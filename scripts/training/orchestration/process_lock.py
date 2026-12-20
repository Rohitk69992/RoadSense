"""PID-verified process locks with stale-lock recovery and graceful stop sentinels."""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def is_pid_alive(pid: int) -> bool:
    """Cross-platform check whether a PID is currently running (uses psutil when available)."""
    if pid <= 0:
        return False
    try:
        import psutil

        return psutil.pid_exists(pid) and psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
    except ImportError:
        pass
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        kernel32.CloseHandle(h)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class ProcessLock:
    """Exclusive lock file preventing duplicate training runs on the same experiment/GPU."""

    def __init__(self, lock_path: Path, experiment_id: str) -> None:
        self.lock_path = lock_path
        self.experiment_id = experiment_id
        self.acquired = False

    def acquire(self) -> dict[str, Any]:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        if self.lock_path.is_file():
            try:
                existing = json.loads(self.lock_path.read_text(encoding="utf-8"))
                old_pid = int(existing.get("pid", -1))
                if is_pid_alive(old_pid) and old_pid != os.getpid():
                    raise RuntimeError(
                        f"Duplicate training prevented: lock {self.lock_path.name} held by active PID {old_pid} "
                        f"(experiment={existing.get('experiment_id')}, started={existing.get('started_at')})."
                    )
            except (json.JSONDecodeError, ValueError, OSError):
                # Corrupt/stale lock -> reclaim cleanly
                pass
            self.lock_path.unlink(missing_ok=True)

        payload = {
            "pid": os.getpid(),
            "experiment_id": self.experiment_id,
            "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        # Atomic exclusive create
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        try:
            fd = os.open(str(self.lock_path), flags)
        except FileExistsError:
            raise RuntimeError(f"Lock contention on {self.lock_path}")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
            fh.write("\n")
        self.acquired = True
        return payload

    def release(self) -> None:
        if self.acquired:
            try:
                if self.lock_path.is_file():
                    data = json.loads(self.lock_path.read_text(encoding="utf-8"))
                    if int(data.get("pid", -1)) == os.getpid():
                        self.lock_path.unlink(missing_ok=True)
            except Exception:
                self.lock_path.unlink(missing_ok=True)
            self.acquired = False

    def __enter__(self) -> dict[str, Any]:
        return self.acquire()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


def request_graceful_stop(stop_file: Path, reason: str = "User requested graceful stop") -> Path:
    stop_file.parent.mkdir(parents=True, exist_ok=True)
    stop_file.write_text(
        json.dumps({"requested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "reason": reason}) + "\n",
        encoding="utf-8",
    )
    return stop_file


def clear_stop_request(stop_file: Path) -> None:
    stop_file.unlink(missing_ok=True)


def stop_requested(stop_file: Path) -> bool:
    return stop_file.is_file()
