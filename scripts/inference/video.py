"""Standalone video inference pipeline emitting annotated MP4 + CSV/JSON detection logs."""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path
from typing import Any

from .detector import PotholeDetector, YoloPotholeDetector


def run_video_inference(
    detector: PotholeDetector,
    video_path: Path,
    output_video_path: Path,
    output_log_json: Path,
    output_log_csv: Path | None = None,
    conf_threshold: float = 0.25,
    max_frames: int | None = None,
) -> dict[str, Any]:
    """Run frame-by-frame pothole detection on an authorized video file."""
    import cv2  # Used on Colab / inference environments

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video: {video_path}")
    fps_in = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    output_video_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(output_video_path), cv2.VideoWriter_fourcc(*"mp4v"), fps_in, (w, h))

    frame_logs: list[dict[str, Any]] = []
    flat_rows: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    frame_idx = 0
    total_dets = 0

    try:
        while True:
            if max_frames is not None and frame_idx >= max_frames:
                break
            ok, frame = cap.read()
            if not ok:
                break
            t0 = time.perf_counter()
            dets = detector.predict(frame, conf_threshold=conf_threshold)
            dt_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(dt_ms)
            total_dets += len(dets)

            for d in dets:
                x1, y1, x2, y2 = int(round(d.x_min)), int(round(d.y_min)), int(round(d.x_max)), int(round(d.y_max))
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 64, 255), 2)
                cv2.putText(frame, f"pothole {d.confidence:.2f}", (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 64, 255), 2)
                flat_rows.append({
                    "frame_idx": frame_idx,
                    "timestamp_sec": round(frame_idx / fps_in, 4),
                    "x_min": round(d.x_min, 2),
                    "y_min": round(d.y_min, 2),
                    "x_max": round(d.x_max, 2),
                    "y_max": round(d.y_max, 2),
                    "confidence": round(d.confidence, 4),
                    "class_name": d.class_name,
                })
            cv2.putText(frame, f"Frame {frame_idx} | {dt_ms:.1f} ms | Dets: {len(dets)}", (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2)
            writer.write(frame)
            frame_logs.append({"frame_idx": frame_idx, "timestamp_sec": round(frame_idx / fps_in, 4), "latency_ms": round(dt_ms, 2), "detections": [d.to_dict() for d in dets]})
            frame_idx += 1
    finally:
        cap.release()
        writer.release()

    mean_ms = sum(latencies_ms) / max(1, len(latencies_ms))
    summary = {
        "video_input": video_path.name,
        "frames_processed": frame_idx,
        "total_detections": total_dets,
        "conf_threshold": conf_threshold,
        "mean_latency_ms": round(mean_ms, 2),
        "avg_fps": round(1000.0 / mean_ms, 2) if mean_ms > 0 else 0.0,
        "caveat": "Bounding box size does NOT represent calibrated physical distance.",
        "output_video": str(output_video_path),
    }
    output_log_json.parent.mkdir(parents=True, exist_ok=True)
    output_log_json.write_text(json.dumps({"summary": summary, "frames": frame_logs}, indent=2) + "\n", encoding="utf-8")
    if output_log_csv is not None:
        output_log_csv.parent.mkdir(parents=True, exist_ok=True)
        with output_log_csv.open("w", encoding="utf-8", newline="") as fh:
            w_csv = csv.DictWriter(fh, fieldnames=["frame_idx", "timestamp_sec", "x_min", "y_min", "x_max", "y_max", "confidence", "class_name"], lineterminator="\n")
            w_csv.writeheader()
            w_csv.writerows(flat_rows)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RoadSense standalone video inference")
    ap.add_argument("--weights", type=Path, required=True)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--out-video", type=Path, default=Path("output_annotated.mp4"))
    ap.add_argument("--out-json", type=Path, default=Path("output_detections.json"))
    ap.add_argument("--out-csv", type=Path, default=Path("output_detections.csv"))
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--max-frames", type=int, default=None)
    args = ap.parse_args(argv)
    det = YoloPotholeDetector(args.weights, imgsz=args.imgsz)
    print(json.dumps(run_video_inference(det, args.video, args.out_video, args.out_json, args.out_csv, args.conf, args.max_frames), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
