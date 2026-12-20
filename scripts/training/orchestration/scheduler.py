"""Windows-safe detached background process launcher (survives VS Code / terminal closure)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .process_lock import is_pid_alive


def launch_detached_training(
    command: list[str],
    cwd: Path,
    logs_dir: Path,
    experiment_id: str,
) -> dict[str, Any]:
    """Launch a standalone detached Python process with persistent stdout/stderr and status JSON."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stdout_log = logs_dir / f"{experiment_id}_{ts}.stdout.log"
    stderr_log = logs_dir / f"{experiment_id}_{ts}.stderr.log"
    status_file = logs_dir / f"{experiment_id}.process.json"

    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    stdout_fh = stdout_log.open("a", encoding="utf-8")
    stderr_fh = stderr_log.open("a", encoding="utf-8")

    creationflags = 0
    if os.name == "nt":
        # Use CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW (DETACHED_PROCESS is mutually exclusive
        # with CREATE_NO_WINDOW on Win32). Keep close_fds=False so stdout/stderr file handles inherit cleanly.
        creationflags = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        )
        proc = subprocess.Popen(
            command,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=stdout_fh,
            stderr=stderr_fh,
            close_fds=False,
            creationflags=creationflags,
        )
    else:
        proc = subprocess.Popen(
            command,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=stdout_fh,
            stderr=stderr_fh,
            close_fds=True,
            start_new_session=True,
        )

    stdout_fh.close()
    stderr_fh.close()

    info = {
        "experiment_id": experiment_id,
        "pid": proc.pid,
        "command": command,
        "cwd": str(cwd),
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stdout_log": str(stdout_log),
        "stderr_log": str(stderr_log),
        "status": "RUNNING",
        "exit_code": None,
    }
    tmp = status_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, status_file)
    return info


def read_process_status(logs_dir: Path, experiment_id: str) -> dict[str, Any] | None:
    p = logs_dir / f"{experiment_id}.process.json"
    if not p.is_file():
        return None
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    pid = int(data.get("pid", -1))
    data["alive"] = is_pid_alive(pid)
    return data
