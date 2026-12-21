"""Measure genuine local CPU inference benchmarks for YOLO11n without touching CUDA / EXP-002."""
from __future__ import annotations

import json
import os
import statistics
import time
from pathlib import Path

import numpy as np
import psutil
from PIL import Image

from backend.config import Settings
from backend.models.registry import ModelRegistry


def main() -> None:
    cfg = Settings(inference_device="cpu", allow_cpu_fallback=True)
    reg = ModelRegistry(cfg)
    proc = psutil.Process(os.getpid())
    ram_before_mb = round(proc.memory_info().rss / (1024 * 1024), 1)
    t_load0 = time.perf_counter()
    h = reg.load_default()
    load_sec = round(time.perf_counter() - t_load0, 2)
    ram_after_mb = round(proc.memory_info().rss / (1024 * 1024), 1)

    adapter = reg.active_adapter()
    assert adapter is not None and h.ready, f"Model not ready: {h}"

    val_dir = Path(r"C:\final_year_project\data\processed\roadsense_pothole_v1\yolo\images\val")
    imgs = sorted(val_dir.glob("*.jpg"))[:10]
    latencies: list[float] = []
    det_counts: list[dict[str, object]] = []
    for p in imgs:
        arr = np.asarray(Image.open(p).convert("RGB"), dtype=np.uint8)
        pred = adapter.predict(arr, conf_threshold=0.25)
        latencies.append(pred.inference_ms)
        det_counts.append(
            {
                "file": p.name,
                "size": [pred.source_width, pred.source_height],
                "inference_ms": pred.inference_ms,
                "detections": len(pred.detections),
                "max_conf": round(max((d.confidence for d in pred.detections), default=0.0), 4)
                if pred.detections
                else None,
            }
        )

    mean_ms = round(statistics.mean(latencies), 2)
    p50_ms = round(statistics.median(latencies), 2)
    out = {
        "execution_mode": h.execution_mode,
        "device": h.device,
        "reason": h.reason,
        "load_time_sec": load_sec,
        "ram_before_mb": ram_before_mb,
        "ram_after_mb": ram_after_mb,
        "ram_delta_mb": round(ram_after_mb - ram_before_mb, 1),
        "samples": len(imgs),
        "mean_inference_ms": mean_ms,
        "p50_inference_ms": p50_ms,
        "min_ms": round(min(latencies), 2),
        "max_ms": round(max(latencies), 2),
        "cpu_fps_estimate": round(1000.0 / mean_ms, 2) if mean_ms > 0 else None,
        "per_image": det_counts,
    }
    print(json.dumps(out, indent=2))
    reg.unload_all()


if __name__ == "__main__":
    main()
