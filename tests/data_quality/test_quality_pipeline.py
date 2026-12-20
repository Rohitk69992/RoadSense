"""Comprehensive automated QA test suite for RoadSense Phase 1.3 pipeline.

Covers synthetic fixtures, failure injection, path safety, parsing adapters,
box validation, empty-label semantics, exact & near duplicates, leakage graphs,
eligibility & external evaluation isolation, checkpoint recovery, atomic writes,
deterministic reruns, and report reconciliation.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageOps

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.data.quality.annotation_adapters import (
    CanonicalBox,
    _cross_check_box_sets,
    parse_voc_xml_file,
    parse_yolo_5field_file,
    parse_yolo_9field_polygon_file,
)
from scripts.data.quality.annotation_validation import validate_boxes
from scripts.data.quality.checkpoint import (
    CheckpointManager,
    SingleWriterLockError,
    atomic_write_json,
    read_json,
    single_writer_lock,
)
from scripts.data.quality.config import ConfigError, RuntimePaths, load_config, safe_resolve_under, stable_sample_id
from scripts.data.quality.eligibility import assign_eligibility_and_quarantine, build_proposed_split_plan
from scripts.data.quality.exact_duplicates import detect_exact_duplicates
from scripts.data.quality.image_quality import _process_single_image
from scripts.data.quality.leakage import analyze_leakage
from scripts.data.quality.near_duplicates import BKTree, detect_near_duplicates, hamming64, hex64_to_uint64
from scripts.data.quality.negative_samples import analyze_negative_samples
from scripts.data.quality.object_analysis import _simulate_letterbox, _simulate_tiling_4k
from scripts.data.quality.reporting import _reconcile_counts


@pytest.fixture()
def base_cfg() -> dict[str, Any]:
    return load_config(repo_root=REPO_ROOT)


def _make_img(path: Path, size: tuple[int, int] = (160, 120), color: tuple[int, int, int] = (100, 110, 120), pattern: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.full((size[1], size[0], 3), color, dtype=np.uint8)
    if pattern:
        rng = np.random.default_rng(sum(color) + size[0])
        noise = rng.integers(0, 80, size=arr.shape, dtype=np.uint8)
        arr = np.clip(arr.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        # Add structured edge band for perceptual hash distinctiveness
        arr[20:60, 30:110, 0] = 240
        arr[70:100, 10:90, 2] = 20
    Image.fromarray(arr, mode="RGB").save(path, format="JPEG", quality=92)


# 1. Path safety & deterministic sample IDs
def test_path_safety_rejects_traversal_and_absolute(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        safe_resolve_under(tmp_path, "../escape")
    with pytest.raises(ConfigError):
        safe_resolve_under(tmp_path, str(tmp_path.resolve()))
    good = safe_resolve_under(tmp_path, "sub/dir/file.txt")
    assert good.is_relative_to(tmp_path.resolve())


def test_stable_sample_id_is_deterministic_and_cross_platform() -> None:
    a = stable_sample_id("H4", "data/raw/hrp4k/HRP4K/train/images/1.jpg")
    b = stable_sample_id("H4", "data\\raw\\hrp4k\\HRP4K\\train\\images\\1.jpg")
    c = stable_sample_id("RDD20", "data/raw/hrp4k/HRP4K/train/images/1.jpg")
    assert a == b
    assert a != c
    assert a.startswith("H4_")


# 2. Image quality & corruption handling
def test_image_quality_valid_blank_and_corrupt(tmp_path: Path, base_cfg: dict[str, Any]) -> None:
    iq_cfg = base_cfg["image_quality"]
    good_p = tmp_path / "good.jpg"
    _make_img(good_p)
    res_ok, thumb_ok = _process_single_image(({"sample_id": "T_1", "dataset_id": "H4"}, str(good_p), iq_cfg))
    assert res_ok["decode_status"] == "OK"
    assert not res_ok["hard_structural_failure"]
    assert len(res_ok["file_sha256"]) == 64
    assert len(res_ok["pixel_sha256_raw"]) == 64
    assert len(res_ok["dhash64"]) == 16
    assert len(res_ok["phash64"]) == 16
    assert len(thumb_ok) == 256

    blank_p = tmp_path / "blank.jpg"
    _make_img(blank_p, color=(128, 128, 128), pattern=False)
    res_b, _ = _process_single_image(({"sample_id": "T_2", "dataset_id": "H4"}, str(blank_p), iq_cfg))
    assert res_b["is_blank_or_uniform"] is True
    assert res_b["hard_structural_failure"] is True
    assert "BLANK_OR_NEAR_UNIFORM" in res_b["image_quality_flags"]

    corrupt_p = tmp_path / "corrupt.jpg"
    corrupt_p.write_bytes(b"\xff\xd8\xff\xe0CORRUPTED_BYTES")
    res_c, _ = _process_single_image(({"sample_id": "T_3", "dataset_id": "H4"}, str(corrupt_p), iq_cfg))
    assert res_c["decode_status"] == "CORRUPT_OR_TRUNCATED"
    assert res_c["hard_structural_failure"] is True

    empty_p = tmp_path / "empty.jpg"
    empty_p.write_bytes(b"")
    res_e, _ = _process_single_image(({"sample_id": "T_4", "dataset_id": "H4"}, str(empty_p), iq_cfg))
    assert res_e["decode_status"] == "EMPTY_FILE"
    assert res_e["hard_structural_failure"] is True


# 3. Annotation adapters: YOLO 5-field, VOC XML, YOLO 9-field polygon, malformed
def test_yolo_5field_parser_valid_empty_and_malformed(tmp_path: Path, base_cfg: dict[str, Any]) -> None:
    scfg = base_cfg["sources"]["H4"]
    p_valid = tmp_path / "ok.txt"
    p_valid.write_text("0 0.5 0.5 0.2 0.1\n", encoding="utf-8")
    boxes, errs = parse_yolo_5field_file(p_valid, "S1", "H4", scfg, 1000, 500, "yolo_txt")
    assert len(boxes) == 1 and not errs
    assert boxes[0].canonical_class == "pothole"
    assert abs(boxes[0].x_min - 400.0) < 1e-6 and abs(boxes[0].x_max - 600.0) < 1e-6

    p_empty = tmp_path / "empty.txt"
    p_empty.write_text("", encoding="utf-8")
    boxes_e, errs_e = parse_yolo_5field_file(p_empty, "S2", "H4", scfg, 1000, 500, "yolo_txt")
    assert boxes_e == [] and errs_e == []

    p_bad = tmp_path / "bad.txt"
    p_bad.write_text("0 0.5 0.5 0.2\n0 bad 0.5 0.2 0.1\n", encoding="utf-8")
    boxes_b, errs_b = parse_yolo_5field_file(p_bad, "S3", "H4", scfg, 1000, 500, "yolo_txt")
    assert boxes_b == [] and len(errs_b) == 2

    boxes_m, errs_m = parse_yolo_5field_file(tmp_path / "missing.txt", "S4", "H4", scfg, 1000, 500, "yolo_txt")
    assert boxes_m == [] and errs_m[0]["error_type"] == "MISSING_ANNOTATION_FILE"


def test_voc_xml_parser_and_malformed_xml(tmp_path: Path, base_cfg: dict[str, Any]) -> None:
    scfg = base_cfg["sources"]["RDD20"]
    xml_ok = tmp_path / "India_1.xml"
    xml_ok.write_text(
        """<annotation><filename>India_1.jpg</filename><size><width>720</width><height>720</height></size>
        <object><name>D40</name><difficult>0</difficult><truncated>0</truncated>
        <bndbox><xmin>10</xmin><ymin>20</ymin><xmax>110</xmax><ymax>120</ymax></bndbox></object>
        <object><name>D00</name><bndbox><xmin>200</xmin><ymin>200</ymin><xmax>300</xmax><ymax>300</ymax></bndbox></object>
        <object><name>D99</name><bndbox><xmin>400</xmin><ymin>400</ymin><xmax>450</xmax><ymax>450</ymax></bndbox></object>
        </annotation>""",
        encoding="utf-8",
    )
    boxes, errs, meta = parse_voc_xml_file(xml_ok, "R1", "RDD20", scfg, "India_1.jpg", 720, 720)
    assert not errs and not meta["dim_mismatch"]
    assert [b.canonical_class for b in boxes] == ["pothole", "non_pothole", "unknown"]

    xml_bad = tmp_path / "bad.xml"
    xml_bad.write_text("<annotation><broken>", encoding="utf-8")
    b2, e2, _ = parse_voc_xml_file(xml_bad, "R2", "RDD20", scfg, "bad.jpg", 720, 720)
    assert b2 == [] and e2[0]["error_type"] == "MALFORMED_XML"


def test_yolo_9field_polygon_rectangular_and_rotated(tmp_path: Path, base_cfg: dict[str, Any]) -> None:
    scfg = base_cfg["sources"]["IT"]
    p = tmp_path / "poly.txt"
    p.write_text(
        "0 0.1 0.2 0.3 0.2 0.3 0.5 0.1 0.5\n"
        "2 0.5 0.1 0.7 0.2 0.6 0.5 0.4 0.4\n",
        encoding="utf-8",
    )
    boxes, errs = parse_yolo_9field_polygon_file(p, "I1", "IT", scfg, 640, 360, 0.001)
    assert not errs and len(boxes) == 2
    assert boxes[0].canonical_class == "pothole" and boxes[0].polygon_is_axis_aligned is True
    assert boxes[1].canonical_class == "non_pothole" and boxes[1].polygon_is_axis_aligned is False
    assert "NON_RECTANGULAR_OR_ROTATED_POLYGON" in boxes[1].validation_flags


def test_cross_representation_mismatch_detection() -> None:
    b1 = CanonicalBox("1", "S1", "WET", "0", "pothole", "pothole", 10, 10, 50, 50, 100, 100, "xml", "")
    b2 = CanonicalBox("2", "S1", "WET", "0", "pothole", "pothole", 11, 10, 50, 50, 100, 100, "txt", "")
    ok = _cross_check_box_sets("S1", "WET", [b1], [b2], "xml", "txt", 0.85, 3.0)
    assert ok["status"] == "MATCH"
    cnt_bad = _cross_check_box_sets("S1", "WET", [b1], [], "xml", "txt", 0.85, 3.0)
    assert cnt_bad["status"] == "COUNT_MISMATCH"


# 4. Bounding box validation & non-silent repair logging
def test_bbox_validation_flags_and_non_silent_repairs(base_cfg: dict[str, Any]) -> None:
    boxes = [
        CanonicalBox("b_valid", "S1", "H4", "0", "pothole", "pothole", 100, 100, 200, 200, 1000, 1000, "coco", ""),
        CanonicalBox("b_nan", "S1", "H4", "0", "pothole", "pothole", float("nan"), 10, 50, 50, 1000, 1000, "coco", ""),
        CanonicalBox("b_rev", "S1", "H4", "0", "pothole", "pothole", 200, 100, 100, 200, 1000, 1000, "coco", ""),
        CanonicalBox("b_unk", "S1", "RDD20", "X99", "UNKNOWN:X99", "unknown", 10, 10, 50, 50, 1000, 1000, "voc", ""),
        CanonicalBox("b_rep", "S2", "H4", "0", "pothole", "pothole", -1.2, 50, 100, 150, 1000, 1000, "coco", ""),
        CanonicalBox("b_dup1", "S3", "H4", "0", "pothole", "pothole", 50, 50, 150, 150, 1000, 1000, "coco", ""),
        CanonicalBox("b_dup2", "S3", "H4", "0", "pothole", "pothole", 51, 51, 150, 150, 1000, 1000, "coco", ""),
    ]
    ann_sum = {
        "S1": {"parse_error_count": 0, "cross_repr_status": "MATCH"},
        "S2": {"parse_error_count": 0, "cross_repr_status": "MATCH"},
        "S3": {"parse_error_count": 0, "cross_repr_status": "MATCH"},
    }
    img_m = {"S1": {"exif_orientation": 1}, "S2": {"exif_orientation": 1}, "S3": {"exif_orientation": 1}}
    rep, repairs = validate_boxes(boxes, ann_sum, img_m, base_cfg)
    by_id = {b.box_id: b for b in boxes}
    assert by_id["b_valid"].validation_status == "VALID"
    assert by_id["b_nan"].validation_status == "INVALID"
    assert by_id["b_rev"].validation_status == "INVALID"
    assert by_id["b_unk"].validation_status == "INVALID"
    assert by_id["b_rep"].validation_status == "DETERMINISTICALLY_REPAIRABLE"
    assert by_id["b_rep"].x_min == -1.2  # original value MUST NOT be silently mutated!
    assert len(repairs) == 1 and repairs[0]["proposed_xyxy"][0] == 0.0
    assert by_id["b_dup2"].validation_status == "REQUIRES_HUMAN_REVIEW"
    assert rep["status_counts"]["INVALID"] == 3


# 5. Negative sample semantics
def test_negative_sample_semantics_never_auto_verify(base_cfg: dict[str, Any]) -> None:
    recs = [
        {"sample_id": "H1", "dataset_id": "H4", "role": "primary_development", "original_split": "train", "file_name": "a.jpg"},
        {"sample_id": "R1", "dataset_id": "RDD20", "role": "primary_development", "original_split": "train", "file_name": "b.jpg"},
        {"sample_id": "R2", "dataset_id": "RDD20", "role": "primary_development", "original_split": "train", "file_name": "c.jpg"},
        {"sample_id": "B1", "dataset_id": "BN", "role": "external_evaluation", "original_split": "test", "file_name": "d.jpg"},
    ]
    img_m = {r["sample_id"]: {"luma_mean": 100.0, "laplacian_var_640": 150.0, "wet_glare_heuristic": False, "shadow_heuristic": False} for r in recs}
    ann_s = {
        "H1": {"pothole_count": 0, "ambiguous_pothole_count": 0, "non_pothole_count": 0, "annotation_count": 0, "parse_error_count": 0, "ann_file_empty": True, "declared_defect_free": False, "original_classes": "NONE"},
        "R1": {"pothole_count": 0, "ambiguous_pothole_count": 0, "non_pothole_count": 2, "annotation_count": 2, "parse_error_count": 0, "ann_file_empty": False, "declared_defect_free": False, "original_classes": "D00|D10"},
        "R2": {"pothole_count": 0, "ambiguous_pothole_count": 0, "non_pothole_count": 0, "annotation_count": 0, "parse_error_count": 0, "ann_file_empty": True, "declared_defect_free": False, "original_classes": "NONE"},
        "B1": {"pothole_count": 0, "ambiguous_pothole_count": 0, "non_pothole_count": 0, "annotation_count": 0, "parse_error_count": 0, "ann_file_empty": True, "declared_defect_free": False, "original_classes": "NONE"},
    }
    neg_map, summary, _ = analyze_negative_samples(recs, img_m, ann_s, base_cfg, {})
    assert neg_map["H1"] == "AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED"
    assert neg_map["R1"] == "UNCERTAIN_NEGATIVE_CRACKS_ONLY"
    assert neg_map["R2"] == "UNCERTAIN_NEGATIVE_EMPTY_XML"
    assert neg_map["B1"] == "EMPTY_LABEL_REQUIRES_REVIEW"
    assert summary["verified_negatives_independently_audited"] == 0


# 6. Exact duplicate grouping & annotation conflict detection
def test_exact_duplicate_grouping_and_label_conflict(base_cfg: dict[str, Any]) -> None:
    recs = [
        {"sample_id": "A", "dataset_id": "H4", "role": "primary_development", "original_split": "train", "rel_image_path": "a.jpg"},
        {"sample_id": "B", "dataset_id": "IT", "role": "external_evaluation", "original_split": "UNSPECIFIED", "rel_image_path": "b.jpg"},
    ]
    img_m = {
        "A": {"file_sha256": "abc", "pixel_sha256_raw": "pix1", "pixel_sha256_oriented": "pix1"},
        "B": {"file_sha256": "def", "pixel_sha256_raw": "pix1", "pixel_sha256_oriented": "pix1"},
    }
    boxes = [CanonicalBox("x1", "A", "H4", "0", "pothole", "pothole", 10, 10, 50, 50, 100, 100, "coco", "")]
    info, groups, summary = detect_exact_duplicates(recs, img_m, boxes, base_cfg)
    assert summary["exact_duplicate_groups"] == 1
    assert summary["primary_vs_external_groups"] == 1
    assert summary["annotation_conflict_groups"] == 1
    assert groups[0]["canonical_sample_id"] == "B"  # external preferred for canonical ID
    assert info["A"]["exact_dup_annotation_conflict"] is True


# 7. Near-duplicate BK-tree & end-to-end SSIM verification
def test_bktree_exact_hamming_recall() -> None:
    tree = BKTree()
    hashes = [0x0000000000000000, 0x0000000000000007, 0x00000000000000FF, 0xFFFFFFFFFFFFFFFF]
    for i, h in enumerate(hashes):
        tree.insert(h, f"id_{i}")
    hits = tree.search(0x0000000000000000, 4)
    assert sorted(hits) == [("id_0", 0), ("id_1", 3)]
    assert hamming64(hashes[0], hashes[2]) == 8


def test_near_duplicate_pipeline_detects_recompressed_copy(tmp_path: Path, base_cfg: dict[str, Any]) -> None:
    # Smooth gradient + geometric shapes (realistic road texture, not pure white noise)
    p1 = tmp_path / "img1.jpg"
    p2 = tmp_path / "img2.jpg"
    p3 = tmp_path / "img3.jpg"
    yy, xx = np.mgrid[0:180, 0:240]
    base = np.stack([
        np.clip(80 + yy * 0.5, 0, 255),
        np.clip(85 + yy * 0.4 + xx * 0.1, 0, 255),
        np.clip(90 + xx * 0.3, 0, 255),
    ], axis=-1).astype(np.uint8)
    base[90:140, 70:170] = (35, 35, 40)
    base[20:50, 20:220] = (190, 200, 210)
    Image.fromarray(base, mode="RGB").save(p1, format="JPEG", quality=95)
    with Image.open(p1) as im:
        im.save(p2, format="JPEG", quality=50)
        ImageOps.mirror(im).save(p3, format="JPEG", quality=90)

    recs = [
        {"sample_id": "S1", "dataset_id": "H4", "role": "primary_development", "original_split": "train", "rel_image_path": "img1.jpg"},
        {"sample_id": "S2", "dataset_id": "WET", "role": "primary_development", "original_split": "UNSPECIFIED", "rel_image_path": "img2.jpg"},
        {"sample_id": "S3", "dataset_id": "IT", "role": "external_evaluation", "original_split": "UNSPECIFIED", "rel_image_path": "img3.jpg"},
    ]
    m1, t1 = _process_single_image((recs[0], str(p1), base_cfg["image_quality"]))
    m2, t2 = _process_single_image((recs[1], str(p2), base_cfg["image_quality"]))
    m3, t3 = _process_single_image((recs[2], str(p3), base_cfg["image_quality"]))
    thumbs = np.vstack([np.frombuffer(t1, dtype=np.uint8), np.frombuffer(t2, dtype=np.uint8), np.frombuffer(t3, dtype=np.uint8)])
    ex_info = {r["sample_id"]: {"exact_dup_group_id": "NONE"} for r in recs}
    pairs, groups, summary = detect_near_duplicates(recs, {"S1": m1, "S2": m2, "S3": m3}, thumbs, ex_info, base_cfg, tmp_path)
    pair_map = {(p["sample_a"], p["sample_b"]): p for p in pairs}
    assert ("S1", "S2") in pair_map
    assert pair_map[("S1", "S2")]["tier"] == "CONFIRMED_NEAR_DUPLICATE"
    assert pair_map[("S1", "S2")]["cross_source"] is True
    assert ("S1", "S3") in pair_map
    assert pair_map[("S1", "S3")]["flipped_candidate"] is True
    assert pair_map[("S1", "S3")]["cross_role_primary_external"] is True
    assert pair_map[("S1", "S3")]["tier"] == "CONFIRMED_NEAR_DUPLICATE"
    assert summary["flipped_confirmed_or_suspected_pairs"] >= 1
    assert len(groups) == 1


def test_exif_orientation_and_eligibility_isolation(tmp_path: Path, base_cfg: dict[str, Any]) -> None:
    p_ori = tmp_path / "ori.jpg"
    _make_img(p_ori, size=(200, 100))
    with Image.open(p_ori) as im:
        ex = im.getexif()
        ex[274] = 6  # Rotate 90 CW -> oriented size 100x200
        im.save(p_ori, format="JPEG", exif=ex.tobytes())
    m_ori, _ = _process_single_image(({"sample_id": "O1", "dataset_id": "WET"}, str(p_ori), base_cfg["image_quality"]))
    assert m_ori["exif_orientation"] == 6
    assert m_ori["raw_width"] if "raw_width" in m_ori else m_ori["width"] == 200
    assert m_ori["oriented_width"] == 100 and m_ori["oriented_height"] == 200
    assert "EXIF_ORIENTATION_NON_IDENTITY" in m_ori["image_quality_flags"]

    # Eligibility protects external eval and records quarantine traceability
    recs = [
        {"sample_id": "P_OK", "dataset_id": "H4", "dataset_name": "HRP4K", "dataset_version": "V1.01", "role": "primary_development", "license": "CC BY 4.0", "original_split": "train", "rel_image_path": "p.jpg", "file_name": "p.jpg"},
        {"sample_id": "P_BAD", "dataset_id": "H4", "dataset_name": "HRP4K", "dataset_version": "V1.01", "role": "primary_development", "license": "CC BY 4.0", "original_split": "train", "rel_image_path": "bad.jpg", "file_name": "bad.jpg"},
        {"sample_id": "E_ISO", "dataset_id": "IT", "dataset_name": "IT", "dataset_version": "0.1.0", "role": "external_evaluation", "license": "CC BY 4.0", "original_split": "UNSPECIFIED", "rel_image_path": "e.jpg", "file_name": "e.jpg"},
    ]
    def mk_m(sid: str, fail: bool = False) -> dict[str, Any]:
        return {
            "sample_id": sid, "decode_status": "CORRUPT" if fail else "OK", "hard_structural_failure": fail,
            "decode_error": "corrupt" if fail else "", "image_quality_flags": "CORRUPT" if fail else "",
            "image_format": "JPEG", "image_mode": "RGB", "channel_count": 3,
            "oriented_width": 100, "oriented_height": 100, "width": 100, "height": 100, "aspect_ratio": 1.0,
            "exif_orientation": 1, "exif_has_gps": False, "file_sha256": sid, "pixel_sha256_raw": sid,
            "pixel_sha256_oriented": sid, "ahash64": "0"*16, "dhash64": "0"*16, "vhash64": "0"*16,
            "phash64": "0"*16, "whash64": "0"*16, "luma_mean": 100.0, "luma_std": 30.0, "entropy": 6.0,
            "laplacian_var_640": 120.0, "laplacian_var_native": 120.0, "jpeg_blockiness_ratio": 1.1,
            "bytes_per_pixel": 0.2, "wet_glare_heuristic": False, "shadow_heuristic": False,
        }
    img_ms = {"P_OK": mk_m("P_OK"), "P_BAD": mk_m("P_BAD", fail=True), "E_ISO": mk_m("E_ISO")}
    anns = {
        "P_OK": {"annotation_count": 1, "pothole_count": 1, "ambiguous_pothole_count": 0, "non_pothole_count": 0, "original_classes": "0", "bbox_validity": "VALID", "cross_repr_status": "MATCH", "dim_mismatch": False, "parse_error_count": 0, "declared_defect_free": False},
        "P_BAD": {"annotation_count": 0, "pothole_count": 0, "ambiguous_pothole_count": 0, "non_pothole_count": 0, "original_classes": "NONE", "bbox_validity": "NO_BOXES", "cross_repr_status": "MATCH", "dim_mismatch": False, "parse_error_count": 0, "declared_defect_free": False},
        "E_ISO": {"annotation_count": 1, "pothole_count": 1, "ambiguous_pothole_count": 0, "non_pothole_count": 0, "original_classes": "0", "bbox_validity": "VALID", "cross_repr_status": "SINGLE_REPRESENTATION", "dim_mismatch": False, "parse_error_count": 0, "declared_defect_free": False},
    }
    negs = {"P_OK": "HAS_POTHOLE_LABEL", "P_BAD": "AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED", "E_ISO": "HAS_POTHOLE_LABEL"}
    ex_d = {s: {"exact_dup_group_id": "NONE", "is_exact_dup_member": False, "is_exact_dup_canonical": True, "exact_dup_match_type": "NONE", "exact_dup_annotation_conflict": False} for s in img_ms}
    lk_d = {s: {"leakage_group_id": f"LG_{s}", "leakage_group_size": 1, "leakage_conflict_type": "NONE", "conservative_group_id": f"CLG_{s}", "conservative_conflict_type": "NONE"} for s in img_ms}
    pv_d = {s: {"source_sequence_or_clip_id": "UNKNOWN", "route_or_session_id": "UNKNOWN", "physical_pothole_id": "UNKNOWN", "geographic_metadata": "", "environmental_metadata": "", "device_class": "", "metadata_confidence": "", "previously_inspected_phase11": False} for s in img_ms}
    crows, qrows, esum, _ = assign_eligibility_and_quarantine(recs, img_ms, anns, negs, ex_d, lk_d, pv_d, [], {}, base_cfg)
    by_s = {r["sample_id"]: r["eligibility_status"] for r in crows}
    assert by_s["P_OK"] == "ELIGIBLE_POSITIVE"
    assert by_s["P_BAD"] == "INVALID_IMAGE"
    assert by_s["E_ISO"] == "EXTERNAL_EVALUATION"
    assert any(q["sample_id"] == "P_BAD" and q["reason_code"] == "HARD_IMAGE_FAILURE" for q in qrows)
    assert esum["eligible_primary_train_pool"] == 1


def test_config_rejects_missing_and_invalid_role(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_config(config_path=tmp_path / "does_not_exist.yaml", repo_root=tmp_path)


# 8. Leakage graph & external evaluation isolation + split proposal
def test_leakage_graph_and_external_isolation(base_cfg: dict[str, Any]) -> None:
    recs = [
        {"sample_id": "P1", "dataset_id": "H4", "role": "primary_development", "original_split": "train", "rel_image_path": "p1.jpg", "file_name": "p1.jpg"},
        {"sample_id": "P2", "dataset_id": "H4", "role": "primary_development", "original_split": "test", "rel_image_path": "p2.jpg", "file_name": "p2.jpg"},
        {"sample_id": "E1", "dataset_id": "BN", "role": "external_evaluation", "original_split": "test", "rel_image_path": "e1.jpg", "file_name": "e1.jpg"},
        {"sample_id": "E2", "dataset_id": "BN", "role": "external_evaluation", "original_split": "test", "rel_image_path": "e2.jpg", "file_name": "e2.jpg"},
    ]
    ex_groups = [{
        "group_id": "EXDUP_00001",
        "match_type": "BYTE_IDENTICAL",
        "members": [{"sample_id": "P1"}, {"sample_id": "E1"}],
    }]
    prov = {
        "P1": {"physical_pothole_id": "UNKNOWN", "source_sequence_or_clip_id": "UNKNOWN", "route_or_session_id": "UNKNOWN", "geographic_metadata": "", "environmental_metadata": "", "device_class": "", "metadata_confidence": "", "previously_inspected_phase11": False},
        "P2": {"physical_pothole_id": "UNKNOWN", "source_sequence_or_clip_id": "UNKNOWN", "route_or_session_id": "UNKNOWN", "geographic_metadata": "", "environmental_metadata": "", "device_class": "", "metadata_confidence": "", "previously_inspected_phase11": False},
        "E1": {"physical_pothole_id": "HOLE_001", "source_sequence_or_clip_id": "BN", "route_or_session_id": "BN_1", "geographic_metadata": "", "environmental_metadata": "", "device_class": "", "metadata_confidence": "", "previously_inspected_phase11": False},
        "E2": {"physical_pothole_id": "HOLE_001", "source_sequence_or_clip_id": "BN", "route_or_session_id": "BN_1", "geographic_metadata": "", "environmental_metadata": "", "device_class": "", "metadata_confidence": "", "previously_inspected_phase11": False},
    }
    lk_by_id, summary, conflicts = analyze_leakage(recs, ex_groups, [], prov)
    assert summary["hard_primary_vs_external_conflicts"] == 1
    assert lk_by_id["P1"]["leakage_group_id"] == lk_by_id["E2"]["leakage_group_id"]  # transitive via HOLE_001!
    assert conflicts[0]["severity"] == "CRITICAL"


def test_split_proposal_keeps_connected_groups_together(base_cfg: dict[str, Any]) -> None:
    rows = []
    for i in range(20):
        rows.append({
            "sample_id": f"RDD_{i:03d}",
            "dataset_id": "RDD20",
            "role": "primary_development",
            "original_split": "train",
            "eligibility_status": "ELIGIBLE_POSITIVE",
            "leakage_group_id": f"LG_{i // 2}",
            "conservative_group_id": f"CLG_{i // 2}",
            "source_sequence_or_clip_id": f"BLK_{i // 4}",
            "pothole_annotation_count": 1,
        })
    plan_a, sum_a = build_proposed_split_plan(rows, base_cfg)
    plan_b, _ = build_proposed_split_plan(rows, base_cfg)
    assert sum_a["conservative_group_cross_split_leaks"] == 0
    assert plan_a == plan_b  # deterministic rerun!


# 9. Letterbox & tiling simulations
def test_letterbox_and_tiling_math() -> None:
    b = CanonicalBox("b1", "H1", "H4", "0", "pothole", "pothole", 100, 100, 196, 148, 3840, 2160, "coco", "")
    sim = _simulate_letterbox([b], 640)
    # Scale = 640/3840 = 1/6 -> width=16, height=8
    assert abs(sim["short_side_px"]["mean"] - 8.0) < 0.05
    t_sim = _simulate_tiling_4k([b], 1024, 0.20)
    assert t_sim["fully_contained_in_at_least_one_tile"] == 1


# 10. Checkpointing, atomic writes & single-writer lock
def test_checkpoint_recovery_atomic_write_and_lock(tmp_path: Path, base_cfg: dict[str, Any]) -> None:
    paths = RuntimePaths.from_config(base_cfg, repo_root=tmp_path)
    paths.ensure_dirs()
    out_file = paths.cache_dir / "stage.json"
    atomic_write_json(out_file, {"ok": True})
    assert read_json(out_file) == {"ok": True}

    cm = CheckpointManager(paths, "1.3.0", 2)
    cm.mark_stage_complete("00", "Stage zero", "fp_in", "fp_cfg", 0.1, 1, outputs=["stage.json"])
    assert cm.is_stage_valid("00", "fp_in", "fp_cfg", [out_file]) is True
    assert cm.is_stage_valid("00", "fp_CHANGED", "fp_cfg", [out_file]) is False
    assert cm.is_stage_valid("00", "fp_in", "fp_CHANGED", [out_file]) is False
    assert cm.is_stage_valid("00", "fp_in", "fp_cfg", [paths.cache_dir / "missing.json"]) is False

    lock_p = paths.checkpoints_dir / "test.lock"
    with single_writer_lock(lock_p):
        with pytest.raises(SingleWriterLockError):
            with single_writer_lock(lock_p):
                pass


# 11. Report reconciliation logic
def test_report_reconciliation_catches_mismatch() -> None:
    bundle = {
        "reconciliation": {"totals": {"images": 2}, "sources": {"H4": {"actual_images": 2, "expected_images": 2}}},
        "elig_summary": {"total_images": 2, "primary_images": 2, "external_evaluation_images": 0, "valid_images": 2, "invalid_images": 0, "status_counts": {"ELIGIBLE_POSITIVE": 1}},  # intentional mismatch sum=1 != 2!
        "neg_summary": {"total_counts": {"HAS_POTHOLE_LABEL": 2}},
        "bbox_val_report": {"total_boxes": 2, "status_counts": {"VALID": 2}},
        "class_map_report": {"sources": {"H4": {"total_boxes": 2}}},
        "exact_dup_summary": {"exact_duplicate_groups": 0},
        "near_dup_summary": {"verified_pairs_ssim": 0, "candidate_pairs_prefiltered": 0},
        "split_summary": {"conservative_group_cross_split_leaks": 0},
    }
    res = _reconcile_counts(bundle)
    assert res["all_passed"] is False
    failed = [c["check"] for c in res["checks"] if not c["pass"]]
    assert "elig_status_sum_eq_total" in failed
