"""Common architecture-agnostic COCO-style evaluation, calibration, and latency benchmarking.

Pure NumPy implementation guarantees identical, reproducible metrics across YOLO, RF-DETR,
and D-FINE predictions without metric-implementation drift.
"""
from __future__ import annotations

import math
import time
from typing import Any, Callable

import numpy as np

IOU_THRESHOLDS = np.linspace(0.50, 0.95, 10)


def box_iou_matrix(boxes_a: np.ndarray, boxes_b: np.ndarray) -> np.ndarray:
    """Compute pairwise IoU matrix (N x M) for xyxy arrays."""
    if boxes_a.size == 0 or boxes_b.size == 0:
        return np.zeros((boxes_a.shape[0], boxes_b.shape[0]), dtype=np.float64)
    ax1, ay1, ax2, ay2 = boxes_a[:, 0:1], boxes_a[:, 1:2], boxes_a[:, 2:3], boxes_a[:, 3:4]
    bx1, by1, bx2, by2 = boxes_b[None, :, 0], boxes_b[None, :, 1], boxes_b[None, :, 2], boxes_b[None, :, 3]
    ix1 = np.maximum(ax1, bx1)
    iy1 = np.maximum(ay1, by1)
    ix2 = np.minimum(ax2, bx2)
    iy2 = np.minimum(ay2, by2)
    inter = np.maximum(0.0, ix2 - ix1) * np.maximum(0.0, iy2 - iy1)
    area_a = np.maximum(0.0, ax2 - ax1) * np.maximum(0.0, ay2 - ay1)
    area_b = np.maximum(0.0, bx2 - bx1) * np.maximum(0.0, by2 - by1)
    union = area_a + area_b - inter
    return np.where(union > 0.0, inter / union, 0.0)


def _compute_ap_101(recalls: np.ndarray, precisions: np.ndarray) -> float:
    """COCO 101-point interpolated AP."""
    if recalls.size == 0 or precisions.size == 0:
        return 0.0
    mrec = np.concatenate(([0.0], recalls, [1.0]))
    mpre = np.concatenate(([1.0], precisions, [0.0]))
    for i in range(mpre.size - 2, -1, -1):
        mpre[i] = max(mpre[i], mpre[i + 1])
    recall_pts = np.linspace(0.0, 1.0, 101)
    inds = np.searchsorted(mrec, recall_pts, side="left")
    vals = [mpre[idx] if idx < mpre.size else 0.0 for idx in inds]
    return float(np.mean(vals))


def _ap_at_iou(
    gt_by_img: dict[str, np.ndarray],
    preds: list[dict[str, Any]],
    iou_thr: float,
    area_range: tuple[float, float] | None = None,
) -> tuple[float, float, float, float]:
    """Return (AP, max_F1_precision, max_F1_recall, max_F1) at a fixed IoU threshold."""
    filtered_gt: dict[str, np.ndarray] = {}
    total_gt = 0
    for img_id, arr in gt_by_img.items():
        if arr.size == 0:
            filtered_gt[img_id] = np.zeros((0, 4), dtype=np.float64)
            continue
        if area_range is None:
            keep = arr
        else:
            areas = np.maximum(0.0, arr[:, 2] - arr[:, 0]) * np.maximum(0.0, arr[:, 3] - arr[:, 1])
            keep = arr[(areas >= area_range[0]) & (areas < area_range[1])]
        filtered_gt[img_id] = keep
        total_gt += keep.shape[0]
    if total_gt == 0:
        return float("nan"), 0.0, 0.0, 0.0

    # Keep predictions sorted globally by descending confidence
    sorted_preds = sorted(preds, key=lambda p: float(p["score"]), reverse=True)
    if not sorted_preds:
        return 0.0, 0.0, 0.0, 0.0

    matched: dict[str, np.ndarray] = {k: np.zeros(v.shape[0], dtype=bool) for k, v in filtered_gt.items()}
    tp = np.zeros(len(sorted_preds), dtype=np.float64)
    fp = np.zeros(len(sorted_preds), dtype=np.float64)

    for idx, p in enumerate(sorted_preds):
        img_id = str(p["image_id"])
        gts = filtered_gt.get(img_id)
        if gts is None or gts.shape[0] == 0:
            fp[idx] = 1.0
            continue
        pbox = np.array([p["bbox_xyxy"]], dtype=np.float64)
        ious = box_iou_matrix(pbox, gts)[0]
        # Ignore predictions outside area_range? Standard COCO evaluation filters unmatched preds outside range
        best_j = int(np.argmax(ious))
        if ious[best_j] >= iou_thr and not matched[img_id][best_j]:
            tp[idx] = 1.0
            matched[img_id][best_j] = True
        else:
            # Skip counting FP if prediction itself falls outside area_range
            if area_range is not None:
                px1, py1, px2, py2 = p["bbox_xyxy"]
                pa = max(0.0, px2 - px1) * max(0.0, py2 - py1)
                if not (area_range[0] <= pa < area_range[1]):
                    continue
            fp[idx] = 1.0

    cum_tp = np.cumsum(tp)
    cum_fp = np.cumsum(fp)
    recalls = cum_tp / float(total_gt)
    precisions = cum_tp / np.maximum(cum_tp + cum_fp, 1e-12)
    ap = _compute_ap_101(recalls, precisions)
    f1s = 2.0 * precisions * recalls / np.maximum(precisions + recalls, 1e-12)
    best_i = int(np.argmax(f1s))
    return ap, float(precisions[best_i]), float(recalls[best_i]), float(f1s[best_i])


def compute_ece(confidences: np.ndarray, correct: np.ndarray, n_bins: int = 10) -> float:
    """Expected Calibration Error (ECE) over detection confidence bins."""
    if confidences.size == 0:
        return 0.0
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = float(confidences.size)
    for b0, b1 in zip(bins[:-1], bins[1:]):
        mask = (confidences > b0) & (confidences <= b1) if b0 > 0 else (confidences >= b0) & (confidences <= b1)
        if not np.any(mask):
            continue
        acc = float(correct[mask].mean())
        conf = float(confidences[mask].mean())
        ece += (float(mask.sum()) / n) * abs(acc - conf)
    return round(ece, 5)


def evaluate_detections(
    gt_by_img: dict[str, np.ndarray],
    preds: list[dict[str, Any]],
    operating_conf: float = 0.25,
    iou_match_thr: float = 0.50,
    negative_image_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Compute unified COCO-style detection metrics, operating-point P/R/F1/FNR, neg FP rate, and ECE."""
    aps = [_ap_at_iou(gt_by_img, preds, float(thr))[0] for thr in IOU_THRESHOLDS]
    valid_aps = [a for a in aps if not math.isnan(a)]
    ap50, best_p, best_r, best_f1 = _ap_at_iou(gt_by_img, preds, 0.50)
    ap75 = _ap_at_iou(gt_by_img, preds, 0.75)[0]
    def _safe_area_ap(lo: float, hi: float) -> float:
        vals = [_ap_at_iou(gt_by_img, preds, float(t), (lo, hi))[0] for t in IOU_THRESHOLDS]
        valid = [v for v in vals if not math.isnan(v)]
        return float(np.mean(valid)) if valid else float("nan")

    ap_small = _safe_area_ap(0.0, 32.0**2)
    ap_med = _safe_area_ap(32.0**2, 96.0**2)
    ap_large = _safe_area_ap(96.0**2, 1e18)

    # Fixed operating-point metrics (used for FNR, neg FPR, ECE)
    op_preds = sorted([p for p in preds if float(p["score"]) >= operating_conf], key=lambda p: float(p["score"]), reverse=True)
    matched: dict[str, np.ndarray] = {k: np.zeros(v.shape[0], dtype=bool) for k, v in gt_by_img.items()}
    tp = fp = 0
    confs, corr = [], []
    neg_fp_imgs: set[str] = set()
    neg_fp_boxes = 0
    neg_set = negative_image_ids or {k for k, v in gt_by_img.items() if v.shape[0] == 0}

    for p in op_preds:
        iid = str(p["image_id"])
        gts = gt_by_img.get(iid, np.zeros((0, 4), dtype=np.float64))
        confs.append(float(p["score"]))
        if gts.shape[0] == 0:
            fp += 1
            corr.append(0.0)
            if iid in neg_set:
                neg_fp_imgs.add(iid)
                neg_fp_boxes += 1
            continue
        ious = box_iou_matrix(np.array([p["bbox_xyxy"]], dtype=np.float64), gts)[0]
        bj = int(np.argmax(ious))
        if ious[bj] >= iou_match_thr and not matched[iid][bj]:
            tp += 1
            matched[iid][bj] = True
            corr.append(1.0)
        else:
            fp += 1
            corr.append(0.0)

    total_gt = sum(int(v.shape[0]) for v in gt_by_img.values())
    fn = max(0, total_gt - tp)
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, total_gt)
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    fnr = fn / max(1, total_gt)
    neg_fpr_img = (len(neg_fp_imgs) / len(neg_set)) if neg_set else None

    def _clean(v: float) -> float | None:
        return None if math.isnan(v) else round(v, 5)

    return {
        "total_images": len(gt_by_img),
        "total_gt_boxes": total_gt,
        "ap50": _clean(ap50),
        "ap75": _clean(ap75),
        "map50_95": _clean(float(np.mean(valid_aps))) if valid_aps else None,
        "ap_small": _clean(ap_small),
        "ap_medium": _clean(ap_med),
        "ap_large": _clean(ap_large),
        "best_f1": round(best_f1, 5),
        "best_f1_precision": round(best_p, 5),
        "best_f1_recall": round(best_r, 5),
        "operating_conf": operating_conf,
        "op_tp": tp,
        "op_fp": fp,
        "op_fn": fn,
        "op_precision": round(prec, 5),
        "op_recall": round(rec, 5),
        "op_f1": round(f1, 5),
        "op_fnr": round(fnr, 5),
        "negative_images_count": len(neg_set),
        "negative_fp_images": len(neg_fp_imgs),
        "negative_fp_boxes": neg_fp_boxes,
        "negative_image_fpr": round(neg_fpr_img, 5) if neg_fpr_img is not None else None,
        "ece": compute_ece(np.array(confs, dtype=np.float64), np.array(corr, dtype=np.float64)),
    }


def evaluate_negative_only_fp(
    negative_image_ids: list[str],
    preds: list[dict[str, Any]],
    conf_threshold: float = 0.25,
) -> dict[str, Any]:
    """Protocol for negative-only evaluation subsets (e.g. COC Type=0 defect-free frames)."""
    neg_set = set(negative_image_ids)
    fp_preds = [p for p in preds if str(p["image_id"]) in neg_set and float(p["score"]) >= conf_threshold]
    fp_imgs = {str(p["image_id"]) for p in fp_preds}
    n = len(neg_set)
    return {
        "negative_frames": n,
        "conf_threshold": conf_threshold,
        "fp_frames": len(fp_imgs),
        "fp_boxes": len(fp_preds),
        "frame_fpr": round(len(fp_imgs) / n, 5) if n > 0 else None,
        "fp_boxes_per_frame": round(len(fp_preds) / n, 5) if n > 0 else None,
    }


def evaluate_physical_pothole_recall(
    img_to_hole_ids: dict[str, list[str]],
    gt_by_img: dict[str, np.ndarray],
    preds: list[dict[str, Any]],
    conf_threshold: float = 0.25,
    iou_thr: float = 0.50,
) -> dict[str, Any]:
    """Evaluate BN-style physical-object recall: was each physical hole detected in >=1 view?"""
    hole_seen: dict[str, bool] = {}
    for iid, holes in img_to_hole_ids.items():
        for h in holes:
            if h and h != "UNKNOWN":
                hole_seen.setdefault(h, False)
    preds_by_img: dict[str, list[dict[str, Any]]] = {}
    for p in preds:
        if float(p["score"]) >= conf_threshold:
            preds_by_img.setdefault(str(p["image_id"]), []).append(p)
    for iid, holes in img_to_hole_ids.items():
        if not holes or iid not in preds_by_img:
            continue
        gts = gt_by_img.get(iid, np.zeros((0, 4), dtype=np.float64))
        if gts.shape[0] == 0:
            continue
        pboxes = np.array([p["bbox_xyxy"] for p in preds_by_img[iid]], dtype=np.float64)
        ious = box_iou_matrix(pboxes, gts)
        for j, h in enumerate(holes):
            if j < ious.shape[1] and h != "UNKNOWN" and float(ious[:, j].max()) >= iou_thr:
                hole_seen[h] = True
    total = len(hole_seen)
    detected = sum(1 for v in hole_seen.values() if v)
    return {
        "unique_physical_holes": total,
        "detected_physical_holes": detected,
        "physical_hole_recall": round(detected / total, 5) if total > 0 else None,
    }


def benchmark_latency(
    infer_fn: Callable[[], Any],
    warmup: int = 10,
    iters: int = 50,
    sync_cuda: bool = True,
) -> dict[str, float]:
    """Measure synchronized inference latency (mean, p50, p95, FPS)."""
    torch_mod = None
    if sync_cuda:
        try:
            import torch

            if torch.cuda.is_available():
                torch_mod = torch
        except ImportError:
            pass
    for _ in range(warmup):
        infer_fn()
        if torch_mod is not None:
            torch_mod.cuda.synchronize()
    times_ms: list[float] = []
    for _ in range(iters):
        t0 = time.perf_counter()
        infer_fn()
        if torch_mod is not None:
            torch_mod.cuda.synchronize()
        times_ms.append((time.perf_counter() - t0) * 1000.0)
    arr = np.array(times_ms, dtype=np.float64)
    mean_ms = float(arr.mean())
    return {
        "warmup_iters": warmup,
        "timed_iters": iters,
        "mean_ms": round(mean_ms, 3),
        "p50_ms": round(float(np.percentile(arr, 50)), 3),
        "p95_ms": round(float(np.percentile(arr, 95)), 3),
        "fps": round(1000.0 / mean_ms, 2) if mean_ms > 0 else 0.0,
    }
