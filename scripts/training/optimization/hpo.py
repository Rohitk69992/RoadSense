"""Optuna sequential hyperparameter optimization helper (validation-only, Drive-persisted)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable


def run_optuna_study(
    study_name: str,
    storage_sqlite: Path,
    objective_fn: Callable[[Any], float],
    n_trials: int = 12,
    direction: str = "maximize",
    export_csv: Path | None = None,
) -> dict[str, Any]:
    """Run resumable Optuna study with MedianPruner on validation metric ONLY."""
    import optuna

    storage_sqlite.parent.mkdir(parents=True, exist_ok=True)
    study = optuna.create_study(
        study_name=study_name,
        storage=f"sqlite:///{storage_sqlite.resolve()}",
        load_if_exists=True,
        direction=direction,
        pruner=optuna.pruners.MedianPruner(n_startup_trials=3, n_warmup_steps=5),
    )
    study.optimize(objective_fn, n_trials=n_trials, gc_after_trial=True)
    if export_csv is not None:
        export_csv.parent.mkdir(parents=True, exist_ok=True)
        study.trials_dataframe().to_csv(export_csv, index=False)
    best = study.best_trial
    summary = {
        "study_name": study_name,
        "n_trials_total": len(study.trials),
        "best_trial_number": best.number,
        "best_value": float(best.value) if best.value is not None else None,
        "best_params": best.params,
    }
    summary_path = storage_sqlite.with_suffix(".best.json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
