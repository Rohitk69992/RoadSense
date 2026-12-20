"""Persistent interruption recovery state manager with bounded retry policies."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..checkpointing import verify_resume_with_fallback


class RecoveryManager:
    """Tracks retry budgets, last valid checkpoint selection, and atomic progress.json updates."""

    def __init__(self, state_dir: Path, max_retries: int = 3) -> None:
        self.state_dir = state_dir
        self.max_retries = max_retries
        self.state_dir.mkdir(parents=True, exist_ok=True)

    def _retry_file(self, experiment_id: str) -> Path:
        return self.state_dir / f"{experiment_id}.recovery.json"

    def load_state(self, experiment_id: str) -> dict[str, Any]:
        p = self._retry_file(experiment_id)
        if not p.is_file():
            return {"experiment_id": experiment_id, "consecutive_failures": 0, "history": []}
        return json.loads(p.read_text(encoding="utf-8"))

    def record_outcome(self, experiment_id: str, outcome: str, detail: str = "") -> dict[str, Any]:
        st = self.load_state(experiment_id)
        if outcome in ("OK", "COMPLETE", "INTERRUPTED_USER"):
            st["consecutive_failures"] = 0
        else:
            st["consecutive_failures"] = int(st.get("consecutive_failures", 0)) + 1
        st["history"] = (st.get("history", []) + [{
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "outcome": outcome,
            "detail": detail[:300],
        }])[-25:]
        st["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        p = self._retry_file(experiment_id)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, p)
        return st

    def can_auto_retry(self, experiment_id: str) -> tuple[bool, str]:
        st = self.load_state(experiment_id)
        n = int(st.get("consecutive_failures", 0))
        if n >= self.max_retries:
            return False, f"Retry budget exhausted ({n}/{self.max_retries} consecutive failures); manual inspection required."
        return True, f"Retry allowed ({n}/{self.max_retries} consecutive failures)."

    def select_resumable_checkpoint(
        self,
        ckpt_dir: Path,
        experiment_id: str,
        architecture: str,
        dataset_fingerprint: str,
    ) -> tuple[bool, Path | None, str, bool]:
        """Return (ok, ckpt_path, reason, used_prev_generation)."""
        return verify_resume_with_fallback(
            ckpt_dir,
            expected_architecture=architecture,
            expected_dataset_fingerprint=dataset_fingerprint,
            tag="latest",
            expected_experiment_id=experiment_id,
        )


def atomic_update_progress(progress_json: Path, updates: dict[str, Any]) -> dict[str, Any]:
    """Atomically merge updates into reports/local_training/progress.json."""
    progress_json.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if progress_json.is_file():
        data = json.loads(progress_json.read_text(encoding="utf-8"))
    for k, v in updates.items():
        if k == "stages" and isinstance(v, dict) and isinstance(data.get("stages"), dict):
            merged_stages = dict(data["stages"])
            merged_stages.update(v)
            data["stages"] = merged_stages
        else:
            data[k] = v
    data["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    tmp = progress_json.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, progress_json)
    return data
