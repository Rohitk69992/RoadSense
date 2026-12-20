"""Atomic checkpoint persistence, SHA-256 verification, and resume-compatibility guards."""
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


def atomic_persist_checkpoint(
    src_ckpt: Path,
    dest_dir: Path,
    tag: str,  # "latest" | "best"
    metadata: dict[str, Any],
) -> dict[str, Any]:
    """Atomically copy a checkpoint + metadata sidecar to persistent storage (e.g. Google Drive).

    Verifies byte length AND SHA-256 after copy so partial Drive syncs never corrupt saved state.
    """
    if not src_ckpt.is_file():
        raise FileNotFoundError(f"Source checkpoint missing: {src_ckpt}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    src_sha = sha256_file(src_ckpt)
    src_size = src_ckpt.stat().st_size

    dst_ckpt = dest_dir / f"{tag}{src_ckpt.suffix}"
    tmp_ckpt = dest_dir / f".{tag}{src_ckpt.suffix}.{os.getpid()}.tmp"
    shutil.copy2(src_ckpt, tmp_ckpt)
    if tmp_ckpt.stat().st_size != src_size or sha256_file(tmp_ckpt) != src_sha:
        tmp_ckpt.unlink(missing_ok=True)
        raise RuntimeError(f"Checkpoint verification failed during persist to {dst_ckpt}")
    os.replace(tmp_ckpt, dst_ckpt)

    sidecar = {
        **metadata,
        "tag": tag,
        "filename": dst_ckpt.name,
        "size_bytes": src_size,
        "sha256": src_sha,
        "persisted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    meta_path = dest_dir / f"{tag}.meta.json"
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
    """Best-effort inspection of resumable keys inside a PyTorch/Ultralytics .pt checkpoint."""
    info: dict[str, Any] = {
        "inspected": False,
        "resumable": None,
        "epoch": None,
        "has_optimizer": None,
        "has_scaler": None,
        "has_ema": None,
        "best_fitness": None,
    }
    try:
        import torch

        obj = torch.load(str(ckpt_path), map_location="cpu", weights_only=False)
        if isinstance(obj, dict):
            has_opt = obj.get("optimizer") is not None
            has_scaler = obj.get("scaler") is not None
            ep = obj.get("epoch")
            bf = obj.get("best_fitness")
            info.update({
                "inspected": True,
                "resumable": bool(has_opt and isinstance(ep, int) and ep >= 0),
                "epoch": int(ep) if isinstance(ep, int) else None,
                "has_optimizer": has_opt,
                "has_scaler": has_scaler,
                "has_ema": obj.get("ema") is not None,
                "best_fitness": float(bf) if bf is not None else None,
            })
    except Exception:
        pass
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
