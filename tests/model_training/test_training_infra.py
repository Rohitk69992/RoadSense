"""Automated tests for RoadSense training infrastructure, dataset exports, evaluation, and notebooks."""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from typing import Any

import nbformat
import numpy as np
import pandas as pd
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.inference.detector import Detection
from scripts.training.checkpointing import atomic_persist_checkpoint, sha256_file, verify_resume_compatibility
from scripts.training.environment import detect_runtime_environment
from scripts.training.evaluation.ensemble import soft_nms_single, weighted_boxes_fusion_single
from scripts.training.evaluation.metrics import (
    evaluate_detections,
    evaluate_negative_only_fp,
    evaluate_physical_pothole_recall,
)
from scripts.training.export.exporter import check_box_parity
from scripts.training.registry import VALID_STATES, ExperimentRegistry


def test_frozen_dataset_eligibility_leakage_and_external_isolation() -> None:
    ds_root = REPO_ROOT / "data/processed/roadsense_pothole_v1"
    dv = json.loads((ds_root / "manifests/dataset_version.json").read_text(encoding="utf-8"))
    sp = pd.read_parquet(ds_root / "manifests/split_manifest.parquet")
    bx = pd.read_parquet(ds_root / "manifests/frozen_boxes.parquet")

    # Reconciled counts & zero cross-split leakage
    assert dv["primary_total_images"] == len(sp) == 7978
    assert dv["primary_valid_pothole_boxes"] == len(bx) == 11179
    assert dv["leakage_checks"]["exact_sha_cross_split_leaks"] == 0
    assert dv["leakage_checks"]["hard_leakage_group_cross_split_leaks"] == 0
    assert dv["leakage_checks"]["conservative_near_dup_cross_split_leaks"] == 0
    # Zero external evaluation datasets leaked into primary training!
    assert set(sp["dataset_id"].unique()) == {"H4", "RDD20", "WET"}
    # Excluded EXIF mismatch image MUST NOT appear!
    assert "H4_c1870122e6ad" not in set(sp["sample_id"])
    # Excluded H4 duplicate-box image MUST NOT appear!
    assert "H4_f0a7e17871b9" not in set(sp["sample_id"])
    # Single canonical class 0 = pothole
    assert set(bx["class_id"].unique()) == {0}
    assert set(bx["class_name"].unique()) == {"pothole"}
    # Only H4 author negatives allowed as negative images
    neg_ds = set(sp[sp["is_negative"]]["dataset_id"].unique())
    assert neg_ds == {"H4"}


def test_yolo_and_coco_exports_match_and_validate() -> None:
    ds_root = REPO_ROOT / "data/processed/roadsense_pothole_v1"
    ys = json.loads((ds_root / "manifests/yolo_export_summary.json").read_text(encoding="utf-8"))
    cs = json.loads((ds_root / "manifests/coco_export_summary.json").read_text(encoding="utf-8"))
    assert ys["validation_status"] == "PASS"
    assert cs["validation_status"] == "PASS"
    assert ys["invalid_lines"] == 0
    assert ys["verified_pairs"] == 7978
    for part in ("train", "val", "test"):
        assert cs["validation_by_partition"][part]["max_yolo_coco_coord_diff_px"] <= 0.05
        assert cs["validation_by_partition"][part]["annotations"] == ys["boxes"][part]
        rf_part = "valid" if part == "val" else part
        assert (ds_root / "rfdetr" / rf_part / "_annotations.coco.json").is_file()
    data_yaml = yaml.safe_load((ds_root / "yolo/data.yaml").read_text(encoding="utf-8"))
    assert data_yaml["nc"] == 1 and data_yaml["names"][0] == "pothole"


def test_experiment_configs_and_requirements_exist() -> None:
    expected = [
        "configs/experiments/yolo11n.yaml",
        "configs/experiments/yolo11x.yaml",
        "configs/experiments/yolo26x.yaml",
        "configs/experiments/rf_detr_large.yaml",
        "configs/experiments/d_fine_large.yaml",
        "configs/experiments/rf_detr_2xl.yaml",
    ]
    seen_ids = set()
    for rel in expected:
        p = REPO_ROOT / rel
        assert p.is_file(), f"Missing config: {rel}"
        cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
        assert cfg["experiment_id"] not in seen_ids
        seen_ids.add(cfg["experiment_id"])
        assert (REPO_ROOT / cfg["requirements_file"]).is_file()
        assert "license_code" in cfg and "license_weights" in cfg


def test_all_14_notebooks_valid_nbformat_and_python_ast() -> None:
    nb_dir = REPO_ROOT / "notebooks"
    nbs = sorted(nb_dir.glob("*.ipynb"))
    assert len(nbs) == 14
    for nb_path in nbs:
        nb = nbformat.read(nb_path, as_version=4)
        nbformat.validate(nb)
        for i, cell in enumerate(nb.cells):
            if cell.cell_type == "code":
                src = "\n".join(ln for ln in cell.source.splitlines() if not ln.lstrip().startswith(("!", "%")))
                ast.parse(src, filename=f"{nb_path.name}#cell{i}")
                # Ensure no Windows-only hardcoded paths in Colab notebooks!
                assert "C:\\final_year_project" not in cell.source
                assert "C:/final_year_project" not in cell.source


def test_environment_probe_runs_safely() -> None:
    env = detect_runtime_environment()
    assert "python_version" in env
    assert "cuda_available" in env
    assert "native_bf16_tensor_cores" in env
    assert env["preferred_amp_dtype"] in ("fp32", "fp16", "bf16")


def test_experiment_registry_state_machine_and_mirrors(tmp_path: Path) -> None:
    db = tmp_path / "reg.sqlite"
    csv_m = tmp_path / "reg.csv"
    json_m = tmp_path / "reg.json"
    reg = ExperimentRegistry(db, csv_mirror=csv_m, json_mirror=json_m)
    reg.upsert({"experiment_id": "EXP-001", "model_architecture": "YOLO11n", "status": "PENDING", "dataset_fingerprint": "fp1"})
    reg.upsert({"experiment_id": "EXP-001", "status": "COMPLETE", "val_map50_95": 0.42, "val_recall": 0.71})
    row = reg.get("EXP-001")
    assert row is not None and row["status"] == "COMPLETE" and row["val_map50_95"] == 0.42
    assert csv_m.is_file() and json_m.is_file()
    with pytest.raises(ValueError):
        reg.upsert({"experiment_id": "EXP-BAD", "status": "NOT_A_STATE"})
    assert "BLOCKED_PENDING_COMPUTE" in VALID_STATES


def test_checkpoint_atomic_persist_and_resume_compatibility(tmp_path: Path) -> None:
    src = tmp_path / "best.pt"
    src.write_bytes(b"FAKE_WEIGHTS_123456")
    dest = tmp_path / "drive_ckpt"
    meta = atomic_persist_checkpoint(src, dest, "latest", {"architecture": "YOLO11n", "dataset_fingerprint": "fp_abc"})
    assert meta["sha256"] == sha256_file(src)
    ok, path, reason = verify_resume_compatibility(dest, "YOLO11n", "fp_abc", "latest")
    assert ok is True and path is not None and reason == "OK"
    ok_arch, _, _ = verify_resume_compatibility(dest, "YOLO11x", "fp_abc", "latest")
    assert ok_arch is False
    ok_fp, _, _ = verify_resume_compatibility(dest, "YOLO11n", "fp_OTHER", "latest")
    assert ok_fp is False
    # Corrupt persisted file -> checksum mismatch caught!
    (dest / "latest.pt").write_bytes(b"CORRUPTED")
    ok_cor, _, r_cor = verify_resume_compatibility(dest, "YOLO11n", "fp_abc", "latest")
    assert ok_cor is False and "checksum" in r_cor.lower()


def test_common_evaluator_synthetic_perfect_and_fp() -> None:
    gt = {
        "img1": np.array([[10.0, 10.0, 50.0, 50.0]]),       # area 1600 (medium)
        "img2": np.array([[100.0, 100.0, 120.0, 120.0]]),   # area 400 (small)
        "neg1": np.zeros((0, 4)),
    }
    preds = [
        {"image_id": "img1", "bbox_xyxy": [10.0, 10.0, 50.0, 50.0], "score": 0.95},
        {"image_id": "img2", "bbox_xyxy": [100.0, 100.0, 120.0, 120.0], "score": 0.85},
        {"image_id": "neg1", "bbox_xyxy": [5.0, 5.0, 20.0, 20.0], "score": 0.40},  # 1 FP on negative image
    ]
    res = evaluate_detections(gt, preds, operating_conf=0.25)
    assert res["ap50"] == 1.0
    assert res["map50_95"] == 1.0
    assert res["op_tp"] == 2 and res["op_fp"] == 1 and res["op_fn"] == 0
    assert res["op_recall"] == 1.0 and res["op_fnr"] == 0.0
    assert res["negative_image_fpr"] == 1.0

    neg_res = evaluate_negative_only_fp(["neg1"], preds, conf_threshold=0.25)
    assert neg_res["fp_frames"] == 1 and neg_res["frame_fpr"] == 1.0

    phys_res = evaluate_physical_pothole_recall({"img1": ["HOLE_1"], "img2": ["HOLE_2"]}, gt, preds, conf_threshold=0.25)
    assert phys_res["physical_hole_recall"] == 1.0


def test_wbf_soft_nms_and_export_parity() -> None:
    fb, fs = weighted_boxes_fusion_single(
        model_boxes=[[[10, 10, 50, 50]], [[12, 10, 52, 50]]],
        model_scores=[[0.9], [0.7]],
        weights=[1.0, 1.0],
        iou_thr=0.55,
    )
    assert fb.shape == (1, 4) and 0.79 <= fs[0] <= 0.81
    sb, ss = soft_nms_single(np.array([[10, 10, 50, 50], [12, 10, 52, 50]], dtype=float), np.array([0.9, 0.7]))
    assert sb.shape[0] == 2 and ss[0] == 0.9 and ss[1] < 0.7
    parity_ok = check_box_parity(fb, fs, fb + 0.5, fs - 0.01)
    assert parity_ok["pass"] is True
    parity_bad = check_box_parity(fb, fs, np.zeros((0, 4)), np.zeros((0,)))
    assert parity_bad["pass"] is False
    d = Detection(1.0, 2.0, 3.0, 4.0, 0.9)
    assert d.to_dict()["class_name"] == "pothole"
