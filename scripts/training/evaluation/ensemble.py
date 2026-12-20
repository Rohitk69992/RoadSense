"""Validation-only detection ensembling (Weighted Boxes Fusion, NMS, Soft-NMS)."""
from __future__ import annotations

from typing import Any

import numpy as np

from .metrics import box_iou_matrix


def weighted_boxes_fusion_single(
    model_boxes: list[list[list[float]]],
    model_scores: list[list[float]],
    weights: list[float] | None = None,
    iou_thr: float = 0.55,
    skip_box_thr: float = 0.01,
) -> tuple[np.ndarray, np.ndarray]:
    """Single-class Weighted Boxes Fusion (Solovyev et al.) on xyxy coordinates.

    Returns fused (N, 4) xyxy boxes and (N,) confidence scores.
    """
    n_models = len(model_boxes)
    if n_models == 0:
        return np.zeros((0, 4), dtype=np.float64), np.zeros((0,), dtype=np.float64)
    w = np.array(weights if weights is not None else [1.0] * n_models, dtype=np.float64)
    w_sum = float(w.sum()) if float(w.sum()) > 0 else 1.0

    # Gather all predictions above skip_box_thr
    all_items: list[tuple[float, float, list[float]]] = []  # (weighted_score, weight, xyxy)
    for mi in range(n_models):
        for box, score in zip(model_boxes[mi], model_scores[mi]):
            if score >= skip_box_thr:
                all_items.append((float(score) * float(w[mi]), float(w[mi]), [float(v) for v in box]))
    if not all_items:
        return np.zeros((0, 4), dtype=np.float64), np.zeros((0,), dtype=np.float64)
    all_items.sort(key=lambda x: x[0], reverse=True)

    clusters_boxes: list[list[tuple[float, list[float]]]] = []
    clusters_rep: list[np.ndarray] = []

    for wscore, mw, box in all_items:
        if not clusters_rep:
            clusters_boxes.append([(wscore, box)])
            clusters_rep.append(np.array(box, dtype=np.float64))
            continue
        ious = box_iou_matrix(np.array([box], dtype=np.float64), np.vstack(clusters_rep))[0]
        best_c = int(np.argmax(ious))
        if ious[best_c] >= iou_thr:
            clusters_boxes[best_c].append((wscore, box))
            cb = clusters_boxes[best_c]
            ws = np.array([x[0] for x in cb], dtype=np.float64)
            bs = np.array([x[1] for x in cb], dtype=np.float64)
            clusters_rep[best_c] = np.sum(bs * ws[:, None], axis=0) / max(float(ws.sum()), 1e-12)
        else:
            clusters_boxes.append([(wscore, box)])
            clusters_rep.append(np.array(box, dtype=np.float64))

    fused_boxes = np.vstack(clusters_rep)
    fused_scores = np.array([sum(x[0] for x in cb) / w_sum for cb in clusters_boxes], dtype=np.float64)
    order = np.argsort(-fused_scores)
    return fused_boxes[order], np.clip(fused_scores[order], 0.0, 1.0)


def soft_nms_single(
    boxes: np.ndarray,
    scores: np.ndarray,
    iou_thr: float = 0.50,
    sigma: float = 0.50,
    score_thr: float = 0.01,
) -> tuple[np.ndarray, np.ndarray]:
    """Gaussian Soft-NMS for single-class xyxy detections."""
    if boxes.size == 0:
        return np.zeros((0, 4), dtype=np.float64), np.zeros((0,), dtype=np.float64)
    b = boxes.copy().astype(np.float64)
    s = scores.copy().astype(np.float64)
    keep_b: list[np.ndarray] = []
    keep_s: list[float] = []
    while s.size > 0:
        idx = int(np.argmax(s))
        best_b = b[idx]
        best_s = float(s[idx])
        if best_s < score_thr:
            break
        keep_b.append(best_b)
        keep_s.append(best_s)
        mask = np.ones(s.size, dtype=bool)
        mask[idx] = False
        b = b[mask]
        s = s[mask]
        if s.size == 0:
            break
        ious = box_iou_matrix(best_b[None, :], b)[0]
        decay = np.exp(-(ious * ious) / max(sigma, 1e-6))
        s = s * np.where(ious > iou_thr, decay, 1.0)
    if not keep_b:
        return np.zeros((0, 4), dtype=np.float64), np.zeros((0,), dtype=np.float64)
    return np.vstack(keep_b), np.array(keep_s, dtype=np.float64)
