"""Official Ultralytics YOLO adapter (YOLO11n, YOLO11x, YOLO26x)."""
from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

from ..checkpointing import atomic_persist_checkpoint
from ..environment import detect_runtime_environment


def train_yolo(
    exp_cfg: dict[str, Any],
    data_yaml: Path,
    local_output_dir: Path,
    drive_ckpt_dir: Path | None,
    dataset_fingerprint: str,
    smoke: bool = False,
    resume_ckpt: Path | None = None,
) -> dict[str, Any]:
    """Train or resume YOLO11n / YOLO11x / YOLO26x via the official ultralytics API."""
    import torch
    from ultralytics import YOLO

    env = detect_runtime_environment()
    tr = exp_cfg["training"]
    aug = exp_cfg.get("augmentation", {})
    use_amp = bool(env["cuda_available"])
    epochs = int(tr["smoke_epochs"] if smoke else tr["epochs"])
    imgsz = int(tr["imgsz"])
    fallback_batches = [int(b) for b in exp_cfg.get("oom_fallback_batches", [tr["batch_size"], 4, 2, 1])]
    if resume_ckpt is not None:
        # Official Ultralytics exact state resumption (optimizer, scheduler, scaler, epoch, EMA)
        model = YOLO(str(resume_ckpt))
        t0 = time.monotonic()
        results = model.train(resume=True)
        elapsed = time.monotonic() - t0
        used_batch = int(tr["batch_size"])
        save_dir = Path(model.trainer.save_dir)
    else:
        used_batch = fallback_batches[0]
        results = None
        save_dir = local_output_dir / exp_cfg["experiment_id"]
        t0 = time.monotonic()
        last_oom: Exception | None = None
        for bsz in fallback_batches:
            try:
                model = YOLO(str(exp_cfg["pretrained_checkpoint"]))
                kwargs: dict[str, Any] = {
                    "data": str(data_yaml),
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
                    "workers": int(tr.get("workers", 2)),
                    "save_period": int(tr.get("save_period", 5)),
                    "cache": bool(tr.get("cache", False)),
                    "seed": int(exp_cfg.get("seed", 42)),
                    "project": str(local_output_dir),
                    "name": f"{exp_cfg['experiment_id']}{'_smoke' if smoke else ''}",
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

    # Persist best + latest checkpoints atomically to Google Drive if mounted
    persisted: dict[str, str] = {}
    if drive_ckpt_dir is not None:
        meta = {
            "experiment_id": exp_cfg["experiment_id"],
            "architecture": exp_cfg["architecture"],
            "dataset_fingerprint": dataset_fingerprint,
            "imgsz": imgsz,
            "batch_size": used_batch,
            "smoke": smoke,
        }
        if best_pt.is_file():
            sc = atomic_persist_checkpoint(best_pt, drive_ckpt_dir, "best", meta)
            persisted["best"] = str(drive_ckpt_dir / sc["filename"])
        if last_pt.is_file():
            sc = atomic_persist_checkpoint(last_pt, drive_ckpt_dir, "latest", meta)
            persisted["latest"] = str(drive_ckpt_dir / sc["filename"])
        for art_name in ("results.csv", "results.png", "args.yaml"):
            ap = save_dir / art_name
            if ap.is_file():
                shutil.copy2(ap, drive_ckpt_dir / art_name)

    return {
        "status": "COMPLETE",
        "architecture": exp_cfg["architecture"],
        "physical_batch_size": used_batch,
        "effective_batch_size": used_batch,
        "epochs_completed": epochs,
        "training_duration_sec": round(elapsed, 2),
        "gpu_model": env.get("gpu_name") or "UNKNOWN",
        "peak_gpu_memory_gib": peak_vram_gib,
        "save_dir": str(save_dir),
        "best_checkpoint_path": persisted.get("best", str(best_pt)),
        "latest_checkpoint_path": persisted.get("latest", str(last_pt)),
        **metrics,
    }
