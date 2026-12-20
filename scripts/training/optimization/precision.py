"""Mixed-precision policy selection (FP16 / BF16 / FP32) grounded in actual hardware."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PrecisionPolicy:
    mode: str  # "fp16" | "bf16" | "fp32"
    use_amp: bool
    use_grad_scaler: bool
    reason: str


def select_precision_policy(
    cuda_available: bool,
    compute_capability: str | None = None,
    bf16_supported: bool = False,
    requested: str = "auto",
    force_fp32_fallback: bool = False,
) -> PrecisionPolicy:
    """Choose a numerically safe AMP precision policy without casting raw weights globally."""
    req = requested.lower().strip()
    if force_fp32_fallback or req == "fp32" or not cuda_available:
        return PrecisionPolicy(
            mode="fp32",
            use_amp=False,
            use_grad_scaler=False,
            reason="CPU host or explicit FP32 fallback for numerical stability.",
        )

    major = 0
    if compute_capability and "." in compute_capability:
        try:
            major = int(compute_capability.split(".")[0])
        except ValueError:
            major = 0

    if req == "bf16":
        if bf16_supported and major >= 8:
            return PrecisionPolicy(
                mode="bf16",
                use_amp=True,
                use_grad_scaler=False,
                reason=f"Requested BF16 verified supported on sm_{compute_capability}.",
            )
        return PrecisionPolicy(
            mode="fp16",
            use_amp=True,
            use_grad_scaler=True,
            reason=f"BF16 unavailable/non-native on sm_{compute_capability}; falling back to FP16 + GradScaler.",
        )

    # Safe default ("auto" or "fp16"): FP16 + GradScaler maximizes compatibility across Ultralytics,
    # RF-DETR, and D-FINE on 4 GB Ampere (sm_86) and Turing (sm_75) GPUs.
    return PrecisionPolicy(
        mode="fp16",
        use_amp=True,
        use_grad_scaler=True,
        reason=f"FP16 AMP + GradScaler selected for CUDA sm_{compute_capability or 'unknown'} (lower activation footprint, wide framework compatibility).",
    )


def torch_amp_dtype(mode: str) -> Any:
    import torch

    if mode == "bf16":
        return torch.bfloat16
    if mode == "fp16":
        return torch.float16
    return torch.float32
