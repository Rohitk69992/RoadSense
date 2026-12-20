"""Official export utilities (ONNX, TorchScript, TensorRT) with deployment metadata sidecars."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


def export_yolo_model(
    weights_pt: Path,
    formats: list[str],
    imgsz: int = 640,
    nms_free_yolo26: bool = False,
    output_meta_json: Path | None = None,
) -> dict[str, Any]:
    """Export trained Ultralytics YOLO checkpoint and emit deployment metadata."""
    from ultralytics import YOLO

    model = YOLO(str(weights_pt))
    exported: dict[str, str] = {"pt": str(weights_pt)}
    for fmt in formats:
        if fmt == "pt":
            continue
        kwargs: dict[str, Any] = {"format": fmt, "imgsz": imgsz, "dynamic": fmt == "onnx"}
        if fmt == "onnx" and nms_free_yolo26:
            kwargs["nms"] = False
        out_path = model.export(**kwargs)
        exported[fmt] = str(out_path)

    meta = {
        "source_weights": str(weights_pt),
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_size": [imgsz, imgsz],
        "color_space": "RGB",
        "normalization": "pixel / 255.0",
        "resize_policy": "letterbox_aspect_preserving",
        "class_map": {"0": "pothole"},
        "yolo26_nms_free": nms_free_yolo26,
        "artifacts": exported,
    }
    if output_meta_json:
        output_meta_json.parent.mkdir(parents=True, exist_ok=True)
        output_meta_json.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def check_box_parity(
    native_xyxy: np.ndarray,
    native_scores: np.ndarray,
    exported_xyxy: np.ndarray,
    exported_scores: np.ndarray,
    score_tol: float = 0.05,
    coord_tol_px: float = 2.0,
) -> dict[str, Any]:
    """Compare exported model detections against native PyTorch predictions on a sample."""
    count_match = int(native_xyxy.shape[0]) == int(exported_xyxy.shape[0])
    if native_xyxy.size == 0 and exported_xyxy.size == 0:
        return {"pass": True, "count_match": True, "max_score_diff": 0.0, "max_coord_diff_px": 0.0}
    if not count_match:
        return {
            "pass": False,
            "count_match": False,
            "native_count": int(native_xyxy.shape[0]),
            "exported_count": int(exported_xyxy.shape[0]),
        }
    max_s = float(np.max(np.abs(np.sort(native_scores) - np.sort(exported_scores))))
    ni = np.lexsort((native_xyxy[:, 1], native_xyxy[:, 0]))
    ei = np.lexsort((exported_xyxy[:, 1], exported_xyxy[:, 0]))
    max_c = float(np.max(np.abs(native_xyxy[ni] - exported_xyxy[ei])))
    return {
        "pass": bool(max_s <= score_tol and max_c <= coord_tol_px),
        "count_match": True,
        "max_score_diff": round(max_s, 5),
        "max_coord_diff_px": round(max_c, 3),
    }
