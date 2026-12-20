"""Modular pothole detector interface ready for ByteTrack, calibrated depth, and risk modules."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol

import numpy as np


@dataclass(frozen=True)
class Detection:
    """Canonical frame-level detection output (no uncalibrated physical distance inferred)."""

    x_min: float
    y_min: float
    x_max: float
    y_max: float
    confidence: float
    class_id: int = 0
    class_name: str = "pothole"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PotholeDetector(Protocol):
    """Protocol implemented by all RoadSense detector backends."""

    def predict(self, frame_bgr_or_rgb: np.ndarray, conf_threshold: float = 0.25) -> list[Detection]:
        ...


class YoloPotholeDetector:
    """Ultralytics YOLO backend (YOLO11n, YOLO11x, YOLO26x)."""

    def __init__(self, weights_path: Path, imgsz: int = 640, nms_arg: bool | None = None) -> None:
        from ultralytics import YOLO

        self.weights_path = Path(weights_path)
        self.imgsz = int(imgsz)
        self.nms_arg = nms_arg
        self.model = YOLO(str(self.weights_path))

    def predict(self, frame_bgr_or_rgb: np.ndarray, conf_threshold: float = 0.25) -> list[Detection]:
        kwargs: dict[str, Any] = {"imgsz": self.imgsz, "conf": conf_threshold, "verbose": False}
        if self.nms_arg is not None:
            kwargs["nms"] = self.nms_arg
        res = self.model.predict(frame_bgr_or_rgb, **kwargs)[0]
        if res.boxes is None or len(res.boxes) == 0:
            return []
        xyxy = res.boxes.xyxy.cpu().numpy()
        confs = res.boxes.conf.cpu().numpy()
        clss = res.boxes.cls.cpu().numpy().astype(int)
        return [
            Detection(float(b[0]), float(b[1]), float(b[2]), float(b[3]), float(c), int(k), "pothole")
            for b, c, k in zip(xyxy, confs, clss)
        ]
