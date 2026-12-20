"""Stage 07 rigorous bounding box and annotation geometry validation (non-destructive)."""
from __future__ import annotations

import collections
import math
from typing import Any

from .annotation_adapters import CanonicalBox, _iou_xyxy


def validate_boxes(
    boxes: list[CanonicalBox],
    sample_ann_summary: dict[str, dict[str, Any]],
    img_metrics_by_id: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Validate every canonical box without modifying source data or silently clamping.

    Classification labels:
        VALID | VALID_WITH_WARNING | DETERMINISTICALLY_REPAIRABLE | AMBIGUOUS | INVALID | REQUIRES_HUMAN_REVIEW
    """
    vcfg = cfg["annotation_validation"]
    oob_tol = float(vcfg["out_of_bounds_tolerance_px"])
    repair_max = float(vcfg["repair_clamp_max_overshoot_px"])
    dup_iou = float(vcfg["duplicate_box_iou_threshold"])
    tiny_side = float(vcfg["tiny_box_min_side_px"])
    tiny_area = float(vcfg["tiny_box_min_area_px2"])
    large_frac = float(vcfg["large_box_area_frac_warn"])
    extreme_ar = float(vcfg["extreme_aspect_ratio_warn"])
    min_area = float(vcfg["min_area_px2"])

    boxes_by_sample: dict[str, list[CanonicalBox]] = collections.defaultdict(list)
    for b in boxes:
        boxes_by_sample[b.sample_id].append(b)

    repair_log: list[dict[str, Any]] = []
    status_counts = collections.Counter()
    flag_counts = collections.Counter()
    per_source_status: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    per_source_flags: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)

    for sample_id, sboxes in boxes_by_sample.items():
        im_m = img_metrics_by_id.get(sample_id, {})
        ori = int(im_m.get("exif_orientation", 1))
        has_ori_risk = ori != 1
        cross_status = sample_ann_summary.get(sample_id, {}).get("cross_repr_status", "")

        # Detect duplicate boxes within the same image & class
        dup_indices: set[int] = set()
        for i in range(len(sboxes)):
            bi = sboxes[i]
            if not all(math.isfinite(v) for v in (bi.x_min, bi.y_min, bi.x_max, bi.y_max)):
                continue
            for j in range(i + 1, len(sboxes)):
                bj = sboxes[j]
                if bi.canonical_class != bj.canonical_class:
                    continue
                if not all(math.isfinite(v) for v in (bj.x_min, bj.y_min, bj.x_max, bj.y_max)):
                    continue
                iou = _iou_xyxy((bi.x_min, bi.y_min, bi.x_max, bi.y_max), (bj.x_min, bj.y_min, bj.x_max, bj.y_max))
                if iou >= dup_iou:
                    dup_indices.add(j)

        for idx, b in enumerate(sboxes):
            flags = list(b.validation_flags)
            w_img = float(b.image_width)
            h_img = float(b.image_height)
            severe_invalid = False
            needs_review = False
            repairable = False
            proposed: dict[str, float] | None = None
            reasons: list[str] = []

            coords = (b.x_min, b.y_min, b.x_max, b.y_max)
            if not all(math.isfinite(v) for v in coords):
                flags.append("NAN_OR_INF_COORD")
                severe_invalid = True
            elif w_img <= 0 or h_img <= 0:
                flags.append("INVALID_IMAGE_DIMENSIONS")
                severe_invalid = True
            else:
                if b.canonical_class == "unknown":
                    flags.append("UNKNOWN_CLASS_ID")
                    severe_invalid = True
                if not b.original_class_id:
                    flags.append("MISSING_CLASS_ID")
                    severe_invalid = True

                bw = b.x_max - b.x_min
                bh = b.y_max - b.y_min
                if b.x_max < b.x_min or b.y_max < b.y_min:
                    flags.append("REVERSED_COORDINATES")
                    severe_invalid = True
                if bw <= 0 or bh <= 0 or (bw * bh) < min_area:
                    flags.append("ZERO_OR_SUBPIXEL_AREA")
                    severe_invalid = True

                # Out-of-bounds / negative coords
                overshoot_left = max(0.0, -b.x_min)
                overshoot_top = max(0.0, -b.y_min)
                overshoot_right = max(0.0, b.x_max - w_img)
                overshoot_bot = max(0.0, b.y_max - h_img)
                max_over = max(overshoot_left, overshoot_top, overshoot_right, overshoot_bot)
                if overshoot_left > oob_tol or overshoot_top > oob_tol:
                    flags.append("NEGATIVE_COORDINATES")
                if max_over > oob_tol:
                    flags.append("OUT_OF_BOUNDS_BOX")
                    if max_over <= repair_max and not severe_invalid:
                        repairable = True
                        proposed = {
                            "x_min": round(max(0.0, min(w_img, b.x_min)), 3),
                            "y_min": round(max(0.0, min(h_img, b.y_min)), 3),
                            "x_max": round(max(0.0, min(w_img, b.x_max)), 3),
                            "y_max": round(max(0.0, min(h_img, b.y_max)), 3),
                        }
                        reasons.append(f"Minor boundary overshoot ({max_over:.2f}px <= {repair_max}px); clamp candidate")
                    elif max_over > repair_max:
                        flags.append("SEVERE_OUT_OF_BOUNDS")
                        needs_review = True

                # Size / aspect / area warnings
                if bw > 0 and bh > 0:
                    area = bw * bh
                    area_frac = area / max(1.0, w_img * h_img)
                    ar = max(bw / bh, bh / bw)
                    if min(bw, bh) < tiny_side or area < tiny_area:
                        flags.append("EXTREMELY_SMALL_BOX")
                    if area_frac >= large_frac:
                        flags.append("UNUSUALLY_LARGE_BOX")
                        needs_review = True
                    if ar >= extreme_ar:
                        flags.append("EXTREME_ASPECT_RATIO")
                    if b.declared_area is not None and b.declared_area > 0:
                        rel_err = abs(b.declared_area - area) / max(b.declared_area, area)
                        if rel_err > 0.05:
                            flags.append("DECLARED_AREA_MISMATCH")

                if idx in dup_indices:
                    flags.append("DUPLICATE_BOX_IN_IMAGE")
                    needs_review = True

                if b.canonical_class == "ambiguous_pothole":
                    flags.append("AMBIGUOUS_CLASS_SEMANTICS")

                if b.is_polygon_derived and b.polygon_is_axis_aligned is False:
                    flags.append("NON_RECTANGULAR_POLYGON")
                    needs_review = True

                if "DEGENERATE_POLYGON" in flags:
                    severe_invalid = True

                if has_ori_risk:
                    flags.append("EXIF_ORIENTATION_COORDINATE_RISK")
                    needs_review = True

                if cross_status not in ("", "MATCH", "SINGLE_REPRESENTATION"):
                    flags.append(f"CROSS_REPR_{cross_status}")
                    if cross_status in ("COUNT_MISMATCH", "CLASS_MISMATCH", "BOX_ALIGNMENT_MISMATCH"):
                        needs_review = True

            # Deduplicate flags preserving order
            uniq_flags = list(dict.fromkeys(flags))
            b.validation_flags = uniq_flags

            if severe_invalid:
                status = "INVALID"
            elif b.canonical_class == "ambiguous_pothole":
                status = "AMBIGUOUS"
            elif repairable and not needs_review:
                status = "DETERMINISTICALLY_REPAIRABLE"
                b.proposed_repair = proposed
                b.repair_reason = "; ".join(reasons)
                repair_log.append(
                    {
                        "box_id": b.box_id,
                        "sample_id": b.sample_id,
                        "dataset_id": b.dataset_id,
                        "original_xyxy": [round(b.x_min, 3), round(b.y_min, 3), round(b.x_max, 3), round(b.y_max, 3)],
                        "proposed_xyxy": [proposed["x_min"], proposed["y_min"], proposed["x_max"], proposed["y_max"]] if proposed else None,
                        "reason": b.repair_reason,
                        "annotation_source": b.annotation_source,
                    }
                )
            elif needs_review:
                status = "REQUIRES_HUMAN_REVIEW"
            elif uniq_flags:
                status = "VALID_WITH_WARNING"
            else:
                status = "VALID"

            b.validation_status = status
            status_counts[status] += 1
            per_source_status[b.dataset_id][status] += 1
            for fl in uniq_flags:
                flag_counts[fl] += 1
                per_source_flags[b.dataset_id][fl] += 1

    # Update per-sample validity rollup
    for sample_id, summary in sample_ann_summary.items():
        sboxes = boxes_by_sample.get(sample_id, [])
        if summary["parse_error_count"] > 0 and not sboxes:
            summary["bbox_validity"] = "PARSE_ERROR"
        elif not sboxes:
            summary["bbox_validity"] = "NO_BOXES"
        else:
            st_set = {b.validation_status for b in sboxes}
            if "INVALID" in st_set:
                summary["bbox_validity"] = "HAS_INVALID"
            elif "REQUIRES_HUMAN_REVIEW" in st_set:
                summary["bbox_validity"] = "REQUIRES_HUMAN_REVIEW"
            elif "AMBIGUOUS" in st_set:
                summary["bbox_validity"] = "HAS_AMBIGUOUS"
            elif "DETERMINISTICALLY_REPAIRABLE" in st_set:
                summary["bbox_validity"] = "HAS_REPAIRABLE"
            elif "VALID_WITH_WARNING" in st_set:
                summary["bbox_validity"] = "VALID_WITH_WARNING"
            else:
                summary["bbox_validity"] = "VALID"

    report = {
        "total_boxes": len(boxes),
        "status_counts": dict(status_counts),
        "flag_counts": dict(flag_counts.most_common()),
        "repair_candidates_count": len(repair_log),
        "per_source_status": {k: dict(v) for k, v in sorted(per_source_status.items())},
        "per_source_flags": {k: dict(v.most_common()) for k, v in sorted(per_source_flags.items())},
    }
    return report, repair_log
