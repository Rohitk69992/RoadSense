"""Safe, Windows-compatible optimizer/parameter CPU offloading helpers and capability audit.

Avoids assuming DeepSpeed/FSDP/bitsandbytes work natively on Windows 4 GB GPU + 16 GB RAM hosts.
"""
from __future__ import annotations

from typing import Any


def detect_offloading_backends() -> dict[str, Any]:
    """Probe actually installed, Windows-compatible memory-saving & offloading backends."""
    out: dict[str, Any] = {
        "torch_activation_checkpointing": False,
        "torch_cpu_offload_hooks": False,
        "accelerate_installed": False,
        "bitsandbytes_installed": False,
        "deepspeed_installed": False,
        "peft_lora_installed": False,
    }
    try:
        import torch.utils.checkpoint as cp  # noqa: F401

        out["torch_activation_checkpointing"] = True
    except Exception:
        pass
    try:
        from torch.autograd.graph import save_on_cpu  # noqa: F401

        out["torch_cpu_offload_hooks"] = True
    except Exception:
        pass
    for key, mod in (
        ("accelerate_installed", "accelerate"),
        ("bitsandbytes_installed", "bitsandbytes"),
        ("deepspeed_installed", "deepspeed"),
        ("peft_lora_installed", "peft"),
    ):
        try:
            __import__(mod)
            out[key] = True
        except Exception:
            pass
    return out


def compute_optimizer_ram_estimate_gib(num_trainable_params: int, optimizer: str = "adamw", fp32_master: bool = True) -> float:
    """Rough host RAM cost for offloaded optimizer states (AdamW stores m+v (+master weights))."""
    bytes_per_param = 8 if optimizer.lower() in ("adamw", "adam") else 4
    if fp32_master:
        bytes_per_param += 4
    return round((num_trainable_params * bytes_per_param) / (1024**3), 3)


def assess_cpu_offload_safety(
    num_trainable_params: int,
    ram_available_gb: float,
    optimizer: str = "adamw",
    ram_reserve_gb: float = 3.0,
) -> tuple[bool, float, str]:
    """Guard against blindly pushing VRAM pressure into 16 GB system RAM (thrashing/OOM)."""
    est_gib = compute_optimizer_ram_estimate_gib(num_trainable_params, optimizer=optimizer)
    budget = max(0.0, ram_available_gb - ram_reserve_gb)
    if est_gib <= budget:
        return True, est_gib, f"Estimated optimizer RAM {est_gib:.2f} GiB fits within host budget {budget:.2f} GiB."
    return (
        False,
        est_gib,
        f"Estimated optimizer RAM {est_gib:.2f} GiB exceeds available host RAM budget {budget:.2f} GiB (free={ram_available_gb:.2f} GiB, reserve={ram_reserve_gb:.2f} GiB).",
    )
