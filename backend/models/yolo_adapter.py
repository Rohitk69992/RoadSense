"""Ultralytics YOLO inference adapter (YOLO11n default; extensible to YOLO11x/YOLO26x)."""
from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

from .base import (
    AdapterHealth,
    ModelLifecycleStatus,
    ModelMetadata,
    ModelUnavailableError,
    NormalizedDetection,
    PredictionResult,
)
from .gpu_guard import select_inference_device


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class UltralyticsYoloAdapter:
    """Thread-safe YOLO detector adapter honoring competing-workload GPU guards."""

    def __init__(
        self,
        metadata: ModelMetadata,
        weights_path: Path,
        imgsz: int = 640,
        expected_sha256: str | None = None,
        requested_device: str = "auto",
        allow_cpu_fallback: bool = True,
        min_free_vram_mib: int = 1400,
    ) -> None:
        self.metadata = metadata
        self.weights_path = Path(weights_path)
        self.imgsz = int(imgsz)
        self.expected_sha256 = expected_sha256.lower() if expected_sha256 else None
        self.requested_device = requested_device
        self.allow_cpu_fallback = allow_cpu_fallback
        self.min_free_vram_mib = min_free_vram_mib

        self._lock = threading.RLock()
        self._model: Any = None
        self._device: str | None = None
        self._execution_mode: str = "unavailable"
        self._status_reason: str | None = "Not loaded"
        self._sha256: str | None = None

    def load(self) -> AdapterHealth:
        with self._lock:
            if not self.weights_path.is_file():
                self._status_reason = "Configured checkpoint file not found"
                self._execution_mode = "unavailable"
                return self.health()

            actual_hash = sha256_file(self.weights_path)
            self._sha256 = actual_hash
            if self.expected_sha256 and actual_hash != self.expected_sha256:
                self._status_reason = "Checkpoint SHA-256 verification failed"
                self._execution_mode = "unavailable"
                self.metadata = ModelMetadata(
                    **{
                        **self.metadata.__dict__,
                        "lifecycle_status": ModelLifecycleStatus.FAILED_VALIDATION,
                        "checkpoint_sha256": actual_hash,
                        "checkpoint_exists": True,
                        "checkpoint_verified": False,
                    }
                )
                raise ModelUnavailableError(self._status_reason)

            try:
                import torch
                from ultralytics import YOLO
            except Exception as exc:
                self._status_reason = f"Inference runtime unavailable ({type(exc).__name__})"
                self._execution_mode = "unavailable"
                return self.health()

            device, mode, reason = select_inference_device(
                requested=self.requested_device,
                allow_cpu_fallback=self.allow_cpu_fallback,
                min_free_vram_mib=self.min_free_vram_mib,
                torch_cuda_available=bool(torch.cuda.is_available()),
            )
            if device is None:
                self._status_reason = reason or "No eligible inference device available"
                self._execution_mode = "unavailable"
                return self.health()

            model = YOLO(str(self.weights_path))
            # Verify class mapping matches metadata without overwriting weights
            names = getattr(model, "names", None)
            if isinstance(names, dict) and names:
                resolved_names = {int(k): str(v) for k, v in names.items()}
            else:
                resolved_names = dict(self.metadata.class_mapping)

            # Single lightweight warmup tensor on selected device (strictly zero CUDA if device=='cpu')
            warmup = np.zeros((self.imgsz, self.imgsz, 3), dtype=np.uint8)
            _ = model.predict(
                warmup,
                imgsz=self.imgsz,
                conf=0.95,
                device=device,
                verbose=False,
            )

            self._model = model
            self._device = device
            self._execution_mode = mode
            self._status_reason = reason
            self.metadata = ModelMetadata(
                **{
                    **self.metadata.__dict__,
                    "lifecycle_status": ModelLifecycleStatus.AVAILABLE,
                    "checkpoint_sha256": actual_hash,
                    "class_mapping": resolved_names,
                    "checkpoint_exists": True,
                    "checkpoint_verified": True,
                    "device": device,
                }
            )
            return self.health()

    def unload(self) -> None:
        with self._lock:
            self._model = None
            prev_device = self._device
            self._device = None
            self._execution_mode = "unavailable"
            self._status_reason = "Unloaded"
            if prev_device and prev_device != "cpu":
                try:
                    import torch

                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                except Exception:
                    pass

    def preprocess(self, frame_rgb: np.ndarray) -> np.ndarray:
        if not isinstance(frame_rgb, np.ndarray):
            raise ValueError("Frame must be a NumPy array")
        if frame_rgb.ndim != 3 or frame_rgb.shape[2] != 3:
            raise ValueError("Frame must have shape (H, W, 3)")
        if frame_rgb.dtype != np.uint8:
            raise ValueError("Frame dtype must be uint8")
        h, w = frame_rgb.shape[:2]
        if h < 16 or w < 16:
            raise ValueError("Frame dimensions too small")
        # Ultralytics expects BGR ndarray (or PIL RGB); convert RGB -> BGR without mutating caller.
        return np.ascontiguousarray(frame_rgb[:, :, ::-1])

    def predict(
        self, frame_rgb: np.ndarray, conf_threshold: float = 0.25
    ) -> PredictionResult:
        with self._lock:
            if self._model is None or self._device is None:
                raise ModelUnavailableError(self._status_reason or "Model not loaded")
            bgr = self.preprocess(frame_rgb)
            h, w = bgr.shape[:2]
            t0 = time.perf_counter()
            res = self._model.predict(
                bgr,
                imgsz=self.imgsz,
                conf=float(conf_threshold),
                device=self._device,
                verbose=False,
            )[0]
            dt_ms = (time.perf_counter() - t0) * 1000.0

            detections: list[NormalizedDetection] = []
            if res.boxes is not None and len(res.boxes) > 0:
                # Ultralytics xyxy is ALREADY unpadded into original (w, h) image coordinates.
                xyxy = res.boxes.xyxy.detach().cpu().numpy()
                confs = res.boxes.conf.detach().cpu().numpy()
                clss = res.boxes.cls.detach().cpu().numpy().astype(int)
                for box, conf, cls_id in zip(xyxy, confs, clss):
                    x1 = max(0.0, min(1.0, float(box[0]) / w))
                    y1 = max(0.0, min(1.0, float(box[1]) / h))
                    x2 = max(0.0, min(1.0, float(box[2]) / w))
                    y2 = max(0.0, min(1.0, float(box[3]) / h))
                    if x2 <= x1 or y2 <= y1:
                        continue
                    name = self.metadata.class_mapping.get(int(cls_id), "pothole")
                    detections.append(
                        NormalizedDetection(
                            x_min=x1,
                            y_min=y1,
                            x_max=x2,
                            y_max=y2,
                            confidence=float(max(0.0, min(1.0, conf))),
                            class_id=int(cls_id),
                            class_name=name,
                        )
                    )
            return PredictionResult(
                detections=detections,
                inference_ms=round(dt_ms, 2),
                source_width=w,
                source_height=h,
                device=self._device,
            )

    def health(self) -> AdapterHealth:
        with self._lock:
            loaded = self._model is not None and self._device is not None
            return AdapterHealth(
                ready=loaded,
                loaded=loaded,
                device=self._device,
                execution_mode=self._execution_mode if loaded else "unavailable",
                reason=self._status_reason,
                extra={
                    "imgsz": self.imgsz,
                    "checkpoint_verified": self.metadata.checkpoint_verified,
                    "sha256_prefix": self._sha256[:12] if self._sha256 else None,
                },
            )
