"""Stage 08 negative sample and empty-label semantics analysis."""
from __future__ import annotations

import collections
import random
from typing import Any


def analyze_negative_samples(
    records: list[dict[str, Any]],
    img_metrics_by_id: dict[str, dict[str, Any]],
    sample_ann_summary: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    aux_metadata: dict[str, Any],
) -> tuple[dict[str, str], dict[str, Any], list[dict[str, Any]]]:
    """Classify every image with zero pothole annotations without over-claiming verification.

    Returns:
        neg_class_by_id: sample_id -> negative semantic category (or "HAS_POTHOLE_LABEL" / "AMBIGUOUS_DEFECT_ONLY")
        summary: aggregate counts by source and category
        review_sample: deterministic stratified sample of empty/uncertain-negative images for human review
    """
    neg_class_by_id: dict[str, str] = {}
    by_source = collections.defaultdict(collections.Counter)
    total_counts = collections.Counter()
    hard_neg_candidates: list[dict[str, Any]] = []
    coc_add = aux_metadata.get("coc_additional_info", {})

    for rec in records:
        sid = rec["dataset_id"]
        sample_id = rec["sample_id"]
        ann = sample_ann_summary[sample_id]
        im_m = img_metrics_by_id[sample_id]
        scfg = cfg["sources"][sid]

        if ann["pothole_count"] > 0:
            cat = "HAS_POTHOLE_LABEL"
        elif ann["ambiguous_pothole_count"] > 0:
            cat = "AMBIGUOUS_C04_EROSION_OR_HOLE"
        elif ann["parse_error_count"] > 0 and ann["annotation_count"] == 0:
            cat = "MISSING_OR_UNPARSEABLE_ANNOTATION"
        elif sid == "H4" and ann["ann_file_empty"]:
            # Author-designated intentional negative frames (still unaudited independently!)
            cat = "AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED"
        elif sid == "COC" and ann["declared_defect_free"] and ann["annotation_count"] == 0:
            cat = "AUTHOR_DECLARED_DEFECT_FREE_UNAUDITED"
        elif sid == "COC" and ann["non_pothole_count"] > 0 and ann["ambiguous_pothole_count"] == 0:
            cat = "NON_POTHOLE_CRACKS_ONLY_DEFECT_SCENE"
        elif sid == "RDD20" and ann["non_pothole_count"] > 0:
            cat = "UNCERTAIN_NEGATIVE_CRACKS_ONLY"
        elif sid == "RDD20" and ann["annotation_count"] == 0:
            cat = "UNCERTAIN_NEGATIVE_EMPTY_XML"
        elif sid == "IT" and ann["non_pothole_count"] > 0:
            cat = "UNCERTAIN_NEGATIVE_CRACKS_OR_MANHOLES_ONLY"
        elif sid == "IT" and ann["annotation_count"] == 0:
            cat = "UNCERTAIN_NEGATIVE_EMPTY_LABEL"
        elif sid == "BN" and ann["ann_file_empty"]:
            cat = "EMPTY_LABEL_REQUIRES_REVIEW"
        elif ann["annotation_count"] == 0 and not scfg.get("author_negatives_exhaustive", False):
            cat = "UNCERTAIN_NEGATIVE_EMPTY_LABEL"
        else:
            cat = "UNCERTAIN_NEGATIVE_OTHER"

        neg_class_by_id[sample_id] = cat
        by_source[sid][cat] += 1
        total_counts[cat] += 1

        # Identify hard-negative proxy candidates (non-pothole defects, shadows, glare, manholes)
        if cat != "HAS_POTHOLE_LABEL" and cat != "AMBIGUOUS_C04_EROSION_OR_HOLE":
            reasons: list[str] = []
            if cat in ("UNCERTAIN_NEGATIVE_CRACKS_ONLY", "NON_POTHOLE_CRACKS_ONLY_DEFECT_SCENE"):
                reasons.append("labeled_non_pothole_cracks")
            if cat == "UNCERTAIN_NEGATIVE_CRACKS_OR_MANHOLES_ONLY":
                reasons.append(f"labeled_classes:{ann['original_classes']}")
            if im_m.get("wet_glare_heuristic"):
                reasons.append("specular_glare_puddle_proxy")
            if im_m.get("shadow_heuristic"):
                reasons.append("strong_road_shadow_proxy")
            if sid == "COC":
                ai = coc_add.get(rec["file_name"], {})
                for k_flag in ("Manhole", "Shadow", "Painting", "Milling", "Outlandish", "Grain or binder defects"):
                    if str(ai.get(k_flag)) in ("1", "1.0"):
                        reasons.append(f"coc_tag:{k_flag}")
            if reasons:
                hard_neg_candidates.append(
                    {
                        "sample_id": sample_id,
                        "dataset_id": sid,
                        "role": rec["role"],
                        "original_split": rec["original_split"],
                        "negative_category": cat,
                        "hard_negative_signals": "|".join(reasons),
                        "luma_mean": im_m.get("luma_mean", 0.0),
                        "laplacian_var_640": im_m.get("laplacian_var_640", 0.0),
                    }
                )

    # Deterministic stratified sampling of PRIMARY empty/uncertain negatives for contact sheets
    rng = random.Random(int(cfg["random_seed"]))
    primary_review_buckets: dict[tuple[str, str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for rec in records:
        if rec["role"] != "primary_development":
            continue
        cat = neg_class_by_id[rec["sample_id"]]
        if cat == "HAS_POTHOLE_LABEL":
            continue
        im_m = img_metrics_by_id[rec["sample_id"]]
        luma = im_m.get("luma_mean", 100.0)
        l_bin = "dark" if luma < 70 else ("bright" if luma > 160 else "mid")
        key = (rec["dataset_id"], cat, l_bin)
        primary_review_buckets[key].append(
            {
                "sample_id": rec["sample_id"],
                "dataset_id": rec["dataset_id"],
                "original_split": rec["original_split"],
                "negative_category": cat,
                "luma_bin": l_bin,
                "luma_mean": luma,
                "laplacian_var_640": im_m.get("laplacian_var_640", 0.0),
            }
        )

    review_sample: list[dict[str, Any]] = []
    for key in sorted(primary_review_buckets.keys()):
        bucket = sorted(primary_review_buckets[key], key=lambda x: x["sample_id"])
        rng.shuffle(bucket)
        review_sample.extend(bucket[:8])

    author_designated_total = (
        total_counts["AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED"]
        + total_counts["AUTHOR_DECLARED_DEFECT_FREE_UNAUDITED"]
    )
    uncertain_total = sum(
        v
        for k, v in total_counts.items()
        if k.startswith("UNCERTAIN_NEGATIVE") or k == "EMPTY_LABEL_REQUIRES_REVIEW"
    )
    summary = {
        "total_counts": dict(total_counts),
        "per_source": {k: dict(v) for k, v in sorted(by_source.items())},
        "author_designated_negatives_total": int(author_designated_total),
        "author_designated_negatives_primary": int(by_source["H4"]["AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED"]),
        "author_designated_negatives_external": int(by_source["COC"]["AUTHOR_DECLARED_DEFECT_FREE_UNAUDITED"]),
        "verified_negatives_independently_audited": 0,
        "uncertain_negatives_total": int(uncertain_total),
        "uncertain_negatives_primary": int(
            sum(
                v
                for sid, cnt in by_source.items()
                if cfg["sources"][sid]["role"] == "primary_development"
                for k, v in cnt.items()
                if k.startswith("UNCERTAIN_NEGATIVE") or k == "EMPTY_LABEL_REQUIRES_REVIEW"
            )
        ),
        "uncertain_negatives_external": int(
            sum(
                v
                for sid, cnt in by_source.items()
                if cfg["sources"][sid]["role"] == "external_evaluation"
                for k, v in cnt.items()
                if k.startswith("UNCERTAIN_NEGATIVE") or k == "EMPTY_LABEL_REQUIRES_REVIEW"
            )
        ),
        "hard_negative_candidates_count": len(hard_neg_candidates),
        "stratified_review_sample_count": len(review_sample),
        "audit_note": (
            "Automated statistics CANNOT prove absence of potholes. Independent human verification has NOT been "
            "completed in Phase 1.3; verified_negatives_independently_audited is strictly 0."
        ),
    }
    return neg_class_by_id, summary, review_sample
