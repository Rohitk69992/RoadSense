"""Centralized SQLite + JSON + CSV experiment registry for RoadSense model training.

Backward-compatible with Phase 2 schema while supporting local Windows metadata,
cloud-to-local continuation lineage, memory optimization attributes, and explicit
feasibility statuses.
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_STATES = frozenset({
    "PENDING",
    "READY",
    "RUNNING",
    "INTERRUPTED",
    "COMPLETE",
    "FAILED",
    "BLOCKED",
    "BLOCKED_PENDING_COMPUTE",
    "BLOCKED_PENDING_MEMORY",
    "BLOCKED_PENDING_COMPATIBILITY",
    "BLOCKED_PENDING_STORAGE",
    "BLOCKED_PENDING_USER_ACTION",
    "TRAINABLE_NATIVE",
    "TRAINABLE_OPTIMIZED",
    "TRAINABLE_PARTIAL_FINE_TUNING",
    "TRAINABLE_CPU_OFFLOAD",
    "TRAINABLE_CPU_ONLY",
})

CSV_COLUMNS = [
    "experiment_id",
    "parent_experiment_id",
    "runtime_backend",
    "model_architecture",
    "training_mode",
    "implementation_version",
    "pretrained_checkpoint",
    "dataset_version",
    "dataset_fingerprint",
    "hardware_profile",
    "git_commit",
    "seed",
    "image_resolution",
    "physical_batch_size",
    "effective_batch_size",
    "precision",
    "activation_checkpointing",
    "offloading_mode",
    "trainable_params",
    "frozen_params",
    "optimizer",
    "lr_schedule",
    "epochs_target",
    "epochs_completed",
    "current_step",
    "training_duration_sec",
    "avg_epoch_duration_sec",
    "estimated_remaining_sec",
    "gpu_model",
    "peak_gpu_memory_gib",
    "peak_system_ram_gib",
    "val_map50",
    "val_map50_95",
    "val_precision",
    "val_recall",
    "val_f1",
    "best_checkpoint_path",
    "latest_checkpoint_path",
    "status",
    "failure_reason",
    "updated_at",
]

_EXTRA_MIGRATION_COLS: list[tuple[str, str]] = [
    ("parent_experiment_id", "TEXT DEFAULT ''"),
    ("runtime_backend", "TEXT DEFAULT 'UNKNOWN'"),
    ("training_mode", "TEXT DEFAULT 'FULL_FINE_TUNE'"),
    ("hardware_profile", "TEXT DEFAULT 'UNKNOWN'"),
    ("precision", "TEXT DEFAULT 'UNKNOWN'"),
    ("activation_checkpointing", "INTEGER DEFAULT 0"),
    ("offloading_mode", "TEXT DEFAULT 'NONE'"),
    ("trainable_params", "INTEGER"),
    ("frozen_params", "INTEGER"),
    ("current_step", "INTEGER"),
    ("peak_system_ram_gib", "REAL"),
    ("avg_epoch_duration_sec", "REAL"),
    ("estimated_remaining_sec", "REAL"),
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ExperimentRegistry:
    """Lightweight SQLite-backed experiment tracker with atomic JSON/CSV mirrors."""

    def __init__(self, db_path: Path, csv_mirror: Path | None = None, json_mirror: Path | None = None) -> None:
        self.db_path = db_path
        self.csv_mirror = csv_mirror
        self.json_mirror = json_mirror
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    experiment_id TEXT PRIMARY KEY,
                    parent_experiment_id TEXT DEFAULT '',
                    runtime_backend TEXT DEFAULT 'UNKNOWN',
                    model_architecture TEXT NOT NULL,
                    training_mode TEXT DEFAULT 'FULL_FINE_TUNE',
                    implementation_version TEXT DEFAULT 'UNKNOWN',
                    pretrained_checkpoint TEXT DEFAULT 'UNKNOWN',
                    dataset_version TEXT DEFAULT 'UNKNOWN',
                    dataset_fingerprint TEXT DEFAULT 'UNKNOWN',
                    hardware_profile TEXT DEFAULT 'UNKNOWN',
                    git_commit TEXT DEFAULT 'UNKNOWN',
                    seed INTEGER DEFAULT 42,
                    training_config_json TEXT DEFAULT '{}',
                    augmentation_config_json TEXT DEFAULT '{}',
                    image_resolution INTEGER,
                    physical_batch_size INTEGER,
                    effective_batch_size INTEGER,
                    precision TEXT DEFAULT 'UNKNOWN',
                    activation_checkpointing INTEGER DEFAULT 0,
                    offloading_mode TEXT DEFAULT 'NONE',
                    trainable_params INTEGER,
                    frozen_params INTEGER,
                    optimizer TEXT DEFAULT 'UNKNOWN',
                    lr_schedule TEXT DEFAULT 'UNKNOWN',
                    epochs_target INTEGER,
                    epochs_completed INTEGER DEFAULT 0,
                    current_step INTEGER,
                    training_duration_sec REAL,
                    avg_epoch_duration_sec REAL,
                    estimated_remaining_sec REAL,
                    gpu_model TEXT DEFAULT 'UNKNOWN',
                    peak_gpu_memory_gib REAL,
                    peak_system_ram_gib REAL,
                    val_map50 REAL,
                    val_map50_95 REAL,
                    val_precision REAL,
                    val_recall REAL,
                    val_f1 REAL,
                    extra_metrics_json TEXT DEFAULT '{}',
                    best_checkpoint_path TEXT DEFAULT '',
                    latest_checkpoint_path TEXT DEFAULT '',
                    status TEXT NOT NULL,
                    failure_reason TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            existing_cols = {r["name"] for r in conn.execute("PRAGMA table_info(experiments)").fetchall()}
            for col_name, col_ddl in _EXTRA_MIGRATION_COLS:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE experiments ADD COLUMN {col_name} {col_ddl}")
            conn.commit()

    def upsert(self, record: dict[str, Any]) -> None:
        status = str(record.get("status", "PENDING"))
        if status not in VALID_STATES:
            raise ValueError(f"Invalid experiment state: {status!r}")
        now = _utc_now()
        eid = str(record["experiment_id"])
        existing = self.get(eid)
        created_at = existing["created_at"] if existing else now

        def _val(key: str, default: Any = None) -> Any:
            if key in record and record[key] is not None:
                return record[key]
            if existing is not None and key in existing:
                return existing[key]
            return default

        merged = {
            "experiment_id": eid,
            "parent_experiment_id": str(_val("parent_experiment_id", "")),
            "runtime_backend": str(_val("runtime_backend", "UNKNOWN")),
            "model_architecture": str(_val("model_architecture", "UNKNOWN")),
            "training_mode": str(_val("training_mode", "FULL_FINE_TUNE")),
            "implementation_version": str(_val("implementation_version", "UNKNOWN")),
            "pretrained_checkpoint": str(_val("pretrained_checkpoint", "UNKNOWN")),
            "dataset_version": str(_val("dataset_version", "UNKNOWN")),
            "dataset_fingerprint": str(_val("dataset_fingerprint", "UNKNOWN")),
            "hardware_profile": str(_val("hardware_profile", "UNKNOWN")),
            "git_commit": str(_val("git_commit", "UNKNOWN")),
            "seed": int(_val("seed", 42)),
            "training_config_json": json.dumps(
                record.get("training_config", json.loads(existing["training_config_json"]) if existing else {})
            ),
            "augmentation_config_json": json.dumps(
                record.get("augmentation_config", json.loads(existing["augmentation_config_json"]) if existing else {})
            ),
            "image_resolution": _val("image_resolution", None),
            "physical_batch_size": _val("physical_batch_size", None),
            "effective_batch_size": _val("effective_batch_size", None),
            "precision": str(_val("precision", "UNKNOWN")),
            "activation_checkpointing": int(bool(_val("activation_checkpointing", False))),
            "offloading_mode": str(_val("offloading_mode", "NONE")),
            "trainable_params": _val("trainable_params", None),
            "frozen_params": _val("frozen_params", None),
            "optimizer": str(_val("optimizer", "UNKNOWN")),
            "lr_schedule": str(_val("lr_schedule", "UNKNOWN")),
            "epochs_target": _val("epochs_target", None),
            "epochs_completed": int(_val("epochs_completed", 0)),
            "current_step": _val("current_step", None),
            "training_duration_sec": _val("training_duration_sec", None),
            "avg_epoch_duration_sec": _val("avg_epoch_duration_sec", None),
            "estimated_remaining_sec": _val("estimated_remaining_sec", None),
            "gpu_model": str(_val("gpu_model", "UNKNOWN")),
            "peak_gpu_memory_gib": _val("peak_gpu_memory_gib", None),
            "peak_system_ram_gib": _val("peak_system_ram_gib", None),
            "val_map50": _val("val_map50", None),
            "val_map50_95": _val("val_map50_95", None),
            "val_precision": _val("val_precision", None),
            "val_recall": _val("val_recall", None),
            "val_f1": _val("val_f1", None),
            "extra_metrics_json": json.dumps(
                record.get("extra_metrics", json.loads(existing["extra_metrics_json"]) if existing else {})
            ),
            "best_checkpoint_path": str(_val("best_checkpoint_path", "")),
            "latest_checkpoint_path": str(_val("latest_checkpoint_path", "")),
            "status": status,
            "failure_reason": str(record.get("failure_reason", existing["failure_reason"] if existing else "")),
            "created_at": created_at,
            "updated_at": now,
        }
        cols = list(merged.keys())
        placeholders = ", ".join(["?"] * len(cols))
        updates = ", ".join(f"{c}=excluded.{c}" for c in cols if c != "experiment_id")
        with self._connect() as conn:
            conn.execute(
                f"INSERT INTO experiments ({', '.join(cols)}) VALUES ({placeholders}) ON CONFLICT(experiment_id) DO UPDATE SET {updates}",
                [merged[c] for c in cols],
            )
            conn.commit()
        self.export_mirrors()

    def get(self, experiment_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM experiments WHERE experiment_id=?", (experiment_id,)).fetchone()
        return dict(row) if row else None

    def list_all(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM experiments ORDER BY experiment_id").fetchall()
        return [dict(r) for r in rows]

    def export_mirrors(self) -> None:
        rows = self.list_all()
        if self.csv_mirror:
            self.csv_mirror.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.csv_mirror.with_suffix(".csv.tmp")
            with tmp.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS, lineterminator="\n")
                writer.writeheader()
                for r in rows:
                    writer.writerow({k: "" if r.get(k) is None else r.get(k) for k in CSV_COLUMNS})
            os.replace(tmp, self.csv_mirror)
        if self.json_mirror:
            self.json_mirror.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.json_mirror.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(tmp, self.json_mirror)
