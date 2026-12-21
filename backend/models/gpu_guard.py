"""Non-invasive GPU VRAM and competing-training workload guard.

Reads nvidia-smi and psutil only. NEVER modifies, signals, or terminates any
external process (such as active EXP-002 training).
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class GpuSnapshot:
    available: bool
    name: str | None
    total_mib: int | None
    used_mib: int | None
    free_mib: int | None
    competing_training_pids: tuple[int, ...]
    error: str | None = None


def inspect_gpu() -> GpuSnapshot:
    """Query GPU memory and detect running RoadSense training processes safely."""
    competing: list[int] = []
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if "python" not in name:
                continue
            cmdline = " ".join(proc.info.get("cmdline") or ())
            if "scripts.training.local" in cmdline or "scripts/training/local" in cmdline:
                if " train " in f" {cmdline} ":
                    competing.append(int(proc.info["pid"]))
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    smi = shutil.which("nvidia-smi")
    if not smi:
        return GpuSnapshot(
            available=False,
            name=None,
            total_mib=None,
            used_mib=None,
            free_mib=None,
            competing_training_pids=tuple(sorted(competing)),
            error="nvidia-smi not available",
        )

    try:
        proc_out = subprocess.run(
            [
                smi,
                "--query-gpu=name,memory.total,memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        line = proc_out.stdout.strip().splitlines()[0]
        parts = [p.strip() for p in line.split(",")]
        return GpuSnapshot(
            available=True,
            name=parts[0],
            total_mib=int(float(parts[1])),
            used_mib=int(float(parts[2])),
            free_mib=int(float(parts[3])),
            competing_training_pids=tuple(sorted(competing)),
        )
    except Exception as exc:
        return GpuSnapshot(
            available=False,
            name=None,
            total_mib=None,
            used_mib=None,
            free_mib=None,
            competing_training_pids=tuple(sorted(competing)),
            error=f"nvidia-smi query failed: {type(exc).__name__}",
        )


def select_inference_device(
    requested: str,
    allow_cpu_fallback: bool,
    min_free_vram_mib: int,
    torch_cuda_available: bool,
) -> tuple[str | None, str, str | None]:
    """Choose execution device safely without colliding with active training.

    Returns: (torch_device_or_None, execution_mode, status_reason)
    """
    req = requested.strip().lower()
    if req == "cpu":
        return "cpu", "cpu", "CPU execution explicitly configured"

    snap = inspect_gpu()
    if snap.competing_training_pids:
        reason = (
            f"GPU reserved by active training process (VRAM free: "
            f"{snap.free_mib if snap.free_mib is not None else 'unknown'} MiB)"
        )
        if req == "cuda" or req == "0":
            return None, "unavailable", reason
        if allow_cpu_fallback:
            return "cpu", "cpu", f"{reason}; running on CPU to preserve training"
        return None, "unavailable", reason

    if not torch_cuda_available or not snap.available or snap.free_mib is None:
        if allow_cpu_fallback and req != "cuda":
            return "cpu", "cpu", "CUDA unavailable; running on CPU"
        return None, "unavailable", "CUDA unavailable"

    if snap.free_mib < min_free_vram_mib:
        reason = f"Insufficient free VRAM ({snap.free_mib} MiB < {min_free_vram_mib} MiB)"
        if req == "cuda" or not allow_cpu_fallback:
            return None, "unavailable", reason
        return "cpu", "cpu", f"{reason}; running on CPU"

    return "0", "gpu", f"GPU ready ({snap.free_mib} MiB free)"
