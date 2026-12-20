"""Candidate batch-size, effective-batch-size, and gradient-accumulation planning."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BatchPlan:
    physical_batch_size: int
    grad_accum_steps: int
    effective_batch_size: int
    batchnorm_note: str


def build_batch_plan(physical_batch: int, target_effective_batch: int = 32) -> BatchPlan:
    """Compute exact integer gradient accumulation steps toward target effective batch size."""
    p = max(1, int(physical_batch))
    t = max(p, int(target_effective_batch))
    accum = max(1, (t + p - 1) // p)
    eff = p * accum
    bn_note = (
        "Exact batch match (no BatchNorm divergence from accumulation)."
        if accum == 1
        else (
            f"Physical batch={p} accumulated x{accum} (effective={eff}). "
            f"NOTE: BatchNorm running stats still see physical batch={p}, not {eff}; LayerNorm transformers are unaffected."
        )
    )
    return BatchPlan(physical_batch_size=p, grad_accum_steps=accum, effective_batch_size=eff, batchnorm_note=bn_note)


def select_best_profiling_result(
    attempts: list[dict[str, Any]],
    vram_budget_mib: float,
    ram_free_floor_gb: float = 0.8,
) -> dict[str, Any] | None:
    """Pick the highest-fidelity feasible configuration preserving full-network fine-tuning first.

    Ranking priority:
    1. FULL_FINE_TUNE > PARTIAL_FINE_TUNE > CPU_OFFLOAD > CPU_ONLY
    2. Higher resolution (better small-pothole recall)
    3. Larger physical batch size (better BatchNorm & GPU throughput)
    4. Faster measured step duration
    """
    mode_rank = {
        "FULL_FINE_TUNE": 4,
        "FULL_FINE_TUNE_CKPT": 3,
        "PARTIAL_FINE_TUNE": 2,
        "CPU_OFFLOAD": 1,
        "CPU_ONLY": 0,
    }
    feasible = []
    for a in attempts:
        if not a.get("ok"):
            continue
        peak_vram = a.get("peak_vram_mib")
        if a.get("device") != "cpu" and peak_vram is not None and peak_vram > vram_budget_mib:
            continue
        ram_min_free = a.get("min_ram_free_gb")
        if ram_min_free is not None and ram_min_free < ram_free_floor_gb:
            continue
        feasible.append(a)
    if not feasible:
        return None
    feasible.sort(
        key=lambda x: (
            mode_rank.get(str(x.get("training_mode", "FULL_FINE_TUNE")), 0),
            int(x.get("resolution", 0)),
            int(x.get("physical_batch_size", 0)),
            -float(x.get("step_duration_ms", 1e9)),
        ),
        reverse=True,
    )
    return feasible[0]


def classify_feasibility_status(best: dict[str, Any] | None, all_attempts: list[dict[str, Any]]) -> str:
    """Map profiling attempts to the mandatory RoadSense feasibility status enum."""
    if best is None:
        errs = " ".join(str(a.get("error", "")).lower() for a in all_attempts)
        if any(k in errs for k in ("missing", "modulenotfound", "unavailable", "no module", "not installed", "syntaxerror", "typeerror", "attributeerror")):
            return "BLOCKED_PENDING_COMPATIBILITY"
        if "disk" in errs or "space" in errs:
            return "BLOCKED_PENDING_STORAGE"
        return "BLOCKED_PENDING_MEMORY"
    mode = str(best.get("training_mode", "FULL_FINE_TUNE"))
    if mode == "CPU_ONLY":
        return "TRAINABLE_CPU_ONLY"
    if mode == "CPU_OFFLOAD":
        return "TRAINABLE_CPU_OFFLOAD"
    if mode == "PARTIAL_FINE_TUNE":
        return "TRAINABLE_PARTIAL_FINE_TUNING"
    if best.get("optimized"):
        return "TRAINABLE_OPTIMIZED"
    return "TRAINABLE_NATIVE"


def estimate_training_duration(
    step_duration_ms: float,
    num_train_images: int,
    physical_batch_size: int,
    epochs_target: int,
    val_images: int = 1196,
    checkpoint_overhead_sec: float = 2.0,
) -> dict[str, Any]:
    """Estimate epoch and full-run wall-clock duration from measured forward+backward+step time."""
    import math

    batches_per_epoch = math.ceil(num_train_images / max(1, physical_batch_size))
    train_sec_per_epoch = (step_duration_ms / 1000.0) * batches_per_epoch
    # Validation is forward-only; approximate ~0.35x of a training step per batch
    val_batches = math.ceil(val_images / max(1, physical_batch_size))
    val_sec_per_epoch = (step_duration_ms / 1000.0) * 0.35 * val_batches
    total_epoch_sec = train_sec_per_epoch + val_sec_per_epoch + checkpoint_overhead_sec
    total_sec = total_epoch_sec * epochs_target
    total_hours = total_sec / 3600.0
    if total_hours <= 12:
        band = "PRACTICALLY_FEASIBLE"
    elif total_hours <= 72:
        band = "TECHNICALLY_FEASIBLE_SLOW"
    elif total_hours <= 336:
        band = "EXTREMELY_SLOW_EXECUTABLE"
    else:
        band = "MULTI_WEEK_IMPRACTICAL"
    return {
        "batches_per_epoch": batches_per_epoch,
        "step_duration_ms": round(step_duration_ms, 2),
        "train_sec_per_epoch": round(train_sec_per_epoch, 2),
        "val_sec_per_epoch": round(val_sec_per_epoch, 2),
        "checkpoint_overhead_sec": round(checkpoint_overhead_sec, 2),
        "estimated_epoch_sec": round(total_epoch_sec, 2),
        "estimated_total_hours": round(total_hours, 2),
        "feasibility_band": band,
    }
