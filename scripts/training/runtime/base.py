"""Abstract runtime contract separating local Windows and optional Google Colab execution."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class RuntimeBackend(ABC):
    """Provides paths, device detection, storage checks, and layout preparation."""

    backend_name: str

    @abstractmethod
    def workspace_root(self) -> Path:
        ...

    @abstractmethod
    def dataset_root(self) -> Path:
        ...

    @abstractmethod
    def checkpoint_dir(self, experiment_id: str) -> Path:
        ...

    @abstractmethod
    def checkpoint_import_dir(self, experiment_id: str) -> Path:
        ...

    @abstractmethod
    def pretrained_dir(self) -> Path:
        ...

    @abstractmethod
    def experiment_output_dir(self, experiment_id: str) -> Path:
        ...

    @abstractmethod
    def logs_dir(self, experiment_id: str | None = None) -> Path:
        ...

    @abstractmethod
    def profiling_dir(self) -> Path:
        ...

    @abstractmethod
    def evaluation_dir(self) -> Path:
        ...

    @abstractmethod
    def exports_dir(self) -> Path:
        ...

    @abstractmethod
    def temporary_dir(self) -> Path:
        ...

    @abstractmethod
    def registry_paths(self) -> tuple[Path, Path, Path]:
        """Return (sqlite_path, csv_mirror_path, json_mirror_path)."""
        ...

    @abstractmethod
    def reports_dir(self) -> Path:
        ...

    @abstractmethod
    def detect_device(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def ensure_directories(self) -> None:
        ...

    @abstractmethod
    def check_free_disk_gb(self) -> float:
        ...

    @abstractmethod
    def prepare_dataset_layout(self, fmt: str) -> Path:
        """Return a ready-to-use dataset directory/file for format: yolo|coco|rfdetr."""
        ...
