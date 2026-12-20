"""Stage 02 reconciliation and Stage 03 canonical image inventory enumeration."""
from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Any

from .checkpoint import read_json
from .config import IMAGE_EXTENSIONS, rel_posix, safe_resolve_under, stable_sample_id


def _load_phase11_inspected_hashes(repo_root: Path, csv_rel: str) -> dict[str, str]:
    """Load SHA-256 hashes of Phase 1.1 inspected convenience samples."""
    csv_path = safe_resolve_under(repo_root, csv_rel)
    mapping: dict[str, str] = {}
    if not csv_path.is_file():
        return mapping
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            sha = (row.get("sha256") or "").strip().lower()
            fname = (row.get("file") or "").strip()
            if sha:
                mapping[sha] = fname
    return mapping


def _infer_original_split(dataset_id: str, rel_parts: tuple[str, ...]) -> str:
    """Infer original dataset split solely from documented source folder layout."""
    low = [p.lower() for p in rel_parts[:-1]]
    if dataset_id == "H4":
        for part in low:
            if part == "train":
                return "train"
            if part in ("val", "valid", "validation"):
                return "validation"
            if part == "test":
                return "test"
        return "UNKNOWN"
    if dataset_id == "RDD20":
        return "train" if "train" in low else "UNKNOWN"
    if dataset_id == "BN":
        return "test"
    # WET, COC, IT have no official train/val/test partitions
    return "UNSPECIFIED"


def reconcile_storage_and_acquisition(cfg: dict[str, Any], repo_root: Path) -> dict[str, Any]:
    """Reconcile actual local disk datasets against Phase 1.2 acquisition reports."""
    acq_progress_path = safe_resolve_under(repo_root, cfg["paths"]["acquisition_progress"])
    acq_progress = read_json(acq_progress_path, default={}) or {}
    data_root = safe_resolve_under(repo_root, cfg["paths"]["data_root"])

    area_stats: dict[str, dict[str, int]] = {}
    for area in ("archives", "raw", "external_evaluation", "manifests", "temporary", "processed", "quarantine", "supplementary"):
        ap = data_root / area
        if not ap.exists():
            area_stats[area] = {"files": 0, "bytes": 0}
            continue
        f_cnt = 0
        b_cnt = 0
        for root, _, files in os.walk(ap):
            for fn in files:
                st = os.stat(os.path.join(root, fn))
                f_cnt += 1
                b_cnt += st.st_size
        area_stats[area] = {"files": f_cnt, "bytes": b_cnt}

    source_reconciliation: dict[str, dict[str, Any]] = {}
    for sid, scfg in cfg["sources"].items():
        ds_dir = safe_resolve_under(repo_root, scfg["directory"])
        exists = ds_dir.is_dir()
        f_cnt = 0
        b_cnt = 0
        img_cnt = 0
        if exists:
            for root, _, files in os.walk(ds_dir):
                for fn in files:
                    fp = Path(root) / fn
                    st = fp.stat()
                    f_cnt += 1
                    b_cnt += st.st_size
                    if fp.suffix.lower() in IMAGE_EXTENSIONS:
                        if sid == "BN" and "images" not in [p.lower() for p in fp.relative_to(ds_dir).parts[:-1]]:
                            continue
                        img_cnt += 1
        acq_entry = acq_progress.get(sid, {}) if isinstance(acq_progress, dict) else {}
        acq_counts = acq_entry.get("counts", {})
        expected_imgs = int(scfg["expected_images"])
        acq_imgs = acq_counts.get("images")
        acq_bytes = acq_counts.get("bytes")
        acq_files = acq_counts.get("files")
        source_reconciliation[sid] = {
            "name": scfg["name"],
            "role": scfg["role"],
            "directory": scfg["directory"],
            "exists": exists,
            "acquisition_state": acq_entry.get("state", "UNKNOWN"),
            "expected_images": expected_imgs,
            "acquired_reported_images": acq_imgs,
            "actual_images": img_cnt,
            "acquired_reported_files": acq_files,
            "actual_files": f_cnt,
            "acquired_reported_bytes": acq_bytes,
            "actual_bytes": b_cnt,
            "image_count_match": (img_cnt == expected_imgs) and (acq_imgs is None or img_cnt == acq_imgs),
            "file_count_match": (acq_files is None or f_cnt == acq_files),
            "byte_count_match": (acq_bytes is None or b_cnt == acq_bytes),
            "archive_sha256": acq_entry.get("sha256", "UNKNOWN"),
            "publisher_verification": acq_entry.get("publisher", "UNKNOWN"),
        }

    total_actual_images = sum(v["actual_images"] for v in source_reconciliation.values())
    total_primary = sum(v["actual_images"] for v in source_reconciliation.values() if v["role"] == "primary_development")
    total_external = sum(v["actual_images"] for v in source_reconciliation.values() if v["role"] == "external_evaluation")
    total_archive_bytes = area_stats["archives"]["bytes"]
    total_extracted_bytes = area_stats["raw"]["bytes"] + area_stats["external_evaluation"]["bytes"]
    all_matched = all(
        v["image_count_match"] and v["file_count_match"] and v["byte_count_match"]
        for v in source_reconciliation.values()
    )
    return {
        "areas": area_stats,
        "sources": source_reconciliation,
        "totals": {
            "images": total_actual_images,
            "primary_images": total_primary,
            "external_images": total_external,
            "archive_bytes": total_archive_bytes,
            "extracted_bytes": total_extracted_bytes,
            "data_bytes_excl_quality": sum(v["bytes"] for v in area_stats.values()),
        },
        "all_reconciled": all_matched,
    }


def enumerate_source_images(cfg: dict[str, Any], repo_root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Build deterministic canonical enumeration of all image files across all sources."""
    inspected_hashes = _load_phase11_inspected_hashes(repo_root, cfg["paths"]["phase11_sample_hashes"])
    records: list[dict[str, Any]] = []

    for sid in sorted(cfg["sources"].keys()):
        scfg = cfg["sources"][sid]
        ds_dir = safe_resolve_under(repo_root, scfg["directory"])
        if not ds_dir.is_dir():
            continue

        if sid == "H4":
            search_root = ds_dir / scfg["images_subdir"]
            candidates = []
            for sp_name in ("train", "valid", "test"):
                img_dir = search_root / sp_name / "images"
                if img_dir.is_dir():
                    for p in sorted(img_dir.iterdir(), key=lambda x: x.name):
                        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS:
                            candidates.append(p)
        elif sid == "BN":
            search_root = ds_dir / scfg["inner_dir"] / scfg["images_subdir"]
            candidates = sorted(
                (p for p in search_root.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS),
                key=lambda x: x.name,
            )
        else:
            search_root = ds_dir / scfg["images_subdir"]
            candidates = sorted(
                (p for p in search_root.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS),
                key=lambda x: x.name,
            )

        for img_path in candidates:
            rel_img = rel_posix(img_path, repo_root)
            rel_ds_parts = img_path.relative_to(ds_dir).parts
            orig_split = _infer_original_split(sid, rel_ds_parts)
            rel_ann = _locate_annotation_rel(sid, scfg, ds_dir, img_path, repo_root, orig_split)
            rel_ann_sec = _locate_secondary_annotation_rel(sid, scfg, ds_dir, img_path, repo_root, orig_split)
            st = img_path.stat()
            records.append(
                {
                    "sample_id": stable_sample_id(sid, rel_img),
                    "dataset_id": sid,
                    "dataset_name": scfg["name"],
                    "dataset_version": str(scfg["version"]),
                    "role": scfg["role"],
                    "license": scfg["license"],
                    "original_split": orig_split,
                    "rel_image_path": rel_img,
                    "file_name": img_path.name,
                    "file_stem": img_path.stem,
                    "file_ext": img_path.suffix.lower(),
                    "file_size_bytes": int(st.st_size),
                    "rel_annotation_path": rel_ann,
                    "rel_annotation_secondary_path": rel_ann_sec,
                    "annotation_representation": scfg["annotation_format"],
                    "source_country_meta": scfg.get("country", "UNKNOWN"),
                    "source_camera_meta": scfg.get("camera", "UNKNOWN"),
                    "source_lighting_meta": scfg.get("lighting_note", "UNKNOWN"),
                }
            )

    # Guarantee deterministic unique sample IDs
    ids = [r["sample_id"] for r in records]
    if len(ids) != len(set(ids)):
        raise RuntimeError("Collision detected in deterministic sample_id generation")
    return records, inspected_hashes


def _locate_annotation_rel(
    sid: str,
    scfg: dict[str, Any],
    ds_dir: Path,
    img_path: Path,
    repo_root: Path,
    orig_split: str,
) -> str:
    stem = img_path.stem
    if sid == "H4":
        split_folder = {"train": "train", "validation": "valid", "test": "test"}.get(orig_split, "")
        p = ds_dir / scfg["images_subdir"] / f"{split_folder}.json"
        return rel_posix(p, repo_root) if p.is_file() else "MISSING"
    if sid == "RDD20":
        p = ds_dir / scfg["annotations_subdir"] / f"{stem}.xml"
        return rel_posix(p, repo_root) if p.is_file() else "MISSING"
    if sid == "WET":
        p = ds_dir / scfg["xml_subdir"] / f"{stem}.xml"
        return rel_posix(p, repo_root) if p.is_file() else "MISSING"
    if sid == "COC":
        p = ds_dir / scfg["coco_json_path"]
        return rel_posix(p, repo_root) if p.is_file() else "MISSING"
    if sid == "IT":
        p = ds_dir / scfg["txt_subdir"] / f"{stem}.txt"
        return rel_posix(p, repo_root) if p.is_file() else "MISSING"
    if sid == "BN":
        p = ds_dir / scfg["inner_dir"] / scfg["txt_subdir"] / f"{stem}.txt"
        return rel_posix(p, repo_root) if p.is_file() else "MISSING"
    return "UNKNOWN"


def _locate_secondary_annotation_rel(
    sid: str,
    scfg: dict[str, Any],
    ds_dir: Path,
    img_path: Path,
    repo_root: Path,
    orig_split: str,
) -> str:
    stem = img_path.stem
    if sid == "H4":
        split_folder = {"train": "train", "validation": "valid", "test": "test"}.get(orig_split, "")
        p = ds_dir / scfg["images_subdir"] / split_folder / "labels" / f"{stem}.txt"
        return rel_posix(p, repo_root) if p.is_file() else "MISSING"
    if sid == "WET":
        p = ds_dir / scfg["txt_subdir"] / f"{stem}.txt"
        return rel_posix(p, repo_root) if p.is_file() else "MISSING"
    return "NONE"
