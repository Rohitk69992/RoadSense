"""Optional Google Colab runtime backend (preserved for future cloud execution)."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ..environment import detect_runtime_environment
from .base import RuntimeBackend


class ColabRuntime(RuntimeBackend):
    """Legacy/optional Google Colab + Google Drive runtime wrapper."""

    backend_name = "GOOGLE_COLAB"

    def __init__(
        self,
        drive_root: Path = Path("/content/drive/MyDrive/RoadSense"),
        dataset_root: Path = Path("/content/roadsense_data/roadsense_pothole_v1"),
        runs_root: Path = Path("/content/runs"),
    ) -> None:
        self._drive_root = Path(drive_root)
        self._dataset_root = Path(dataset_root)
        self._runs_root = Path(runs_root)

    def workspace_root(self) -> Path:
        return Path("/content/RoadSense")

    def dataset_root(self) -> Path:
        return self._dataset_root

    def checkpoint_dir(self, experiment_id: str) -> Path:
        return self._drive_root / "checkpoints" / experiment_id

    def checkpoint_import_dir(self, experiment_id: str) -> Path:
        return self._drive_root / "checkpoint_imports" / experiment_id

    def pretrained_dir(self) -> Path:
        return self._drive_root / "pretrained"

    def experiment_output_dir(self, experiment_id: str) -> Path:
        return self._runs_root / experiment_id

    def logs_dir(self, experiment_id: str | None = None) -> Path:
        base = self._drive_root / "logs"
        return (base / experiment_id) if experiment_id else base

    def profiling_dir(self) -> Path:
        return self._drive_root / "profiling"

    def evaluation_dir(self) -> Path:
        return self._drive_root / "evaluation"

    def exports_dir(self) -> Path:
        return self._drive_root / "exports"

    def temporary_dir(self) -> Path:
        return self._runs_root

    def registry_paths(self) -> tuple[Path, Path, Path]:
        exp_dir = self._drive_root / "experiments"
        return exp_dir / "registry.sqlite", exp_dir / "registry.csv", exp_dir / "registry.json"

    def reports_dir(self) -> Path:
        return self._drive_root / "reports"

    def detect_device(self) -> dict[str, Any]:
        return detect_runtime_environment(str(self._drive_root))

    def ensure_directories(self) -> None:
        for d in (
            self._drive_root / "checkpoints",
            self._drive_root / "experiments",
            self.pretrained_dir(),
            self.logs_dir(),
            self._runs_root,
        ):
            d.mkdir(parents=True, exist_ok=True)

    def check_free_disk_gb(self) -> float:
        target = self._runs_root if self._runs_root.exists() else Path("/")
        return round(shutil.disk_usage(target).free / (1024**3), 2)

    def prepare_dataset_layout(self, fmt: str) -> Path:
        f = fmt.lower().strip()
        if f == "yolo":
            return self._dataset_root / "yolo" / "data.yaml"
        if f == "coco":
            return self._dataset_root / "coco"
        if f in ("rfdetr", "rfdetr_coco"):
            return self._dataset_root / "rfdetr"
        raise ValueError(f"Unsupported dataset layout format: {fmt!r}")
