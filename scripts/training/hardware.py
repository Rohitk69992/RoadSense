"""Dynamic Windows/CUDA hardware and software capability detection.

Never hardcodes GPU, CPU, RAM, or disk specifications. Clearly separates
dedicated GPU VRAM from Windows WDDM shared system GPU memory.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _run_cmd(args: list[str], timeout: int = 15) -> tuple[int, str]:
    try:
        r = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False,
        )
        return r.returncode, r.stdout.strip()
    except Exception:
        return 1, ""


def _parse_float(val: str) -> float | None:
    s = val.strip().replace("[N/A]", "").replace("N/A", "").replace("MiB", "").replace("W", "").replace("%", "").strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _query_nvidia_smi() -> dict[str, Any]:
    out: dict[str, Any] = {"available": False, "gpus": [], "processes": []}
    if not shutil.which("nvidia-smi"):
        return out
    rc, text = _run_cmd([
        "nvidia-smi",
        "--query-gpu=index,name,driver_version,compute_cap,memory.total,memory.used,memory.free,power.limit,power.max_limit,power.draw,temperature.gpu,utilization.gpu,pstate",
        "--format=csv,noheader,nounits",
    ])
    if rc != 0 or not text:
        return out
    out["available"] = True
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 13:
            continue
        out["gpus"].append({
            "index": int(parts[0]) if parts[0].isdigit() else 0,
            "name": parts[1],
            "driver_version": parts[2],
            "compute_capability": parts[3],
            "dedicated_memory_total_mib": _parse_float(parts[4]),
            "dedicated_memory_used_mib": _parse_float(parts[5]),
            "dedicated_memory_free_mib": _parse_float(parts[6]),
            "power_limit_w": _parse_float(parts[7]),
            "power_max_limit_w": _parse_float(parts[8]),
            "power_draw_w": _parse_float(parts[9]),
            "temperature_c": _parse_float(parts[10]),
            "utilization_gpu_pct": _parse_float(parts[11]),
            "pstate": parts[12],
        })
    rc_p, proc_text = _run_cmd([
        "nvidia-smi",
        "--query-compute-apps=pid,process_name,used_memory",
        "--format=csv,noheader,nounits",
    ])
    if rc_p == 0 and proc_text:
        for line in proc_text.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                out["processes"].append({
                    "pid": parts[0],
                    "process_name": parts[1],
                    "used_memory_mib": _parse_float(parts[2]),
                })
    return out


def _query_windows_details() -> dict[str, Any]:
    details: dict[str, Any] = {
        "os_caption": platform.platform(),
        "os_version": platform.version(),
        "os_architecture": platform.machine(),
        "cpu_model": platform.processor() or "UNKNOWN",
        "cpu_physical_cores": None,
        "cpu_logical_threads": os.cpu_count() or 1,
        "virtual_memory_total_gb": None,
        "virtual_memory_free_gb": None,
        "display_adapters": [],
        "shared_gpu_memory_note": (
            "Windows WDDM shared GPU memory is pageable host RAM, NOT dedicated VRAM. "
            "Training performance collapses sharply if allocations spill into shared memory."
        ),
        "shared_gpu_memory_gb_estimate": None,
    }
    if os.name != "nt":
        return details
    ps_script = (
        "$os=Get-CimInstance Win32_OperatingSystem;"
        "$cpu=Get-CimInstance Win32_Processor | Select-Object -First 1;"
        "$gpus=@(Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,AdapterRAM);"
        "@{os_caption=$os.Caption;os_version=$os.Version;os_arch=$os.OSArchitecture;"
        "virt_total=[math]::Round($os.TotalVirtualMemorySize/1MB,2);"
        "virt_free=[math]::Round($os.FreeVirtualMemory/1MB,2);"
        "ram_total=[math]::Round($os.TotalVisibleMemorySize/1MB,2);"
        "ram_free=[math]::Round($os.FreePhysicalMemory/1MB,2);"
        "cpu_name=$cpu.Name.Trim();cpu_cores=$cpu.NumberOfCores;cpu_threads=$cpu.NumberOfLogicalProcessors;"
        "gpus=$gpus} | ConvertTo-Json -Depth 4 -Compress"
    )
    rc, raw = _run_cmd(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script], timeout=20)
    if rc == 0 and raw:
        try:
            data = json.loads(raw)
            details["os_caption"] = data.get("os_caption") or details["os_caption"]
            details["os_version"] = data.get("os_version") or details["os_version"]
            details["os_architecture"] = data.get("os_arch") or details["os_architecture"]
            details["cpu_model"] = data.get("cpu_name") or details["cpu_model"]
            details["cpu_physical_cores"] = data.get("cpu_cores")
            details["cpu_logical_threads"] = data.get("cpu_threads") or details["cpu_logical_threads"]
            details["virtual_memory_total_gb"] = data.get("virt_total")
            details["virtual_memory_free_gb"] = data.get("virt_free")
            if data.get("ram_total"):
                details["shared_gpu_memory_gb_estimate"] = round(float(data["ram_total"]) / 2.0, 2)
            gpus = data.get("gpus") or []
            if isinstance(gpus, dict):
                gpus = [gpus]
            details["display_adapters"] = gpus
        except Exception:
            pass
    return details


def _discover_python_envs(repo_root: Path) -> dict[str, Any]:
    installs: list[str] = []
    if shutil.which("py"):
        rc, out = _run_cmd(["py", "--list-paths"], timeout=10)
        if rc == 0 and out:
            installs = [ln.strip() for ln in out.splitlines() if ln.strip()]
    venvs: list[str] = []
    for p in sorted(repo_root.iterdir()) if repo_root.is_dir() else []:
        if p.is_dir() and (p.name.startswith(".venv") or p.name in ("venv", "env")):
            py_bin = p / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            if py_bin.is_file():
                venvs.append(str(p.relative_to(repo_root)))
    return {
        "current_executable": sys.executable,
        "current_version": platform.python_version(),
        "py_launcher_installs": installs,
        "repo_virtual_environments": venvs,
        "uv_available": bool(shutil.which("uv")),
    }


def _probe_torch_capabilities() -> dict[str, Any]:
    info: dict[str, Any] = {
        "torch_installed": False,
        "torch_version": None,
        "torch_cuda_build": None,
        "cudnn_version": None,
        "cuda_available": False,
        "device_name": None,
        "dedicated_vram_gib": None,
        "compute_capability": None,
        "fp16_supported": False,
        "bf16_supported": False,
        "native_bf16_tensor_cores": False,
        "tf32_supported": False,
        "preferred_amp_dtype": "fp32",
        "cuda_op_smoke": None,
    }
    try:
        import torch

        info["torch_installed"] = True
        info["torch_version"] = torch.__version__
        info["torch_cuda_build"] = torch.version.cuda
        info["cudnn_version"] = torch.backends.cudnn.version() if torch.backends.cudnn.is_available() else None
        info["cuda_available"] = bool(torch.cuda.is_available())
        if info["cuda_available"]:
            props = torch.cuda.get_device_properties(0)
            info["device_name"] = props.name
            info["dedicated_vram_gib"] = round(props.total_memory / (1024**3), 3)
            info["compute_capability"] = f"{props.major}.{props.minor}"
            info["fp16_supported"] = True
            info["native_bf16_tensor_cores"] = props.major >= 8
            info["tf32_supported"] = props.major >= 8
            try:
                info["bf16_supported"] = bool(torch.cuda.is_bf16_supported())
            except Exception:
                info["bf16_supported"] = props.major >= 8
            # Safe AMP default: FP16 avoids BF16 dynamic-range quirks on small-batch YOLOs/4GB VRAM
            info["preferred_amp_dtype"] = "fp16"
    except ImportError:
        pass
    return info


def detect_hardware_capabilities(repo_root: Path | None = None) -> dict[str, Any]:
    """Return a complete, machine-readable hardware & software capability report."""
    root = (repo_root or Path.cwd()).resolve()
    win = _query_windows_details()
    nvsmi = _query_nvidia_smi()
    torch_info = _probe_torch_capabilities()

    ram_total_gb = None
    ram_available_gb = None
    ram_percent = None
    try:
        import psutil

        vm = psutil.virtual_memory()
        ram_total_gb = round(vm.total / (1024**3), 2)
        ram_available_gb = round(vm.available / (1024**3), 2)
        ram_percent = round(vm.percent, 1)
        if win["cpu_physical_cores"] is None:
            win["cpu_physical_cores"] = psutil.cpu_count(logical=False)
        if win["virtual_memory_total_gb"] is None:
            sw = psutil.swap_memory()
            win["virtual_memory_total_gb"] = round((vm.total + sw.total) / (1024**3), 2)
            win["virtual_memory_free_gb"] = round((vm.available + sw.free) / (1024**3), 2)
    except ImportError:
        pass

    du = shutil.disk_usage(root)
    primary_gpu = nvsmi["gpus"][0] if nvsmi["gpus"] else None
    dedicated_vram_mib = (
        primary_gpu["dedicated_memory_total_mib"]
        if primary_gpu
        else (round(torch_info["dedicated_vram_gib"] * 1024, 1) if torch_info["dedicated_vram_gib"] else None)
    )

    return {
        "schema_version": "1.0.0",
        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repo_root": str(root),
        "os": {
            "system": platform.system(),
            "caption": win["os_caption"],
            "version": win["os_version"],
            "architecture": win["os_architecture"],
        },
        "cpu": {
            "model": win["cpu_model"],
            "architecture": platform.machine(),
            "physical_cores": win["cpu_physical_cores"],
            "logical_threads": win["cpu_logical_threads"],
        },
        "memory": {
            "ram_total_gb": ram_total_gb,
            "ram_available_gb": ram_available_gb,
            "ram_used_percent": ram_percent,
            "virtual_memory_total_gb": win["virtual_memory_total_gb"],
            "virtual_memory_free_gb": win["virtual_memory_free_gb"],
            "shared_gpu_memory_gb_estimate": win["shared_gpu_memory_gb_estimate"],
            "shared_gpu_memory_note": win["shared_gpu_memory_note"],
        },
        "storage": {
            "mount": str(root.anchor or root),
            "total_gb": round(du.total / (1024**3), 2),
            "used_gb": round(du.used / (1024**3), 2),
            "free_gb": round(du.free / (1024**3), 2),
        },
        "gpu": {
            "nvidia_smi_available": nvsmi["available"],
            "dedicated_gpu_detected": primary_gpu is not None,
            "name": primary_gpu["name"] if primary_gpu else torch_info["device_name"],
            "driver_version": primary_gpu["driver_version"] if primary_gpu else None,
            "compute_capability": primary_gpu["compute_capability"] if primary_gpu else torch_info["compute_capability"],
            "dedicated_vram_mib": dedicated_vram_mib,
            "dedicated_vram_gib": round(dedicated_vram_mib / 1024.0, 2) if dedicated_vram_mib else None,
            "dedicated_vram_used_mib": primary_gpu["dedicated_memory_used_mib"] if primary_gpu else None,
            "dedicated_vram_free_mib": primary_gpu["dedicated_memory_free_mib"] if primary_gpu else None,
            "power_limit_w": primary_gpu["power_limit_w"] if primary_gpu else None,
            "power_max_limit_w": primary_gpu["power_max_limit_w"] if primary_gpu else None,
            "power_draw_w": primary_gpu["power_draw_w"] if primary_gpu else None,
            "temperature_c": primary_gpu["temperature_c"] if primary_gpu else None,
            "utilization_gpu_pct": primary_gpu["utilization_gpu_pct"] if primary_gpu else None,
            "pstate": primary_gpu["pstate"] if primary_gpu else None,
            "active_compute_processes": nvsmi["processes"],
            "all_gpus": nvsmi["gpus"],
            "display_adapters": win["display_adapters"],
        },
        "pytorch": torch_info,
        "python": _discover_python_envs(root),
    }


def save_hardware_report(report: dict[str, Any], out_json: Path) -> Path:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_json.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, out_json)
    return out_json


if __name__ == "__main__":
    rep = detect_hardware_capabilities()
    print(json.dumps(rep, indent=2))
