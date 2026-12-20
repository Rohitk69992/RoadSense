"""Stage 14 environmental and domain diversity analysis (verified vs heuristic strata)."""
from __future__ import annotations

import collections
from typing import Any


def analyze_domain_diversity(
    records: list[dict[str, Any]],
    img_metrics_by_id: dict[str, dict[str, Any]],
    prov_by_id: dict[str, dict[str, Any]],
    sample_ann_summary: dict[str, dict[str, Any]],
    aux_metadata: dict[str, Any],
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Summarize verified source metadata separately from heuristic visual appearance estimates."""
    per_source: dict[str, Any] = {}
    coc_add = aux_metadata.get("coc_additional_info", {})

    for sid in sorted(cfg["sources"].keys()):
        scfg = cfg["sources"][sid]
        srecs = [r for r in records if r["dataset_id"] == sid]
        n = max(1, len(srecs))
        res_counts = collections.Counter()
        ar_counts = collections.Counter()
        flags_counter = collections.Counter()
        luma_bins = collections.Counter()
        device_counts = collections.Counter()
        pos_count = 0

        for r in srecs:
            sample_id = r["sample_id"]
            m = img_metrics_by_id[sample_id]
            p = prov_by_id[sample_id]
            ann = sample_ann_summary[sample_id]
            if ann["pothole_count"] > 0:
                pos_count += 1
            res_counts[f"{m['oriented_width']}x{m['oriented_height']}"] += 1
            ar = float(m["aspect_ratio"])
            if 0.95 <= ar <= 1.05:
                ar_counts["square_1:1"] += 1
            elif 1.65 <= ar <= 1.90:
                ar_counts["widescreen_16:9"] += 1
            elif 1.25 <= ar <= 1.45:
                ar_counts["standard_4:3"] += 1
            elif ar < 0.95:
                ar_counts["portrait"] += 1
            else:
                ar_counts["other_landscape"] += 1
            lm = float(m["luma_mean"])
            if lm < 25:
                luma_bins["very_dark_lt25"] += 1
            elif lm < 50:
                luma_bins["dark_25_50"] += 1
            elif lm < 100:
                luma_bins["dim_50_100"] += 1
            elif lm < 160:
                luma_bins["mid_100_160"] += 1
            else:
                luma_bins["bright_gte160"] += 1
            for fl in m.get("image_quality_flags", "").split("|"):
                if fl:
                    flags_counter[fl] += 1
            device_counts[p["device_class"]] += 1

        entry: dict[str, Any] = {
            "name": scfg["name"],
            "role": scfg["role"],
            "image_count": len(srecs),
            "pothole_labeled_images": pos_count,
            "verified_metadata": {
                "country": scfg.get("country", "UNKNOWN"),
                "camera": scfg.get("camera", "UNKNOWN"),
                "lighting_note": scfg.get("lighting_note", "UNKNOWN"),
                "license": scfg["license"],
                "top_resolutions": dict(res_counts.most_common(5)),
                "distinct_resolutions": len(res_counts),
                "device_classes": dict(device_counts),
            },
            "heuristic_estimates": {
                "confidence": "HEURISTIC_LOW_TO_MODERATE (NOT verified weather/time-of-day)",
                "luma_mean_bins": dict(luma_bins),
                "aspect_ratio_bins": dict(ar_counts),
                "dark_image_pct": round(100.0 * (flags_counter["DARK_IMAGE"] + flags_counter["VERY_DARK_IMAGE"]) / n, 2),
                "underexposed_pct": round(100.0 * flags_counter["UNDEREXPOSED_HEURISTIC"] / n, 2),
                "overexposed_pct": round(100.0 * flags_counter["OVEREXPOSED_HEURISTIC"] / n, 2),
                "wet_glare_proxy_count": int(flags_counter["WET_GLARE_HEURISTIC"]),
                "wet_glare_proxy_pct": round(100.0 * flags_counter["WET_GLARE_HEURISTIC"] / n, 2),
                "shadow_contrast_proxy_count": int(flags_counter["STRONG_SHADOW_CONTRAST_HEURISTIC"]),
                "shadow_contrast_proxy_pct": round(100.0 * flags_counter["STRONG_SHADOW_CONTRAST_HEURISTIC"] / n, 2),
                "low_sharpness_abs_count": int(flags_counter["LOW_LAPLACIAN_SHARPNESS"]),
                "low_sharpness_abs_pct": round(100.0 * flags_counter["LOW_LAPLACIAN_SHARPNESS"] / n, 2),
                "motion_blur_proxy_count": int(flags_counter["MOTION_BLUR_CANDIDATE"]),
                "compression_artifact_proxy_count": int(flags_counter["COMPRESSION_ARTIFACT_CANDIDATE"]),
            },
        }
        if sid == "COC" and coc_add:
            tag_counts: dict[str, int] = {}
            for tag in ("Type", "Shadow", "Painting", "Milling", "Outlandish", "Grain or binder defects", "Manhole"):
                tag_counts[tag] = sum(1 for r in srecs if str(coc_add.get(r["file_name"], {}).get(tag)) in ("1", "1.0"))
            entry["verified_metadata"]["coc_additional_info_positive_tags"] = tag_counts
        per_source[sid] = entry

    domain_gap_matrix = [
        {"domain": "Indian daytime urban/highway", "primary_coverage": "HIGH (RDD20 India, 7,706 imgs; single phone model Galaxy J6)", "external_coverage": "NONE", "gap_status": "PARTIAL (limited camera/city diversity)"},
        {"domain": "Indian nighttime", "primary_coverage": "NONE verified (dark heuristic != authentic night)", "external_coverage": "NONE (BN is Indonesia stationary tripod)", "gap_status": "CRITICAL GAP"},
        {"domain": "Indian monsoon / wet roads / rain", "primary_coverage": "NONE verified", "external_coverage": "NONE", "gap_status": "CRITICAL GAP"},
        {"domain": "Wet / puddle / specular reflection", "primary_coverage": "LOW-MODERATE (WET 713 imgs, Kent UK, no per-image wet tag, low/close view)", "external_coverage": "PARTIAL (IT includes wet, untagged)", "gap_status": "SIGNIFICANT GAP"},
        {"domain": "Nighttime authentic captures", "primary_coverage": "UNVERIFIED SUBSET of WET (count unknown)", "external_coverage": "TINY (BN 70 imgs, 18 physical holes, stationary tripod)", "gap_status": "CRITICAL GAP"},
        {"domain": "Dusk / dawn", "primary_coverage": "UNKNOWN (not tagged in any primary source)", "external_coverage": "UNKNOWN", "gap_status": "GAP"},
        {"domain": "Forward 4K small/distant targets", "primary_coverage": "HIGH (H4 6,003 imgs, 3840x2160, China Zhejiang daylight)", "external_coverage": "NONE at 4K", "gap_status": "STRONG IN DAYLIGHT ONLY"},
        {"domain": "Manhole / crack / patch hard negatives", "primary_coverage": "PARTIAL (RDD20 D00/D10/D20 cracks; H4 2,000 unaudited negatives)", "external_coverage": "HIGH (IT manholes/cracks; COC cracks/manholes/paint/shadows)", "gap_status": "MODERATE (primary lacks explicit manhole labels)"},
        {"domain": "Diverse camera viewpoints & heights", "primary_coverage": "MODERATE (4K mirrorless + Galaxy J6 + close Note 8)", "external_coverage": "HIGH (GoPro + Galaxy A14 + Logitech Brio + tripod)", "gap_status": "MODERATE (few dashcam wide-angle Indian feeds)"},
    ]
    return {
        "per_source": per_source,
        "domain_gap_matrix": domain_gap_matrix,
        "caveat": (
            "Heuristic brightness/specular/shadow metrics MUST NOT be interpreted as verified nighttime, rain, or geographic labels. "
            "Darkened daytime frames are distinct from authentic nighttime captures with headlights and noise."
        ),
    }
