"""Unified RoadSense training CLI (used by Colab notebooks and CLI runs)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from .architectures.dfine_adapter import train_dfine
from .architectures.rfdetr_adapter import train_rfdetr
from .architectures.yolo_adapter import train_yolo
from .checkpointing import verify_resume_compatibility
from .environment import detect_runtime_environment
from .registry import ExperimentRegistry


def _git_short_commit(repo_root: Path) -> str:
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(repo_root), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False)
    return r.stdout.strip() or "UNKNOWN"


def run_experiment(
    exp_yaml: Path,
    dataset_root: Path,
    output_root: Path,
    drive_root: Path | None = None,
    smoke: bool = False,
    resume: bool = False,
    dfine_repo_dir: Path | None = None,
    pretrained_pth: Path | None = None,
    registry_db: Path | None = None,
) -> dict[str, Any]:
    exp_cfg = yaml.safe_load(exp_yaml.read_text(encoding="utf-8"))
    dv_path = dataset_root / "manifests" / "dataset_version.json"
    dv = json.loads(dv_path.read_text(encoding="utf-8"))
    ds_fp = str(dv["dataset_fingerprint"])
    ds_ver = str(dv["dataset_version"])
    eid = f"{exp_cfg['experiment_id']}{'_SMOKE' if smoke else ''}"
    family = str(exp_cfg["model_family"])
    env = detect_runtime_environment(str(drive_root) if drive_root else "/content/drive/MyDrive/RoadSense")

    drive_ckpt_dir = (drive_root / "checkpoints" / eid) if (drive_root and drive_root.exists()) else None
    reg_path = registry_db or ((drive_root / "experiments" / "registry.sqlite") if drive_root else (output_root / "registry.sqlite"))
    reg = ExperimentRegistry(
        reg_path,
        csv_mirror=reg_path.with_suffix(".csv"),
        json_mirror=reg_path.with_suffix(".json"),
    )

    resume_ckpt: Path | None = None
    if resume:
        if drive_ckpt_dir is None:
            raise RuntimeError("Cannot resume: persistent drive_ckpt_dir unavailable.")
        ok, ckpt_p, reason = verify_resume_compatibility(
            drive_ckpt_dir,
            exp_cfg["architecture"],
            ds_fp,
            tag="latest",
            expected_experiment_id=eid,
        )
        if not ok or ckpt_p is None:
            raise RuntimeError(f"Resume compatibility check failed: {reason}")
        resume_ckpt = ckpt_p

    reg.upsert({
        "experiment_id": eid,
        "model_architecture": exp_cfg["architecture"],
        "pretrained_checkpoint": exp_cfg["pretrained_checkpoint"],
        "dataset_version": ds_ver,
        "dataset_fingerprint": ds_fp,
        "git_commit": _git_short_commit(Path.cwd()),
        "seed": exp_cfg.get("seed", 42),
        "training_config": exp_cfg["training"],
        "augmentation_config": exp_cfg.get("augmentation", {}),
        "image_resolution": exp_cfg["training"].get("imgsz") or exp_cfg["training"].get("resolution"),
        "optimizer": exp_cfg["training"].get("optimizer", "AdamW"),
        "epochs_target": exp_cfg["training"]["smoke_epochs"] if smoke else exp_cfg["training"]["epochs"],
        "gpu_model": env.get("gpu_name") or "UNKNOWN",
        "status": "RUNNING",
    })

    try:
        if family == "yolo":
            res = train_yolo(
                exp_cfg,
                dataset_root / "yolo" / "data.yaml",
                output_root,
                drive_ckpt_dir,
                ds_fp,
                smoke=smoke,
                resume_ckpt=resume_ckpt,
                experiment_id=eid,
            )
        elif family == "rfdetr":
            res = train_rfdetr(exp_cfg, dataset_root / "rfdetr", output_root, drive_ckpt_dir, ds_fp, smoke=smoke, resume_ckpt=resume_ckpt)
        elif family == "dfine":
            if dfine_repo_dir is None:
                raise ValueError("--dfine-repo is required for D-FINE experiments")
            res = train_dfine(exp_cfg, dfine_repo_dir, dataset_root / "coco", output_root, drive_ckpt_dir, ds_fp, pretrained_pth=pretrained_pth, smoke=smoke, resume_ckpt=resume_ckpt)
        else:
            raise ValueError(f"Unsupported model_family: {family}")
        reg.upsert({"experiment_id": eid, **res})
        return res
    except KeyboardInterrupt:
        reg.upsert({"experiment_id": eid, "status": "INTERRUPTED", "failure_reason": "Interrupted (KeyboardInterrupt); latest callback checkpoint preserved if Drive mounted."})
        raise
    except Exception as exc:
        msg = str(exc)
        status = "BLOCKED_PENDING_COMPUTE" if "BLOCKED_PENDING_COMPUTE" in msg else "BLOCKED" if "BLOCKED:" in msg else "FAILED"
        reg.upsert({"experiment_id": eid, "status": status, "failure_reason": msg[:500]})
        raise


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RoadSense unified cloud training entry point")
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--dataset-root", type=Path, required=True)
    ap.add_argument("--output-root", type=Path, default=Path("/content/runs"))
    ap.add_argument("--drive-root", type=Path, default=None)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--dfine-repo", type=Path, default=None)
    ap.add_argument("--pretrained-pth", type=Path, default=None)
    args = ap.parse_args(argv)
    res = run_experiment(
        args.config,
        args.dataset_root,
        args.output_root,
        drive_root=args.drive_root,
        smoke=args.smoke,
        resume=args.resume,
        dfine_repo_dir=args.dfine_repo,
        pretrained_pth=args.pretrained_pth,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
