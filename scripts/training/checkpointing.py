"""Atomic checkpoint persistence, generation backups, SHA-256 verification, and resume guards."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_disk_space_for_file(dest_dir: Path, required_bytes: int, min_free_gb: float = 0.0) -> None:
    """Verify destination filesystem can fit a checkpoint write plus safety headroom."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    free_bytes = shutil.disk_usage(dest_dir).free
    reserve_bytes = int(min_free_gb * (1024**3))
    # Require space for temp copy + generation backup safety margin (2x size or min_free_gb)
    needed = max(required_bytes * 2, required_bytes + reserve_bytes)
    if free_bytes < needed:
        raise OSError(
            f"Insufficient disk space at {dest_dir}: free={free_bytes / (1024**3):.2f} GiB, "
            f"needed={needed / (1024**3):.2f} GiB (checkpoint={required_bytes / (1024**2):.1f} MiB)"
        )


def atomic_persist_checkpoint(
    src_ckpt: Path,
    dest_dir: Path,
    tag: str,  # "latest" | "best"
    metadata: dict[str, Any],
    keep_previous_generation: bool = True,
    min_free_disk_gb: float = 0.0,
) -> dict[str, Any]:
    """Atomically copy a checkpoint + metadata sidecar to persistent storage (SSD or Drive).

    Verifies byte length AND SHA-256 BEFORE promoting temp -> dst, and optionally retains
    the previous valid generation (`{tag}.prev{suffix}` + `{tag}.prev.meta.json`) so an
    interrupted write can never destroy the only recovery point.
    """
    if not src_ckpt.is_file():
        raise FileNotFoundError(f"Source checkpoint missing: {src_ckpt}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    src_sha = sha256_file(src_ckpt)
    src_size = src_ckpt.stat().st_size

    if min_free_disk_gb > 0:
        ensure_disk_space_for_file(dest_dir, src_size, min_free_gb=min_free_disk_gb)

    dst_ckpt = dest_dir / f"{tag}{src_ckpt.suffix}"
    tmp_ckpt = dest_dir / f".{tag}{src_ckpt.suffix}.{os.getpid()}.tmp"
    shutil.copy2(src_ckpt, tmp_ckpt)
    if tmp_ckpt.stat().st_size != src_size or sha256_file(tmp_ckpt) != src_sha:
        tmp_ckpt.unlink(missing_ok=True)
        raise RuntimeError(f"Checkpoint verification failed during persist to {dst_ckpt}")

    meta_path = dest_dir / f"{tag}.meta.json"

    # Retain previous valid generation before promoting new file
    if keep_previous_generation and dst_ckpt.is_file():
        prev_ckpt = dest_dir / f"{tag}.prev{src_ckpt.suffix}"
        prev_meta = dest_dir / f"{tag}.prev.meta.json"
        try:
            # Verify existing dst matches its sidecar before rotating to .prev
            rotate_ok = True
            if meta_path.is_file():
                old_meta = json.loads(meta_path.read_text(encoding="utf-8"))
                if dst_ckpt.stat().st_size != old_meta.get("size_bytes"):
                    rotate_ok = False
                elif sha256_file(dst_ckpt) != old_meta.get("sha256"):
                    rotate_ok = False
            if rotate_ok:
                tmp_prev = dest_dir / f".{tag}.prev{src_ckpt.suffix}.{os.getpid()}.tmp"
                shutil.copy2(dst_ckpt, tmp_prev)
                os.replace(tmp_prev, prev_ckpt)
                if meta_path.is_file():
                    tmp_prev_meta = dest_dir / f".{tag}.prev.meta.{os.getpid()}.tmp"
                    shutil.copy2(meta_path, tmp_prev_meta)
                    os.replace(tmp_prev_meta, prev_meta)
        except Exception:
            # Never block promoting the new verified checkpoint if .prev rotation fails
            pass

    os.replace(tmp_ckpt, dst_ckpt)

    sidecar = {
        **metadata,
        "tag": tag,
        "filename": dst_ckpt.name,
        "size_bytes": src_size,
        "sha256": src_sha,
        "persisted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    tmp_meta = dest_dir / f".{tag}.meta.{os.getpid()}.tmp"
    tmp_meta.write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_meta, meta_path)
    return sidecar


def atomic_copy_file(src: Path, dst: Path) -> None:
    """Atomically copy an auxiliary artifact (CSV/YAML/PNG) without leaving partial files."""
    if not src.is_file():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.{os.getpid()}.tmp")
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def inspect_torch_checkpoint_state(ckpt_path: Path) -> dict[str, Any]:
    """Inspect resumable state inside a trusted PyTorch/Ultralytics .pt/.pth checkpoint."""
    info: dict[str, Any] = {
        "inspected": False,
        "resumable": None,
        "epoch": None,
        "has_optimizer": None,
        "has_scaler": None,
        "has_ema": None,
        "has_lr_scheduler": None,
        "best_fitness": None,
        "train_args": None,
        "version": None,
    }
    try:
        import torch

        # Only deserialize trusted checkpoints originating from the user's own RoadSense workflow.
        obj = torch.load(str(ckpt_path), map_location="cpu", weights_only=False)
        if isinstance(obj, dict):
            has_opt = obj.get("optimizer") is not None
            has_scaler = obj.get("scaler") is not None
            has_sched = obj.get("lr_scheduler") is not None or obj.get("scheduler") is not None
            ep = obj.get("epoch")
            bf = obj.get("best_fitness")
            ta = obj.get("train_args")
            info.update({
                "inspected": True,
                "resumable": bool(has_opt and isinstance(ep, int) and ep >= 0),
                "epoch": int(ep) if isinstance(ep, int) else None,
                "has_optimizer": has_opt,
                "has_scaler": has_scaler,
                "has_ema": obj.get("ema") is not None,
                "has_lr_scheduler": has_sched,
                "best_fitness": float(bf) if bf is not None else None,
                "train_args": dict(ta) if isinstance(ta, dict) else None,
                "version": str(obj.get("version")) if obj.get("version") is not None else None,
            })
    except Exception as exc:
        info["inspect_error"] = f"{type(exc).__name__}: {exc}"
    return info


def verify_resume_compatibility(
    ckpt_dir: Path,
    expected_architecture: str,
    expected_dataset_fingerprint: str,
    tag: str = "latest",
    expected_experiment_id: str | None = None,
) -> tuple[bool, Path | None, str]:
    """Verify persisted checkpoint integrity and compatibility before resuming training."""
    meta_path = ckpt_dir / f"{tag}.meta.json"
    if not meta_path.is_file():
        return False, None, f"Missing metadata sidecar: {meta_path.name}"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    ckpt_path = ckpt_dir / str(meta.get("filename", ""))
    if not ckpt_path.is_file():
        return False, None, f"Missing checkpoint file: {ckpt_path.name}"
    if expected_experiment_id is not None and meta.get("experiment_id") != expected_experiment_id:
        return (
            False,
            None,
            f"Experiment ID mismatch: saved={meta.get('experiment_id')} expected={expected_experiment_id}",
        )
    if meta.get("architecture") != expected_architecture:
        return False, None, f"Architecture mismatch: saved={meta.get('architecture')} expected={expected_architecture}"
    if meta.get("dataset_fingerprint") != expected_dataset_fingerprint:
        return False, None, f"Dataset fingerprint mismatch: saved={meta.get('dataset_fingerprint')} expected={expected_dataset_fingerprint}"
    if meta.get("resumable") is False:
        return False, None, "Persisted checkpoint is marked non-resumable (likely stripped final weights)"
    if ckpt_path.stat().st_size != meta.get("size_bytes") or sha256_file(ckpt_path) != meta.get("sha256"):
        return False, None, "Checkpoint checksum verification failed (corrupted or truncated file)"
    return True, ckpt_path, "OK"


def verify_resume_with_fallback(
    ckpt_dir: Path,
    expected_architecture: str,
    expected_dataset_fingerprint: str,
    tag: str = "latest",
    expected_experiment_id: str | None = None,
) -> tuple[bool, Path | None, str, bool]:
    """Verify primary checkpoint; if corrupted/missing, fall back to previous generation (.prev).

    Returns (ok, ckpt_path, reason, used_previous_generation).
    """
    ok, path, reason = verify_resume_compatibility(
        ckpt_dir, expected_architecture, expected_dataset_fingerprint, tag=tag, expected_experiment_id=expected_experiment_id
    )
    if ok:
        return True, path, reason, False
    prev_meta_path = ckpt_dir / f"{tag}.prev.meta.json"
    if not prev_meta_path.is_file():
        return False, None, reason, False
    meta = json.loads(prev_meta_path.read_text(encoding="utf-8"))
    # Locate matching .prev checkpoint file (filename recorded in sidecar was original dst; swap to .prev suffix)
    orig_name = str(meta.get("filename", ""))
    suffix = Path(orig_name).suffix if orig_name else ".pt"
    prev_ckpt = ckpt_dir / f"{tag}.prev{suffix}"
    if not prev_ckpt.is_file():
        return False, None, f"{reason}; previous generation missing", False
    if expected_experiment_id is not None and meta.get("experiment_id") != expected_experiment_id:
        return False, None, f"{reason}; previous generation experiment ID mismatch", False
    if meta.get("architecture") != expected_architecture or meta.get("dataset_fingerprint") != expected_dataset_fingerprint:
        return False, None, f"{reason}; previous generation incompatible", False
    if meta.get("resumable") is False:
        return False, None, f"{reason}; previous generation non-resumable", False
    if prev_ckpt.stat().st_size != meta.get("size_bytes") or sha256_file(prev_ckpt) != meta.get("sha256"):
        return False, None, f"{reason}; previous generation checksum failed", False
    return True, prev_ckpt, f"Recovered from previous generation after primary failure: {reason}", True
