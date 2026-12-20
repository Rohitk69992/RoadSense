"""Atomic checkpointing, single-writer locking, progress tracking, and structured logging."""
from __future__ import annotations

import json
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator, TypeVar

from .config import RuntimePaths, canonical_json_hash

T = TypeVar("T")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write bytes atomically via temp file + fsync + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with tmp.open("wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def atomic_write_text(path: Path, text: str) -> None:
    atomic_write_bytes(path, text.encode("utf-8"))


def atomic_write_json(path: Path, payload: Any, indent: int = 2) -> None:
    atomic_write_text(path, json.dumps(payload, indent=indent, ensure_ascii=False, sort_keys=False) + "\n")


def read_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


class SingleWriterLockError(RuntimeError):
    """Raised when another pipeline instance already holds the lock."""


@contextmanager
def single_writer_lock(lock_path: Path) -> Iterator[None]:
    """Cross-platform non-blocking single-writer advisory file lock."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = lock_path.open("a+b")
    locked = False
    try:
        fh.seek(0, os.SEEK_END)
        if fh.tell() == 0:
            fh.write(b"0")
            fh.flush()
        fh.seek(0)
        if sys.platform == "win32":
            import msvcrt

            try:
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                locked = True
            except OSError as exc:
                raise SingleWriterLockError(f"Pipeline lock held at {lock_path.name}") from exc
        else:
            import fcntl

            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
            except OSError as exc:
                raise SingleWriterLockError(f"Pipeline lock held at {lock_path.name}") from exc
        yield
    finally:
        if locked:
            try:
                fh.seek(0)
                if sys.platform == "win32":
                    import msvcrt

                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        fh.close()


class StructuredLogger:
    """Append-only JSONL structured logger stored under ignored data/quality/logs/."""

    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, level: str, stage: str, event: str, **fields: Any) -> None:
        record = {
            "ts": utc_now_iso(),
            "level": level,
            "stage": stage,
            "event": event,
            **fields,
        }
        line = json.dumps(record, ensure_ascii=False, default=str) + "\n"
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(line)

    def info(self, stage: str, event: str, **fields: Any) -> None:
        self.emit("INFO", stage, event, **fields)

    def warning(self, stage: str, event: str, **fields: Any) -> None:
        self.emit("WARNING", stage, event, **fields)

    def error(self, stage: str, event: str, **fields: Any) -> None:
        self.emit("ERROR", stage, event, **fields)


class CheckpointManager:
    """Per-stage persistent checkpoints and top-level progress.json management."""

    def __init__(self, paths: RuntimePaths, schema_version: str, total_stages: int) -> None:
        self.paths = paths
        self.schema_version = schema_version
        self.total_stages = total_stages
        self.progress_path = paths.reports_dir / "progress.json"
        self.logger = StructuredLogger(paths.logs_dir / "pipeline.jsonl")
        self._run_start = time.monotonic()
        self.state: dict[str, Any] = self._load_progress()

    def _load_progress(self) -> dict[str, Any]:
        existing = read_json(self.progress_path)
        if isinstance(existing, dict) and existing.get("schema_version") == self.schema_version:
            return existing
        return {
            "schema_version": self.schema_version,
            "phase": "1.3",
            "status": "INITIALIZED",
            "started_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
            "total_stages": self.total_stages,
            "current_stage": None,
            "completed_stages": [],
            "failed_stages": [],
            "warnings": [],
            "errors": [],
            "stages": {},
        }

    def stage_checkpoint_path(self, stage_id: str) -> Path:
        return self.paths.checkpoints_dir / f"{stage_id}.json"

    def is_stage_valid(
        self,
        stage_id: str,
        input_fingerprint: str,
        config_fingerprint: str,
        required_outputs: list[Path] | None = None,
    ) -> bool:
        cp = read_json(self.stage_checkpoint_path(stage_id))
        if not isinstance(cp, dict):
            return False
        if cp.get("status") != "COMPLETE":
            return False
        if cp.get("schema_version") != self.schema_version:
            return False
        if cp.get("input_fingerprint") != input_fingerprint:
            return False
        if cp.get("config_fingerprint") != config_fingerprint:
            return False
        if required_outputs:
            for out_path in required_outputs:
                if not out_path.is_file() or out_path.stat().st_size == 0:
                    return False
        return True

    def mark_stage_started(
        self,
        stage_id: str,
        stage_name: str,
        total_items: int = 0,
    ) -> None:
        now = utc_now_iso()
        self.state["status"] = "RUNNING"
        self.state["current_stage"] = stage_id
        self.state["updated_at"] = now
        self.state["stages"][stage_id] = {
            "name": stage_name,
            "status": "RUNNING",
            "started_at": now,
            "finished_at": None,
            "processed": 0,
            "total": total_items,
            "remaining": total_items,
            "rate_per_sec": 0.0,
            "elapsed_sec": 0.0,
            "eta_sec": None,
            "checkpoint_status": "IN_PROGRESS",
            "warnings_count": 0,
            "errors_count": 0,
        }
        self._flush_progress()
        self.logger.info(stage_id, "stage_started", stage_name=stage_name, total_items=total_items)

    def update_stage_progress(
        self,
        stage_id: str,
        processed: int,
        total: int,
        elapsed_sec: float,
    ) -> None:
        entry = self.state["stages"].get(stage_id)
        if not entry:
            return
        rate = processed / elapsed_sec if elapsed_sec > 0 else 0.0
        remaining = max(0, total - processed)
        eta = remaining / rate if rate > 0 else None
        entry["processed"] = processed
        entry["total"] = total
        entry["remaining"] = remaining
        entry["rate_per_sec"] = round(rate, 2)
        entry["elapsed_sec"] = round(elapsed_sec, 2)
        entry["eta_sec"] = round(eta, 1) if eta is not None else None
        self.state["updated_at"] = utc_now_iso()
        self._flush_progress()

    def mark_stage_complete(
        self,
        stage_id: str,
        stage_name: str,
        input_fingerprint: str,
        config_fingerprint: str,
        elapsed_sec: float,
        processed: int = 0,
        summary: dict[str, Any] | None = None,
        outputs: list[str] | None = None,
        warnings_count: int = 0,
        reused: bool = False,
    ) -> None:
        now = utc_now_iso()
        cp = {
            "schema_version": self.schema_version,
            "stage_id": stage_id,
            "stage_name": stage_name,
            "status": "COMPLETE",
            "completed_at": now,
            "input_fingerprint": input_fingerprint,
            "config_fingerprint": config_fingerprint,
            "elapsed_sec": round(elapsed_sec, 3),
            "processed": processed,
            "outputs": outputs or [],
            "summary": summary or {},
            "warnings_count": warnings_count,
        }
        atomic_write_json(self.stage_checkpoint_path(stage_id), cp)
        rate = processed / elapsed_sec if elapsed_sec > 0 and processed > 0 else 0.0
        self.state["stages"][stage_id] = {
            "name": stage_name,
            "status": "COMPLETE",
            "finished_at": now,
            "processed": processed,
            "total": processed,
            "remaining": 0,
            "rate_per_sec": round(rate, 2),
            "elapsed_sec": round(elapsed_sec, 2),
            "eta_sec": 0.0,
            "checkpoint_status": "REUSED" if reused else "SAVED",
            "warnings_count": warnings_count,
            "errors_count": 0,
            "summary": summary or {},
        }
        if stage_id not in self.state["completed_stages"]:
            self.state["completed_stages"].append(stage_id)
        self.state["failed_stages"] = [s for s in self.state["failed_stages"] if s != stage_id]
        self.state["updated_at"] = now
        self._flush_progress()
        self.logger.info(
            stage_id,
            "stage_reused" if reused else "stage_complete",
            elapsed_sec=round(elapsed_sec, 3),
            processed=processed,
            warnings_count=warnings_count,
        )

    def mark_stage_failed(self, stage_id: str, stage_name: str, error_message: str, elapsed_sec: float) -> None:
        now = utc_now_iso()
        cp = {
            "schema_version": self.schema_version,
            "stage_id": stage_id,
            "stage_name": stage_name,
            "status": "FAILED",
            "failed_at": now,
            "error": error_message,
            "elapsed_sec": round(elapsed_sec, 3),
        }
        atomic_write_json(self.stage_checkpoint_path(stage_id), cp)
        self.state["stages"][stage_id] = {
            "name": stage_name,
            "status": "FAILED",
            "finished_at": now,
            "elapsed_sec": round(elapsed_sec, 2),
            "checkpoint_status": "FAILED",
            "error": error_message,
            "warnings_count": 0,
            "errors_count": 1,
        }
        if stage_id not in self.state["failed_stages"]:
            self.state["failed_stages"].append(stage_id)
        self.state["errors"].append({"stage": stage_id, "ts": now, "message": error_message})
        self.state["status"] = "FAILED"
        self.state["updated_at"] = now
        self._flush_progress()
        self.logger.error(stage_id, "stage_failed", error=error_message)

    def add_warning(self, stage_id: str, message: str) -> None:
        self.state["warnings"].append({"stage": stage_id, "ts": utc_now_iso(), "message": message})
        if stage_id in self.state["stages"]:
            self.state["stages"][stage_id]["warnings_count"] = (
                self.state["stages"][stage_id].get("warnings_count", 0) + 1
            )
        self.logger.warning(stage_id, "warning", message=message)

    def set_final_status(self, status: str) -> None:
        self.state["status"] = status
        self.state["current_stage"] = None
        self.state["total_elapsed_sec"] = round(time.monotonic() - self._run_start, 2)
        self.state["updated_at"] = utc_now_iso()
        self._flush_progress()

    def _flush_progress(self) -> None:
        atomic_write_json(self.progress_path, self.state)


def compute_corpus_fingerprint(cfg: dict[str, Any], repo_root: Path) -> str:
    """Fast deterministic fingerprint of raw dataset trees (file counts, sizes, manifest SHAs)."""
    snapshot: dict[str, Any] = {}
    for sid, scfg in sorted(cfg["sources"].items()):
        ds_dir = (repo_root / scfg["directory"]).resolve()
        if not ds_dir.exists():
            snapshot[sid] = {"exists": False}
            continue
        file_count = 0
        total_bytes = 0
        max_mtime_ns = 0
        for root, _, files in os.walk(ds_dir):
            for fn in files:
                st = os.stat(os.path.join(root, fn))
                file_count += 1
                total_bytes += st.st_size
                if st.st_mtime_ns > max_mtime_ns:
                    max_mtime_ns = st.st_mtime_ns
        manifest_path = repo_root / "data" / "manifests" / f"{sid}.json"
        source_sha = None
        if manifest_path.is_file():
            m = read_json(manifest_path)
            if isinstance(m, dict):
                source_sha = m.get("source_sha") or m.get("sha256")
        snapshot[sid] = {
            "exists": True,
            "file_count": file_count,
            "total_bytes": total_bytes,
            "max_mtime_ns": max_mtime_ns,
            "source_sha": source_sha,
        }
    return canonical_json_hash(snapshot)


def run_with_retries(fn: Callable[[], T], max_retries: int = 2, delay_sec: float = 0.5) -> T:
    """Execute fn with bounded retries on transient OSError."""
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except OSError as exc:
            last_exc = exc
            if attempt >= max_retries:
                raise
            time.sleep(delay_sec * (attempt + 1))
    assert last_exc is not None
    raise last_exc
