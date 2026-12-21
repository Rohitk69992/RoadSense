"""Model-agnostic inference abstractions for RoadSense.

Supports progressive integration of YOLO11n, YOLO11x, YOLO26x, RF-DETR Large,
D-FINE Large, and RF-DETR 2XL without coupling frontend, tracking, or mapping
to any framework-specific prediction object.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

import numpy as np


class ModelLifecycleStatus(str, Enum):
    PLANNED = "Planned"
    COMPATIBILITY_PENDING = "Compatibility pending"
    TRAINING = "Training"
    TRAINED = "Trained"
    EVALUATED = "Evaluated"
    AVAILABLE = "Available for inference"
    UNAVAILABLE = "Unavailable"
    FAILED_VALIDATION = "Failed validation"
    RETIRED = "Retired"


class ModelUnavailableError(RuntimeError):
    """Raised when an adapter cannot perform real inference (no fake fallback)."""


@dataclass(frozen=True)
class NormalizedDetection:
    """Framework-independent normalized frame detection."""

    x_min: float  # Normalized [0, 1] relative to original unpadded image width
    y_min: float  # Normalized [0, 1] relative to original unpadded image height
    x_max: float
    y_max: float
    confidence: float
    class_id: int
    class_name: str

    def as_xywh_normalized(self) -> tuple[float, float, float, float]:
        x1 = max(0.0, min(1.0, self.x_min))
        y1 = max(0.0, min(1.0, self.y_min))
        x2 = max(x1 + 1e-6, min(1.0, self.x_max))
        y2 = max(y1 + 1e-6, min(1.0, self.y_max))
        return x1, y1, min(1.0 - x1, x2 - x1), min(1.0 - y1, y2 - y1)

    def as_xyxy_pixels(self, width: int, height: int) -> tuple[float, float, float, float]:
        return (
            self.x_min * width,
            self.y_min * height,
            self.x_max * width,
            self.y_max * height,
        )


@dataclass(frozen=True)
class PredictionResult:
    detections: list[NormalizedDetection]
    inference_ms: float
    source_width: int
    source_height: int
    device: str


@dataclass(frozen=True)
class ModelMetadata:
    """Internal server-side model metadata (never serialized directly to public API)."""

    model_id: str
    architecture: str
    experiment_id: str
    adapter_id: str
    lifecycle_status: ModelLifecycleStatus
    version: str | None = None
    checkpoint_sha256: str | None = None
    dataset_fingerprint: str | None = None
    imgsz: int | None = None
    class_mapping: dict[int, str] = field(default_factory=lambda: {0: "pothole"})
    evaluation_metrics: dict[str, float | int | None] = field(default_factory=dict)
    notes: str | None = None
    checkpoint_exists: bool = False
    checkpoint_verified: bool = False
    device: str | None = None


@dataclass(frozen=True)
class AdapterHealth:
    ready: bool
    loaded: bool
    device: str | None
    execution_mode: str  # "cpu" | "gpu" | "unavailable"
    reason: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


class InferenceAdapter(Protocol):
    """Contract implemented by every RoadSense detection backend."""

    metadata: ModelMetadata

    def load(self) -> AdapterHealth:
        """Load and validate weights for inference. Must raise on invalid weights."""
        ...

    def unload(self) -> None:
        """Release model memory and GPU handles."""
        ...

    def preprocess(self, frame_rgb: np.ndarray) -> np.ndarray:
        """Validate/normalize input image array (H, W, 3 uint8 RGB)."""
        ...

    def predict(
        self, frame_rgb: np.ndarray, conf_threshold: float = 0.25
    ) -> PredictionResult:
        """Run genuine inference and return normalized detections."""
        ...

    def health(self) -> AdapterHealth:
        """Report current readiness without running fabricated predictions."""
        ...
