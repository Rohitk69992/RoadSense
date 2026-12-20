"""Dynamic runtime environment inspection for Google Colab and NVIDIA GPU hosts.

Never hardcodes GPU specs or assumes BF16 acceleration when only software emulation exists.
Tesla T4 (sm_75) does NOT have native BF16 Tensor Core acceleration -> prefers FP16.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any


def detect_runtime_environment(drive_root: str = "/content/drive/MyDrive/RoadSense") -> dict[str, Any]:
    info: dict[str, Any] = {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "is_colab": "google.colab" in sys.modules or os.path.exists("/content"),
        "cpu_count": os.cpu_count() or 1,
        "ram_total_gb": None,
        "disk_free_gb": round(shutil.disk_usage(Path.cwd()).free / (1024**3), 2),
        "torch_installed": False,
        "torch_version": None,
        "cuda_available": False,
        "cuda_version": None,
        "gpu_name": None,
        "gpu_vram_gib": None,
        "compute_capability": None,
        "native_bf16_tensor_cores": False,
        "preferred_amp_dtype": "fp32",
        "drive_mounted": Path(drive_root).exists(),
        "drive_root": drive_root,
        "drive_fs_note": (
            "Mounted Drive filesystem free bytes do NOT always reflect account quota. "
            "Verify Google Drive quota separately at drive.google.com/drive/quota."
        ),
    }

    try:
        import psutil

        info["ram_total_gb"] = round(psutil.virtual_memory().total / (1024**3), 2)
    except ImportError:
        pass

    try:
        import torch

        info["torch_installed"] = True
        info["torch_version"] = torch.__version__
        info["cuda_version"] = torch.version.cuda
        info["cuda_available"] = bool(torch.cuda.is_available())
        if info["cuda_available"]:
            props = torch.cuda.get_device_properties(0)
            info["gpu_name"] = props.name
            info["gpu_vram_gib"] = round(props.total_memory / (1024**3), 2)
            info["compute_capability"] = f"{props.major}.{props.minor}"
            # Native BF16 Tensor Core acceleration starts on Ampere (sm_80+).
            # Turing Tesla T4 (sm_75) must prefer FP16 even if software BF16 executes!
            info["native_bf16_tensor_cores"] = props.major >= 8
            info["preferred_amp_dtype"] = "bf16" if props.major >= 8 else "fp16"
    except ImportError:
        pass

    return info


def run_cuda_smoke_test() -> dict[str, Any]:
    """Execute a small CUDA tensor matmul + backward smoke test and measure peak VRAM."""
    import torch

    if not torch.cuda.is_available():
        return {"ok": False, "reason": "CUDA unavailable"}
    torch.cuda.reset_peak_memory_stats()
    x = torch.randn(512, 512, device="cuda", requires_grad=True)
    y = (x @ x.T).sum()
    y.backward()
    torch.cuda.synchronize()
    peak_mb = round(torch.cuda.max_memory_allocated() / (1024**2), 2)
    return {"ok": True, "loss_check": float(y.item()), "peak_vram_mb": peak_mb}


def check_package_versions(names: list[str] | None = None) -> dict[str, str]:
    targets = names or [
        "torch", "torchvision", "ultralytics", "rfdetr", "supervision",
        "pycocotools", "albumentations", "optuna", "ensemble_boxes", "onnx", "onnxruntime",
    ]
    out: dict[str, str] = {}
    for name in targets:
        try:
            mod = __import__(name)
            out[name] = str(getattr(mod, "__version__", "installed"))
        except ImportError:
            out[name] = "MISSING"
    return out


if __name__ == "__main__":
    print(json.dumps(detect_runtime_environment(), indent=2))
