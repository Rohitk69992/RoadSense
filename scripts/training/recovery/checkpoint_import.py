"""Trusted checkpoint import & verification utility for Google Colab -> local Windows migration.

Never modifies original imported files inside `artifacts/checkpoint_imports/<EXP>/`.
Classifies resume compatibility explicitly as:
- EXACT_STATEFUL_RESUME
- HARDWARE_ADAPTED_STATEFUL_CONTINUATION
- WEIGHT_ONLY_CONTINUATION
- FRESH_TRAINING_REQUIRED
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from ..checkpointing import inspect_torch_checkpoint_state, sha256_file


def verify_imported_checkpoint(
    import_dir: Path,
    expected_experiment_id: str,
    expected_architecture: str,
    expected_dataset_fingerprint: str,
    tag: str = "latest",
) -> dict[str, Any]:
    """Verify imported checkpoint directory integrity, metadata, and resumable state."""
    report: dict[str, Any] = {
        "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "import_dir": str(import_dir),
        "tag": tag,
        "exists": False,
        "checksum_ok": False,
        "experiment_id_ok": False,
        "architecture_ok": False,
        "dataset_fingerprint_ok": False,
        "resumable": False,
        "epoch": None,
        "total_epochs": None,
        "has_optimizer": None,
        "has_scaler": None,
        "has_ema": None,
        "has_lr_scheduler": None,
        "original_framework_version": None,
        "original_train_args": None,
        "sha256_actual": None,
        "sha256_expected": None,
        "size_bytes": None,
        "auxiliary_files": [],
        "resume_classification": "FRESH_TRAINING_REQUIRED",
        "issues": [],
    }

    if not import_dir.is_dir():
        report["issues"].append(f"Import directory not found: {import_dir}")
        return report

    for aux in ("args.yaml", "results.csv", "best.pt", "best.meta.json", "latest.pt", "latest.meta.json"):
        if (import_dir / aux).is_file():
            report["auxiliary_files"].append(aux)

    meta_path = import_dir / f"{tag}.meta.json"
    meta: dict[str, Any] = {}
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        report["sha256_expected"] = meta.get("sha256")
        report["experiment_id_ok"] = meta.get("experiment_id") == expected_experiment_id
        report["architecture_ok"] = meta.get("architecture") == expected_architecture
        report["dataset_fingerprint_ok"] = meta.get("dataset_fingerprint") == expected_dataset_fingerprint
        report["total_epochs"] = meta.get("total_epochs")
        if not report["experiment_id_ok"]:
            report["issues"].append(f"Experiment ID mismatch: saved={meta.get('experiment_id')} expected={expected_experiment_id}")
        if not report["architecture_ok"]:
            report["issues"].append(f"Architecture mismatch: saved={meta.get('architecture')} expected={expected_architecture}")
        if not report["dataset_fingerprint_ok"]:
            report["issues"].append(f"Dataset fingerprint mismatch: saved={meta.get('dataset_fingerprint')} expected={expected_dataset_fingerprint}")
        ckpt_name = str(meta.get("filename", f"{tag}.pt"))
    else:
        ckpt_name = f"{tag}.pt"
        report["issues"].append(f"Missing sidecar {meta_path.name}; cannot verify original experiment/dataset metadata without sidecar.")

    ckpt_path = import_dir / ckpt_name
    if not ckpt_path.is_file():
        report["issues"].append(f"Checkpoint file missing: {ckpt_path}")
        return report

    report["exists"] = True
    report["checkpoint_path"] = str(ckpt_path)
    report["size_bytes"] = ckpt_path.stat().st_size
    actual_sha = sha256_file(ckpt_path)
    report["sha256_actual"] = actual_sha
    if report["sha256_expected"]:
        size_ok = meta.get("size_bytes") is None or report["size_bytes"] == meta.get("size_bytes")
        report["checksum_ok"] = bool(size_ok and actual_sha == report["sha256_expected"])
        if not report["checksum_ok"]:
            report["issues"].append("SHA-256 or byte-size mismatch between checkpoint file and metadata sidecar.")
    else:
        report["checksum_ok"] = False

    # Inspect internal checkpoint tensors (trusted RoadSense checkpoint only)
    st = inspect_torch_checkpoint_state(ckpt_path)
    report["epoch"] = st.get("epoch") if st.get("epoch") is not None else meta.get("epoch")
    report["has_optimizer"] = st.get("has_optimizer") if st.get("inspected") else meta.get("has_optimizer")
    report["has_scaler"] = st.get("has_scaler") if st.get("inspected") else meta.get("has_scaler")
    report["has_ema"] = st.get("has_ema") if st.get("inspected") else meta.get("has_ema")
    report["has_lr_scheduler"] = st.get("has_lr_scheduler")
    report["original_framework_version"] = st.get("version")
    report["best_fitness"] = st.get("best_fitness") if st.get("best_fitness") is not None else meta.get("best_fitness")

    orig_args = st.get("train_args")
    args_yaml = import_dir / "args.yaml"
    if orig_args is None and args_yaml.is_file():
        orig_args = yaml.safe_load(args_yaml.read_text(encoding="utf-8"))
    report["original_train_args"] = orig_args

    resumable = bool(st.get("resumable") if st.get("inspected") else meta.get("resumable"))
    report["resumable"] = resumable

    if report["checksum_ok"] and report["experiment_id_ok"] and report["architecture_ok"] and report["dataset_fingerprint_ok"]:
        if resumable and report["has_optimizer"]:
            report["resume_classification"] = "HARDWARE_ADAPTED_STATEFUL_CONTINUATION"
        else:
            report["resume_classification"] = "WEIGHT_ONLY_CONTINUATION"
    elif report["exists"] and st.get("inspected") and report["dataset_fingerprint_ok"] and report["architecture_ok"]:
        report["resume_classification"] = "WEIGHT_ONLY_CONTINUATION"
    else:
        report["resume_classification"] = "FRESH_TRAINING_REQUIRED"

    return report


def stage_imported_checkpoint_for_local_continuation(
    import_dir: Path,
    local_ckpt_dir: Path,
    verification: dict[str, Any],
    continuation_experiment_id: str,
    target_batch_size: int | None = None,
    target_workers: int | None = None,
    local_data_yaml: Path | None = None,
) -> dict[str, Any]:
    """Copy verified imported checkpoint into local_ckpt_dir without mutating original import.

    Also writes `import_provenance.json` recording parent cloud run ID and any adapted args.
    """
    if not verification.get("exists"):
        raise FileNotFoundError("Cannot stage non-existent imported checkpoint.")
    src_ckpt = Path(verification["checkpoint_path"])
    local_ckpt_dir.mkdir(parents=True, exist_ok=True)
    dst_ckpt = local_ckpt_dir / src_ckpt.name
    shutil.copy2(src_ckpt, dst_ckpt)

    # Copy best.pt and results.csv/args.yaml as reference copies if present
    for ref_name in ("best.pt", "best.meta.json", "results.csv", "args.yaml"):
        ref_src = import_dir / ref_name
        if ref_src.is_file() and not (local_ckpt_dir / f"cloud_{ref_name}").exists():
            shutil.copy2(ref_src, local_ckpt_dir / f"cloud_{ref_name}")

    orig_args = verification.get("original_train_args") or {}
    adaptations: dict[str, Any] = {}
    if target_batch_size is not None and orig_args.get("batch") != target_batch_size:
        adaptations["batch"] = {"cloud": orig_args.get("batch"), "local": target_batch_size}
    if target_workers is not None and orig_args.get("workers") != target_workers:
        adaptations["workers"] = {"cloud": orig_args.get("workers"), "local": target_workers}
    if local_data_yaml is not None:
        adaptations["data"] = {"cloud": orig_args.get("data"), "local": local_data_yaml.resolve().as_posix()}

    provenance = {
        "continuation_experiment_id": continuation_experiment_id,
        "parent_experiment_id": "EXP-001",
        "source_import_dir": str(import_dir),
        "source_sha256": verification.get("sha256_actual"),
        "recovered_epoch": verification.get("epoch"),
        "total_epochs": verification.get("total_epochs"),
        "resume_classification": (
            "EXACT_STATEFUL_RESUME"
            if (verification.get("resumable") and not adaptations)
            else verification.get("resume_classification")
        ),
        "hardware_adaptations": adaptations,
        "staged_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (local_ckpt_dir / "import_provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")

    # Sidecar for local continuation experiment
    sidecar = {
        "experiment_id": continuation_experiment_id,
        "parent_experiment_id": "EXP-001",
        "architecture": (orig_args.get("model") or "YOLO11n") if not verification.get("architecture_ok") else "YOLO11n",
        "dataset_fingerprint": json.loads((import_dir / "latest.meta.json").read_text(encoding="utf-8")).get("dataset_fingerprint")
        if (import_dir / "latest.meta.json").is_file()
        else None,
        "epoch": verification.get("epoch"),
        "total_epochs": verification.get("total_epochs"),
        "best_fitness": verification.get("best_fitness"),
        "resumable": verification.get("resumable"),
        "has_optimizer": verification.get("has_optimizer"),
        "has_scaler": verification.get("has_scaler"),
        "has_ema": verification.get("has_ema"),
        "tag": "latest",
        "filename": dst_ckpt.name,
        "size_bytes": dst_ckpt.stat().st_size,
        "sha256": sha256_file(dst_ckpt),
        "resume_classification": provenance["resume_classification"],
        "persisted_at": provenance["staged_at"],
    }
    (local_ckpt_dir / "latest.meta.json").write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")
    return provenance


def prepare_adapted_ultralytics_checkpoint(
    src_ckpt: Path,
    dst_ckpt: Path,
    data_yaml: Path,
    project_dir: Path,
    run_name: str,
    batch_size: int | None = None,
    workers: int | None = None,
    device: str | int = 0,
    amp: bool = True,
    nbs: int | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """Create a hardware-adapted copy of a trusted Ultralytics checkpoint for official `resume=True`.

    Preserves model weights, EMA, optimizer state, scaler state, epoch, and best_fitness verbatim!
    Updates ONLY hardware/path keys inside `train_args` (data, project, name, save_dir, batch,
    workers, device, amp, nbs) so Ultralytics official `resume=True` works cleanly on Windows/4GB GPU.
    """
    import torch

    obj = torch.load(str(src_ckpt), map_location="cpu", weights_only=False)
    if not isinstance(obj, dict) or obj.get("optimizer") is None or int(obj.get("epoch", -1)) < 0:
        raise RuntimeError(f"Checkpoint {src_ckpt} lacks resumable optimizer/epoch state.")

    orig_args = dict(obj.get("train_args") or {})
    changes: dict[str, Any] = {}

    def _set(key: str, new_val: Any) -> None:
        if new_val is not None and orig_args.get(key) != new_val:
            changes[key] = {"from": orig_args.get(key), "to": new_val}
            orig_args[key] = new_val

    _set("data", data_yaml.resolve().as_posix())
    _set("project", project_dir.resolve().as_posix())
    _set("name", run_name)
    _set("save_dir", (project_dir / run_name).resolve().as_posix())
    _set("batch", int(batch_size) if batch_size is not None else None)
    _set("workers", int(workers) if workers is not None else None)
    _set("device", device)
    _set("amp", bool(amp))
    _set("cache", False)
    if nbs is not None:
        _set("nbs", int(nbs))
    if seed is not None:
        _set("seed", int(seed))
    # Clear stale Linux resume path inside train_args so Ultralytics uses the local file
    _set("model", str(dst_ckpt.resolve()))
    _set("resume", True)

    # Normalize 4D optimizer state tensors (e.g. Colab T4 channels_last NHWC -> local NCHW contiguous)
    # so PyTorch _fused_adam on RTX 3050 matches model parameter memory layout with zero numeric loss.
    normalized_states = 0
    opt_state = obj.get("optimizer")
    if isinstance(opt_state, dict) and isinstance(opt_state.get("state"), dict):
        for st_entry in opt_state["state"].values():
            if not isinstance(st_entry, dict):
                continue
            for sk, sv in list(st_entry.items()):
                if torch.is_tensor(sv) and sv.ndim == 4 and not sv.is_contiguous():
                    st_entry[sk] = sv.contiguous(memory_format=torch.contiguous_format)
                    normalized_states += 1
        if normalized_states > 0:
            changes["optimizer_state_memory_format"] = {
                "from": "channels_last (NHWC) / non-contiguous",
                "to": "contiguous_format (NCHW)",
                "tensors_converted": normalized_states,
            }

    obj["train_args"] = orig_args
    dst_ckpt.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst_ckpt.with_suffix(dst_ckpt.suffix + ".tmp")
    torch.save(obj, str(tmp))
    import os

    os.replace(tmp, dst_ckpt)
    return {
        "adapted_checkpoint": str(dst_ckpt),
        "epoch": int(obj["epoch"]),
        "has_optimizer": obj.get("optimizer") is not None,
        "has_scaler": obj.get("scaler") is not None,
        "has_ema": obj.get("ema") is not None,
        "optimizer_state_tensors_normalized": normalized_states,
        "train_args_changes": changes,
    }
