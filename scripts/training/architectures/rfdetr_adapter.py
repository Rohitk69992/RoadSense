"""Official Roboflow RF-DETR adapter (RFDETRLarge [Apache 2.0] and RFDETR2XLarge [PML 1.0])."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ..checkpointing import atomic_persist_checkpoint
from ..environment import detect_runtime_environment


def train_rfdetr(
    exp_cfg: dict[str, Any],
    rfdetr_dataset_dir: Path,
    local_output_dir: Path,
    drive_ckpt_dir: Path | None,
    dataset_fingerprint: str,
    smoke: bool = False,
    resume_ckpt: Path | None = None,
    gradient_checkpointing: bool = False,
    resolution_override: int | None = None,
) -> dict[str, Any]:
    """Train or resume RFDETRLarge / RFDETR2XLarge via the official rfdetr Python API.

    Expects `rfdetr_dataset_dir` with train/, valid/, test/ subfolders containing `_annotations.coco.json`.
    Note: `gradient_checkpointing=True` is a constructor-only RF-DETR option.
    """
    try:
        import rfdetr
    except ImportError as exc:
        raise RuntimeError(f"BLOCKED_PENDING_COMPATIBILITY: rfdetr not installed ({exc})") from exc
    import torch

    cls_name = str(exp_cfg["model_class"])
    if not hasattr(rfdetr, cls_name):
        raise RuntimeError(
            f"BLOCKED_PENDING_COMPATIBILITY: {cls_name} unavailable in installed rfdetr package. "
            "For RFDETR2XLarge install pip install 'rfdetr[plus,train]'."
        )
    model_cls = getattr(rfdetr, cls_name)
    env = detect_runtime_environment()
    tr = exp_cfg["training"]
    epochs = int(tr["smoke_epochs"] if smoke else tr["epochs"])
    resolution = int(resolution_override if resolution_override is not None else tr["resolution"])
    target_eff = int(tr["batch_size"]) * int(tr["grad_accum_steps"])
    fallback_batches = [int(b) for b in exp_cfg.get("oom_fallback_batches", [tr["batch_size"], 2, 1])]
    out_dir = local_output_dir / f"{exp_cfg['experiment_id']}{'_smoke' if smoke else ''}"
    out_dir.mkdir(parents=True, exist_ok=True)

    used_batch = fallback_batches[0]
    used_accum = max(1, target_eff // used_batch)
    t0 = time.monotonic()
    last_oom: Exception | None = None

    for bsz in fallback_batches:
        accum = max(1, target_eff // bsz)
        try:
            ctor_kwargs: dict[str, Any] = {}
            if gradient_checkpointing:
                ctor_kwargs["gradient_checkpointing"] = True
            model = model_cls(**ctor_kwargs)
            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
            kwargs: dict[str, Any] = {
                "dataset_dir": str(rfdetr_dataset_dir),
                "epochs": epochs,
                "batch_size": bsz,
                "grad_accum_steps": accum,
                "resolution": resolution,
                "lr": float(tr.get("lr", 1e-4)),
                "lr_encoder": float(tr.get("lr_encoder", 1.5e-4)),
                "weight_decay": float(tr.get("weight_decay", 1e-4)),
                "early_stopping": bool(tr.get("early_stopping", True)),
                "use_ema": bool(tr.get("use_ema", True)),
                "checkpoint_interval": int(tr.get("checkpoint_interval", 5)),
                "num_workers": int(tr.get("workers", 2)),
                "output_dir": str(out_dir),
            }
            if resume_ckpt is not None:
                kwargs["resume"] = str(resume_ckpt)
            model.train(**kwargs)
            used_batch = bsz
            used_accum = accum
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
    if last_oom is not None:
        raise RuntimeError(f"BLOCKED_PENDING_COMPUTE: {cls_name} OOM across batches {fallback_batches}: {last_oom}")

    peak_vram_gib = round(torch.cuda.max_memory_allocated() / (1024**3), 2) if torch.cuda.is_available() else None
    # Locate official checkpoints (checkpoint_best_total.pth / checkpoint_best_ema.pth / checkpoint.pth)
    best_candidates = [out_dir / n for n in ("checkpoint_best_total.pth", "checkpoint_best_ema.pth", "checkpoint_best_regular.pth")]
    best_pth = next((p for p in best_candidates if p.is_file()), None)
    latest_pth = out_dir / "checkpoint.pth"

    persisted: dict[str, str] = {}
    if drive_ckpt_dir is not None:
        meta = {
            "experiment_id": exp_cfg["experiment_id"],
            "architecture": exp_cfg["architecture"],
            "dataset_fingerprint": dataset_fingerprint,
            "resolution": resolution,
            "batch_size": used_batch,
            "grad_accum_steps": used_accum,
            "smoke": smoke,
        }
        if best_pth and best_pth.is_file():
            sc = atomic_persist_checkpoint(best_pth, drive_ckpt_dir, "best", meta)
            persisted["best"] = str(drive_ckpt_dir / sc["filename"])
        if latest_pth.is_file():
            sc = atomic_persist_checkpoint(latest_pth, drive_ckpt_dir, "latest", meta)
            persisted["latest"] = str(drive_ckpt_dir / sc["filename"])

    return {
        "status": "COMPLETE",
        "architecture": exp_cfg["architecture"],
        "activation_checkpointing": bool(gradient_checkpointing),
        "image_resolution": resolution,
        "physical_batch_size": used_batch,
        "effective_batch_size": used_batch * used_accum,
        "epochs_completed": epochs,
        "training_duration_sec": round(elapsed, 2),
        "gpu_model": env.get("gpu_name") or "UNKNOWN",
        "peak_gpu_memory_gib": peak_vram_gib,
        "save_dir": str(out_dir),
        "best_checkpoint_path": persisted.get("best", str(best_pth or "")),
        "latest_checkpoint_path": persisted.get("latest", str(latest_pth)),
    }
