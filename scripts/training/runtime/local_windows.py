"""Windows-native local SSD runtime backend (default RoadSense execution backend).

Zero google.colab, Drive mounting, /content/, OAuth, or Linux-only dependencies.
Uses pathlib and zero-copy NTFS hardlinks/junctions when bridging YOLO images
to COCO / RF-DETR directory layouts without modifying frozen source data.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import yaml

from ..hardware import detect_hardware_capabilities
from .base import RuntimeBackend


def _create_zero_copy_link(src: Path, dst: Path) -> None:
    if dst.exists() or dst.is_symlink():
        return
    try:
        os.link(src.resolve(), dst)
    except OSError:
        try:
            os.symlink(src.resolve(), dst)
        except OSError:
            shutil.copy2(src, dst)


def _create_dir_junction_or_links(src_dir: Path, dst_dir: Path) -> None:
    """Link src_dir -> dst_dir without duplicating image payloads on disk."""
    if dst_dir.exists() and any(dst_dir.iterdir()):
        return
    dst_dir.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt" and not dst_dir.exists():
        # NTFS directory junction works without admin privileges or Developer Mode!
        r = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(dst_dir.resolve()), str(src_dir.resolve())],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if r.returncode == 0 and dst_dir.exists():
            return
    dst_dir.mkdir(parents=True, exist_ok=True)
    for item in src_dir.iterdir():
        if item.is_file():
            _create_zero_copy_link(item, dst_dir / item.name)


class LocalWindowsRuntime(RuntimeBackend):
    """Default local Windows training runtime backed by repository-local SSD storage."""

    backend_name = "LOCAL_WINDOWS"

    def __init__(
        self,
        repo_root: Path | None = None,
        config_path: Path | None = None,
        dataset_root_override: Path | None = None,
        artifacts_root_override: Path | None = None,
    ) -> None:
        self._repo_root = (repo_root or Path(__file__).resolve().parents[3]).resolve()
        self.config_path = config_path or (self._repo_root / "configs" / "runtime" / "local_windows.yaml")
        self.config: dict[str, Any] = {}
        if self.config_path.is_file():
            self.config = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
        ds_cfg = self.config.get("dataset", {})
        art_cfg = self.config.get("artifacts", {})
        rep_cfg = self.config.get("reports", {})
        reg_cfg = self.config.get("registry", {})

        self._dataset_root = (
            dataset_root_override.resolve()
            if dataset_root_override
            else (self._repo_root / ds_cfg.get("processed_root", "data/processed/roadsense_pothole_v1")).resolve()
        )
        self._artifacts_root = (
            artifacts_root_override.resolve()
            if artifacts_root_override
            else (self._repo_root / art_cfg.get("root", "artifacts")).resolve()
        )
        self._reports_dir = (self._repo_root / rep_cfg.get("dir", "reports/local_training")).resolve()
        self._reg_db = (self._repo_root / reg_cfg.get("db_path", "artifacts/experiments/registry.sqlite")).resolve()
        self._reg_csv = (self._repo_root / reg_cfg.get("csv_mirror", "reports/local_training/09_EXPERIMENT_REGISTRY.csv")).resolve()
        self._reg_json = (self._repo_root / reg_cfg.get("json_mirror", "artifacts/experiments/registry.json")).resolve()

    def workspace_root(self) -> Path:
        return self._repo_root

    def dataset_root(self) -> Path:
        return self._dataset_root

    def artifacts_root(self) -> Path:
        return self._artifacts_root

    def expected_dataset_fingerprint(self) -> str:
        return str(self.config.get("dataset", {}).get(
            "expected_fingerprint",
            "85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948",
        ))

    def checkpoint_dir(self, experiment_id: str) -> Path:
        return self._artifacts_root / "checkpoints" / experiment_id

    def checkpoint_import_dir(self, experiment_id: str) -> Path:
        return self._artifacts_root / "checkpoint_imports" / experiment_id

    def pretrained_dir(self) -> Path:
        return self._artifacts_root / "pretrained"

    def experiment_output_dir(self, experiment_id: str) -> Path:
        return self._artifacts_root / "experiments" / experiment_id

    def logs_dir(self, experiment_id: str | None = None) -> Path:
        base = self._artifacts_root / "logs"
        return (base / experiment_id) if experiment_id else base

    def profiling_dir(self) -> Path:
        return self._artifacts_root / "profiling"

    def evaluation_dir(self) -> Path:
        return self._artifacts_root / "evaluation"

    def exports_dir(self) -> Path:
        return self._artifacts_root / "exports"

    def temporary_dir(self) -> Path:
        return self._artifacts_root / "temporary"

    def registry_paths(self) -> tuple[Path, Path, Path]:
        if self._artifacts_root != (self._repo_root / "artifacts").resolve():
            exp_dir = self._artifacts_root / "experiments"
            return exp_dir / "registry.sqlite", exp_dir / "registry.csv", exp_dir / "registry.json"
        return self._reg_db, self._reg_csv, self._reg_json

    def reports_dir(self) -> Path:
        return self._reports_dir

    def safety_config(self) -> dict[str, Any]:
        return dict(self.config.get("safety", {}))

    def detect_device(self) -> dict[str, Any]:
        return detect_hardware_capabilities(self._repo_root)

    def ensure_directories(self) -> None:
        for d in (
            self._artifacts_root / "checkpoint_imports",
            self._artifacts_root / "checkpoints",
            self.pretrained_dir(),
            self._artifacts_root / "experiments",
            self.logs_dir(),
            self.evaluation_dir(),
            self.exports_dir(),
            self.profiling_dir(),
            self.temporary_dir(),
            self._reports_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    def check_free_disk_gb(self) -> float:
        target = self._artifacts_root if self._artifacts_root.exists() else self._repo_root
        return round(shutil.disk_usage(target).free / (1024**3), 2)

    def verify_dataset(self) -> dict[str, Any]:
        ds = self._dataset_root
        dv_path = ds / "manifests" / "dataset_version.json"
        if not dv_path.is_file():
            raise FileNotFoundError(f"Canonical dataset_version.json missing at {dv_path}")
        dv = json.loads(dv_path.read_text(encoding="utf-8"))
        expected_fp = self.expected_dataset_fingerprint()
        actual_fp = str(dv.get("dataset_fingerprint", ""))
        if expected_fp and actual_fp != expected_fp:
            raise RuntimeError(f"Dataset fingerprint mismatch: actual={actual_fp} expected={expected_fp}")
        counts: dict[str, int] = {}
        for part in ("train", "val", "test"):
            p = ds / "yolo" / "images" / part
            counts[part] = sum(1 for f in p.iterdir() if f.is_file()) if p.is_dir() else 0
            exp_n = int(dv.get("primary_by_partition", {}).get(part, 0))
            if counts[part] != exp_n:
                raise RuntimeError(f"Dataset partition {part} image count mismatch: got={counts[part]} expected={exp_n}")
        return {
            "ok": True,
            "dataset_root": str(ds),
            "dataset_version": dv.get("dataset_version"),
            "dataset_fingerprint": actual_fp,
            "partition_image_counts": counts,
            "valid_pothole_boxes": dv.get("primary_valid_pothole_boxes"),
            "external_eval_isolated": dv.get("external_eval_total_images"),
        }

    def prepare_dataset_layout(self, fmt: str) -> Path:
        """Prepare zero-copy Windows dataset views without modifying frozen data/processed/."""
        ds = self._dataset_root
        f = fmt.lower().strip()
        if f == "yolo":
            data_yaml = ds / "yolo" / "data.yaml"
            if not data_yaml.is_file():
                raise FileNotFoundError(f"YOLO data.yaml not found at {data_yaml}")
            return data_yaml
        if f == "coco":
            # Build zero-copy view inside artifacts/temporary/coco_view with junctions to yolo/images/*
            view = self.temporary_dir() / "dataset_views" / "coco"
            ann_dst = view / "annotations"
            ann_dst.mkdir(parents=True, exist_ok=True)
            for part in ("train", "val", "test"):
                _create_dir_junction_or_links(ds / "yolo" / "images" / part, view / "images" / part)
                ann_src = ds / "coco" / "annotations" / f"instances_{part}.json"
                if ann_src.is_file():
                    _create_zero_copy_link(ann_src, ann_dst / ann_src.name)
            return view
        if f in ("rfdetr", "rfdetr_coco"):
            # RF-DETR expects {train,valid,test}/ containing both image files and _annotations.coco.json
            view = self.temporary_dir() / "dataset_views" / "rfdetr"
            for part, rf_part in (("train", "train"), ("val", "valid"), ("test", "test")):
                part_dir = view / rf_part
                part_dir.mkdir(parents=True, exist_ok=True)
                ann_src = ds / "rfdetr" / rf_part / "_annotations.coco.json"
                if ann_src.is_file():
                    _create_zero_copy_link(ann_src, part_dir / "_annotations.coco.json")
                img_src = ds / "yolo" / "images" / part
                if img_src.is_dir():
                    for item in img_src.iterdir():
                        if item.is_file():
                            _create_zero_copy_link(item, part_dir / item.name)
            return view
        raise ValueError(f"Unsupported dataset layout format: {fmt!r}")
