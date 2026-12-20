"""Official Peterande/D-FINE adapter (Apache 2.0) generating custom COCO config YAML and launching train.py."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from ..checkpointing import atomic_persist_checkpoint
from ..environment import detect_runtime_environment


def write_dfine_dataset_config(
    out_yaml: Path,
    base_config_in_repo: str,
    coco_root: Path,
    epochs: int,
    batch_size: int,
    output_dir: Path,
) -> Path:
    """Write an override YAML extending the official D-FINE custom config for RoadSense 1-class COCO."""
    cfg = {
        "__include__": [base_config_in_repo],
        "output_dir": output_dir.resolve().as_posix(),
        "num_classes": 1,
        "remap_mscoco_category": False,
        "epoches": int(epochs),
        "train_dataloader": {
            "total_batch_size": int(batch_size),
            "dataset": {
                "img_folder": (coco_root / "images" / "train").resolve().as_posix(),
                "ann_file": (coco_root / "annotations" / "instances_train.json").resolve().as_posix(),
            },
        },
        "val_dataloader": {
            "total_batch_size": max(2, int(batch_size)),
            "dataset": {
                "img_folder": (coco_root / "images" / "val").resolve().as_posix(),
                "ann_file": (coco_root / "annotations" / "instances_val.json").resolve().as_posix(),
            },
        },
    }
    out_yaml.parent.mkdir(parents=True, exist_ok=True)
    out_yaml.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return out_yaml


def train_dfine(
    exp_cfg: dict[str, Any],
    dfine_repo_dir: Path,
    coco_root: Path,
    local_output_dir: Path,
    drive_ckpt_dir: Path | None,
    dataset_fingerprint: str,
    pretrained_pth: Path | None = None,
    smoke: bool = False,
    resume_ckpt: Path | None = None,
) -> dict[str, Any]:
    """Launch official Peterande/D-FINE train.py via torchrun with AMP FP16/BF16 support."""
    if not (dfine_repo_dir / "train.py").is_file():
        raise FileNotFoundError(f"Official D-FINE repo missing train.py at {dfine_repo_dir}")

    env = detect_runtime_environment()
    tr = exp_cfg["training"]
    epochs = int(tr["smoke_epochs"] if smoke else tr["epochs"])
    out_dir = local_output_dir / f"{exp_cfg['experiment_id']}{'_smoke' if smoke else ''}"
    out_dir.mkdir(parents=True, exist_ok=True)

    override_yaml = write_dfine_dataset_config(
        out_dir / "roadsense_dfine_l.yml",
        str(exp_cfg["config_in_repo"]),
        coco_root,
        epochs=epochs,
        batch_size=int(tr["batch_size"]),
        output_dir=out_dir,
    )

    if os.name == "nt":
        # On Windows single-GPU hosts, invoke train.py directly to avoid torchrun DDP/libuv issues.
        cmd = [
            sys.executable,
            "train.py", "-c", str(override_yaml),
            "--seed", str(exp_cfg.get("seed", 42)),
        ]
    else:
        cmd = [
            "torchrun", "--master_port=7777", "--nproc_per_node=1",
            "train.py", "-c", str(override_yaml),
            "--seed", str(exp_cfg.get("seed", 42)),
        ]
    if tr.get("use_amp", True) and env["cuda_available"]:
        cmd.append("--use-amp")
    if resume_ckpt is not None:
        cmd.extend(["-r", str(resume_ckpt)])
    elif pretrained_pth is not None and pretrained_pth.is_file():
        cmd.extend(["-t", str(pretrained_pth)])

    t0 = time.monotonic()
    res = subprocess.run(cmd, cwd=str(dfine_repo_dir), check=False)
    elapsed = time.monotonic() - t0
    if res.returncode != 0:
        raise RuntimeError(f"D-FINE training exited with code {res.returncode}")

    best_pth = out_dir / "best_stg2.pth"
    if not best_pth.is_file():
        best_pth = out_dir / "best_stg1.pth"
    latest_pth = out_dir / "last.pth"

    persisted: dict[str, str] = {}
    if drive_ckpt_dir is not None:
        meta = {
            "experiment_id": exp_cfg["experiment_id"],
            "architecture": exp_cfg["architecture"],
            "dataset_fingerprint": dataset_fingerprint,
            "imgsz": int(tr["imgsz"]),
            "batch_size": int(tr["batch_size"]),
            "smoke": smoke,
        }
        if best_pth.is_file():
            sc = atomic_persist_checkpoint(best_pth, drive_ckpt_dir, "best", meta)
            persisted["best"] = str(drive_ckpt_dir / sc["filename"])
        if latest_pth.is_file():
            sc = atomic_persist_checkpoint(latest_pth, drive_ckpt_dir, "latest", meta)
            persisted["latest"] = str(drive_ckpt_dir / sc["filename"])

    return {
        "status": "COMPLETE",
        "architecture": exp_cfg["architecture"],
        "physical_batch_size": int(tr["batch_size"]),
        "effective_batch_size": int(tr["batch_size"]) * int(tr.get("grad_accum_steps", 1)),
        "epochs_completed": epochs,
        "training_duration_sec": round(elapsed, 2),
        "gpu_model": env.get("gpu_name") or "UNKNOWN",
        "save_dir": str(out_dir),
        "best_checkpoint_path": persisted.get("best", str(best_pth)),
        "latest_checkpoint_path": persisted.get("latest", str(latest_pth)),
    }
