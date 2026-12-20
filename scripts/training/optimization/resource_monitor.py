"""Local laptop resource, VRAM, RAM, disk, and GPU thermal safety monitor.

Does NOT alter GPU clocks, voltages, fans, TDR registry keys, or thermal throttling.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SafetyThresholds:
    gpu_temp_warn_c: float = 80.0
    gpu_temp_stop_c: float = 87.0
    ram_free_warn_gb: float = 1.0
    ram_free_stop_gb: float = 0.4
    disk_free_warn_gb: float = 8.0
    disk_free_stop_gb: float = 3.0
    vram_safety_margin_mib: float = 384.0

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "SafetyThresholds":
        if not data:
            return cls()
        return cls(
            gpu_temp_warn_c=float(data.get("gpu_temp_warn_c", 80.0)),
            gpu_temp_stop_c=float(data.get("gpu_temp_stop_c", 87.0)),
            ram_free_warn_gb=float(data.get("ram_free_warn_gb", 1.0)),
            ram_free_stop_gb=float(data.get("ram_free_stop_gb", 0.4)),
            disk_free_warn_gb=float(data.get("disk_free_warn_gb", 8.0)),
            disk_free_stop_gb=float(data.get("disk_free_stop_gb", 3.0)),
            vram_safety_margin_mib=float(data.get("vram_safety_margin_mib", 384.0)),
        )


def sample_gpu_metrics() -> dict[str, float | None]:
    """Query live GPU stats via nvidia-smi without disrupting CUDA contexts."""
    out: dict[str, float | None] = {
        "gpu_temp_c": None,
        "gpu_util_pct": None,
        "vram_used_mib": None,
        "vram_total_mib": None,
        "vram_free_mib": None,
        "power_draw_w": None,
    }
    if not shutil.which("nvidia-smi"):
        return out
    try:
        r = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total,memory.free,power.draw",
                "--format=csv,noheader,nounits",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
            check=False,
        )
        if r.returncode != 0 or not r.stdout.strip():
            return out
        parts = [p.strip() for p in r.stdout.strip().splitlines()[0].split(",")]
        if len(parts) < 6:
            return out

        def _f(v: str) -> float | None:
            v = v.replace("[N/A]", "").replace("N/A", "").strip()
            try:
                return float(v) if v else None
            except ValueError:
                return None

        out["gpu_temp_c"] = _f(parts[0])
        out["gpu_util_pct"] = _f(parts[1])
        out["vram_used_mib"] = _f(parts[2])
        out["vram_total_mib"] = _f(parts[3])
        out["vram_free_mib"] = _f(parts[4])
        out["power_draw_w"] = _f(parts[5])
    except Exception:
        pass
    return out


def sample_system_metrics(disk_path: Path | None = None) -> dict[str, Any]:
    """Capture a single telemetry snapshot (GPU, CPU, RAM, disk)."""
    gpu = sample_gpu_metrics()
    cpu_pct = None
    ram_total_gb = None
    ram_avail_gb = None
    ram_used_gb = None
    try:
        import psutil

        vm = psutil.virtual_memory()
        ram_total_gb = round(vm.total / (1024**3), 2)
        ram_avail_gb = round(vm.available / (1024**3), 2)
        ram_used_gb = round((vm.total - vm.available) / (1024**3), 2)
        cpu_pct = round(psutil.cpu_percent(interval=None), 1)
    except ImportError:
        pass
    target = disk_path if (disk_path and disk_path.exists()) else Path.cwd()
    disk_free_gb = round(shutil.disk_usage(target).free / (1024**3), 2)
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cpu_util_pct": cpu_pct,
        "ram_total_gb": ram_total_gb,
        "ram_used_gb": ram_used_gb,
        "ram_avail_gb": ram_avail_gb,
        "disk_free_gb": disk_free_gb,
        **gpu,
        "note": "GPU temperature alone does not guarantee complete laptop VRM/CPU thermal safety.",
    }


def evaluate_safety(snapshot: dict[str, Any], thresholds: SafetyThresholds) -> tuple[str, list[str]]:
    """Classify snapshot as OK | WARN | STOP with human-readable reasons."""
    warns: list[str] = []
    stops: list[str] = []

    temp = snapshot.get("gpu_temp_c")
    if temp is not None:
        if temp >= thresholds.gpu_temp_stop_c:
            stops.append(f"GPU temperature {temp:.0f}C >= stop threshold {thresholds.gpu_temp_stop_c:.0f}C")
        elif temp >= thresholds.gpu_temp_warn_c:
            warns.append(f"GPU temperature {temp:.0f}C >= warn threshold {thresholds.gpu_temp_warn_c:.0f}C")

    ram_free = snapshot.get("ram_avail_gb")
    if ram_free is not None:
        if ram_free <= thresholds.ram_free_stop_gb:
            stops.append(f"Free system RAM {ram_free:.2f} GiB <= stop threshold {thresholds.ram_free_stop_gb:.2f} GiB")
        elif ram_free <= thresholds.ram_free_warn_gb:
            warns.append(f"Free system RAM {ram_free:.2f} GiB <= warn threshold {thresholds.ram_free_warn_gb:.2f} GiB")

    disk_free = snapshot.get("disk_free_gb")
    if disk_free is not None:
        if disk_free <= thresholds.disk_free_stop_gb:
            stops.append(f"Free disk {disk_free:.2f} GiB <= stop threshold {thresholds.disk_free_stop_gb:.2f} GiB")
        elif disk_free <= thresholds.disk_free_warn_gb:
            warns.append(f"Free disk {disk_free:.2f} GiB <= warn threshold {thresholds.disk_free_warn_gb:.2f} GiB")

    if stops:
        return "STOP", stops + warns
    if warns:
        return "WARN", warns
    return "OK", []


def append_telemetry_jsonl(path: Path, snapshot: dict[str, Any], level: str = "OK", messages: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {**snapshot, "safety_level": level, "messages": messages or []}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
