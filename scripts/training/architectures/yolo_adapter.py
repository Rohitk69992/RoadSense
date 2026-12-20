"""Official Ultralytics YOLO adapter (YOLO11n, YOLO11x, YOLO26x) with callback persistence."""
from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

import yaml

from ..checkpointing import (
    atomic_copy_file,
    atomic_persist_checkpoint,
    inspect_torch_checkpoint_state,
    sha256_file,
)
from ..environment import detect_runtime_environment
from ..optimization.resource_monitor import (
    SafetyThresholds,
    append_telemetry_jsonl,
    evaluate_safety,
    sample_system_metrics,
)
from ..recovery.checkpoint_import import prepare_adapted_ultralytics_checkpoint


def resolve_yolo_data_yaml(data_yaml: Path, out_dir: Path) -> Path:
    """Write a runtime data_resolved.yaml with absolute `path:` without modifying source data.yaml.

    Prevents Ultralytics from resolving `path: .` against cwd/datasets_dir instead of data_yaml.parent.
    """
    raw = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid YOLO data.yaml mapping: {data_yaml}")
    raw_path = raw.get("path")
    base_dir = data_yaml.parent.resolve()
    if raw_path in (None, "", "."):
        resolved_root = base_dir
    else:
        p = Path(str(raw_path))
        resolved_root = p.resolve() if p.is_absolute() else (base_dir / p).resolve()
    resolved = dict(raw)
    resolved["path"] = resolved_root.as_posix()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_yaml = out_dir / "data_resolved.yaml"
    out_yaml.write_text(yaml.safe_dump(resolved, sort_keys=False), encoding="utf-8")
    return out_yaml


class YoloDrivePersistenceCallback:
    """Ultralytics callback persisting checksum-verified latest/best checkpoints during training."""

    def __init__(
        self,
        drive_ckpt_dir: Path | None,
        base_metadata: dict[str, Any],
        persist_every_epochs: int = 2,
        keep_previous_generation: bool = True,
        min_free_disk_gb: float = 0.0,
        stop_file: Path | None = None,
        telemetry_jsonl: Path | None = None,
        safety_thresholds: SafetyThresholds | None = None,
    ) -> None:
        self.drive_ckpt_dir = drive_ckpt_dir
        self.base_metadata = dict(base_metadata)
        self.persist_every_epochs = max(1, int(persist_every_epochs))
        self.keep_previous_generation = keep_previous_generation
        self.min_free_disk_gb = float(min_free_disk_gb)
        self.stop_file = stop_file
        self.telemetry_jsonl = telemetry_jsonl
        self.safety_thresholds = safety_thresholds or SafetyThresholds()
        self.last_best_sha: str | None = None
        self.last_persisted_epoch: int = -1
        self.latest_saves_count: int = 0
        self.best_saves_count: int = 0
        self.persist_errors: list[str] = []
        self.best_path_persisted: str = ""
        self.latest_path_persisted: str = ""
        self.latest_resumable_saved: bool = False
        self.stop_reason: str = ""

    def _safe_persist(self, src: Path, tag: str, extra_meta: dict[str, Any]) -> dict[str, Any] | None:
        assert self.drive_ckpt_dir is not None
        meta = {**self.base_metadata, **extra_meta}
        last_err: Exception | None = None
        for attempt in range(2):
            try:
                return atomic_persist_checkpoint(
                    src,
                    self.drive_ckpt_dir,
                    tag,
                    meta,
                    keep_previous_generation=self.keep_previous_generation,
                    min_free_disk_gb=self.min_free_disk_gb,
                )
            except OSError as exc:
                last_err = exc
                if attempt == 0:
                    time.sleep(0.5)
        self.persist_errors.append(f"{tag}: {type(last_err).__name__}: {last_err}")
        return None

    def on_fit_epoch_end(self, trainer: Any) -> None:
        """Check graceful stop sentinel & laptop thermal/RAM/disk safety after each epoch."""
        if self.stop_file is not None and self.stop_file.is_file():
            self.stop_reason = f"Graceful stop requested via {self.stop_file.name}"
            trainer.stop = True
        if self.telemetry_jsonl is not None:
            snap = sample_system_metrics(self.drive_ckpt_dir or Path.cwd())
            snap["epoch"] = int(getattr(trainer, "epoch", -1))
            snap["total_epochs"] = int(getattr(trainer, "epochs", 0) or 0)
            snap["best_fitness"] = float(getattr(trainer, "best_fitness", 0.0) or 0.0)
            level, msgs = evaluate_safety(snap, self.safety_thresholds)
            append_telemetry_jsonl(self.telemetry_jsonl, snap, level=level, messages=msgs)
            if level == "STOP":
                self.stop_reason = "Safety stop triggered: " + "; ".join(msgs)
                trainer.stop = True

    def on_model_save(self, trainer: Any) -> None:
        """Triggered by Ultralytics BaseTrainer.save_model() BEFORE strip_optimizer()."""
        if self.drive_ckpt_dir is None:
            return
        epoch_idx = int(getattr(trainer, "epoch", -1))
        total_epochs = int(getattr(trainer, "epochs", 0) or 0)
        best_fitness = getattr(trainer, "best_fitness", None)
        best_pt = Path(trainer.best) if getattr(trainer, "best", None) else None
        last_pt = Path(trainer.last) if getattr(trainer, "last", None) else None
        save_dir = Path(trainer.save_dir) if getattr(trainer, "save_dir", None) else None

        # 1. Persist best.pt immediately whenever it changes (new best validation fitness)
        best_updated = False
        if best_pt is not None and best_pt.is_file():
            try:
                cur_sha = sha256_file(best_pt)
            except OSError:
                cur_sha = ""
            if cur_sha and cur_sha != self.last_best_sha:
                state_b = inspect_torch_checkpoint_state(best_pt)
                sc = self._safe_persist(
                    best_pt,
                    "best",
                    {
                        "epoch": epoch_idx,
                        "total_epochs": total_epochs,
                        "best_fitness": float(best_fitness) if best_fitness is not None else None,
                        "resumable": state_b["resumable"],
                        "has_optimizer": state_b["has_optimizer"],
                        "has_scaler": state_b["has_scaler"],
                    },
                )
                if sc is not None:
                    self.last_best_sha = cur_sha
                    self.best_saves_count += 1
                    self.best_path_persisted = str(self.drive_ckpt_dir / sc["filename"])
                    best_updated = True

        # 2. Persist resumable last.pt at bounded frequency (every N epochs, epoch 0, final epoch, stop, or new best)
        is_final_ep = total_epochs > 0 and epoch_idx >= (total_epochs - 1)
        is_stop = bool(getattr(trainer, "stop", False))
        due = (
            epoch_idx == 0
            or best_updated
            or is_final_ep
            or is_stop
            or (epoch_idx >= 0 and (epoch_idx + 1) % self.persist_every_epochs == 0)
        )
        if due and last_pt is not None and last_pt.is_file():
            state_l = inspect_torch_checkpoint_state(last_pt)
            # Only overwrite a previously saved resumable latest.pt if this checkpoint is resumable (or unknown locally)
            if state_l["resumable"] is False and self.latest_resumable_saved:
                return
            sc = self._safe_persist(
                last_pt,
                "latest",
                {
                    "epoch": epoch_idx,
                    "total_epochs": total_epochs,
                    "best_fitness": float(best_fitness) if best_fitness is not None else None,
                    "resumable": state_l["resumable"] if state_l["inspected"] else None,
                    "has_optimizer": state_l["has_optimizer"],
                    "has_scaler": state_l["has_scaler"],
                    "has_ema": state_l["has_ema"],
                },
            )
            if sc is not None:
                self.latest_saves_count += 1
                self.last_persisted_epoch = epoch_idx
                self.latest_path_persisted = str(self.drive_ckpt_dir / sc["filename"])
                if state_l["resumable"] is True:
                    self.latest_resumable_saved = True
                if save_dir is not None:
                    for art in ("results.csv", "args.yaml"):
                        try:
                            atomic_copy_file(save_dir / art, self.drive_ckpt_dir / art)
                        except OSError as exc:
                            self.persist_errors.append(f"{art}: {exc}")

    def on_train_end(self, trainer: Any) -> None:
        """Persist final artifacts & updated best.pt without clobbering resumable latest.pt with stripped weights."""
        if self.drive_ckpt_dir is None:
            return
        save_dir = Path(trainer.save_dir) if getattr(trainer, "save_dir", None) else None
        best_pt = Path(trainer.best) if getattr(trainer, "best", None) else None
        if best_pt is not None and best_pt.is_file():
            try:
                cur_sha = sha256_file(best_pt)
            except OSError:
                cur_sha = ""
            if cur_sha and cur_sha != self.last_best_sha:
                state_b = inspect_torch_checkpoint_state(best_pt)
                sc = self._safe_persist(
                    best_pt,
                    "best",
                    {
                        "epoch": int(getattr(trainer, "epoch", -1)),
                        "total_epochs": int(getattr(trainer, "epochs", 0) or 0),
                        "training_completed": True,
                        "resumable": state_b["resumable"],
                        "has_optimizer": state_b["has_optimizer"],
                        "has_scaler": state_b["has_scaler"],
                    },
                )
                if sc is not None:
                    self.last_best_sha = cur_sha
                    self.best_saves_count += 1
                    self.best_path_persisted = str(self.drive_ckpt_dir / sc["filename"])
        if save_dir is not None:
            for art in ("results.csv", "results.png", "args.yaml"):
                try:
                    atomic_copy_file(save_dir / art, self.drive_ckpt_dir / art)
                except OSError as exc:
                    self.persist_errors.append(f"{art}: {exc}")


def train_yolo(
    exp_cfg: dict[str, Any],
    data_yaml: Path,
    local_output_dir: Path,
    drive_ckpt_dir: Path | None,
    dataset_fingerprint: str,
    smoke: bool = False,
    resume_ckpt: Path | None = None,
    experiment_id: str | None = None,
    batch_override: int | None = None,
    workers_override: int | None = None,
    imgsz_override: int | None = None,
    epochs_override: int | None = None,
    nbs_override: int | None = None,
    freeze_override: int | None = None,
    adapt_resume_args: bool = False,
    stop_file: Path | None = None,
    telemetry_jsonl: Path | None = None,
    safety_thresholds: SafetyThresholds | None = None,
    min_free_disk_gb: float = 0.0,
) -> dict[str, Any]:
    """Train or resume YOLO11n / YOLO11x / YOLO26x via the official ultralytics API."""
    import torch
    from ultralytics import YOLO

    env = detect_runtime_environment()
    tr = exp_cfg["training"]
    aug = exp_cfg.get("augmentation", {})
    use_amp = bool(env["cuda_available"])
    epochs = int(epochs_override if epochs_override is not None else (tr["smoke_epochs"] if smoke else tr["epochs"]))
    imgsz = int(imgsz_override if imgsz_override is not None else tr["imgsz"])
    workers_cfg = int(workers_override if workers_override is not None else tr.get("workers", 2))
    eid = experiment_id or f"{exp_cfg['experiment_id']}{'_SMOKE' if smoke else ''}"
    run_name = f"{eid.lower()}" if (experiment_id and experiment_id != exp_cfg["experiment_id"]) else f"{exp_cfg['experiment_id']}{'_smoke' if smoke else ''}"
    persist_every = int(
        tr.get("smoke_drive_persist_every_epochs", 1) if smoke else tr.get("drive_persist_every_epochs", 1)
    )
    primary_batch = int(batch_override if batch_override is not None else tr["batch_size"])
    if batch_override is not None:
        fallback_batches = [b for b in [primary_batch, 4, 2, 1] if b <= primary_batch]
        fallback_batches = list(dict.fromkeys(fallback_batches))
    else:
        fallback_batches = [int(b) for b in exp_cfg.get("oom_fallback_batches", [tr["batch_size"], 4, 2, 1])]

    def _build_cb(batch_used: int) -> YoloDrivePersistenceCallback:
        meta = {
            "experiment_id": eid,
            "architecture": exp_cfg["architecture"],
            "dataset_fingerprint": dataset_fingerprint,
            "imgsz": imgsz,
            "batch_size": batch_used,
            "smoke": smoke,
        }
        return YoloDrivePersistenceCallback(
            drive_ckpt_dir,
            meta,
            persist_every_epochs=persist_every,
            keep_previous_generation=True,
            min_free_disk_gb=min_free_disk_gb,
            stop_file=stop_file,
            telemetry_jsonl=telemetry_jsonl,
            safety_thresholds=safety_thresholds,
        )

    adapt_info: dict[str, Any] | None = None
    if resume_ckpt is not None:
        # Stage persistent checkpoint onto local SSD run dir before invoking official Ultralytics resume=True
        stage_dir = local_output_dir / run_name / "weights"
        stage_dir.mkdir(parents=True, exist_ok=True)
        local_resume = stage_dir / f"resume_{resume_ckpt.name}"
        resolved_data_yaml = resolve_yolo_data_yaml(data_yaml, local_output_dir / run_name)
        if adapt_resume_args:
            adapt_info = prepare_adapted_ultralytics_checkpoint(
                resume_ckpt,
                local_resume,
                data_yaml=resolved_data_yaml,
                project_dir=local_output_dir,
                run_name=run_name,
                batch_size=primary_batch,
                workers=workers_cfg,
                device=0 if env["cuda_available"] else "cpu",
                amp=use_amp,
                nbs=nbs_override,
                seed=int(exp_cfg.get("seed", 42)),
            )
            # Also copy cloud results.csv into run_dir if absent so curves continue seamlessly
            if drive_ckpt_dir is not None:
                cloud_csv = drive_ckpt_dir / "cloud_results.csv"
                target_csv = local_output_dir / run_name / "results.csv"
                if cloud_csv.is_file() and not target_csv.is_file():
                    shutil.copy2(cloud_csv, target_csv)
            # Clear stale optimizer/device cache warnings cleanly before resume
            if env["cuda_available"]:
                torch.cuda.empty_cache()
        else:
            shutil.copy2(resume_ckpt, local_resume)
        model = YOLO(str(local_resume))
        cb = _build_cb(primary_batch)
        model.add_callback("on_fit_epoch_end", cb.on_fit_epoch_end)
        model.add_callback("on_model_save", cb.on_model_save)
        model.add_callback("on_train_end", cb.on_train_end)
        t0 = time.monotonic()
        results = model.train(resume=True)
        elapsed = time.monotonic() - t0
        used_batch = int(getattr(getattr(model, "trainer", None), "batch_size", primary_batch))
        save_dir = Path(model.trainer.save_dir)
    else:
        resolved_data_yaml = resolve_yolo_data_yaml(data_yaml, local_output_dir / run_name)
        used_batch = fallback_batches[0]
        results = None
        save_dir = local_output_dir / run_name
        cb = _build_cb(used_batch)
        t0 = time.monotonic()
        last_oom: Exception | None = None
        for bsz in fallback_batches:
            try:
                ckpt_ref = str(exp_cfg["pretrained_checkpoint"])
                ckpt_p = Path(ckpt_ref)
                if not ckpt_p.is_absolute() and len(ckpt_p.parts) == 1 and drive_ckpt_dir is not None:
                    pre_dir = drive_ckpt_dir.parent.parent / "pretrained"
                    pre_dir.mkdir(parents=True, exist_ok=True)
                    ckpt_ref = str((pre_dir / ckpt_p.name).resolve())
                model = YOLO(ckpt_ref)
                cb = _build_cb(bsz)
                model.add_callback("on_fit_epoch_end", cb.on_fit_epoch_end)
                model.add_callback("on_model_save", cb.on_model_save)
                model.add_callback("on_train_end", cb.on_train_end)
                kwargs: dict[str, Any] = {
                    "data": str(resolved_data_yaml),
                    "epochs": epochs,
                    "imgsz": imgsz,
                    "batch": bsz,
                    "optimizer": str(tr.get("optimizer", "auto")),
                    "lr0": float(tr.get("lr0", 0.01)),
                    "lrf": float(tr.get("lrf", 0.01)),
                    "weight_decay": float(tr.get("weight_decay", 0.0005)),
                    "warmup_epochs": float(tr.get("warmup_epochs", 3.0)),
                    "patience": int(tr.get("patience", 25)),
                    "cos_lr": bool(tr.get("cos_lr", True)),
                    "amp": use_amp,
                    "close_mosaic": int(tr.get("close_mosaic", 10)),
                    "workers": workers_cfg,
                    "save_period": int(tr.get("save_period", 5)),
                    "cache": bool(tr.get("cache", False)),
                    "seed": int(exp_cfg.get("seed", 42)),
                    "project": str(local_output_dir),
                    "name": run_name,
                    "exist_ok": True,
                    "pretrained": True,
                    "fliplr": float(aug.get("fliplr", 0.5)),
                    "flipud": float(aug.get("flipud", 0.0)),
                    "degrees": float(aug.get("degrees", 0.0)),
                    "translate": float(aug.get("translate", 0.1)),
                    "scale": float(aug.get("scale", 0.5)),
                    "perspective": float(aug.get("perspective", 0.0)),
                    "hsv_h": float(aug.get("hsv_h", 0.015)),
                    "hsv_s": float(aug.get("hsv_s", 0.5)),
                    "hsv_v": float(aug.get("hsv_v", 0.4)),
                    "mosaic": float(aug.get("mosaic", 1.0)),
                    "mixup": float(aug.get("mixup", 0.0)),
                    "erasing": float(aug.get("erasing", 0.0)),
                }
                if nbs_override is not None:
                    kwargs["nbs"] = int(nbs_override)
                if freeze_override is not None:
                    kwargs["freeze"] = int(freeze_override)
                if exp_cfg["architecture"] == "YOLO26x" and "end2end" in tr:
                    kwargs["end2end"] = bool(tr["end2end"])
                if torch.cuda.is_available():
                    torch.cuda.reset_peak_memory_stats()
                results = model.train(**kwargs)
                used_batch = bsz
                save_dir = Path(model.trainer.save_dir)
                last_oom = None
                break
            except RuntimeError as exc:
                if "out of memory" in str(exc).lower():
                    last_oom = exc
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    continue
                raise
        elapsed = time.monotonic() - t0
        if last_oom is not None or results is None:
            raise RuntimeError(f"BLOCKED_PENDING_COMPUTE: OOM across batches {fallback_batches}: {last_oom}")

    peak_vram_gib = round(torch.cuda.max_memory_allocated() / (1024**3), 2) if torch.cuda.is_available() else None
    best_pt = save_dir / "weights" / "best.pt"
    last_pt = save_dir / "weights" / "last.pt"

    metrics: dict[str, Any] = {}
    if hasattr(results, "results_dict") and isinstance(results.results_dict, dict):
        rd = results.results_dict
        metrics = {
            "val_precision": rd.get("metrics/precision(B)"),
            "val_recall": rd.get("metrics/recall(B)"),
            "val_map50": rd.get("metrics/mAP50(B)"),
            "val_map50_95": rd.get("metrics/mAP50-95(B)"),
        }
        p, r = metrics.get("val_precision"), metrics.get("val_recall")
        if p is not None and r is not None and (p + r) > 0:
            metrics["val_f1"] = round(2 * p * r / (p + r), 5)

    # Fallback post-run persist ONLY if callback never persisted best/latest (never overwrite resumable latest with stripped)
    if drive_ckpt_dir is not None:
        if not cb.best_path_persisted and best_pt.is_file():
            st = inspect_torch_checkpoint_state(best_pt)
            sc = atomic_persist_checkpoint(
                best_pt, drive_ckpt_dir, "best",
                {**cb.base_metadata, "resumable": st["resumable"], "has_optimizer": st["has_optimizer"]},
            )
            cb.best_path_persisted = str(drive_ckpt_dir / sc["filename"])
        if not cb.latest_path_persisted and last_pt.is_file():
            st = inspect_torch_checkpoint_state(last_pt)
            sc = atomic_persist_checkpoint(
                last_pt, drive_ckpt_dir, "latest",
                {**cb.base_metadata, "resumable": st["resumable"], "has_optimizer": st["has_optimizer"]},
            )
            cb.latest_path_persisted = str(drive_ckpt_dir / sc["filename"])

    trainer_obj = getattr(model, "trainer", None)
    trainer_epochs = int(getattr(trainer_obj, "epochs", epochs) or epochs)
    trainer_args = getattr(trainer_obj, "args", None)
    trainer_nbs = int(getattr(trainer_args, "nbs", nbs_override if nbs_override is not None else 64) or 64)
    final_status = "INTERRUPTED" if cb.stop_reason else "COMPLETE"
    eff_batch = used_batch * max(1, round(trainer_nbs / max(1, used_batch)))
    epochs_done = int(getattr(trainer_obj, "epoch", trainer_epochs - 1)) + 1 if cb.stop_reason else trainer_epochs

    return {
        "status": final_status,
        "failure_reason": cb.stop_reason,
        "experiment_id": eid,
        "architecture": exp_cfg["architecture"],
        "physical_batch_size": used_batch,
        "effective_batch_size": eff_batch,
        "image_resolution": imgsz,
        "precision": "fp16" if use_amp else "fp32",
        "epochs_completed": epochs_done,
        "epochs_target": trainer_epochs,
        "training_duration_sec": round(elapsed, 2),
        "gpu_model": env.get("gpu_name") or "UNKNOWN",
        "peak_gpu_memory_gib": peak_vram_gib,
        "save_dir": str(save_dir),
        "best_checkpoint_path": cb.best_path_persisted or str(best_pt),
        "latest_checkpoint_path": cb.latest_path_persisted or str(last_pt),
        "extra_metrics": {
            "drive_best_saves": cb.best_saves_count,
            "drive_latest_saves": cb.latest_saves_count,
            "drive_last_persisted_epoch": cb.last_persisted_epoch,
            "drive_persist_errors": cb.persist_errors,
            "resumed_from": str(resume_ckpt) if resume_ckpt else None,
            "adapt_info": adapt_info,
        },
        **metrics,
    }
