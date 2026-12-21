"""Unified Windows-native local training CLI for RoadSense.

Subcommands:
    doctor            Inspect hardware, software, CUDA, dataset fingerprint, disk space
    import-checkpoint Verify & stage imported Google Colab checkpoint (EXP-001 -> EXP-001-LOCAL-CONT)
    profile           Run bounded isolated GPU memory profiling for one or all architectures
    train             Run smoke or full training (foreground or --detached)
    resume            Resume interrupted or imported checkpoint with safety verification
    status            Show registry status, running detached PIDs, GPU/RAM snapshot
    stop              Write graceful STOP.request sentinel for an active experiment
    monitor           Display live GPU/RAM metrics, latest results.csv tail, TensorBoard command
    queue             Run sequential GPU experiment queue (never concurrent)
    evaluate          Evaluate a trained local checkpoint on validation split
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from .architectures.dfine_adapter import train_dfine
from .architectures.rfdetr_adapter import train_rfdetr
from .architectures.yolo_adapter import train_yolo
from .hardware import detect_hardware_capabilities, save_hardware_report
from .optimization.memory_profiler import profile_experiment
from .optimization.resource_monitor import SafetyThresholds, sample_system_metrics
from .orchestration.experiment_queue import (
    DEFAULT_EXPERIMENT_ORDER,
    resolve_experiment_yaml,
    run_sequential_queue,
)
from .orchestration.process_lock import (
    ProcessLock,
    clear_stop_request,
    request_graceful_stop,
)
from .orchestration.scheduler import launch_detached_training, read_process_status
from .recovery.checkpoint_import import (
    stage_imported_checkpoint_for_local_continuation,
    verify_imported_checkpoint,
)
from .recovery.recovery_manager import RecoveryManager
from .registry import ExperimentRegistry
from .runtime.local_windows import LocalWindowsRuntime


def _git_short_commit(repo_root: Path) -> str:
    r = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=str(repo_root),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        check=False,
    )
    return r.stdout.strip() or "UNKNOWN"


def _open_registry(rt: LocalWindowsRuntime) -> ExperimentRegistry:
    db_p, csv_p, json_p = rt.registry_paths()
    return ExperimentRegistry(db_p, csv_mirror=csv_p, json_mirror=json_p)


def _cmd_doctor(rt: LocalWindowsRuntime, args: argparse.Namespace) -> int:
    rt.ensure_directories()
    hw = detect_hardware_capabilities(rt.workspace_root())
    out_hw = rt.profiling_dir() / "hardware_report.json"
    save_hardware_report(hw, out_hw)

    ds_check: dict[str, Any]
    try:
        ds_check = rt.verify_dataset()
    except Exception as exc:
        ds_check = {"ok": False, "error": str(exc)}

    result = {
        "backend": rt.backend_name,
        "hardware_report_path": str(out_hw),
        "hardware": hw,
        "dataset": ds_check,
        "free_disk_gb": rt.check_free_disk_gb(),
    }
    print(json.dumps(result, indent=2))
    return 0 if ds_check.get("ok") else 1


def _cmd_import(rt: LocalWindowsRuntime, args: argparse.Namespace) -> int:
    rt.ensure_directories()
    base_eid = args.experiment.upper().strip()
    cont_eid = args.continuation_id or f"{base_eid}-LOCAL-CONT"
    exp_yaml = resolve_experiment_yaml(rt.workspace_root(), base_eid)
    exp_cfg = yaml.safe_load(exp_yaml.read_text(encoding="utf-8"))
    import_dir = args.import_dir or rt.checkpoint_import_dir(base_eid)
    ds_fp = rt.expected_dataset_fingerprint()

    ver = verify_imported_checkpoint(
        import_dir=import_dir,
        expected_experiment_id=base_eid,
        expected_architecture=str(exp_cfg["architecture"]),
        expected_dataset_fingerprint=ds_fp,
        tag="latest",
    )
    out_ver = rt.profiling_dir() / f"{base_eid}_import_verification.json"
    out_ver.write_text(json.dumps(ver, indent=2) + "\n", encoding="utf-8")

    staged = None
    if args.stage and ver.get("exists") and ver.get("resume_classification") != "FRESH_TRAINING_REQUIRED":
        staged = stage_imported_checkpoint_for_local_continuation(
            import_dir=import_dir,
            local_ckpt_dir=rt.checkpoint_dir(cont_eid),
            verification=ver,
            continuation_experiment_id=cont_eid,
            target_batch_size=args.batch,
            target_workers=args.workers,
            local_data_yaml=rt.prepare_dataset_layout("yolo") if exp_cfg["model_family"] == "yolo" else None,
        )
        reg = _open_registry(rt)
        # Preserve original cloud record read-only / separate from local continuation
        reg.upsert({
            "experiment_id": cont_eid,
            "parent_experiment_id": base_eid,
            "runtime_backend": rt.backend_name,
            "model_architecture": exp_cfg["architecture"],
            "training_mode": "FULL_FINE_TUNE",
            "pretrained_checkpoint": str(ver.get("checkpoint_path")),
            "dataset_version": "roadsense_pothole_v1",
            "dataset_fingerprint": ds_fp,
            "hardware_profile": "rtx3050_4gb",
            "git_commit": _git_short_commit(rt.workspace_root()),
            "seed": exp_cfg.get("seed", 42),
            "image_resolution": (ver.get("original_train_args") or {}).get("imgsz") or exp_cfg["training"].get("imgsz"),
            "physical_batch_size": args.batch or (ver.get("original_train_args") or {}).get("batch"),
            "epochs_target": ver.get("total_epochs") or exp_cfg["training"].get("epochs"),
            "epochs_completed": (int(ver["epoch"]) + 1) if isinstance(ver.get("epoch"), int) else 0,
            "latest_checkpoint_path": str(rt.checkpoint_dir(cont_eid) / "latest.pt"),
            "best_checkpoint_path": str(rt.checkpoint_dir(cont_eid) / "cloud_best.pt"),
            "status": "READY",
            "failure_reason": "",
            "extra_metrics": {"provenance": staged},
        })

    print(json.dumps({"verification": ver, "staged": staged}, indent=2))
    return 0 if ver.get("exists") else 1


def _cmd_profile(rt: LocalWindowsRuntime, args: argparse.Namespace) -> int:
    rt.ensure_directories()
    targets = [eid for eid, _ in DEFAULT_EXPERIMENT_ORDER] if args.all else [args.experiment.upper().strip()]
    hw_prof_path = rt.workspace_root() / "configs" / "hardware_profiles" / "rtx3050_4gb.yaml"
    hw_prof = yaml.safe_load(hw_prof_path.read_text(encoding="utf-8")) if hw_prof_path.is_file() else {}
    vram_budget = float(hw_prof.get("constraints", {}).get("effective_training_vram_budget_mib", 3584.0))
    cand_res_map = hw_prof.get("profiling", {}).get("candidate_resolutions", {})

    results = []
    reg = _open_registry(rt)
    for eid in targets:
        exp_yaml = resolve_experiment_yaml(rt.workspace_root(), eid)
        exp_cfg = yaml.safe_load(exp_yaml.read_text(encoding="utf-8"))
        arch = str(exp_cfg["architecture"])
        cand_b = (
            hw_prof.get("profiling", {}).get("candidate_batches_yolo_nano", [16, 8, 4, 2, 1])
            if "11n" in arch.lower()
            else hw_prof.get("profiling", {}).get("candidate_batches_yolo_xl", [4, 2, 1])
        )
        out_json = rt.profiling_dir() / f"{eid}_profile.json"
        rep = profile_experiment(
            exp_cfg,
            out_json,
            vram_budget_mib=vram_budget,
            candidate_batches=cand_b,
            candidate_resolutions=cand_res_map.get(arch),
            max_attempts=args.max_attempts,
        )
        results.append(rep)
        best = rep.get("best") or {}
        reg.upsert({
            "experiment_id": eid,
            "runtime_backend": rt.backend_name,
            "model_architecture": arch,
            "training_mode": best.get("training_mode", "FULL_FINE_TUNE"),
            "pretrained_checkpoint": exp_cfg["pretrained_checkpoint"],
            "dataset_version": "roadsense_pothole_v1",
            "dataset_fingerprint": rt.expected_dataset_fingerprint(),
            "hardware_profile": "rtx3050_4gb",
            "git_commit": _git_short_commit(rt.workspace_root()),
            "image_resolution": best.get("resolution") or exp_cfg["training"].get("imgsz") or exp_cfg["training"].get("resolution"),
            "physical_batch_size": best.get("physical_batch_size"),
            "effective_batch_size": (rep.get("batch_plan") or {}).get("effective_batch_size"),
            "precision": best.get("precision", "UNKNOWN"),
            "activation_checkpointing": bool(best.get("activation_checkpointing", False)),
            "offloading_mode": best.get("offloading_mode", "NONE"),
            "trainable_params": best.get("trainable_params"),
            "frozen_params": best.get("frozen_params"),
            "epochs_target": exp_cfg["training"].get("epochs"),
            "peak_gpu_memory_gib": round(best["peak_vram_mib"] / 1024.0, 3) if best.get("peak_vram_mib") is not None else None,
            "peak_system_ram_gib": best.get("peak_process_ram_gib"),
            "avg_epoch_duration_sec": (rep.get("duration_estimate") or {}).get("estimated_epoch_sec"),
            "status": rep["status"],
            "failure_reason": rep.get("reason", ""),
        })
    print(json.dumps(results if args.all else results[0], indent=2))
    return 0


def _run_local_train(rt: LocalWindowsRuntime, args: argparse.Namespace, is_resume: bool) -> int:
    rt.ensure_directories()
    raw_eid = args.experiment.upper().strip()
    smoke = bool(getattr(args, "smoke", False)) or raw_eid.endswith("_SMOKE")
    eid = f"{raw_eid}_SMOKE" if (smoke and not raw_eid.endswith("_SMOKE")) else raw_eid

    if getattr(args, "detached", False):
        cmd = [sys.executable, "-m", "scripts.training.local", "resume" if is_resume else "train", "--experiment", raw_eid]
        if smoke:
            cmd.append("--smoke")
        for flag in ("batch", "workers", "imgsz", "epochs", "nbs", "freeze"):
            val = getattr(args, flag, None)
            if val is not None:
                cmd.extend([f"--{flag}", str(val)])
        if getattr(args, "adapt_resume", False):
            cmd.append("--adapt-resume")
        info = launch_detached_training(cmd, rt.workspace_root(), rt.logs_dir(eid), eid)
        print(json.dumps(info, indent=2))
        return 0

    exp_yaml = resolve_experiment_yaml(rt.workspace_root(), raw_eid)
    exp_cfg = yaml.safe_load(exp_yaml.read_text(encoding="utf-8"))
    ds_check = rt.verify_dataset()
    ds_fp = str(ds_check["dataset_fingerprint"])
    family = str(exp_cfg["model_family"])
    ckpt_dir = rt.checkpoint_dir(eid)
    out_root = rt.artifacts_root() / "experiments"
    stop_file = rt.logs_dir(eid) / "STOP.request"
    telemetry_path = rt.logs_dir(eid) / "telemetry.jsonl"
    thresholds = SafetyThresholds.from_dict(rt.safety_config())
    reg = _open_registry(rt)
    rec_mgr = RecoveryManager(rt.logs_dir() / "recovery")
    clear_stop_request(stop_file)

    lock_path = rt.logs_dir() / "gpu_training.lock"
    with ProcessLock(lock_path, eid):
        resume_ckpt: Path | None = None
        if is_resume:
            ok, ckpt_p, reason, used_prev = rec_mgr.select_resumable_checkpoint(
                ckpt_dir, eid, str(exp_cfg["architecture"]), ds_fp
            )
            if not ok or ckpt_p is None:
                raise RuntimeError(f"Resume verification failed for {eid}: {reason}")
            resume_ckpt = ckpt_p
            if used_prev:
                print(f"[RECOVERY] {reason}", file=sys.stderr)

        reg.upsert({
            "experiment_id": eid,
            "parent_experiment_id": raw_eid.replace("-LOCAL-CONT", "") if "-LOCAL-CONT" in raw_eid else "",
            "runtime_backend": rt.backend_name,
            "model_architecture": exp_cfg["architecture"],
            "training_mode": "PARTIAL_FINE_TUNE" if getattr(args, "freeze", None) else "FULL_FINE_TUNE",
            "pretrained_checkpoint": exp_cfg["pretrained_checkpoint"],
            "dataset_version": ds_check["dataset_version"],
            "dataset_fingerprint": ds_fp,
            "hardware_profile": "rtx3050_4gb",
            "git_commit": _git_short_commit(rt.workspace_root()),
            "seed": exp_cfg.get("seed", 42),
            "image_resolution": getattr(args, "imgsz", None) or exp_cfg["training"].get("imgsz") or exp_cfg["training"].get("resolution"),
            "physical_batch_size": getattr(args, "batch", None) or exp_cfg["training"].get("batch_size"),
            "optimizer": exp_cfg["training"].get("optimizer", "AdamW"),
            "epochs_target": getattr(args, "epochs", None) or (exp_cfg["training"]["smoke_epochs"] if smoke else exp_cfg["training"]["epochs"]),
            "status": "RUNNING",
            "failure_reason": "",
        })

        try:
            if family == "yolo":
                data_yaml = rt.prepare_dataset_layout("yolo")
                res = train_yolo(
                    exp_cfg,
                    data_yaml,
                    out_root,
                    ckpt_dir,
                    ds_fp,
                    smoke=smoke,
                    resume_ckpt=resume_ckpt,
                    experiment_id=eid,
                    batch_override=getattr(args, "batch", None),
                    workers_override=getattr(args, "workers", None),
                    imgsz_override=getattr(args, "imgsz", None),
                    epochs_override=getattr(args, "epochs", None),
                    nbs_override=getattr(args, "nbs", None),
                    freeze_override=getattr(args, "freeze", None),
                    adapt_resume_args=bool(getattr(args, "adapt_resume", False) or ("-LOCAL-CONT" in raw_eid)),
                    stop_file=stop_file,
                    telemetry_jsonl=telemetry_path,
                    safety_thresholds=thresholds,
                    min_free_disk_gb=float(rt.config.get("checkpointing", {}).get("min_free_disk_gb", 5.0)),
                )
            elif family == "rfdetr":
                rf_dir = rt.prepare_dataset_layout("rfdetr")
                res = train_rfdetr(
                    exp_cfg,
                    rf_dir,
                    out_root,
                    ckpt_dir,
                    ds_fp,
                    smoke=smoke,
                    resume_ckpt=resume_ckpt,
                    gradient_checkpointing=True,
                    resolution_override=getattr(args, "imgsz", None),
                )
            elif family == "dfine":
                if args.dfine_repo is None:
                    raise RuntimeError("BLOCKED_PENDING_COMPATIBILITY: --dfine-repo required for D-FINE Large")
                coco_dir = rt.prepare_dataset_layout("coco")
                res = train_dfine(
                    exp_cfg,
                    args.dfine_repo,
                    coco_dir,
                    out_root,
                    ckpt_dir,
                    ds_fp,
                    pretrained_pth=args.pretrained_pth,
                    smoke=smoke,
                    resume_ckpt=resume_ckpt,
                )
            else:
                raise ValueError(f"Unsupported model_family: {family}")

            reg.upsert({"experiment_id": eid, **res})
            rec_mgr.record_outcome(eid, res.get("status", "COMPLETE"), res.get("failure_reason", ""))
            clear_stop_request(stop_file)
            print(json.dumps(res, indent=2))
            return 0
        except KeyboardInterrupt:
            reg.upsert({"experiment_id": eid, "status": "INTERRUPTED", "failure_reason": "KeyboardInterrupt; latest verified checkpoint preserved."})
            rec_mgr.record_outcome(eid, "INTERRUPTED_USER", "KeyboardInterrupt")
            raise
        except Exception as exc:
            msg = str(exc)
            if "BLOCKED_PENDING_COMPATIBILITY" in msg:
                st = "BLOCKED_PENDING_COMPATIBILITY"
            elif "BLOCKED_PENDING_MEMORY" in msg or "BLOCKED_PENDING_COMPUTE" in msg or "out of memory" in msg.lower():
                st = "BLOCKED_PENDING_MEMORY"
            else:
                st = "FAILED"
            reg.upsert({"experiment_id": eid, "status": st, "failure_reason": msg[:500]})
            rec_mgr.record_outcome(eid, st, msg[:300])
            raise


def _cmd_status(rt: LocalWindowsRuntime, args: argparse.Namespace) -> int:
    rt.ensure_directories()
    reg = _open_registry(rt)
    rows = reg.list_all()
    procs = {}
    logs_base = rt.logs_dir()
    if logs_base.is_dir():
        for sub in logs_base.iterdir():
            if sub.is_dir():
                ps = read_process_status(sub, sub.name)
                if ps:
                    procs[sub.name] = ps
    out = {
        "backend": rt.backend_name,
        "telemetry": sample_system_metrics(rt.artifacts_root()),
        "active_or_recent_processes": procs,
        "experiments": [
            {
                "experiment_id": r["experiment_id"],
                "parent_experiment_id": r.get("parent_experiment_id"),
                "architecture": r["model_architecture"],
                "status": r["status"],
                "epochs_completed": r["epochs_completed"],
                "epochs_target": r["epochs_target"],
                "resolution": r["image_resolution"],
                "physical_batch": r["physical_batch_size"],
                "peak_vram_gib": r["peak_gpu_memory_gib"],
                "val_map50_95": r["val_map50_95"],
                "latest_checkpoint": r["latest_checkpoint_path"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ],
    }
    print(json.dumps(out, indent=2))
    return 0


def _cmd_stop(rt: LocalWindowsRuntime, args: argparse.Namespace) -> int:
    eid = args.experiment.upper().strip()
    stop_file = rt.logs_dir(eid) / "STOP.request"
    request_graceful_stop(stop_file, reason=args.reason)
    print(json.dumps({"stop_requested": True, "experiment_id": eid, "stop_file": str(stop_file)}, indent=2))
    return 0


def _cmd_monitor(rt: LocalWindowsRuntime, args: argparse.Namespace) -> int:
    eid = (args.experiment or "EXP-001-LOCAL-CONT").upper().strip()
    snap = sample_system_metrics(rt.artifacts_root())
    ps = read_process_status(rt.logs_dir(eid), eid)
    ckpt_dir = rt.checkpoint_dir(eid)
    latest_meta = json.loads((ckpt_dir / "latest.meta.json").read_text(encoding="utf-8")) if (ckpt_dir / "latest.meta.json").is_file() else None
    results_csv = ckpt_dir / "results.csv"
    tail_lines = results_csv.read_text(encoding="utf-8").splitlines()[-5:] if results_csv.is_file() else []
    out = {
        "experiment_id": eid,
        "telemetry": snap,
        "process": ps,
        "latest_checkpoint_meta": latest_meta,
        "results_csv_tail": tail_lines,
        "tensorboard_command": f"tensorboard --logdir {rt.artifacts_root() / 'experiments'} --port 6006",
    }
    print(json.dumps(out, indent=2))
    return 0


def _cmd_evaluate(rt: LocalWindowsRuntime, args: argparse.Namespace) -> int:
    eid = args.experiment.upper().strip()
    ckpt_dir = rt.checkpoint_dir(eid)
    weights = args.weights or (ckpt_dir / "best.pt")
    if not weights.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {weights}")
    exp_yaml = resolve_experiment_yaml(rt.workspace_root(), eid)
    exp_cfg = yaml.safe_load(exp_yaml.read_text(encoding="utf-8"))
    if exp_cfg["model_family"] != "yolo":
        raise RuntimeError(f"BLOCKED_PENDING_COMPATIBILITY: Automated local val currently supports YOLO checkpoints ({exp_cfg['model_family']} pending env).")
    from ultralytics import YOLO

    from .architectures.yolo_adapter import resolve_yolo_data_yaml

    data_yaml = resolve_yolo_data_yaml(rt.prepare_dataset_layout("yolo"), rt.evaluation_dir() / eid)
    model = YOLO(str(weights))
    metrics = model.val(
        data=str(data_yaml),
        split=args.split,
        imgsz=args.imgsz or int(exp_cfg["training"]["imgsz"]),
        batch=args.batch or 4,
        project=str(rt.evaluation_dir() / eid),
        name=f"ultralytics_{args.split}",
        exist_ok=True,
    )
    rd = dict(getattr(metrics, "results_dict", {}))
    out_path = rt.evaluation_dir() / eid / f"val_metrics_{args.split}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"experiment_id": eid, "weights": str(weights), "split": args.split, "metrics": rd}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(out_path), "metrics": rd}, indent=2))
    return 0


def _cmd_queue(rt: LocalWindowsRuntime, args: argparse.Namespace) -> int:
    eids = [eid for eid, _ in DEFAULT_EXPERIMENT_ORDER] if args.all else [e.strip().upper() for e in args.experiments.split(",")]
    if args.profile_only:
        res = run_sequential_queue(eids, lambda eid: {"exit_code": _cmd_profile(rt, argparse.Namespace(experiment=eid, all=False, max_attempts=8))})
    else:
        res = run_sequential_queue(
            eids,
            lambda eid: {"exit_code": _run_local_train(rt, argparse.Namespace(experiment=eid, smoke=False, detached=False, batch=None, workers=2, imgsz=None, epochs=None, nbs=None, freeze=None, adapt_resume=False, dfine_repo=None, pretrained_pth=None), is_resume=False)},
            stop_on_failure=False,
        )
    print(json.dumps(res, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RoadSense Windows-native local training CLI")
    ap.add_argument("--config", type=Path, default=None, help="Optional path to runtime YAML config")
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor")

    p_imp = sub.add_parser("import-checkpoint")
    p_imp.add_argument("--experiment", default="EXP-001")
    p_imp.add_argument("--continuation-id", default=None)
    p_imp.add_argument("--import-dir", type=Path, default=None)
    p_imp.add_argument("--batch", type=int, default=None)
    p_imp.add_argument("--workers", type=int, default=2)
    p_imp.add_argument("--stage", action="store_true")

    p_prof = sub.add_parser("profile")
    p_prof.add_argument("--experiment", default="EXP-001")
    p_prof.add_argument("--all", action="store_true")
    p_prof.add_argument("--max-attempts", type=int, default=10)

    for cmd_name in ("train", "resume"):
        p = sub.add_parser(cmd_name)
        p.add_argument("--experiment", required=True)
        p.add_argument("--smoke", action="store_true")
        p.add_argument("--detached", action="store_true")
        p.add_argument("--batch", type=int, default=None)
        p.add_argument("--workers", type=int, default=2)
        p.add_argument("--imgsz", type=int, default=None)
        p.add_argument("--epochs", type=int, default=None)
        p.add_argument("--nbs", type=int, default=None)
        p.add_argument("--freeze", type=int, default=None)
        p.add_argument("--adapt-resume", action="store_true")
        p.add_argument("--dfine-repo", type=Path, default=None)
        p.add_argument("--pretrained-pth", type=Path, default=None)

    sub.add_parser("status")

    p_stop = sub.add_parser("stop")
    p_stop.add_argument("--experiment", required=True)
    p_stop.add_argument("--reason", default="User requested graceful stop")

    p_mon = sub.add_parser("monitor")
    p_mon.add_argument("--experiment", default="EXP-001-LOCAL-CONT")

    p_eval = sub.add_parser("evaluate")
    p_eval.add_argument("--experiment", required=True)
    p_eval.add_argument("--weights", type=Path, default=None)
    p_eval.add_argument("--split", default="val", choices=["val", "test"])
    p_eval.add_argument("--imgsz", type=int, default=None)
    p_eval.add_argument("--batch", type=int, default=4)

    p_q = sub.add_parser("queue")
    p_q.add_argument("--all", action="store_true")
    p_q.add_argument("--experiments", default="EXP-001")
    p_q.add_argument("--profile-only", action="store_true")

    args = ap.parse_args(argv)
    rt = LocalWindowsRuntime(config_path=args.config)

    if args.command == "doctor":
        return _cmd_doctor(rt, args)
    if args.command == "import-checkpoint":
        return _cmd_import(rt, args)
    if args.command == "profile":
        return _cmd_profile(rt, args)
    if args.command == "train":
        return _run_local_train(rt, args, is_resume=False)
    if args.command == "resume":
        return _run_local_train(rt, args, is_resume=True)
    if args.command == "status":
        return _cmd_status(rt, args)
    if args.command == "stop":
        return _cmd_stop(rt, args)
    if args.command == "monitor":
        return _cmd_monitor(rt, args)
    if args.command == "evaluate":
        return _cmd_evaluate(rt, args)
    if args.command == "queue":
        return _cmd_queue(rt, args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
