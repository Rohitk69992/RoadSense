import shutil
import statistics
import subprocess
import threading
from collections import deque
from pathlib import Path
from uuid import UUID

import psutil
from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from core import User, audit, cfg, fail, owner, pool
from vision import deployed, runtime

routes = APIRouter(dependencies=[Depends(owner)])
measurements: deque = deque(maxlen=2048)
guard = threading.Lock()


@routes.get("/private")
def dashboard():
    return FileResponse(Path(__file__).resolve().parent / "private.html")


@routes.get("/private/app.js")
def script():
    return FileResponse(Path(__file__).resolve().parent / "private.js", media_type="text/javascript")


@routes.get("/api/v1/owner/openapi")
def schema(request: Request):
    return request.app.openapi()


@routes.post("/api/v1/owner/deploy/{mid}", status_code=204)
def deploy(mid: UUID, user: User = Depends(owner)):
    with pool.connection() as c:
        c.execute("select pg_advisory_xact_lock(hashtext('deploy'))")
        model = c.execute("select * from models where id=%s", (mid,)).fetchone()
        if not model:
            fail(404, "Unknown artifact")
        if not runtime.ready(model):
            fail(503, "Artifact unavailable")
        active = deployed(c)
        if not active or active["id"] != mid:
            c.execute("insert into deployments(model,actor) values(%s,%s)", (mid, user.id))
            audit(c, user.id, "model selected")


def gpu():
    if not shutil.which("nvidia-smi"):
        return None
    try:
        return subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader",
            ],
            text=True,
            timeout=2,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


@routes.get("/api/v1/owner")
def metrics():
    with guard:
        values = list(measurements)
    with pool.connection() as c:
        active = deployed(c)
        ready = runtime.ready(active)
        report: dict = {
            name: c.execute(query).fetchall()
            for name, query in {
                "registry snapshot": "select name,architecture,status,snapshot,imported from experiments order by imported desc limit 200",
                "artifacts": "select * from models",
                "deployment history": "select id,model,created from deployments order by id desc limit 50",
                "jobs": "select status,count(*) total,error from jobs group by status,error",
                "worker heartbeat": "select touched,model from workers order by touched desc limit 20",
                "audit": "select action,created from audit order by id desc limit 50",
                "inference ms": "select model,kind,count(*) frames,percentile_cont(array[0.5,0.95,0.99]) within group(order by ms) percentiles from frames join sources s on s.id=frames.source group by model,kind",
                "activity": "select count(*) sessions from sessions where expires>now()",
            }.items()
        }
    times = [r[0] for r in values]
    span = values[-1][2] - values[0][2] if values else 0
    report["runtime"] = dict(
        ready=ready,
        active=active["id"] if active else None,
        device=getattr(runtime.model, "device", None),
        cpuPercent=psutil.cpu_percent(0.1),
        gpuUsageUsedTotal=gpu(),
        memoryAvailable=psutil.virtual_memory().available,
        rss=psutil.Process().memory_info().rss,
        diskFree=shutil.disk_usage(cfg.storage).free,
        pool=pool.get_stats(),
        requests=len(times),
        requestsPerSecond=(len(times) - 1) / span if span else None,
        errors=sum(v[1] >= 400 for v in values),
        medianMs=statistics.median(times) if times else None,
    )
    return report
