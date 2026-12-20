"""Backend-independent runtime abstraction for RoadSense (LOCAL_WINDOWS and GOOGLE_COLAB)."""
from .base import RuntimeBackend
from .colab import ColabRuntime
from .local_windows import LocalWindowsRuntime

__all__ = ["RuntimeBackend", "LocalWindowsRuntime", "ColabRuntime", "build_runtime"]


def build_runtime(backend: str = "LOCAL_WINDOWS", **kwargs) -> RuntimeBackend:
    name = backend.upper().strip()
    if name in ("LOCAL_WINDOWS", "LOCAL"):
        return LocalWindowsRuntime(**kwargs)
    if name in ("GOOGLE_COLAB", "COLAB"):
        return ColabRuntime(**kwargs)
    raise ValueError(f"Unsupported runtime backend: {backend!r} (expected LOCAL_WINDOWS or GOOGLE_COLAB)")
