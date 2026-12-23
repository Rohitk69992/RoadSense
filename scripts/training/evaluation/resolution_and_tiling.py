"""Resolution sensitivity and tiled/sliced inference evaluator for RoadSense.

Strictly evaluation-only on the validation split (`val`). Never modifies weights,
datasets, or sealed test / external evaluation partitions.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from .metrics import benchmark_latency, evaluate_detections


def compute_tile_windows(width: int, height: int, tile_size: int, overlap: float = 0.25) -> list[tuple[int, int, int, int]]:
    """Generate exact overlapping (x1, y1, x2, y2) tiles covering [0, width) x [0, height).

    Border windows snap flush to image edges so zero pixels are dropped.
    """
    if width <= int(tile_size * 1.1) and height <= int(tile_size * 1.1):
        return [(0, 0, width, height)]

    tw = min(width, tile_size)
    th = min(height, tile_size)
    step_x = max(1, int(round(tw * (1.0 - overlap))))
    step_y = max(1, int(round(th * (1.0 - overlap))))

    xs = list(range(0, max(1, width - tw + 1), step_x))
    if not xs or xs[-1] + tw < width:
        xs.append(max(0, width - tw))
    ys = list(range(0, max(1, height - th + 1), step_y))
    if not ys or ys[-1] + th < height:
        ys.append(max(0, height - th))

    return [(x, y, min(width, x + tw), min(height, y + th)) for y in ys for x in xs]


def nms_xyxy(boxes: np.ndarray, scores: np.ndarray, iou_thr: float = 0.55) -> tuple[np.ndarray, np.ndarray]:
    """Pure NumPy greedy NMS on xyxy boxes (used to merge overlapping tile detections)."""
    if boxes.shape[0] == 0:
        return np.zeros((0, 4), dtype=np.float64), np.zeros((0,), dtype=np.float64)
    order = np.argsort(-scores)
    x1 = boxes[:, 0]
    y1 = boxes[:, 1]
    x2 = boxes[:, 2]
    y2 = boxes[:, 3]
    areas = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)

    keep: list[int] = []
    while order.size > 0:
        i = int(order[0])
        keep.append(i)
        if order.size == 1:
            break
        rest = order[1:]
        xx1 = np.maximum(x1[i], x1[rest])
        yy1 = np.maximum(y1[i], y1[rest])
        xx2 = np.minimum(x2[i], x2[rest])
        yy2 = np.minimum(y2[i], y2[rest])
        inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
        union = areas[i] + areas[rest] - inter
        ious = np.where(union > 0.0, inter / union, 0.0)
        order = rest[ious <= iou_thr]
    idx = np.array(keep, dtype=np.int64)
    return boxes[idx], scores[idx]


def transform_tile_boxes(
    boxes_xyxy: np.ndarray,
    x_offset: int,
    y_offset: int,
    full_w: int,
    full_h: int,
) -> np.ndarray:
    """Shift tile-local xyxy boxes into full-image pixel coords and clip to image bounds."""
    if boxes_xyxy.size == 0:
        return np.zeros((0, 4), dtype=np.float64)
    out = boxes_xyxy.astype(np.float64).copy()
    out[:, [0, 2]] += float(x_offset)
    out[:, [1, 3]] += float(y_offset)
    out[:, [0, 2]] = np.clip(out[:, [0, 2]], 0.0, float(full_w))
    out[:, [1, 3]] = np.clip(out[:, [1, 3]], 0.0, float(full_h))
    # Drop degenerate zero-area boxes
    valid = (out[:, 2] > out[:, 0] + 0.5) & (out[:, 3] > out[:, 1] + 0.5)
    return out[valid]


def _load_coco_gt(coco_json: Path) -> tuple[dict[str, np.ndarray], set[str]]:
    coco = json.loads(coco_json.read_text(encoding="utf-8"))
    id_to_file = {im["id"]: im["file_name"] for im in coco["images"]}
    gt_lists: dict[str, list[list[float]]] = {Path(fn).stem: [] for fn in id_to_file.values()}
    for ann in coco["annotations"]:
        x, y, w, h = ann["bbox"]
        gt_lists[Path(id_to_file[ann["image_id"]]).stem].append([x, y, x + w, y + h])
    gt_np = {k: (np.array(v, dtype=np.float64) if v else np.zeros((0, 4), dtype=np.float64)) for k, v in gt_lists.items()}
    neg_ids = {k for k, v in gt_np.items() if v.shape[0] == 0}
    return gt_np, neg_ids


def _score_by_source(
    gt_np: dict[str, np.ndarray],
    neg_ids: set[str],
    preds: list[dict[str, Any]],
    operating_conf: float = 0.25,
) -> tuple[dict[str, Any], dict[str, Any]]:
    overall = evaluate_detections(gt_np, preds, operating_conf=operating_conf, iou_match_thr=0.50, negative_image_ids=neg_ids)
    by_src: dict[str, Any] = {}
    for src in ("H4", "RDD20", "WET"):
        sub_gt = {k: v for k, v in gt_np.items() if k.startswith(src)}
        if sub_gt:
            sub_neg = {k for k in sub_gt if k in neg_ids}
            sub_preds = [p for p in preds if p["image_id"] in sub_gt]
            by_src[src] = evaluate_detections(sub_gt, sub_preds, operating_conf=operating_conf, iou_match_thr=0.50, negative_image_ids=sub_neg)
    return overall, by_src


def evaluate_resolution_sensitivity(
    weights: Path,
    dataset_root: Path,
    resolutions: list[int],
    out_json: Path,
    batch_size: int = 8,
    conf_raw: float = 0.001,
    iou_nms: float = 0.7,
    operating_conf: float = 0.25,
) -> dict[str, Any]:
    """Evaluate a frozen YOLO checkpoint across multiple input resolutions on val."""
    import cv2
    import torch
    from ultralytics import YOLO

    gt_np, neg_ids = _load_coco_gt(dataset_root / "coco" / "annotations" / "instances_val.json")
    img_paths = sorted([p for p in (dataset_root / "yolo" / "images" / "val").iterdir() if p.is_file()])
    sample_frame = cv2.imread(str(img_paths[0]))
    model = YOLO(str(weights))

    results_by_res: list[dict[str, Any]] = []
    for imgsz in resolutions:
        entry: dict[str, Any] = {"imgsz": int(imgsz), "ok": False}
        bsz = batch_size if imgsz <= 768 else max(1, min(4, batch_size // 2))
        try:
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            preds: list[dict[str, Any]] = []
            t0 = time.perf_counter()
            for i in range(0, len(img_paths), bsz):
                chunk = img_paths[i : i + bsz]
                res_list = model.predict([str(p) for p in chunk], imgsz=imgsz, conf=conf_raw, iou=iou_nms, verbose=False, device=0, max_det=300)
                for p, r in zip(chunk, res_list):
                    if r.boxes is None or len(r.boxes) == 0:
                        continue
                    xyxy = r.boxes.xyxy.cpu().numpy()
                    confs = r.boxes.conf.cpu().numpy()
                    sid = p.stem
                    for b, c in zip(xyxy, confs):
                        preds.append({"image_id": sid, "bbox_xyxy": [float(b[0]), float(b[1]), float(b[2]), float(b[3])], "score": float(c)})
            wall_sec = time.perf_counter() - t0
            peak_vram_mib = round(torch.cuda.max_memory_allocated() / (1024**2), 1)
            overall, by_src = _score_by_source(gt_np, neg_ids, preds, operating_conf=operating_conf)
            lat = benchmark_latency(
                lambda s=imgsz: model.predict(sample_frame, imgsz=s, conf=operating_conf, verbose=False, device=0),
                warmup=8,
                iters=40,
                sync_cuda=True,
            )
            entry.update({
                "ok": True,
                "eval_batch_size": bsz,
                "pred_count": len(preds),
                "eval_wall_sec": round(wall_sec, 2),
                "peak_vram_mib": peak_vram_mib,
                "overall": overall,
                "by_source": by_src,
                "latency_batch1_in_memory": lat,
            })
        except RuntimeError as exc:
            entry["error"] = str(exc)[:400]
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        results_by_res.append(entry)
        print(json.dumps({
            "imgsz": entry["imgsz"],
            "ok": entry["ok"],
            "mAP50": entry.get("overall", {}).get("ap50"),
            "mAP50_95": entry.get("overall", {}).get("map50_95"),
            "AP_small": entry.get("overall", {}).get("ap_small"),
            "FNR": entry.get("overall", {}).get("op_fnr"),
            "lat_ms": entry.get("latency_batch1_in_memory", {}).get("mean_ms"),
            "peak_vram_mib": entry.get("peak_vram_mib"),
        }), flush=True)

    payload = {
        "weights": str(weights),
        "split": "val",
        "conf_raw": conf_raw,
        "iou_nms": iou_nms,
        "operating_conf": operating_conf,
        "resolutions": results_by_res,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def evaluate_tiled_inference(
    weights: Path,
    dataset_root: Path,
    out_json: Path,
    tile_size: int = 1280,
    overlap: float = 0.25,
    tile_imgsz: int = 640,
    include_global_context: bool = True,
    merge_iou_thr: float = 0.55,
    conf_raw: float = 0.001,
    operating_conf: float = 0.25,
) -> dict[str, Any]:
    """Run SAHI-style overlapping tiled inference + optional full-frame global context on val."""
    import cv2
    import torch
    from ultralytics import YOLO

    gt_np, neg_ids = _load_coco_gt(dataset_root / "coco" / "annotations" / "instances_val.json")
    img_paths = sorted([p for p in (dataset_root / "yolo" / "images" / "val").iterdir() if p.is_file()])
    model = YOLO(str(weights))
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    preds_all: list[dict[str, Any]] = []
    sliced_images = 0
    total_tiles = 0
    per_img_ms: list[float] = []
    t0 = time.perf_counter()

    for p in img_paths:
        frame = cv2.imread(str(p))
        if frame is None:
            continue
        h, w = frame.shape[:2]
        windows = compute_tile_windows(w, h, tile_size=tile_size, overlap=overlap)
        is_sliced = len(windows) > 1
        if is_sliced:
            sliced_images += 1
        total_tiles += len(windows)

        t_img0 = time.perf_counter()
        crops = [frame[y1:y2, x1:x2] for (x1, y1, x2, y2) in windows]
        if is_sliced and include_global_context:
            crops_all = crops + [frame]
        else:
            crops_all = crops

        # Batch all tiles of this image together for fast GPU throughput
        res_list = model.predict(crops_all, imgsz=tile_imgsz, conf=conf_raw, iou=0.7, verbose=False, device=0, max_det=150)

        box_chunks: list[np.ndarray] = []
        score_chunks: list[np.ndarray] = []
        for idx, (win, r) in enumerate(zip(windows, res_list[: len(windows)])):
            if r.boxes is None or len(r.boxes) == 0:
                continue
            xyxy = r.boxes.xyxy.cpu().numpy()
            confs = r.boxes.conf.cpu().numpy()
            mapped = transform_tile_boxes(xyxy, win[0], win[1], w, h)
            if mapped.shape[0] > 0:
                # Re-filter confs matching valid mask
                raw = xyxy.astype(np.float64).copy()
                raw[:, [0, 2]] = np.clip(raw[:, [0, 2]] + win[0], 0.0, float(w))
                raw[:, [1, 3]] = np.clip(raw[:, [1, 3]] + win[1], 0.0, float(h))
                valid = (raw[:, 2] > raw[:, 0] + 0.5) & (raw[:, 3] > raw[:, 1] + 0.5)
                box_chunks.append(raw[valid])
                score_chunks.append(confs[valid].astype(np.float64))

        if is_sliced and include_global_context:
            rg = res_list[-1]
            if rg.boxes is not None and len(rg.boxes) > 0:
                box_chunks.append(rg.boxes.xyxy.cpu().numpy().astype(np.float64))
                score_chunks.append(rg.boxes.conf.cpu().numpy().astype(np.float64))

        if box_chunks:
            merged_b, merged_s = nms_xyxy(np.vstack(box_chunks), np.concatenate(score_chunks), iou_thr=merge_iou_thr)
            # Cap detections per image identically to COCO max_det=300
            if merged_b.shape[0] > 300:
                merged_b = merged_b[:300]
                merged_s = merged_s[:300]
            sid = p.stem
            for b, s in zip(merged_b, merged_s):
                preds_all.append({"image_id": sid, "bbox_xyxy": [float(b[0]), float(b[1]), float(b[2]), float(b[3])], "score": float(s)})

        per_img_ms.append((time.perf_counter() - t_img0) * 1000.0)

    wall_sec = time.perf_counter() - t0
    peak_vram_mib = round(torch.cuda.max_memory_allocated() / (1024**2), 1)
    overall, by_src = _score_by_source(gt_np, neg_ids, preds_all, operating_conf=operating_conf)
    arr_ms = np.array(per_img_ms, dtype=np.float64)

    payload = {
        "weights": str(weights),
        "split": "val",
        "config": {
            "tile_size": tile_size,
            "overlap": overlap,
            "tile_imgsz": tile_imgsz,
            "include_global_context": include_global_context,
            "merge_iou_thr": merge_iou_thr,
            "conf_raw": conf_raw,
            "operating_conf": operating_conf,
        },
        "sliced_images": sliced_images,
        "total_images": len(img_paths),
        "total_tiles": total_tiles,
        "pred_count": len(preds_all),
        "eval_wall_sec": round(wall_sec, 2),
        "peak_vram_mib": peak_vram_mib,
        "latency_per_image_ms": {
            "mean_ms": round(float(arr_ms.mean()), 2),
            "p50_ms": round(float(np.percentile(arr_ms, 50)), 2),
            "p95_ms": round(float(np.percentile(arr_ms, 95)), 2),
            "fps": round(1000.0 / float(arr_ms.mean()), 2) if arr_ms.mean() > 0 else 0.0,
        },
        "overall": overall,
        "by_source": by_src,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "tile_size": tile_size,
        "include_global": include_global_context,
        "mAP50": overall["ap50"],
        "mAP50_95": overall["map50_95"],
        "AP_small": overall["ap_small"],
        "FNR": overall["op_fnr"],
        "neg_FPR": overall["negative_image_fpr"],
        "mean_ms": payload["latency_per_image_ms"]["mean_ms"],
        "peak_vram_mib": peak_vram_mib,
    }), flush=True)
    return payload


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RoadSense resolution & tiled inference evaluation")
    ap.add_argument("--weights", type=Path, required=True)
    ap.add_argument("--dataset-root", type=Path, default=Path("data/processed/roadsense_pothole_v1"))
    ap.add_argument("--mode", choices=["resolutions", "tiled", "both"], default="both")
    ap.add_argument("--resolutions", default="640,768,960,1280")
    ap.add_argument("--out-dir", type=Path, default=Path("artifacts/evaluation/EXP-001-LOCAL-CONT/ablation"))
    ap.add_argument("--tile-size", type=int, default=1280)
    ap.add_argument("--overlap", type=float, default=0.25)
    ap.add_argument("--tile-imgsz", type=int, default=640)
    args = ap.parse_args(argv)

    if args.mode in ("resolutions", "both"):
        res_list = [int(x.strip()) for x in args.resolutions.split(",") if x.strip()]
        evaluate_resolution_sensitivity(args.weights, args.dataset_root, res_list, args.out_dir / "resolution_sensitivity.json")
    if args.mode in ("tiled", "both"):
        evaluate_tiled_inference(
            args.weights, args.dataset_root, args.out_dir / f"tiled_{args.tile_size}_global.json",
            tile_size=args.tile_size, overlap=args.overlap, tile_imgsz=args.tile_imgsz, include_global_context=True,
        )
        evaluate_tiled_inference(
            args.weights, args.dataset_root, args.out_dir / f"tiled_{args.tile_size}_only.json",
            tile_size=args.tile_size, overlap=args.overlap, tile_imgsz=args.tile_imgsz, include_global_context=False,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
