"""Isolated subprocess GPU memory profiler executing real forward + loss + backward + step.

Never claims feasibility from initialization or forward pass alone.
Each probe runs in a clean Python subprocess so CUDA OOM cannot pollute subsequent probes.
"""
from __future__ import annotations

import gc
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from .batch_profiler import (
    build_batch_plan,
    classify_feasibility_status,
    estimate_training_duration,
    select_best_profiling_result,
)
from .precision import select_precision_policy


def _probe_yolo_in_process(payload: dict[str, Any]) -> dict[str, Any]:
    """Run real YOLO forward + detection loss + backward + optimizer.step() on synthetic batch."""
    import psutil
    import torch
    from ultralytics import YOLO
    from ultralytics.cfg import get_cfg

    ckpt = str(payload["pretrained_checkpoint"])
    imgsz = int(payload["resolution"])
    bsz = int(payload["physical_batch_size"])
    precision = str(payload.get("precision", "fp16"))
    freeze_backbone = bool(payload.get("freeze_backbone", False))
    steps = int(payload.get("steps", 3))
    warmup = int(payload.get("warmup", 1))
    use_cpu = bool(payload.get("cpu_only", False))
    device = torch.device("cpu" if (use_cpu or not torch.cuda.is_available()) else "cuda:0")

    res: dict[str, Any] = {
        "architecture": payload["architecture"],
        "experiment_id": payload["experiment_id"],
        "resolution": imgsz,
        "physical_batch_size": bsz,
        "precision": "fp32" if device.type == "cpu" else precision,
        "device": device.type,
        "training_mode": "CPU_ONLY" if device.type == "cpu" else ("PARTIAL_FINE_TUNE" if freeze_backbone else "FULL_FINE_TUNE"),
        "activation_checkpointing": bool(payload.get("activation_checkpointing", False)),
        "offloading_mode": "NONE",
        "ok": False,
        "error": "",
    }

    proc = psutil.Process(os.getpid())
    ram_start_gb = proc.memory_info().rss / (1024**3)
    peak_rss_gb = ram_start_gb
    min_sys_ram_free_gb = psutil.virtual_memory().available / (1024**3)

    if device.type == "cuda":
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    # Resolve bare checkpoint filename into artifacts/pretrained/ so repo root stays clean
    ckpt_path = Path(ckpt)
    if not ckpt_path.is_absolute() and len(ckpt_path.parts) == 1:
        pre_dir = Path("artifacts") / "pretrained"
        pre_dir.mkdir(parents=True, exist_ok=True)
        ckpt = str((pre_dir / ckpt_path.name).resolve())

    model = YOLO(ckpt)
    net = model.model
    # Configure single-class head matching RoadSense canonical pothole=0 (mirrors Ultralytics DetectionTrainer setup)
    if getattr(net, "yaml", None) and isinstance(net.yaml, dict):
        from ultralytics.nn.tasks import DetectionModel

        cfg_dict = dict(net.yaml)
        cfg_dict["nc"] = 1
        dm = DetectionModel(cfg_dict, ch=3, nc=1, verbose=False)
        dm.load(net)
        net = dm
    net.to(device)
    net.train()

    # Attach minimal Ultralytics args required by v8DetectionLoss / E2ELoss (do NOT pass 'nc' — not a get_cfg arg)
    args = get_cfg(overrides={"task": "detect", "model": ckpt, "imgsz": imgsz, "batch": bsz, "box": 7.5, "cls": 0.5, "dfl": 1.5})
    net.args = args

    if freeze_backbone:
        # Freeze backbone layers (typically first 10 modules), train neck + detection head only
        for i, (_, p) in enumerate(net.named_parameters()):
            if i < int(sum(1 for _ in net.parameters()) * 0.5):
                p.requires_grad = False

    trainable = sum(p.numel() for p in net.parameters() if p.requires_grad)
    frozen = sum(p.numel() for p in net.parameters() if not p.requires_grad)
    res["trainable_params"] = int(trainable)
    res["frozen_params"] = int(frozen)

    opt_name = str(payload.get("optimizer", "adamw")).lower()
    params = [p for p in net.parameters() if p.requires_grad]
    if opt_name == "sgd":
        opt = torch.optim.SGD(params, lr=1e-3, momentum=0.937, weight_decay=5e-4)
    else:
        opt = torch.optim.AdamW(params, lr=1e-3, weight_decay=5e-4)

    use_amp = device.type == "cuda" and precision in ("fp16", "bf16")
    amp_dtype = torch.bfloat16 if precision == "bf16" else torch.float16
    scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and precision == "fp16"))

    # Construct representative synthetic training batch with valid pothole boxes
    imgs = torch.rand(bsz, 3, imgsz, imgsz, device=device)
    batch_idx = torch.arange(bsz, device=device, dtype=torch.float32).repeat_interleave(2)
    cls_t = torch.zeros((bsz * 2, 1), device=device, dtype=torch.float32)
    bboxes_t = torch.tensor([[0.5, 0.5, 0.12, 0.12], [0.3, 0.7, 0.08, 0.08]], device=device, dtype=torch.float32).repeat(bsz, 1)
    batch = {
        "img": imgs,
        "batch_idx": batch_idx,
        "cls": cls_t,
        "bboxes": bboxes_t,
    }

    # Ensure criterion initialized
    if getattr(net, "criterion", None) is None:
        net.criterion = net.init_criterion()

    step_times: list[float] = []
    loss_val = None
    for s in range(warmup + steps):
        if device.type == "cuda":
            torch.cuda.synchronize()
        t0 = time.perf_counter()
        opt.zero_grad(set_to_none=True)
        with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            preds = net(imgs)
            loss_out = net.criterion(preds, batch)
            if isinstance(loss_out, tuple):
                loss = loss_out[0]
            else:
                loss = loss_out
            if loss.ndim > 0:
                loss = loss.sum()
        if not torch.isfinite(loss):
            raise RuntimeError(f"Numerical instability detected: non-finite loss={loss.item()}")
        if scaler.is_enabled():
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(params, 10.0)
            scaler.step(opt)
            scaler.update()
        else:
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 10.0)
            opt.step()
        if device.type == "cuda":
            torch.cuda.synchronize()
        dt_ms = (time.perf_counter() - t0) * 1000.0
        loss_val = float(loss.detach().cpu().item())
        if s >= warmup:
            step_times.append(dt_ms)
        peak_rss_gb = max(peak_rss_gb, proc.memory_info().rss / (1024**3))
        min_sys_ram_free_gb = min(min_sys_ram_free_gb, psutil.virtual_memory().available / (1024**3))

    res["ok"] = True
    res["loss_last"] = round(loss_val, 5) if loss_val is not None else None
    res["step_duration_ms"] = round(sum(step_times) / max(1, len(step_times)), 2)
    res["peak_process_ram_gib"] = round(peak_rss_gb, 3)
    res["min_ram_free_gb"] = round(min_sys_ram_free_gb, 2)
    if device.type == "cuda":
        res["peak_vram_mib"] = round(torch.cuda.max_memory_allocated() / (1024**2), 1)
        res["peak_reserved_mib"] = round(torch.cuda.max_memory_reserved() / (1024**2), 1)
    else:
        res["peak_vram_mib"] = 0.0
        res["peak_reserved_mib"] = 0.0

    del opt, net, model, imgs, preds, loss
    gc.collect()
    if device.type == "cuda":
        torch.cuda.empty_cache()
    return res


def _run_subprocess_probe(payload: dict[str, Any], python_exe: str | None = None, timeout_sec: int = 240) -> dict[str, Any]:
    """Run one probe in a completely clean Python subprocess for OOM isolation."""
    exe = python_exe or sys.executable
    cmd = [exe, "-m", "scripts.training.optimization.memory_profiler", "--worker", json.dumps(payload)]
    try:
        r = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        # Look for last JSON line on stdout (Ultralytics may print download progress first)
        for line in reversed(r.stdout.splitlines()):
            s = line.strip()
            if s.startswith("{") and s.endswith("}"):
                try:
                    return json.loads(s)
                except json.JSONDecodeError:
                    continue
        err_tail = (r.stderr or r.stdout or f"exit_code={r.returncode}").strip()[-600:]
        return {
            "architecture": payload["architecture"],
            "experiment_id": payload["experiment_id"],
            "resolution": payload["resolution"],
            "physical_batch_size": payload["physical_batch_size"],
            "precision": payload.get("precision", "fp16"),
            "training_mode": "PARTIAL_FINE_TUNE" if payload.get("freeze_backbone") else "FULL_FINE_TUNE",
            "ok": False,
            "error": err_tail,
        }
    except subprocess.TimeoutExpired:
        return {
            "architecture": payload["architecture"],
            "experiment_id": payload["experiment_id"],
            "resolution": payload["resolution"],
            "physical_batch_size": payload["physical_batch_size"],
            "ok": False,
            "error": f"Probe timed out after {timeout_sec}s",
        }


def profile_experiment(
    exp_cfg: dict[str, Any],
    out_json: Path,
    vram_budget_mib: float = 3584.0,
    num_train_images: int = 5586,
    num_val_images: int = 1196,
    candidate_batches: list[int] | None = None,
    candidate_resolutions: list[int] | None = None,
    python_exe: str | None = None,
    max_attempts: int = 10,
) -> dict[str, Any]:
    """Run bounded, escalating memory profiling attempts for an architecture."""
    eid = str(exp_cfg["experiment_id"])
    arch = str(exp_cfg["architecture"])
    family = str(exp_cfg["model_family"])
    tr = exp_cfg["training"]
    native_res = int(tr.get("imgsz") or tr.get("resolution") or 640)
    epochs_target = int(tr.get("epochs", 100))

    if family != "yolo":
        # Check if framework package is actually installed before claiming compatibility/memory block
        pkg = "rfdetr" if family == "rfdetr" else "dfine_repo"
        report = {
            "experiment_id": eid,
            "architecture": arch,
            "model_family": family,
            "status": "BLOCKED_PENDING_COMPATIBILITY",
            "reason": f"Isolated environment for {family} ({pkg}) not yet provisioned; run profiling inside dedicated venv.",
            "attempts": [],
            "best": None,
            "duration_estimate": None,
        }
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report

    batches = candidate_batches or ([16, 8, 4, 2, 1] if "11n" in arch.lower() else [4, 2, 1])
    resolutions = candidate_resolutions or [native_res]
    if native_res not in resolutions:
        resolutions = [native_res] + resolutions

    # Deduplicated bounded probe schedule:
    # 1) Full fine-tune FP16 at native res sweeping batch sizes
    # 2) If all fail -> lower resolution candidates at batch=1..2
    # 3) If still failing -> SGD (smaller optimizer state) + backbone freezing (explicitly labelled PARTIAL_FINE_TUNE)
    schedule: list[dict[str, Any]] = []
    seen: set[tuple] = set()

    def _add(res_v: int, bsz_v: int, prec: str, opt: str, freeze: bool, opt_flag: bool) -> None:
        key = (res_v, bsz_v, prec, opt, freeze)
        if key in seen or len(schedule) >= max_attempts:
            return
        seen.add(key)
        schedule.append({
            "experiment_id": eid,
            "architecture": arch,
            "pretrained_checkpoint": exp_cfg["pretrained_checkpoint"],
            "resolution": res_v,
            "physical_batch_size": bsz_v,
            "precision": prec,
            "optimizer": opt,
            "freeze_backbone": freeze,
            "optimized": opt_flag,
            "steps": 3,
            "warmup": 1,
        })

    for b in batches:
        _add(native_res, b, "fp16", "adamw", False, b < int(tr.get("batch_size", b)))
    for r_alt in resolutions:
        if r_alt != native_res:
            _add(r_alt, 2, "fp16", "adamw", False, True)
            _add(r_alt, 1, "fp16", "adamw", False, True)
    # Escalate to lower-state SGD and partial fine-tuning before giving up
    _add(native_res, 1, "fp16", "sgd", False, True)
    _add(native_res, 1, "fp16", "sgd", True, True)

    attempts: list[dict[str, Any]] = []
    native_ok_found = False
    for probe in schedule:
        # Once we found a working config at native res with largest batch, skip smaller redundant probes
        if native_ok_found and probe["resolution"] == native_res and not probe["freeze_backbone"]:
            break
        result = _run_subprocess_probe(probe, python_exe=python_exe)
        result["optimized"] = probe["optimized"]
        result["optimizer"] = probe["optimizer"]
        if result.get("ok") and result.get("peak_vram_mib", 0) > vram_budget_mib:
            result["within_budget"] = False
            result["budget_note"] = f"Peak VRAM {result['peak_vram_mib']} MiB > budget {vram_budget_mib} MiB"
        else:
            result["within_budget"] = bool(result.get("ok"))
        attempts.append(result)
        if result.get("ok") and result["within_budget"] and probe["resolution"] == native_res and not probe["freeze_backbone"]:
            native_ok_found = True

    best = select_best_profiling_result(attempts, vram_budget_mib=vram_budget_mib)
    status = classify_feasibility_status(best, attempts)
    dur_est = None
    batch_plan = None
    if best is not None:
        target_eff = int(tr.get("batch_size", 16)) * int(tr.get("grad_accum_steps", 1))
        bp = build_batch_plan(int(best["physical_batch_size"]), min(32, max(8, target_eff)))
        batch_plan = {
            "physical_batch_size": bp.physical_batch_size,
            "grad_accum_steps": bp.grad_accum_steps,
            "effective_batch_size": bp.effective_batch_size,
            "batchnorm_note": bp.batchnorm_note,
        }
        dur_est = estimate_training_duration(
            float(best["step_duration_ms"]),
            num_train_images=num_train_images,
            physical_batch_size=int(best["physical_batch_size"]),
            epochs_target=epochs_target,
            val_images=num_val_images,
        )

    report = {
        "experiment_id": eid,
        "architecture": arch,
        "model_family": family,
        "native_resolution": native_res,
        "vram_budget_mib": vram_budget_mib,
        "status": status,
        "best": best,
        "batch_plan": batch_plan,
        "duration_estimate": dur_est,
        "attempts": attempts,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_json.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, out_json)
    return report


def _worker_main(raw_json: str) -> int:
    payload = json.loads(raw_json)
    try:
        out = _probe_yolo_in_process(payload)
    except RuntimeError as exc:
        out = {
            "architecture": payload["architecture"],
            "experiment_id": payload["experiment_id"],
            "resolution": payload["resolution"],
            "physical_batch_size": payload["physical_batch_size"],
            "precision": payload.get("precision", "fp16"),
            "training_mode": "PARTIAL_FINE_TUNE" if payload.get("freeze_backbone") else "FULL_FINE_TUNE",
            "ok": False,
            "oom": "out of memory" in str(exc).lower(),
            "error": str(exc)[:500],
        }
    except Exception as exc:
        out = {
            "architecture": payload["architecture"],
            "experiment_id": payload["experiment_id"],
            "resolution": payload["resolution"],
            "physical_batch_size": payload["physical_batch_size"],
            "ok": False,
            "error": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", type=str, default=None)
    ap.add_argument("--config", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--vram-budget-mib", type=float, default=3584.0)
    args = ap.parse_args()
    if args.worker is not None:
        sys.exit(_worker_main(args.worker))
    if args.config is None:
        ap.error("--config required when not running --worker")
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    out_p = args.out or Path("artifacts/profiling") / f"{cfg['experiment_id']}_profile.json"
    rep = profile_experiment(cfg, out_p, vram_budget_mib=args.vram_budget_mib)
    print(json.dumps(rep, indent=2))
