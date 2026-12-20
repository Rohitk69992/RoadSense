"""Freeze canonical training dataset (roadsense_pothole_v1) and separate external eval set.

Reads Phase 1.3 manifests (never modifies original raw/external/quality files),
applies strict eligibility & orientation checks, applies deterministic repairs to
derived annotations only, verifies zero cross-split leakage, and writes frozen
manifests with a deterministic SHA-256 content fingerprint.
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CFG = REPO_ROOT / "configs" / "dataset_training.yaml"


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _canonical_fingerprint(samples_df: pd.DataFrame, boxes_df: pd.DataFrame, cfg: dict[str, Any]) -> str:
    """Deterministic content fingerprint over frozen samples, splits, and derived boxes."""
    h = hashlib.sha256()
    h.update(json.dumps({"version": cfg["dataset_version"], "seed": cfg["random_seed"], "classes": cfg["canonical_classes"]}, sort_keys=True).encode("utf-8"))
    for _, r in samples_df.sort_values("sample_id").iterrows():
        line = f"{r['sample_id']}|{r['dataset_id']}|{r['partition']}|{r['file_sha256']}|{r['width']}x{r['height']}|{r['is_negative']}\n"
        h.update(line.encode("utf-8"))
    for _, b in boxes_df.sort_values(["sample_id", "box_id"]).iterrows():
        line = f"{b['sample_id']}|{b['class_id']}|{b['x_min']:.4f},{b['y_min']:.4f},{b['x_max']:.4f},{b['y_max']:.4f}\n"
        h.update(line.encode("utf-8"))
    return h.hexdigest()


def build_frozen_dataset_manifests(cfg_path: Path = DEFAULT_CFG, repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    p_cfg = cfg["paths"]
    e_cfg = cfg["eligibility"]

    inv = pd.read_parquet(repo_root / p_cfg["canonical_inventory"])
    boxes = pd.read_parquet(repo_root / p_cfg["canonical_boxes"])
    proposed = pd.read_parquet(repo_root / p_cfg["proposed_splits"])
    near_dups = pd.read_parquet(repo_root / p_cfg["near_dup_pairs"])
    repairs_raw = json.loads((repo_root / p_cfg["proposed_repairs"]).read_text(encoding="utf-8"))
    repairs_by_box_id = {r["box_id"]: r for r in repairs_raw}

    split_map = proposed.set_index("sample_id")["proposed_split"].to_dict()
    boxes_by_sample: dict[str, pd.DataFrame] = {sid: g for sid, g in boxes.groupby("sample_id")}

    # --- 1. Build Primary Frozen Dataset (roadsense_pothole_v1) ---
    included_statuses = set(e_cfg["included_primary_statuses"])
    primary_inv = inv[inv["role"] == "primary_development"].copy()

    frozen_rows: list[dict[str, Any]] = []
    frozen_boxes: list[dict[str, Any]] = []
    excluded_primary_rows: list[dict[str, Any]] = []
    repaired_primary_count = 0

    for _, row in primary_inv.sort_values("sample_id").iterrows():
        sid = str(row["sample_id"])
        ds = str(row["dataset_id"])
        st = str(row["eligibility_status"])
        orig_split = str(row["original_split"])

        reason_excl = ""
        if st not in included_statuses:
            reason_excl = f"PHASE13_STATUS_{st}"
        elif e_cfg["exclude_exif_non_identity_mismatch"] and int(row["exif_orientation"]) != 1 and str(row["cross_repr_status"]) == "BOX_ALIGNMENT_MISMATCH":
            reason_excl = "EXIF_ORIENTATION_COORDINATE_MISMATCH"
        elif e_cfg["exclude_cross_repr_serious_mismatch"] and str(row["cross_repr_status"]) in ("COUNT_MISMATCH", "CLASS_MISMATCH", "BOX_ALIGNMENT_MISMATCH"):
            reason_excl = f"CROSS_REPR_{row['cross_repr_status']}"
        elif int(row["pothole_annotation_count"]) == 0 and not (ds == "H4" and e_cfg["include_hrp4k_author_negatives"] and str(row["negative_category"]) == "AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED"):
            reason_excl = "NON_POSITIVE_NOT_AUTHORIZED_NEGATIVE"

        if not reason_excl:
            sb = boxes_by_sample.get(sid)
            p_boxes = sb[sb["canonical_class"] == "pothole"] if sb is not None else pd.DataFrame()
            if e_cfg["exclude_invalid_or_review_boxes"] and len(p_boxes) > 0:
                bad_st = set(p_boxes["validation_status"]) - {"VALID", "VALID_WITH_WARNING", "DETERMINISTICALLY_REPAIRABLE"}
                if bad_st:
                    reason_excl = f"BAD_POTHOLE_BOX_STATUS_{'_'.join(sorted(bad_st))}"

        # Determine partition
        prop_sp = split_map.get(sid, "")
        part = {"proposed_train": "train", "proposed_val": "val", "proposed_test": "test"}.get(prop_sp, "")
        if not reason_excl and part not in ("train", "val", "test"):
            reason_excl = f"UNASSIGNED_PARTITION_{prop_sp}"

        if reason_excl:
            excluded_primary_rows.append({
                "sample_id": sid,
                "dataset_id": ds,
                "original_split": orig_split,
                "eligibility_status": st,
                "exclusion_reason": reason_excl,
            })
            continue

        # Collect derived canonical pothole boxes (non-destructive)
        iw = int(row["raw_width"]) if int(row["raw_width"]) > 0 else int(row["width"])
        ih = int(row["raw_height"]) if int(row["raw_height"]) > 0 else int(row["height"])
        sb = boxes_by_sample.get(sid)
        p_boxes = sb[sb["canonical_class"] == "pothole"] if sb is not None else pd.DataFrame()
        sample_valid_boxes = 0

        for _, b in p_boxes.iterrows():
            bid = str(b["box_id"])
            x1, y1, x2, y2 = float(b["x_min"]), float(b["y_min"]), float(b["x_max"]), float(b["y_max"])
            orig_xyxy = [x1, y1, x2, y2]
            repaired = False
            repair_reason = ""
            if str(b["validation_status"]) == "DETERMINISTICALLY_REPAIRABLE" and e_cfg["apply_deterministic_repairs"] and bid in repairs_by_box_id:
                rp = repairs_by_box_id[bid]["proposed_xyxy"]
                x1, y1, x2, y2 = float(rp[0]), float(rp[1]), float(rp[2]), float(rp[3])
                repaired = True
                repair_reason = repairs_by_box_id[bid]["reason"]
                repaired_primary_count += 1
            # Strictly reject invalid / degenerate boxes
            if x2 <= x1 or y2 <= y1 or (x2 - x1) < 1.0 or (y2 - y1) < 1.0:
                continue
            frozen_boxes.append({
                "box_id": bid,
                "sample_id": sid,
                "dataset_id": ds,
                "partition": part,
                "class_id": 0,
                "class_name": "pothole",
                "original_class_id": str(b["original_class_id"]),
                "x_min": round(x1, 4),
                "y_min": round(y1, 4),
                "x_max": round(x2, 4),
                "y_max": round(y2, 4),
                "image_width": iw,
                "image_height": ih,
                "annotation_source": str(b["annotation_source"]),
                "repaired_from_original": repaired,
                "original_xyxy_json": json.dumps([round(v, 4) for v in orig_xyxy]) if repaired else "",
                "repair_reason": repair_reason,
            })
            sample_valid_boxes += 1

        is_neg = sample_valid_boxes == 0
        # Enforce clean negative contract: only H4 author-designated negatives allowed as empty labels
        if is_neg and not (ds == "H4" and str(row["negative_category"]) == "AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED"):
            excluded_primary_rows.append({
                "sample_id": sid,
                "dataset_id": ds,
                "original_split": orig_split,
                "eligibility_status": st,
                "exclusion_reason": "ZERO_VALID_BOXES_AFTER_FILTER",
            })
            continue

        # Build collision-free export filename preserving dataset source prefix
        ext = str(row["file_ext"]) or ".jpg"
        export_stem = f"{ds}__{orig_split}__{row['file_stem']}__{sid[-6:]}"
        frozen_rows.append({
            "sample_id": sid,
            "dataset_id": ds,
            "original_split": orig_split,
            "partition": part,
            "rel_image_path": str(row["rel_image_path"]),
            "export_filename": f"{export_stem}{ext}",
            "file_sha256": str(row["file_sha256"]),
            "file_size_bytes": int(row["file_size_bytes"]),
            "width": iw,
            "height": ih,
            "exif_orientation": int(row["exif_orientation"]),
            "eligibility_status": st,
            "quality_flags": str(row["quality_flags"]),
            "leakage_group_id": str(row["leakage_group_id"]),
            "conservative_group_id": str(row["conservative_group_id"]),
            "annotation_source": str(p_boxes.iloc[0]["annotation_source"]) if len(p_boxes) > 0 else "empty_author_negative",
            "pothole_box_count": sample_valid_boxes,
            "is_negative": is_neg,
            "negative_provenance": "AUTHOR_DESIGNATED_UNAUDITED" if is_neg else "POSITIVE_LABELED",
            "non_pothole_classes_present": str(row["original_classes"]) if int(row["non_pothole_count"]) > 0 else "NONE",
            "previously_inspected_phase11": bool(row["previously_inspected_phase11"]),
            "license": "CC BY-NC 3.0" if ds == "RDD20" else "CC BY 4.0",
        })

    samples_df = pd.DataFrame(frozen_rows)
    boxes_df = pd.DataFrame(frozen_boxes)
    excl_df = pd.DataFrame(excluded_primary_rows)

    # Verify zero cross-split leakage across exact, confirmed, and suspected near-duplicate groups!
    cg_to_parts: dict[str, set[str]] = collections.defaultdict(set)
    lg_to_parts: dict[str, set[str]] = collections.defaultdict(set)
    sha_to_parts: dict[str, set[str]] = collections.defaultdict(set)
    for _, r in samples_df.iterrows():
        cg_to_parts[r["conservative_group_id"]].add(r["partition"])
        lg_to_parts[r["leakage_group_id"]].add(r["partition"])
        sha_to_parts[r["file_sha256"]].add(r["partition"])
    cg_leaks = sum(1 for v in cg_to_parts.values() if len(v) > 1)
    lg_leaks = sum(1 for v in lg_to_parts.values() if len(v) > 1)
    sha_leaks = sum(1 for v in sha_to_parts.values() if len(v) > 1)

    # Targeted cross-partition check on high-risk near-dups (including RELATED_SCENE_OR_ADJACENT_FRAME)
    sp_lookup = samples_df.set_index("sample_id")["partition"].to_dict()
    related_cross_split = 0
    for _, nr in near_dups[near_dups["tier"] == "RELATED_SCENE_OR_ADJACENT_FRAME"].iterrows():
        pa, pb = sp_lookup.get(nr["sample_a"]), sp_lookup.get(nr["sample_b"])
        if pa and pb and pa != pb:
            related_cross_split += 1

    if cg_leaks or lg_leaks or sha_leaks:
        raise RuntimeError(f"Leakage violation detected! cg={cg_leaks}, lg={lg_leaks}, sha={sha_leaks}")

    # Guarantee unique export filenames
    if samples_df["export_filename"].nunique() != len(samples_df):
        raise RuntimeError("Collision detected in export_filename generation")

    # Compute deterministic content fingerprint
    fingerprint = _canonical_fingerprint(samples_df, boxes_df, cfg)

    # --- 2. Build Independent External Evaluation Frozen Manifest (separate!) ---
    ext_inv = inv[inv["role"] == "external_evaluation"].copy()
    ext_rows: list[dict[str, Any]] = []
    ext_boxes: list[dict[str, Any]] = []
    ext_repaired_count = 0

    for _, row in ext_inv.sort_values("sample_id").iterrows():
        sid = str(row["sample_id"])
        ds = str(row["dataset_id"])
        st = str(row["eligibility_status"])
        if st == "INVALID_ANNOTATION" or st == "INVALID_IMAGE":
            continue
        iw = int(row["raw_width"]) if int(row["raw_width"]) > 0 else int(row["width"])
        ih = int(row["raw_height"]) if int(row["raw_height"]) > 0 else int(row["height"])
        ext = str(row["file_ext"]) or ".jpg"
        export_fn = f"{ds}__{row['file_stem']}__{sid[-6:]}{ext}"
        sb = boxes_by_sample.get(sid)
        p_cnt = 0
        amb_cnt = 0
        if sb is not None:
            for _, b in sb.iterrows():
                cc = str(b["canonical_class"])
                if cc not in ("pothole", "ambiguous_pothole", "non_pothole"):
                    continue
                bid = str(b["box_id"])
                x1, y1, x2, y2 = float(b["x_min"]), float(b["y_min"]), float(b["x_max"]), float(b["y_max"])
                orig_xyxy = [x1, y1, x2, y2]
                repaired = False
                if str(b["validation_status"]) == "DETERMINISTICALLY_REPAIRABLE" and e_cfg["apply_deterministic_repairs"] and bid in repairs_by_box_id:
                    rp = repairs_by_box_id[bid]["proposed_xyxy"]
                    x1, y1, x2, y2 = float(rp[0]), float(rp[1]), float(rp[2]), float(rp[3])
                    repaired = True
                    ext_repaired_count += 1
                if x2 <= x1 or y2 <= y1:
                    continue
                if cc == "pothole":
                    p_cnt += 1
                elif cc == "ambiguous_pothole":
                    amb_cnt += 1
                ext_boxes.append({
                    "box_id": bid,
                    "sample_id": sid,
                    "dataset_id": ds,
                    "canonical_class": cc,
                    "original_class_id": str(b["original_class_id"]),
                    "x_min": round(x1, 4),
                    "y_min": round(y1, 4),
                    "x_max": round(x2, 4),
                    "y_max": round(y2, 4),
                    "image_width": iw,
                    "image_height": ih,
                    "repaired_from_original": repaired,
                    "original_xyxy_json": json.dumps([round(v, 4) for v in orig_xyxy]) if repaired else "",
                })
        ext_rows.append({
            "sample_id": sid,
            "dataset_id": ds,
            "rel_image_path": str(row["rel_image_path"]),
            "export_filename": export_fn,
            "file_sha256": str(row["file_sha256"]),
            "file_size_bytes": int(row["file_size_bytes"]),
            "width": iw,
            "height": ih,
            "eval_suitability": str(row["eval_suitability"]),
            "is_strict_blind": not bool(row["previously_inspected_phase11"]),
            "physical_pothole_id": str(row["physical_pothole_id"]),
            "route_or_session_id": str(row["route_or_session_id"]),
            "pothole_box_count": p_cnt,
            "ambiguous_c04_count": amb_cnt,
            "non_pothole_count": int(row["non_pothole_count"]),
        })

    ext_samples_df = pd.DataFrame(ext_rows)
    ext_boxes_df = pd.DataFrame(ext_boxes)

    # Save frozen manifests under data/processed/<version>/manifests/
    out_root = repo_root / p_cfg["processed_root"] / cfg["dataset_version"]
    m_dir = out_root / "manifests"
    m_dir.mkdir(parents=True, exist_ok=True)
    samples_df.to_parquet(m_dir / "split_manifest.parquet", index=False, compression="zstd")
    samples_df.to_csv(m_dir / "split_manifest.csv", index=False)
    boxes_df.to_parquet(m_dir / "frozen_boxes.parquet", index=False, compression="zstd")
    excl_df.to_csv(m_dir / "excluded_primary_samples.csv", index=False)

    ext_root = repo_root / p_cfg["processed_root"] / cfg["external_eval_version"]
    em_dir = ext_root / "manifests"
    em_dir.mkdir(parents=True, exist_ok=True)
    ext_samples_df.to_parquet(em_dir / "external_eval_manifest.parquet", index=False, compression="zstd")
    ext_samples_df.to_csv(em_dir / "external_eval_manifest.csv", index=False)
    ext_boxes_df.to_parquet(em_dir / "external_eval_boxes.parquet", index=False, compression="zstd")

    summary = {
        "dataset_version": cfg["dataset_version"],
        "external_eval_version": cfg["external_eval_version"],
        "dataset_fingerprint": fingerprint,
        "random_seed": cfg["random_seed"],
        "primary_total_images": len(samples_df),
        "primary_by_partition": samples_df["partition"].value_counts().to_dict(),
        "primary_by_source_and_partition": {
            f"{ds}:{pt}": int(c) for (ds, pt), c in samples_df.groupby(["dataset_id", "partition"]).size().items()
        },
        "primary_positive_images": int((~samples_df["is_negative"]).sum()),
        "primary_negative_images_author_unaudited": int(samples_df["is_negative"].sum()),
        "primary_valid_pothole_boxes": len(boxes_df),
        "primary_repaired_boxes": repaired_primary_count,
        "primary_total_image_bytes": int(samples_df["file_size_bytes"].sum()),
        "primary_excluded_images": len(excl_df),
        "primary_excluded_by_reason": excl_df["exclusion_reason"].value_counts().to_dict() if len(excl_df) else {},
        "leakage_checks": {
            "exact_sha_cross_split_leaks": sha_leaks,
            "hard_leakage_group_cross_split_leaks": lg_leaks,
            "conservative_near_dup_cross_split_leaks": cg_leaks,
            "related_adjacent_frame_cross_split_pairs": related_cross_split,
        },
        "external_eval_total_images": len(ext_samples_df),
        "external_eval_by_source": ext_samples_df["dataset_id"].value_counts().to_dict(),
        "external_eval_total_image_bytes": int(ext_samples_df["file_size_bytes"].sum()),
        "external_eval_repaired_boxes": ext_repaired_count,
        "external_eval_strict_blind_images": int(ext_samples_df["is_strict_blind"].sum()),
    }
    _atomic_write_json(m_dir / "dataset_version.json", summary)
    return summary


if __name__ == "__main__":
    res = build_frozen_dataset_manifests()
    print(json.dumps(res, indent=2))
