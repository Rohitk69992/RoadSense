"""Stage 15 external evaluation audit, Stage 17 eligibility & quarantine, Stage 18 split proposal."""
from __future__ import annotations

import collections
import random
from typing import Any

from .annotation_adapters import CanonicalBox


def assign_eligibility_and_quarantine(
    records: list[dict[str, Any]],
    img_metrics_by_id: dict[str, dict[str, Any]],
    sample_ann_summary: dict[str, dict[str, Any]],
    neg_class_by_id: dict[str, str],
    exact_dup_info: dict[str, dict[str, Any]],
    leakage_by_id: dict[str, dict[str, Any]],
    prov_by_id: dict[str, dict[str, Any]],
    boxes: list[CanonicalBox],
    aux_metadata: dict[str, Any],
    cfg: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Assign structured eligibility decision, quality flags, and exclusion reasons to every image.

    Returns:
        canonical_rows: merged per-image canonical inventory rows
        quarantine_rows: logical quarantine manifest entries (no files deleted/moved)
        elig_summary: aggregate counts for reporting & reconciliation
        ext_eval_audit: source-specific external evaluation suitability audit
    """
    boxes_by_sample: dict[str, list[CanonicalBox]] = collections.defaultdict(list)
    for b in boxes:
        boxes_by_sample[b.sample_id].append(b)

    canonical_rows: list[dict[str, Any]] = []
    quarantine_rows: list[dict[str, Any]] = []
    elig_counts = collections.Counter()
    per_source_elig = collections.defaultdict(collections.Counter)
    reason_counts = collections.Counter()

    # External evaluation breakdown trackers
    ext_suitability_counts = collections.defaultdict(collections.Counter)
    coc_add = aux_metadata.get("coc_additional_info", {})

    for rec in records:
        sid = rec["dataset_id"]
        sample_id = rec["sample_id"]
        role = rec["role"]
        orig_split = rec["original_split"]
        im_m = img_metrics_by_id[sample_id]
        ann = sample_ann_summary[sample_id]
        neg_cat = neg_class_by_id[sample_id]
        ex = exact_dup_info[sample_id]
        lk = leakage_by_id[sample_id]
        pv = prov_by_id[sample_id]

        flags = [f for f in im_m.get("image_quality_flags", "").split("|") if f]
        if pv.get("previously_inspected_phase11"):
            flags.append("PREVIOUSLY_INSPECTED_PHASE_1_1")
        if ex["is_exact_dup_member"]:
            flags.append(f"EXACT_DUP:{ex['exact_dup_match_type']}")
        if ex["exact_dup_annotation_conflict"]:
            flags.append("EXACT_DUP_ANNOTATION_CONFLICT")
        if lk["leakage_conflict_type"] != "NONE":
            flags.append(lk["leakage_conflict_type"])
        elif lk["conservative_conflict_type"] != "NONE":
            flags.append(lk["conservative_conflict_type"])
        if ann["dim_mismatch"]:
            flags.append("ANNOTATION_IMAGE_DIM_MISMATCH")
        if ann["cross_repr_status"] not in ("MATCH", "SINGLE_REPRESENTATION"):
            flags.append(f"CROSS_REPR_{ann['cross_repr_status']}")
        if ann["bbox_validity"] in ("HAS_INVALID", "PARSE_ERROR"):
            flags.append("HAS_INVALID_ANNOTATION")
        elif ann["bbox_validity"] == "REQUIRES_HUMAN_REVIEW":
            flags.append("BBOX_REQUIRES_HUMAN_REVIEW")
        elif ann["bbox_validity"] == "HAS_REPAIRABLE":
            flags.append("BBOX_DETERMINISTICALLY_REPAIRABLE")
        if neg_cat != "HAS_POTHOLE_LABEL":
            flags.append(neg_cat)

        # Deduplicate flags preserving order
        flags = list(dict.fromkeys(flags))

        exclusions: list[dict[str, str]] = []
        status = ""
        eval_suitability = "NOT_APPLICABLE_PRIMARY"

        # 1. Hard structural image failure takes precedence
        if im_m.get("hard_structural_failure"):
            status = "INVALID_IMAGE"
            exclusions.append({
                "reason_code": "HARD_IMAGE_FAILURE",
                "severity": "CRITICAL",
                "evidence": im_m.get("decode_error") or im_m.get("image_quality_flags") or "decode failure",
                "proposed_resolution": "Exclude logically from training/evaluation; retain original immutable file.",
            })
        # 2. Invalid or unparseable annotations
        elif ann["bbox_validity"] in ("PARSE_ERROR",) or (ann["parse_error_count"] > 0 and ann["annotation_count"] == 0):
            status = "INVALID_ANNOTATION"
            exclusions.append({
                "reason_code": "ANNOTATION_PARSE_ERROR",
                "severity": "HIGH",
                "evidence": f"parse_error_count={ann['parse_error_count']}",
                "proposed_resolution": "Inspect source annotation file; do not train until resolved.",
            })
        elif ann["bbox_validity"] == "HAS_INVALID":
            status = "INVALID_ANNOTATION"
            exclusions.append({
                "reason_code": "INVALID_BBOX_GEOMETRY_OR_CLASS",
                "severity": "HIGH",
                "evidence": f"bbox_validity={ann['bbox_validity']}",
                "proposed_resolution": "Review invalid box(es); do not silently drop or clamp.",
            })
        # 3. External evaluation remains strictly isolated from primary development!
        elif role == "external_evaluation":
            if lk["leakage_conflict_type"] == "PRIMARY_VS_EXTERNAL_LEAKAGE":
                status = "LEAKAGE_CONFLICT"
                exclusions.append({
                    "reason_code": "PRIMARY_VS_EXTERNAL_OVERLAP",
                    "severity": "CRITICAL",
                    "evidence": f"leakage_group={lk['leakage_group_id']}",
                    "proposed_resolution": "Exclude overlapping primary copy from training OR disqualify external sample from blind eval.",
                })
                eval_suitability = "DISQUALIFIED_PENDING_OVERLAP_RESOLUTION"
            else:
                status = "EXTERNAL_EVALUATION"
                eval_suitability = _determine_eval_suitability(sid, ann, pv, coc_add.get(rec["file_name"], {}))
            ext_suitability_counts[sid][eval_suitability] += 1
        # 4. Primary corpus leakage conflicts (primary vs external OR cross-partition official split)
        elif lk["leakage_conflict_type"] == "PRIMARY_VS_EXTERNAL_LEAKAGE":
            status = "LEAKAGE_CONFLICT"
            exclusions.append({
                "reason_code": "PRIMARY_OVERLAPS_EXTERNAL_EVAL",
                "severity": "CRITICAL",
                "evidence": f"leakage_group={lk['leakage_group_id']}",
                "proposed_resolution": "Logically quarantine primary sample from training to protect independent external evaluation.",
            })
        elif lk["leakage_conflict_type"] == "CROSS_PARTITION_OFFICIAL_SPLIT_LEAKAGE":
            status = "LEAKAGE_CONFLICT"
            exclusions.append({
                "reason_code": "CROSS_PARTITION_OFFICIAL_SPLIT_OVERLAP",
                "severity": "HIGH",
                "evidence": f"leakage_group={lk['leakage_group_id']} split={orig_split}",
                "proposed_resolution": "Assign entire connected leakage group to highest-priority holdout split before training.",
            })
        # 5. Exact duplicate annotation conflict
        elif ex["exact_dup_annotation_conflict"]:
            status = "REQUIRES_REVIEW"
            exclusions.append({
                "reason_code": "EXACT_DUP_ANNOTATION_CONFLICT",
                "severity": "HIGH",
                "evidence": f"exact_dup_group={ex['exact_dup_group_id']}",
                "proposed_resolution": "Adjudicate conflicting labels across identical images before keeping canonical representative.",
            })
        # 6. Non-canonical exact duplicate (within primary, same split or unspecified)
        elif ex["is_exact_dup_member"] and not ex["is_exact_dup_canonical"]:
            status = "DUPLICATE_NONCANONICAL"
            exclusions.append({
                "reason_code": "EXACT_DUPLICATE_NONCANONICAL",
                "severity": "MEDIUM",
                "evidence": f"exact_dup_group={ex['exact_dup_group_id']}",
                "proposed_resolution": "Exclude non-canonical duplicate copy from training/metrics; keep canonical representative.",
            })
        # 7. Preserve official H4 validation and test partitions!
        elif sid == "H4" and orig_split == "validation":
            status = "OFFICIAL_VALIDATION"
        elif sid == "H4" and orig_split == "test":
            status = "OFFICIAL_TEST"
        # 8. Cross-representation serious mismatch or bbox review required
        elif ann["cross_repr_status"] in ("COUNT_MISMATCH", "CLASS_MISMATCH", "BOX_ALIGNMENT_MISMATCH") or ann["dim_mismatch"]:
            status = "REQUIRES_REVIEW"
            exclusions.append({
                "reason_code": "ANNOTATION_REPRESENTATION_DISCREPANCY",
                "severity": "MEDIUM",
                "evidence": f"cross_repr={ann['cross_repr_status']} dim_mismatch={ann['dim_mismatch']}",
                "proposed_resolution": "Inspect dual representation (e.g. XML vs TXT or COCO vs YOLO) and resolve before export.",
            })
        elif ann["bbox_validity"] == "REQUIRES_HUMAN_REVIEW":
            status = "REQUIRES_REVIEW"
            exclusions.append({
                "reason_code": "BBOX_NEEDS_HUMAN_REVIEW",
                "severity": "MEDIUM",
                "evidence": f"bbox_validity={ann['bbox_validity']}",
                "proposed_resolution": "Human QA on flagged boxes (severe OOB, huge area, duplicate box, or EXIF orientation risk).",
            })
        # 9. Uncertain negatives (e.g. RDD20 frames with no D40) are NOT auto-promoted!
        elif neg_cat.startswith("UNCERTAIN_NEGATIVE") or neg_cat in ("EMPTY_LABEL_REQUIRES_REVIEW", "MISSING_OR_UNPARSEABLE_ANNOTATION"):
            status = "REQUIRES_REVIEW"
            exclusions.append({
                "reason_code": neg_cat,
                "severity": "LOW",
                "evidence": f"original_classes={ann['original_classes']}; exhaustive_labeling=False",
                "proposed_resolution": "Do not assume pothole-free; audit stratified subset or treat cautiously as unlabeled/background in future ablation.",
            })
        # 10. H4 train author-designated intentional negative (flagged unaudited!)
        elif neg_cat == "AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED":
            status = "ELIGIBLE_NEGATIVE"
        # 11. Pothole positives (distinguishing warning flags vs clean)
        elif ann["pothole_count"] > 0:
            warn_triggers = (
                "CROSS_REPR_MINOR_ROUNDING_OR_SHIFT",
                "BBOX_DETERMINISTICALLY_REPAIRABLE",
                "EOF_MARKER_SUSPECT",
                "EXIF_ORIENTATION_NON_IDENTITY",
                "UNUSUAL_CHANNELS",
                "LETTERBOX_BARS_CANDIDATE",
                "WATERMARK_OR_OVERLAY_CANDIDATE",
            )
            if any(wt in flags for wt in warn_triggers) or lk["conservative_conflict_type"] != "NONE":
                status = "ELIGIBLE_WITH_WARNING"
            else:
                status = "ELIGIBLE_POSITIVE"
        else:
            status = "REQUIRES_REVIEW"
            exclusions.append({
                "reason_code": "UNCLASSIFIED_ELIGIBILITY_CASE",
                "severity": "MEDIUM",
                "evidence": f"neg_cat={neg_cat}",
                "proposed_resolution": "Manual review required.",
            })

        excl_codes = "|".join(e["reason_code"] for e in exclusions) if exclusions else "NONE"
        for e in exclusions:
            reason_counts[e["reason_code"]] += 1

        # Add to logical quarantine manifest when excluded from clean primary training pool
        if status in ("QUARANTINED", "INVALID_IMAGE", "INVALID_ANNOTATION", "LEAKAGE_CONFLICT", "DUPLICATE_NONCANONICAL", "REQUIRES_REVIEW"):
            for e in exclusions:
                quarantine_rows.append(
                    {
                        "sample_id": sample_id,
                        "dataset_id": sid,
                        "role": role,
                        "original_split": orig_split,
                        "rel_image_path": rec["rel_image_path"],
                        "eligibility_status": status,
                        "reason_code": e["reason_code"],
                        "severity": e["severity"],
                        "evidence": e["evidence"],
                        "proposed_resolution": e["proposed_resolution"],
                    }
                )

        elig_counts[status] += 1
        per_source_elig[sid][status] += 1

        # Build merged canonical row
        row: dict[str, Any] = {
            **rec,
            "decode_status": im_m["decode_status"],
            "image_format": im_m["image_format"],
            "image_mode": im_m["image_mode"],
            "channel_count": im_m["channel_count"],
            "width": im_m["oriented_width"],
            "height": im_m["oriented_height"],
            "raw_width": im_m["width"],
            "raw_height": im_m["height"],
            "aspect_ratio": im_m["aspect_ratio"],
            "exif_orientation": im_m["exif_orientation"],
            "exif_has_gps": im_m["exif_has_gps"],
            "file_sha256": im_m["file_sha256"],
            "pixel_sha256_raw": im_m["pixel_sha256_raw"],
            "pixel_sha256_oriented": im_m["pixel_sha256_oriented"],
            "ahash64": im_m["ahash64"],
            "dhash64": im_m["dhash64"],
            "vhash64": im_m["vhash64"],
            "phash64": im_m["phash64"],
            "whash64": im_m["whash64"],
            "luma_mean": im_m["luma_mean"],
            "luma_std": im_m["luma_std"],
            "entropy": im_m["entropy"],
            "laplacian_var_640": im_m["laplacian_var_640"],
            "laplacian_var_native": im_m["laplacian_var_native"],
            "jpeg_blockiness_ratio": im_m["jpeg_blockiness_ratio"],
            "bytes_per_pixel": im_m["bytes_per_pixel"],
            "wet_glare_heuristic": im_m["wet_glare_heuristic"],
            "shadow_heuristic": im_m["shadow_heuristic"],
            "original_classes": ann["original_classes"],
            "annotation_count": ann["annotation_count"],
            "pothole_annotation_count": ann["pothole_count"],
            "ambiguous_pothole_count": ann["ambiguous_pothole_count"],
            "non_pothole_count": ann["non_pothole_count"],
            "bbox_validity": ann["bbox_validity"],
            "cross_repr_status": ann["cross_repr_status"],
            "negative_category": neg_cat,
            "source_sequence_or_clip_id": pv["source_sequence_or_clip_id"],
            "route_or_session_id": pv["route_or_session_id"],
            "physical_pothole_id": pv["physical_pothole_id"],
            "geographic_metadata": pv["geographic_metadata"],
            "environmental_metadata": pv["environmental_metadata"],
            "device_class": pv["device_class"],
            "metadata_confidence": pv["metadata_confidence"],
            "previously_inspected_phase11": pv["previously_inspected_phase11"],
            "duplicate_group_id": ex["exact_dup_group_id"],
            "is_exact_dup_canonical": ex["is_exact_dup_canonical"],
            "leakage_group_id": lk["leakage_group_id"],
            "leakage_group_size": lk["leakage_group_size"],
            "leakage_conflict_type": lk["leakage_conflict_type"],
            "conservative_group_id": lk["conservative_group_id"],
            "eval_suitability": eval_suitability,
            "quality_flags": "|".join(flags),
            "eligibility_status": status,
            "exclusion_reasons": excl_codes,
        }
        canonical_rows.append(row)

    # Compute exact reconciled counts
    valid_images = sum(1 for r in canonical_rows if r["decode_status"] == "OK" and r["eligibility_status"] != "INVALID_IMAGE")
    primary_rows = [r for r in canonical_rows if r["role"] == "primary_development"]
    ext_rows = [r for r in canonical_rows if r["role"] == "external_evaluation"]
    pothole_pos_primary = sum(1 for r in primary_rows if r["pothole_annotation_count"] > 0)
    pothole_pos_ext_pure = sum(1 for r in ext_rows if r["pothole_annotation_count"] > 0)
    eligible_train_primary = sum(
        1 for r in primary_rows if r["eligibility_status"] in ("ELIGIBLE_POSITIVE", "ELIGIBLE_NEGATIVE", "ELIGIBLE_WITH_WARNING")
    )
    quarantined_images_unique = len({q["sample_id"] for q in quarantine_rows})

    elig_summary = {
        "total_images": len(canonical_rows),
        "primary_images": len(primary_rows),
        "external_evaluation_images": len(ext_rows),
        "valid_images": valid_images,
        "invalid_images": len(canonical_rows) - valid_images,
        "pothole_positive_images_primary": pothole_pos_primary,
        "pothole_positive_images_external_pure": pothole_pos_ext_pure,
        "pothole_positive_images_total_pure": pothole_pos_primary + pothole_pos_ext_pure,
        "coc_ambiguous_c04_images": sum(1 for r in ext_rows if r["dataset_id"] == "COC" and r["ambiguous_pothole_count"] > 0),
        "eligible_primary_train_pool": eligible_train_primary,
        "eligible_primary_positive": sum(1 for r in primary_rows if r["eligibility_status"] in ("ELIGIBLE_POSITIVE", "ELIGIBLE_WITH_WARNING")),
        "eligible_primary_negative_author_unaudited": sum(1 for r in primary_rows if r["eligibility_status"] == "ELIGIBLE_NEGATIVE"),
        "official_h4_validation": sum(1 for r in primary_rows if r["eligibility_status"] == "OFFICIAL_VALIDATION"),
        "official_h4_test": sum(1 for r in primary_rows if r["eligibility_status"] == "OFFICIAL_TEST"),
        "quarantined_unique_images": quarantined_images_unique,
        "quarantined_primary_unique": len({q["sample_id"] for q in quarantine_rows if q["role"] == "primary_development"}),
        "quarantined_external_unique": len({q["sample_id"] for q in quarantine_rows if q["role"] == "external_evaluation"}),
        "requires_review_images": elig_counts["REQUIRES_REVIEW"],
        "status_counts": dict(elig_counts),
        "per_source_status": {k: dict(v) for k, v in sorted(per_source_elig.items())},
        "exclusion_reason_counts": dict(reason_counts.most_common()),
    }

    ext_eval_audit = {
        "sources": {
            "COC": {
                "role": "external_evaluation",
                "suitability_counts": dict(ext_suitability_counts["COC"]),
                "protocol": (
                    "DO NOT score raw C04 directly as pure pothole mAP without adjudicating erosion vs cavity potholes. "
                    "Use Type=0 (325 defect-free) and C01-C03 crack-only frames + Manhole/Shadow/Painting tags for false-positive stress evaluation. "
                    "Group strictly by capture Date/prefix session."
                ),
            },
            "IT": {
                "role": "external_evaluation",
                "suitability_counts": dict(ext_suitability_counts["IT"]),
                "protocol": (
                    "9-field quad polygon labels (verify rectangularity before AABB conversion). Class 0 (pothole) supports cross-dataset mAP; "
                    "Class 1 (crack) and Class 2 (manhole) support confounder false-positive analysis. Exclude previously inspected sample 20250216_164325.jpg "
                    "and its session from strict blind claims. Report moving GoPro HERO7 vs stationary Galaxy A14 separately."
                ),
            },
            "BN": {
                "role": "external_evaluation",
                "suitability_counts": dict(ext_suitability_counts["BN"]),
                "protocol": (
                    "Real nighttime tripod test (18 physical potholes on one 2 km route). Report BOTH image-level and physical-pothole-ID-level recall "
                    "with connected pothole_id grouping. Exclude Phase 1.1 inspected image and its physical-hole group from strict blind reporting. "
                    "Review 1 empty-label frame before scoring."
                ),
            },
        },
        "isolation_policy": (
            "COC, IT, and BN MUST remain excluded from training, hyperparameter tuning, augmentation selection, "
            "early stopping, confidence threshold calibration, and ensemble weighting."
        ),
    }
    return canonical_rows, quarantine_rows, elig_summary, ext_eval_audit


def _determine_eval_suitability(
    sid: str,
    ann: dict[str, Any],
    pv: dict[str, Any],
    coc_ai: dict[str, Any],
) -> str:
    insp = bool(pv.get("previously_inspected_phase11"))
    suffix = "_PREV_INSPECTED" if insp else ""
    if sid == "COC":
        if ann["declared_defect_free"] and ann["annotation_count"] == 0:
            return "HARD_NEGATIVE_DEFECT_FREE_FP_EVAL" + suffix
        if ann["ambiguous_pothole_count"] > 0:
            return "AMBIGUOUS_C04_HOLE_OR_EROSION_NEEDS_ADJUDICATION" + suffix
        if ann["non_pothole_count"] > 0:
            return "NON_POTHOLE_CRACK_FP_STRESS_EVAL" + suffix
        return "OTHER_NEEDS_REVIEW" + suffix
    if sid == "IT":
        has_p = ann["pothole_count"] > 0
        has_m = "2" in ann["original_classes"].split("|")
        has_c = "1" in ann["original_classes"].split("|")
        if has_p and (has_m or has_c):
            return "POTHOLE_DETECTION_PLUS_CONFOUNDER_EVAL" + suffix
        if has_p:
            return "POTHOLE_DETECTION_EVAL" + suffix
        if has_m or has_c:
            return "CONFOUNDER_MANHOLE_CRACK_FP_EVAL" + suffix
        return "EMPTY_LABEL_NEEDS_REVIEW" + suffix
    if sid == "BN":
        if ann["pothole_count"] > 0:
            return "NIGHTTIME_PHYSICAL_POTHOLE_EVAL" + suffix
        return "EMPTY_LABEL_NEEDS_REVIEW" + suffix
    return "UNKNOWN"


def build_proposed_split_plan(
    canonical_rows: list[dict[str, Any]],
    cfg: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Generate a logical, leakage-resistant split proposal (NO files copied or materialized)."""
    scfg = cfg["split_proposal"]
    rng = random.Random(int(cfg["random_seed"]))
    plan_rows: list[dict[str, Any]] = []
    counts = collections.defaultdict(collections.Counter)

    # Group RDD20 and WET by conservative_group_id and ordered contiguous numeric blocks (70/15/15 provisional)
    # without collapsing an entire sequentially-numbered dataset into 1 giant train-only block.
    def assign_grouped_splits(
        rows: list[dict[str, Any]],
        tr_frac: float,
        va_frac: float,
    ) -> dict[str, str]:
        if not rows:
            return {}
        by_cg: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for r in rows:
            by_cg[r["conservative_group_id"]].append(r)

        # Sort conservative groups by their earliest file_name/sample_id to keep adjacent captures in contiguous blocks!
        ordered_groups = sorted(
            (sorted(g, key=lambda x: (x.get("file_name", x["sample_id"]), x["sample_id"])) for g in by_cg.values()),
            key=lambda g: (g[0].get("file_name", g[0]["sample_id"]), g[0]["sample_id"]),
        )
        total = len(rows)
        cut_tr = total * tr_frac
        cut_va = total * (tr_frac + va_frac)
        cum = 0
        assignment: dict[str, str] = {}
        for g in ordered_groups:
            mid = cum + len(g) * 0.5
            if mid < cut_tr:
                sp = "proposed_train"
            elif mid < cut_va:
                sp = "proposed_val"
            else:
                sp = "proposed_test"
            for r in g:
                assignment[r["sample_id"]] = sp
            cum += len(g)
        return assignment

    rdd_eligible = [r for r in canonical_rows if r["dataset_id"] == "RDD20" and r["eligibility_status"] in ("ELIGIBLE_POSITIVE", "ELIGIBLE_WITH_WARNING")]
    rdd_review = [r for r in canonical_rows if r["dataset_id"] == "RDD20" and r["eligibility_status"] == "REQUIRES_REVIEW"]
    wet_eligible = [r for r in canonical_rows if r["dataset_id"] == "WET" and r["eligibility_status"] in ("ELIGIBLE_POSITIVE", "ELIGIBLE_WITH_WARNING")]

    rdd_map = assign_grouped_splits(rdd_eligible, float(scfg["rdd20_train_frac"]), float(scfg["rdd20_val_frac"]))
    rdd_rev_map = assign_grouped_splits(rdd_review, float(scfg["rdd20_train_frac"]), float(scfg["rdd20_val_frac"]))
    wet_map = assign_grouped_splits(wet_eligible, float(scfg["wet_train_frac"]), float(scfg["wet_val_frac"]))

    for r in canonical_rows:
        sid = r["dataset_id"]
        sample_id = r["sample_id"]
        st = r["eligibility_status"]
        if r["role"] == "external_evaluation":
            prop = "isolated_external_eval"
            basis = "strict_external_isolation"
        elif st in ("INVALID_IMAGE", "INVALID_ANNOTATION", "LEAKAGE_CONFLICT", "DUPLICATE_NONCANONICAL"):
            prop = "excluded_logical"
            basis = st
        elif sid == "H4":
            prop = {"train": "proposed_train", "validation": "proposed_val", "test": "proposed_test"}.get(r["original_split"], "hold_review")
            basis = "preserve_official_hrp4k_split"
        elif sid == "RDD20":
            if sample_id in rdd_map:
                prop = rdd_map[sample_id]
                basis = "grouped_conservative_plus_provisional_numeric_block_PROVISIONAL"
            elif sample_id in rdd_rev_map:
                prop = f"hold_uncertain_neg_{rdd_rev_map[sample_id]}"
                basis = "uncertain_negative_pending_audit_PROVISIONAL"
            else:
                prop = "hold_review"
                basis = st
        elif sid == "WET":
            if sample_id in wet_map:
                prop = wet_map[sample_id]
                basis = "grouped_conservative_plus_provisional_numeric_block_PROVISIONAL"
            else:
                prop = "hold_review"
                basis = st
        else:
            prop = "hold_review"
            basis = st

        plan_rows.append(
            {
                "sample_id": sample_id,
                "dataset_id": sid,
                "role": r["role"],
                "original_split": r["original_split"],
                "eligibility_status": st,
                "leakage_group_id": r["leakage_group_id"],
                "conservative_group_id": r["conservative_group_id"],
                "proposed_split": prop,
                "assignment_basis": basis,
                "pothole_annotation_count": r["pothole_annotation_count"],
            }
        )
        counts[sid][prop] += 1

    # Verify zero conservative_group_id leakage across proposed_train / proposed_val / proposed_test
    active_splits = ("proposed_train", "proposed_val", "proposed_test")
    cg_to_splits: dict[str, set[str]] = collections.defaultdict(set)
    for pr in plan_rows:
        if pr["proposed_split"] in active_splits:
            cg_to_splits[pr["conservative_group_id"]].add(pr["proposed_split"])
    cross_split_cg_leaks = sum(1 for sps in cg_to_splits.values() if len(sps) > 1)

    summary = {
        "per_source": {k: dict(v) for k, v in sorted(counts.items())},
        "total_by_proposed_split": dict(collections.Counter(pr["proposed_split"] for pr in plan_rows)),
        "conservative_group_cross_split_leaks": cross_split_cg_leaks,
        "caveat": (
            "Logical proposal ONLY — no directories materialized. RDD20 and WET splits are PROVISIONAL because official "
            "route/session IDs are unpublished; H4 official partitions are preserved unless verified leakage conflicts require moving a group."
        ),
    }
    return plan_rows, summary
