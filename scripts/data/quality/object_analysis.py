"""Stage 13 small/distant pothole distributions, letterbox simulations, and tiling feasibility."""
from __future__ import annotations

import collections
import math
from typing import Any

import numpy as np

from .annotation_adapters import CanonicalBox


def _percentiles(arr: np.ndarray) -> dict[str, float]:
    if arr.size == 0:
        return {k: 0.0 for k in ("min", "p05", "p25", "p50", "p75", "p95", "max", "mean")}
    return {
        "min": round(float(arr.min()), 2),
        "p05": round(float(np.percentile(arr, 5)), 2),
        "p25": round(float(np.percentile(arr, 25)), 2),
        "p50": round(float(np.percentile(arr, 50)), 2),
        "p75": round(float(np.percentile(arr, 75)), 2),
        "p95": round(float(np.percentile(arr, 95)), 2),
        "max": round(float(arr.max()), 2),
        "mean": round(float(arr.mean()), 2),
    }


def _simulate_letterbox(boxes: list[CanonicalBox], target_size: int) -> dict[str, Any]:
    """Simulate aspect-ratio-preserving resize + letterbox padding onto target_size x target_size."""
    if not boxes:
        return {"count": 0}
    short_sides = np.empty(len(boxes), dtype=np.float64)
    areas = np.empty(len(boxes), dtype=np.float64)
    widths = np.empty(len(boxes), dtype=np.float64)
    heights = np.empty(len(boxes), dtype=np.float64)

    for i, b in enumerate(boxes):
        scale = target_size / max(1.0, float(max(b.image_width, b.image_height)))
        pw = max(0.0, (b.x_max - b.x_min) * scale)
        ph = max(0.0, (b.y_max - b.y_min) * scale)
        widths[i] = pw
        heights[i] = ph
        short_sides[i] = min(pw, ph)
        areas[i] = pw * ph

    n = float(len(boxes))
    return {
        "resolution": target_size,
        "count": len(boxes),
        "short_side_px": _percentiles(short_sides),
        "area_px2": _percentiles(areas),
        "lt_4px_count": int((short_sides < 4.0).sum()),
        "lt_4px_pct": round(100.0 * float((short_sides < 4.0).sum()) / n, 2),
        "lt_8px_count": int((short_sides < 8.0).sum()),
        "lt_8px_pct": round(100.0 * float((short_sides < 8.0).sum()) / n, 2),
        "lt_12px_count": int((short_sides < 12.0).sum()),
        "lt_12px_pct": round(100.0 * float((short_sides < 12.0).sum()) / n, 2),
        "lt_16px_count": int((short_sides < 16.0).sum()),
        "lt_16px_pct": round(100.0 * float((short_sides < 16.0).sum()) / n, 2),
        "between_16_32px_count": int(((short_sides >= 16.0) & (short_sides < 32.0)).sum()),
        "between_16_32px_pct": round(100.0 * float(((short_sides >= 16.0) & (short_sides < 32.0)).sum()) / n, 2),
        "gte_32px_count": int((short_sides >= 32.0).sum()),
        "gte_32px_pct": round(100.0 * float((short_sides >= 32.0).sum()) / n, 2),
        "coco_small_lt_1024_count": int((areas < 1024.0).sum()),
        "coco_small_lt_1024_pct": round(100.0 * float((areas < 1024.0).sum()) / n, 2),
        "coco_medium_1024_9216_count": int(((areas >= 1024.0) & (areas < 9216.0)).sum()),
        "coco_medium_1024_9216_pct": round(100.0 * float(((areas >= 1024.0) & (areas < 9216.0)).sum()) / n, 2),
        "coco_large_gte_9216_count": int((areas >= 9216.0).sum()),
        "coco_large_gte_9216_pct": round(100.0 * float((areas >= 9216.0).sum()) / n, 2),
        "area_lt_64px2_count": int((areas < 64.0).sum()),
        "area_lt_64px2_pct": round(100.0 * float((areas < 64.0).sum()) / n, 2),
        "area_lt_256px2_count": int((areas < 256.0).sum()),
        "area_lt_256px2_pct": round(100.0 * float((areas < 256.0).sum()) / n, 2),
    }


def _simulate_tiling_4k(h4_boxes: list[CanonicalBox], tile_size: int, overlap_frac: float) -> dict[str, Any]:
    """Simulate sliding-window tiling on 3840x2160 HRP4K frames."""
    w_img, h_img = 3840, 2160
    stride = max(1, int(round(tile_size * (1.0 - overlap_frac))))
    xs = list(range(0, max(1, w_img - tile_size) + 1, stride))
    if xs[-1] + tile_size < w_img:
        xs.append(w_img - tile_size)
    ys = list(range(0, max(1, h_img - tile_size) + 1, stride))
    if ys[-1] + tile_size < h_img:
        ys.append(h_img - tile_size)
    tiles = [(x, y, x + tile_size, y + tile_size) for y in ys for x in xs]

    fully_contained = 0
    partial_only = 0
    larger_than_tile = 0
    for b in h4_boxes:
        bw = b.x_max - b.x_min
        bh = b.y_max - b.y_min
        if bw > tile_size or bh > tile_size:
            larger_than_tile += 1
            continue
        inside = any(tx1 <= b.x_min and b.x_max <= tx2 and ty1 <= b.y_min and b.y_max <= ty2 for tx1, ty1, tx2, ty2 in tiles)
        if inside:
            fully_contained += 1
        else:
            partial_only += 1
    n = max(1, len(h4_boxes))
    return {
        "tile_size": tile_size,
        "overlap_frac": overlap_frac,
        "stride": stride,
        "grid_cols": len(xs),
        "grid_rows": len(ys),
        "tiles_per_4k_image": len(tiles),
        "total_boxes": len(h4_boxes),
        "fully_contained_in_at_least_one_tile": fully_contained,
        "fully_contained_pct": round(100.0 * fully_contained / n, 2),
        "split_across_tile_boundaries": partial_only,
        "split_pct": round(100.0 * partial_only / n, 2),
        "larger_than_single_tile": larger_than_tile,
        "larger_than_tile_pct": round(100.0 * larger_than_tile / n, 2),
    }


def analyze_objects_and_resolutions(
    boxes: list[CanonicalBox],
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Compute native bbox stats, spatial heatmap, letterbox projections, and 4K tiling feasibility."""
    ocfg = cfg["object_analysis"]
    resolutions = [int(r) for r in ocfg["candidate_resolutions"]]
    tile_sizes = [int(t) for t in ocfg["tile_sizes_4k"]]
    overlap = float(ocfg["tile_overlap_frac"])

    valid_pothole = [
        b
        for b in boxes
        if b.canonical_class == "pothole"
        and b.validation_status != "INVALID"
        and (b.x_max > b.x_min)
        and (b.y_max > b.y_min)
        and b.image_width > 0
        and b.image_height > 0
    ]
    primary_pothole = [b for b in valid_pothole if cfg["sources"][b.dataset_id]["role"] == "primary_development"]
    ext_pothole = [b for b in valid_pothole if cfg["sources"][b.dataset_id]["role"] == "external_evaluation"]
    coc_c04 = [
        b
        for b in boxes
        if b.dataset_id == "COC"
        and b.canonical_class == "ambiguous_pothole"
        and b.validation_status != "INVALID"
        and (b.x_max > b.x_min)
        and (b.y_max > b.y_min)
    ]

    def summarize_group(gboxes: list[CanonicalBox]) -> dict[str, Any]:
        if not gboxes:
            return {"count": 0}
        ws = np.array([b.x_max - b.x_min for b in gboxes], dtype=np.float64)
        hs = np.array([b.y_max - b.y_min for b in gboxes], dtype=np.float64)
        areas = ws * hs
        rel_areas = np.array(
            [(b.x_max - b.x_min) * (b.y_max - b.y_min) / max(1.0, b.image_width * b.image_height) * 100.0 for b in gboxes],
            dtype=np.float64,
        )
        ars = ws / np.maximum(hs, 1e-6)
        xcs = np.array([((b.x_min + b.x_max) * 0.5) / max(1.0, b.image_width) for b in gboxes], dtype=np.float64)
        ycs = np.array([((b.y_min + b.y_max) * 0.5) / max(1.0, b.image_height) for b in gboxes], dtype=np.float64)
        per_img = collections.Counter(b.sample_id for b in gboxes)
        pi_arr = np.array(list(per_img.values()), dtype=np.float64)

        # 3x3 normalized spatial grid (row=top/mid/bottom, col=left/center/right)
        grid = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
        for xc, yc in zip(xcs, ycs):
            ri = min(2, max(0, int(yc * 3)))
            ci = min(2, max(0, int(xc * 3)))
            grid[ri][ci] += 1

        return {
            "count": len(gboxes),
            "images_with_boxes": len(per_img),
            "width_px": _percentiles(ws),
            "height_px": _percentiles(hs),
            "short_side_px": _percentiles(np.minimum(ws, hs)),
            "area_px2": _percentiles(areas),
            "relative_area_pct": _percentiles(rel_areas),
            "aspect_ratio_w_over_h": _percentiles(ars),
            "center_x_norm": _percentiles(xcs),
            "center_y_norm": _percentiles(ycs),
            "objects_per_positive_image": _percentiles(pi_arr),
            "spatial_grid_3x3": grid,
            "letterbox_simulations": [_simulate_letterbox(gboxes, res) for res in resolutions],
        }

    per_source: dict[str, Any] = {}
    for sid in sorted(cfg["sources"].keys()):
        if sid == "COC":
            per_source["COC_C04_ambiguous"] = summarize_group(coc_c04)
        else:
            sb = [b for b in valid_pothole if b.dataset_id == sid]
            per_source[sid] = summarize_group(sb)

    h4_boxes = [b for b in valid_pothole if b.dataset_id == "H4"]
    tiling_4k = [_simulate_tiling_4k(h4_boxes, ts, overlap) for ts in tile_sizes]

    return {
        "primary_pothole_summary": summarize_group(primary_pothole),
        "external_pothole_summary": summarize_group(ext_pothole),
        "per_source": per_source,
        "hrp4k_tiling_simulations": tiling_4k,
        "candidate_resolutions": resolutions,
        "caveat": (
            "Bounding box pixel size is NOT a direct measurement of physical distance (depends on camera focal length, "
            "mounting height, pitch, and pothole physical size). COC C04 mixes holes and surface erosion and is analyzed separately."
        ),
    }
