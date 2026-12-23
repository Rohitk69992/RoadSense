"""Unit and mocked integration tests for RoadSense Windows-native local training infrastructure."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.training.checkpointing import (
    atomic_persist_checkpoint,
    sha256_file,
    verify_resume_with_fallback,
)
from scripts.training.hardware import detect_hardware_capabilities
from scripts.training.optimization.batch_profiler import (
    build_batch_plan,
    classify_feasibility_status,
    estimate_training_duration,
    select_best_profiling_result,
)
from scripts.training.optimization.offloading import assess_cpu_offload_safety
from scripts.training.optimization.precision import select_precision_policy
from scripts.training.optimization.resource_monitor import SafetyThresholds, evaluate_safety
from scripts.training.orchestration.experiment_queue import resolve_experiment_yaml, run_sequential_queue
from scripts.training.orchestration.process_lock import ProcessLock, request_graceful_stop, stop_requested
from scripts.training.recovery.checkpoint_import import (
    stage_imported_checkpoint_for_local_continuation,
    verify_imported_checkpoint,
)
from scripts.training.recovery.recovery_manager import RecoveryManager, atomic_update_progress
from scripts.training.registry import VALID_STATES, ExperimentRegistry
from scripts.training.evaluation.resolution_and_tiling import (
    compute_tile_windows,
    nms_xyxy,
    transform_tile_boxes,
)
from scripts.training.runtime import ColabRuntime, LocalWindowsRuntime, build_runtime


def test_runtime_backend_selection_and_windows_paths(tmp_path: Path) -> None:
    local = build_runtime("LOCAL_WINDOWS", repo_root=REPO_ROOT, artifacts_root_override=tmp_path / "art")
    assert isinstance(local, LocalWindowsRuntime)
    assert local.backend_name == "LOCAL_WINDOWS"
    local.ensure_directories()
    assert local.checkpoint_dir("EXP-001").parent.is_dir()
    assert "content" not in str(local.checkpoint_dir("EXP-001")).lower()
    assert local.check_free_disk_gb() > 0

    colab = build_runtime("GOOGLE_COLAB")
    assert isinstance(colab, ColabRuntime)
    assert colab.backend_name == "GOOGLE_COLAB"
    assert "/content/drive/MyDrive/RoadSense/checkpoints/EXP-001" == colab.checkpoint_dir("EXP-001").as_posix()

    with pytest.raises(ValueError):
        build_runtime("UNKNOWN_CLOUD")


def test_local_dataset_discovery_and_fingerprint() -> None:
    rt = LocalWindowsRuntime(repo_root=REPO_ROOT)
    info = rt.verify_dataset()
    assert info["ok"] is True
    assert info["dataset_version"] == "roadsense_pothole_v1"
    assert info["dataset_fingerprint"] == "85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948"
    assert info["partition_image_counts"] == {"train": 5586, "val": 1196, "test": 1196}
    assert info["valid_pothole_boxes"] == 11179


def test_hardware_capability_detection_runs_without_hardcoding() -> None:
    hw = detect_hardware_capabilities(REPO_ROOT)
    assert "os" in hw and "cpu" in hw and "memory" in hw and "storage" in hw and "gpu" in hw and "pytorch" in hw
    assert hw["cpu"]["logical_threads"] >= 1
    assert hw["storage"]["free_gb"] > 0
    assert "shared_gpu_memory_note" in hw["memory"]


def test_precision_policy_and_batch_profiler_logic() -> None:
    p_cpu = select_precision_policy(cuda_available=False)
    assert p_cpu.mode == "fp32" and p_cpu.use_amp is False
    p_t4 = select_precision_policy(cuda_available=True, compute_capability="7.5", bf16_supported=False, requested="bf16")
    assert p_t4.mode == "fp16" and p_t4.use_grad_scaler is True
    p_amp = select_precision_policy(cuda_available=True, compute_capability="8.6", bf16_supported=True, requested="bf16")
    assert p_amp.mode == "bf16" and p_amp.use_grad_scaler is False

    bp = build_batch_plan(physical_batch=4, target_effective_batch=32)
    assert bp.grad_accum_steps == 8 and bp.effective_batch_size == 32
    assert "BatchNorm" in bp.batchnorm_note

    attempts = [
        {"ok": False, "error": "CUDA out of memory", "resolution": 960, "physical_batch_size": 4, "training_mode": "FULL_FINE_TUNE"},
        {"ok": True, "peak_vram_mib": 3950, "resolution": 960, "physical_batch_size": 2, "step_duration_ms": 200, "training_mode": "FULL_FINE_TUNE"},
        {"ok": True, "peak_vram_mib": 2900, "resolution": 640, "physical_batch_size": 2, "step_duration_ms": 150, "training_mode": "FULL_FINE_TUNE", "optimized": True},
        {"ok": True, "peak_vram_mib": 1900, "resolution": 960, "physical_batch_size": 1, "step_duration_ms": 180, "training_mode": "PARTIAL_FINE_TUNE", "optimized": True},
    ]
    best = select_best_profiling_result(attempts, vram_budget_mib=3584.0)
    assert best is not None and best["resolution"] == 640 and best["training_mode"] == "FULL_FINE_TUNE"
    assert classify_feasibility_status(best, attempts) == "TRAINABLE_OPTIMIZED"
    assert classify_feasibility_status(None, [{"error": "ModuleNotFoundError: rfdetr"}]) == "BLOCKED_PENDING_COMPATIBILITY"
    assert classify_feasibility_status(None, [{"error": "CUDA out of memory"}]) == "BLOCKED_PENDING_MEMORY"

    dur = estimate_training_duration(120.0, num_train_images=5586, physical_batch_size=8, epochs_target=100)
    assert dur["batches_per_epoch"] == 699 and dur["estimated_total_hours"] > 0


def test_offload_ram_guard_and_thermal_safety() -> None:
    safe, est, _ = assess_cpu_offload_safety(num_trainable_params=10_000_000, ram_available_gb=6.0)
    assert safe is True and est < 1.0
    unsafe, _, msg = assess_cpu_offload_safety(num_trainable_params=500_000_000, ram_available_gb=4.0)
    assert unsafe is False and "exceeds" in msg

    thr = SafetyThresholds(gpu_temp_warn_c=80, gpu_temp_stop_c=87, ram_free_warn_gb=1.0, ram_free_stop_gb=0.4, disk_free_warn_gb=8.0, disk_free_stop_gb=3.0)
    lvl_ok, _ = evaluate_safety({"gpu_temp_c": 65, "ram_avail_gb": 5.0, "disk_free_gb": 50.0}, thr)
    assert lvl_ok == "OK"
    lvl_w, _ = evaluate_safety({"gpu_temp_c": 82, "ram_avail_gb": 5.0, "disk_free_gb": 50.0}, thr)
    assert lvl_w == "WARN"
    lvl_s, msgs = evaluate_safety({"gpu_temp_c": 89, "ram_avail_gb": 0.2, "disk_free_gb": 2.0}, thr)
    assert lvl_s == "STOP" and len(msgs) >= 3


def test_previous_generation_backup_and_fallback_recovery(tmp_path: Path) -> None:
    ckpt_dir = tmp_path / "ckpt"
    src1 = tmp_path / "ep1.pt"
    src2 = tmp_path / "ep2.pt"
    src1.write_bytes(b"EPOCH_1_STATE_AAAA")
    src2.write_bytes(b"EPOCH_2_STATE_BBBB")
    meta_base = {"experiment_id": "EXP-001", "architecture": "YOLO11n", "dataset_fingerprint": "fp1", "resumable": True}

    atomic_persist_checkpoint(src1, ckpt_dir, "latest", {**meta_base, "epoch": 0}, keep_previous_generation=True)
    atomic_persist_checkpoint(src2, ckpt_dir, "latest", {**meta_base, "epoch": 1}, keep_previous_generation=True)
    assert (ckpt_dir / "latest.prev.pt").is_file()
    assert (ckpt_dir / "latest.prev.meta.json").is_file()

    # Corrupt primary checkpoint -> fallback MUST recover epoch 0 .prev cleanly!
    (ckpt_dir / "latest.pt").write_bytes(b"CORRUPT")
    ok, path, reason, used_prev = verify_resume_with_fallback(ckpt_dir, "YOLO11n", "fp1", "latest", "EXP-001")
    assert ok is True and used_prev is True and path is not None and path.name == "latest.prev.pt"
    assert "previous generation" in reason.lower()


def test_checkpoint_import_verification_and_staging(tmp_path: Path) -> None:
    imp_dir = tmp_path / "import" / "EXP-001"
    imp_dir.mkdir(parents=True)
    ckpt = imp_dir / "latest.pt"
    ckpt.write_bytes(b"NOT_REAL_TORCH_PAYLOAD_BUT_VALID_HASH")
    meta = {
        "experiment_id": "EXP-001",
        "architecture": "YOLO11n",
        "dataset_fingerprint": "fp_xyz",
        "epoch": 36,
        "total_epochs": 100,
        "resumable": True,
        "has_optimizer": True,
        "has_scaler": True,
        "has_ema": True,
        "filename": "latest.pt",
        "size_bytes": ckpt.stat().st_size,
        "sha256": sha256_file(ckpt),
    }
    (imp_dir / "latest.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (imp_dir / "args.yaml").write_text("epochs: 100\nbatch: 32\nimgsz: 640\nworkers: 2\n", encoding="utf-8")
    ver = verify_imported_checkpoint(imp_dir, "EXP-001", "YOLO11n", "fp_xyz", tag="latest")
    assert ver["checksum_ok"] is True
    assert ver["experiment_id_ok"] is True
    assert ver["dataset_fingerprint_ok"] is True
    assert ver["epoch"] == 36
    assert ver["resume_classification"] == "HARDWARE_ADAPTED_STATEFUL_CONTINUATION"

    # Bad fingerprint -> refused for resume!
    ver_bad = verify_imported_checkpoint(imp_dir, "EXP-001", "YOLO11n", "WRONG_FP", tag="latest")
    assert ver_bad["resume_classification"] == "FRESH_TRAINING_REQUIRED"

    # Staging creates continuation copy without mutating original import
    local_dir = tmp_path / "local" / "EXP-001-LOCAL-CONT"
    prov = stage_imported_checkpoint_for_local_continuation(imp_dir, local_dir, ver, "EXP-001-LOCAL-CONT", target_batch_size=8, target_workers=2)
    assert prov["parent_experiment_id"] == "EXP-001"
    assert prov["hardware_adaptations"]["batch"] == {"cloud": 32, "local": 8}
    assert (local_dir / "latest.pt").is_file()
    assert (imp_dir / "latest.pt").is_file()  # original preserved


def test_process_lock_stale_recovery_and_stop_sentinel(tmp_path: Path) -> None:
    lock_p = tmp_path / "gpu.lock"
    # Dead PID 99999999 -> stale lock reclaimed
    lock_p.write_text(json.dumps({"pid": 99999999, "experiment_id": "OLD"}), encoding="utf-8")
    with ProcessLock(lock_p, "EXP-001") as info:
        assert info["experiment_id"] == "EXP-001"
        assert lock_p.is_file()
    assert not lock_p.is_file()

    stop_p = tmp_path / "STOP.request"
    assert stop_requested(stop_p) is False
    request_graceful_stop(stop_p, "test")
    assert stop_requested(stop_p) is True


def test_recovery_manager_retry_budget_and_progress_atomic(tmp_path: Path) -> None:
    rm = RecoveryManager(tmp_path / "rec", max_retries=2)
    assert rm.can_auto_retry("EXP-001")[0] is True
    rm.record_outcome("EXP-001", "FAILED", "boom1")
    rm.record_outcome("EXP-001", "FAILED", "boom2")
    ok, msg = rm.can_auto_retry("EXP-001")
    assert ok is False and "exhausted" in msg.lower()
    rm.record_outcome("EXP-001", "INTERRUPTED_USER", "ctrl+c")
    assert rm.can_auto_retry("EXP-001")[0] is True

    pj = tmp_path / "progress.json"
    atomic_update_progress(pj, {"status": "LOCAL_READY", "stages": {"01": {"state": "DONE"}}})
    atomic_update_progress(pj, {"stages": {"02": {"state": "DONE"}}})
    data = json.loads(pj.read_text(encoding="utf-8"))
    assert data["status"] == "LOCAL_READY" and "01" in data["stages"] and "02" in data["stages"]


def test_registry_extended_schema_and_migration(tmp_path: Path) -> None:
    db = tmp_path / "reg.sqlite"
    csv_m = tmp_path / "reg.csv"
    reg = ExperimentRegistry(db, csv_mirror=csv_m)
    reg.upsert({
        "experiment_id": "EXP-001-LOCAL-CONT",
        "parent_experiment_id": "EXP-001",
        "runtime_backend": "LOCAL_WINDOWS",
        "model_architecture": "YOLO11n",
        "status": "TRAINABLE_OPTIMIZED",
        "precision": "fp16",
        "peak_system_ram_gib": 3.4,
    })
    row = reg.get("EXP-001-LOCAL-CONT")
    assert row is not None and row["parent_experiment_id"] == "EXP-001"
    assert "TRAINABLE_OPTIMIZED" in VALID_STATES
    assert "BLOCKED_PENDING_MEMORY" in VALID_STATES
    assert "parent_experiment_id" in csv_m.read_text(encoding="utf-8").splitlines()[0]


def test_sequential_queue_and_vscode_configs_valid() -> None:
    assert resolve_experiment_yaml(REPO_ROOT, "EXP-001-LOCAL-CONT").name == "yolo11n.yaml"
    order_seen: list[str] = []
    res = run_sequential_queue(["EXP-001", "EXP-002"], lambda eid: (order_seen.append(eid) or {"ok": True}))
    assert order_seen == ["EXP-001", "EXP-002"] and len(res) == 2

    for name in ("tasks.json", "launch.json", "settings.json"):
        p = REPO_ROOT / ".vscode" / name
        assert p.is_file(), f"Missing .vscode/{name}"
        raw = p.read_text(encoding="utf-8")
        parsed = json.loads(raw)
        assert isinstance(parsed, dict)
        assert "C:\\final_year_project" not in raw
        assert "C:/final_year_project" not in raw
        assert "rohit" not in raw.lower()


def test_tiling_windows_coord_transform_and_nms() -> None:
    import numpy as np

    # Small image stays single window
    assert compute_tile_windows(640, 640, tile_size=1280, overlap=0.25) == [(0, 0, 640, 640)]
    # 4K image covers full frame flush to edges
    wins = compute_tile_windows(3840, 2160, tile_size=1280, overlap=0.25)
    assert len(wins) >= 6
    assert min(w[0] for w in wins) == 0 and min(w[1] for w in wins) == 0
    assert max(w[2] for w in wins) == 3840 and max(w[3] for w in wins) == 2160
    # Coordinate mapping & clipping
    local_b = np.array([[10, 20, 110, 120], [1200, 1200, 1400, 1400]], dtype=np.float64)
    mapped = transform_tile_boxes(local_b, x_offset=960, y_offset=880, full_w=3840, full_h=2160)
    assert mapped.shape == (2, 4)
    assert np.allclose(mapped[0], [970, 900, 1070, 1000])
    assert mapped[1, 2] == 2360 and mapped[1, 3] == 2160
    # Greedy NMS suppresses overlapping duplicate from adjacent tile
    kept_b, kept_s = nms_xyxy(
        np.array([[100, 100, 200, 200], [105, 102, 205, 202], [500, 500, 600, 600]], dtype=np.float64),
        np.array([0.9, 0.7, 0.8], dtype=np.float64),
        iou_thr=0.55,
    )
    assert kept_b.shape == (2, 4) and np.allclose(kept_s, [0.9, 0.8])


def test_prepare_adapted_checkpoint_normalizes_nhwc_optimizer_state(tmp_path: Path) -> None:
    torch = pytest.importorskip("torch")
    from scripts.training.recovery.checkpoint_import import prepare_adapted_ultralytics_checkpoint

    src = tmp_path / "cloud_latest.pt"
    dst = tmp_path / "local_resume.pt"
    nhwc = torch.randn(16, 3, 3, 3).to(memory_format=torch.channels_last)
    assert not nhwc.is_contiguous()
    ckpt = {
        "epoch": 36,
        "best_fitness": 0.16,
        "optimizer": {"state": {0: {"step": torch.tensor(10.0), "exp_avg": nhwc, "exp_avg_sq": nhwc.abs()}}, "param_groups": []},
        "scaler": {"scale": 16.0},
        "ema": None,
        "train_args": {"batch": 32, "workers": 2, "data": "/content/runs/data.yaml", "device": ""},
    }
    torch.save(ckpt, str(src))
    info = prepare_adapted_ultralytics_checkpoint(
        src, dst,
        data_yaml=tmp_path / "data_resolved.yaml",
        project_dir=tmp_path / "runs",
        run_name="exp_cont",
        batch_size=16, workers=1, device=0, amp=True,
    )
    assert info["optimizer_state_tensors_normalized"] == 2
    loaded = torch.load(str(dst), map_location="cpu", weights_only=False)
    for k in ("exp_avg", "exp_avg_sq"):
        assert loaded["optimizer"]["state"][0][k].is_contiguous()
    assert torch.allclose(loaded["optimizer"]["state"][0]["exp_avg"], nhwc.contiguous())
    assert loaded["train_args"]["batch"] == 16
    assert loaded["train_args"]["workers"] == 1


