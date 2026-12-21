"""Explicit unavailable stubs for planned non-YOLO architectures.

Preserves model-agnostic extensibility for RF-DETR Large, D-FINE Large, and
RF-DETR 2XL without installing conflicting dependencies or simulating output.
"""
from __future__ import annotations

import numpy as np

from .base import AdapterHealth, ModelMetadata, ModelUnavailableError, PredictionResult


class PlannedArchitectureAdapter:
    """Adapter stub that always reports genuine unavailability."""

    def __init__(self, metadata: ModelMetadata) -> None:
        self.metadata = metadata

    def load(self) -> AdapterHealth:
        return self.health()

    def unload(self) -> None:
        return None

    def preprocess(self, frame_rgb: np.ndarray) -> np.ndarray:
        raise ModelUnavailableError(self.metadata.notes or "Architecture not yet available")

    def predict(
        self, frame_rgb: np.ndarray, conf_threshold: float = 0.25
    ) -> PredictionResult:
        raise ModelUnavailableError(self.metadata.notes or "Architecture not yet available")

    def health(self) -> AdapterHealth:
        return AdapterHealth(
            ready=False,
            loaded=False,
            device=None,
            execution_mode="unavailable",
            reason=self.metadata.notes or "Planned architecture; runtime not provisioned",
        )
