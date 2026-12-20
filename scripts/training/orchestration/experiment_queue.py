"""Sequential GPU experiment queue (never runs concurrent training on 4 GB VRAM)."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

DEFAULT_EXPERIMENT_ORDER = [
    ("EXP-001", "configs/experiments/yolo11n.yaml"),
    ("EXP-002", "configs/experiments/yolo11x.yaml"),
    ("EXP-003", "configs/experiments/yolo26x.yaml"),
    ("EXP-004", "configs/experiments/rf_detr_large.yaml"),
    ("EXP-005", "configs/experiments/d_fine_large.yaml"),
    ("EXP-006", "configs/experiments/rf_detr_2xl.yaml"),
]


def resolve_experiment_yaml(repo_root: Path, experiment_id: str) -> Path:
    eid = experiment_id.upper().strip()
    base_eid = eid.replace("-LOCAL-CONT", "").replace("_SMOKE", "")
    for key, rel in DEFAULT_EXPERIMENT_ORDER:
        if key == base_eid:
            return repo_root / rel
    raise ValueError(f"Unknown experiment ID: {experiment_id!r}")


def run_sequential_queue(
    experiment_ids: list[str],
    runner_fn: Callable[[str], dict],
    stop_on_failure: bool = False,
) -> list[dict]:
    """Execute experiments strictly one at a time on the single local GPU."""
    results: list[dict] = []
    for eid in experiment_ids:
        try:
            res = runner_fn(eid)
            results.append({"experiment_id": eid, **res})
        except Exception as exc:
            results.append({"experiment_id": eid, "status": "FAILED", "error": str(exc)})
            if stop_on_failure:
                break
    return results
