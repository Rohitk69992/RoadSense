"""Centralized SQLite + JSON + CSV experiment registry for RoadSense model training.

Supports all required experiment lifecycle states:
PENDING | READY | RUNNING | INTERRUPTED | COMPLETE | FAILED | BLOCKED |
BLOCKED_PENDING_COMPUTE | BLOCKED_PENDING_USER_ACTION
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
    "BLOCKED_PENDING_USER_ACTION",
})

CSV_COLUMNS = [
    "experiment_id",
    "model_architecture",
    "implementation_version",
    "pretrained_checkpoint",
    "dataset_version",
    "dataset_fingerprint",
    "git_commit",
    "seed",
    "image_resolution",
    "physical_batch_size",
    "effective_batch_size",
    "optimizer",
    "lr_schedule",
    "epochs_target",
    "epochs_completed",
    "training_duration_sec",
    "gpu_model",
    "peak_gpu_memory_gib",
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
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    experiment_id TEXT PRIMARY KEY,
                    model_architecture TEXT NOT NULL,
                    implementation_version TEXT DEFAULT 'UNKNOWN',
                    pretrained_checkpoint TEXT DEFAULT 'UNKNOWN',
                    dataset_version TEXT DEFAULT 'UNKNOWN',
                    dataset_fingerprint TEXT DEFAULT 'UNKNOWN',
                    git_commit TEXT DEFAULT 'UNKNOWN',
                    seed INTEGER DEFAULT 42,
                    training_config_json TEXT DEFAULT '{}',
                    augmentation_config_json TEXT DEFAULT '{}',
                    image_resolution INTEGER,
                    physical_batch_size INTEGER,
                    effective_batch_size INTEGER,
                    optimizer TEXT DEFAULT 'UNKNOWN',
                    lr_schedule TEXT DEFAULT 'UNKNOWN',
                    epochs_target INTEGER,
                    epochs_completed INTEGER DEFAULT 0,
                    training_duration_sec REAL,
                    gpu_model TEXT DEFAULT 'UNKNOWN',
                    peak_gpu_memory_gib REAL,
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
            conn.commit()

    def upsert(self, record: dict[str, Any]) -> None:
        status = str(record.get("status", "PENDING"))
        if status not in VALID_STATES:
            raise ValueError(f"Invalid experiment state: {status!r}")
        now = _utc_now()
        eid = str(record["experiment_id"])
        existing = self.get(eid)
        created_at = existing["created_at"] if existing else now

        merged = {
            "experiment_id": eid,
            "model_architecture": str(record.get("model_architecture", existing["model_architecture"] if existing else "UNKNOWN")),
            "implementation_version": str(record.get("implementation_version", existing["implementation_version"] if existing else "UNKNOWN")),
            "pretrained_checkpoint": str(record.get("pretrained_checkpoint", existing["pretrained_checkpoint"] if existing else "UNKNOWN")),
            "dataset_version": str(record.get("dataset_version", existing["dataset_version"] if existing else "UNKNOWN")),
            "dataset_fingerprint": str(record.get("dataset_fingerprint", existing["dataset_fingerprint"] if existing else "UNKNOWN")),
            "git_commit": str(record.get("git_commit", existing["git_commit"] if existing else "UNKNOWN")),
            "seed": int(record.get("seed", existing["seed"] if existing else 42)),
            "training_config_json": json.dumps(record.get("training_config", json.loads(existing["training_config_json"]) if existing else {})),
            "augmentation_config_json": json.dumps(record.get("augmentation_config", json.loads(existing["augmentation_config_json"]) if existing else {})),
            "image_resolution": record.get("image_resolution", existing["image_resolution"] if existing else None),
            "physical_batch_size": record.get("physical_batch_size", existing["physical_batch_size"] if existing else None),
            "effective_batch_size": record.get("effective_batch_size", existing["effective_batch_size"] if existing else None),
            "optimizer": str(record.get("optimizer", existing["optimizer"] if existing else "UNKNOWN")),
            "lr_schedule": str(record.get("lr_schedule", existing["lr_schedule"] if existing else "UNKNOWN")),
            "epochs_target": record.get("epochs_target", existing["epochs_target"] if existing else None),
            "epochs_completed": int(record.get("epochs_completed", existing["epochs_completed"] if existing else 0)),
            "training_duration_sec": record.get("training_duration_sec", existing["training_duration_sec"] if existing else None),
            "gpu_model": str(record.get("gpu_model", existing["gpu_model"] if existing else "UNKNOWN")),
            "peak_gpu_memory_gib": record.get("peak_gpu_memory_gib", existing["peak_gpu_memory_gib"] if existing else None),
            "val_map50": record.get("val_map50", existing["val_map50"] if existing else None),
            "val_map50_95": record.get("val_map50_95", existing["val_map50_95"] if existing else None),
            "val_precision": record.get("val_precision", existing["val_precision"] if existing else None),
            "val_recall": record.get("val_recall", existing["val_recall"] if existing else None),
            "val_f1": record.get("val_f1", existing["val_f1"] if existing else None),
            "extra_metrics_json": json.dumps(record.get("extra_metrics", json.loads(existing["extra_metrics_json"]) if existing else {})),
            "best_checkpoint_path": str(record.get("best_checkpoint_path", existing["best_checkpoint_path"] if existing else "")),
            "latest_checkpoint_path": str(record.get("latest_checkpoint_path", existing["latest_checkpoint_path"] if existing else "")),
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
