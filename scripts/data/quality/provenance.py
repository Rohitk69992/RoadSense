"""Stage 11 provenance extraction (verified metadata vs explicitly labeled provisional heuristics)."""
from __future__ import annotations

import collections
import re
from datetime import datetime, timezone
from typing import Any


def _epoch_ms_to_date(val: Any) -> str:
    try:
        ms = int(float(val))
        return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        return "UNKNOWN"


def extract_provenance(
    records: list[dict[str, Any]],
    sample_ann_summary: dict[str, dict[str, Any]],
    aux_metadata: dict[str, Any],
    inspected_hashes: dict[str, str],
    img_metrics_by_id: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Attach structured provenance fields without inventing unsupported route/pothole IDs."""
    coc_add = aux_metadata.get("coc_additional_info", {})
    prov_by_id: dict[str, dict[str, Any]] = {}
    stats = collections.defaultdict(collections.Counter)

    rdd_gap = int(cfg["split_proposal"]["rdd20_numeric_gap_block_threshold"])
    wet_gap = int(cfg["split_proposal"]["wet_numeric_gap_block_threshold"])

    # Pre-compute contiguous numeric block IDs ONLY as provisional ordering hints for RDD20 and WET
    rdd_nums: list[tuple[int, str]] = []
    wet_nums: list[tuple[int, str]] = []
    for r in records:
        if r["dataset_id"] == "RDD20":
            m = re.search(r"(\d+)", r["file_stem"])
            if m:
                rdd_nums.append((int(m.group(1)), r["sample_id"]))
        elif r["dataset_id"] == "WET":
            m = re.search(r"(\d+)", r["file_stem"])
            if m:
                wet_nums.append((int(m.group(1)), r["sample_id"]))

    rdd_block_by_id: dict[str, str] = {}
    if rdd_nums:
        rdd_nums.sort()
        blk = 1
        prev = rdd_nums[0][0]
        for num, sid in rdd_nums:
            if num - prev > rdd_gap:
                blk += 1
            rdd_block_by_id[sid] = f"RDD20_PROVBLK_{blk:04d}"
            prev = num

    wet_block_by_id: dict[str, str] = {}
    if wet_nums:
        wet_nums.sort()
        blk = 1
        prev = wet_nums[0][0]
        for num, sid in wet_nums:
            if num - prev > wet_gap:
                blk += 1
            wet_block_by_id[sid] = f"WET_PROVBLK_{blk:04d}"
            prev = num

    for r in records:
        sid = r["dataset_id"]
        sample_id = r["sample_id"]
        stem = r["file_stem"]
        fname = r["file_name"]
        ann = sample_ann_summary[sample_id]
        im_m = img_metrics_by_id[sample_id]
        file_sha = (im_m.get("file_sha256") or "").lower()
        prev_inspected = file_sha in inspected_hashes

        seq_id = "UNKNOWN"
        session_id = "UNKNOWN"
        physical_id = "UNKNOWN"
        geo_meta = r["source_country_meta"]
        env_meta = "UNKNOWN"
        device_class = "UNKNOWN"
        meta_conf = "LOW_UNPUBLISHED_SEQUENCE"
        notes: list[str] = []

        if sid == "H4":
            # Authors report 170 source clips + VisiPics dedup, but release names are sequential integers per split
            seq_id = "UNKNOWN"
            session_id = "UNKNOWN"
            physical_id = "UNKNOWN"
            device_class = "vehicle_mirrorless_forward"
            env_meta = "daylight_mostly_dry (author-reported dataset-level)"
            meta_conf = "VERIFIED_SPLIT_ONLY_CLIP_ID_UNPUBLISHED"
            notes.append("Official train/valid/test folders preserved; original clip IDs not released.")

        elif sid == "RDD20":
            seq_id = rdd_block_by_id.get(sample_id, "UNKNOWN")
            session_id = "UNKNOWN"
            physical_id = "UNKNOWN"
            device_class = "vehicle_smartphone_1hz"
            env_meta = "daylight_varying_illumination (author-reported dataset-level)"
            meta_conf = "PROVISIONAL_NUMERIC_ORDER_ONLY"
            notes.append("Route/session IDs not published; contiguous numeric gaps (>5) are provisional hints only.")

        elif sid == "WET":
            seq_id = wet_block_by_id.get(sample_id, "UNKNOWN")
            session_id = "UNKNOWN"
            physical_id = "UNKNOWN"
            device_class = "smartphone_low_close_view"
            env_meta = "mixed_day_night_wet_dry (per-image tags unavailable)"
            meta_conf = "PROVISIONAL_NUMERIC_ORDER_ONLY"
            notes.append("Session/route IDs and wet/dry labels not published per image.")

        elif sid == "COC":
            ai = coc_add.get(fname, {})
            date_iso = _epoch_ms_to_date(ai.get("Date"))
            pm = re.match(r"^([a-zA-Z]+)(\d+)$", stem)
            prefix = pm.group(1) if pm else "other"
            session_id = f"COC_{prefix}_{date_iso}" if date_iso != "UNKNOWN" else f"COC_{prefix}"
            seq_id = f"COC_{prefix}_seq"
            device_class = "grille_mounted_logitech_brio"
            tags = []
            for tk in ("Shadow", "Painting", "Milling", "Outlandish", "Grain or binder defects", "Manhole"):
                if str(ai.get(tk)) in ("1", "1.0"):
                    tags.append(tk.lower().replace(" ", "_"))
            if str(ai.get("Type")) == "0":
                tags.append("defect_free_type0")
            env_meta = ";".join(tags) if tags else "standard_drive"
            meta_conf = "VERIFIED_SOURCE_ADDITIONAL_INFO_JSON"
            notes.append(f"Capture date from additional_info.json={date_iso}; prefix={prefix}.")

        elif sid == "IT":
            if stem.startswith("vlcsnap"):
                m = re.search(r"(\d{4}-\d{2}-\d{2})", stem)
                date_iso = m.group(1) if m else "UNKNOWN"
                session_id = f"IT_gopro_{date_iso}"
                seq_id = session_id
                device_class = "moving_gopro_hero7"
                meta_conf = "HIGH_CONF_FILENAME_CONVENTION"
            elif re.match(r"^\d{8}_\d{6}", stem):
                date_iso = f"{stem[0:4]}-{stem[4:6]}-{stem[6:8]}"
                session_id = f"IT_phone_{date_iso}"
                seq_id = session_id
                device_class = "stationary_galaxy_a14"
                meta_conf = "HIGH_CONF_FILENAME_CONVENTION"
            else:
                meta_conf = "UNKNOWN_FILENAME_PATTERN"
            env_meta = "dry_and_wet_no_night (author-reported dataset-level)"

        elif sid == "BN":
            # Verified physical pothole IDs from validation_gt.csv
            physical_id = ann.get("physical_pothole_ids", "UNKNOWN")
            ts_m = re.search(r"(\d{8})_(\d{6})", stem)
            if ts_m:
                d_raw = ts_m.group(1)
                date_iso = f"{d_raw[0:4]}-{d_raw[4:6]}-{d_raw[6:8]}"
                session_id = f"BN_night_{date_iso}"
            else:
                session_id = "BN_jl_bencoolen"
            seq_id = "BN_route_jl_bencoolen_2km"
            device_class = "tripod_145cm_front"
            env_meta = "real_nighttime (author-reported)"
            meta_conf = "VERIFIED_VALIDATION_GT_CSV" if physical_id != "UNKNOWN" else "HIGH_CONF_FILENAME_DATE"
            if ".rf." in stem:
                notes.append("Contains Roboflow .rf. export hash suffix in filename.")

        if prev_inspected:
            notes.append(f"Previously inspected in Phase 1.1 ({inspected_hashes[file_sha]}); NOT blind.")

        prov_by_id[sample_id] = {
            "source_sequence_or_clip_id": seq_id,
            "route_or_session_id": session_id,
            "physical_pothole_id": physical_id,
            "geographic_metadata": geo_meta,
            "environmental_metadata": env_meta,
            "device_class": device_class,
            "metadata_confidence": meta_conf,
            "previously_inspected_phase11": prev_inspected,
            "provenance_notes": " ".join(notes),
        }
        stats[sid][f"session:{session_id}"] += 1
        stats[sid]["previously_inspected"] += int(prev_inspected)

    unique_sessions = {
        sid: len({v["route_or_session_id"] for r in records if r["dataset_id"] == sid for v in [prov_by_id[r["sample_id"]]]})
        for sid in sorted(cfg["sources"].keys())
    }
    unique_bn_holes = sorted(
        {
            hid
            for r in records
            if r["dataset_id"] == "BN"
            for hid in prov_by_id[r["sample_id"]]["physical_pothole_id"].split("|")
            if hid and hid != "UNKNOWN"
        }
    )
    inspected_samples = [
        {
            "sample_id": r["sample_id"],
            "dataset_id": r["dataset_id"],
            "role": r["role"],
            "rel_image_path": r["rel_image_path"],
            "phase11_ref": inspected_hashes[(img_metrics_by_id[r["sample_id"]].get("file_sha256") or "").lower()],
        }
        for r in records
        if prov_by_id[r["sample_id"]]["previously_inspected_phase11"]
    ]
    summary = {
        "unique_sessions_per_source": unique_sessions,
        "rdd20_provisional_numeric_blocks": len({v for v in rdd_block_by_id.values()}),
        "wet_provisional_numeric_blocks": len({v for v in wet_block_by_id.values()}),
        "bn_unique_physical_pothole_ids": len(unique_bn_holes),
        "bn_physical_pothole_id_list": unique_bn_holes,
        "previously_inspected_phase11_count": len(inspected_samples),
        "previously_inspected_samples": inspected_samples,
        "coc_prefix_vs_date_note": _check_coc_prefix_vs_date(records, prov_by_id, aux_metadata),
    }
    return prov_by_id, summary


def _check_coc_prefix_vs_date(
    records: list[dict[str, Any]],
    prov_by_id: dict[str, dict[str, Any]],
    aux_metadata: dict[str, Any],
) -> dict[str, Any]:
    coc_add = aux_metadata.get("coc_additional_info", {})
    counts: collections.Counter[str] = collections.Counter()
    for r in records:
        if r["dataset_id"] != "COC":
            continue
        ai = coc_add.get(r["file_name"], {})
        date_iso = _epoch_ms_to_date(ai.get("Date"))
        pm = re.match(r"^([a-zA-Z]+)", r["file_stem"])
        prefix = pm.group(1) if pm else "other"
        counts[f"{prefix}:{date_iso}"] += 1
    return dict(sorted(counts.items()))
