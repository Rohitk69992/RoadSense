"""Bounded local test only, invoked by verify.py --model --benchmark."""

import secrets
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil
from fastapi.testclient import TestClient

from core import cfg, now, pool
from main import app
from private import gpu
from worker import heartbeat


def summary(label, data):
    cuts = statistics.quantiles(data, n=100, method="inclusive")
    print(label, len(data), *(round(cuts[i - 1], 2) for i in [50, 95, 99]))


def measure():
    assert "/rs_verify_" in cfg.db.get_secret_value()
    proc = psutil.Process()
    with TestClient(app, base_url=cfg.origin, headers={"origin": cfg.origin, "x-roadsense": "1"}) as x:
        heartbeat()
        creds = dict(email="perf@example.org", password=secrets.token_urlsafe(24))
        x.post("/api/v1/auth/register", json=creds).raise_for_status()
        x.post("/api/v1/auth/login", json=creds).raise_for_status()

        def get(_):
            start = time.perf_counter()
            x.get("/api/v1/overview").raise_for_status()
            return (time.perf_counter() - start) * 1000

        summary("overview ms", list(map(get, range(20))))
        with ThreadPoolExecutor(4) as t:
            summary("overview 4 threads ms", list(t.map(get, range(20))))
        sql = []
        with pool.connection() as c:
            for _ in range(25):
                start = time.perf_counter()
                c.execute("select count(*) from sessions where expires>now()").fetchone()
                sql.append((time.perf_counter() - start) * 1000)
        summary("sessions DB ms", sql)
        raw = Path(cfg.storage / "frame.jpg").read_bytes()
        path = "/api/v1/live/" + x.post("/api/v1/live").json()["id"]
        inf, live = [], []
        print("warm RSS", proc.memory_info().rss, "GPU", gpu())
        proc.cpu_percent()
        began = time.perf_counter()
        for i in range(20):
            start = time.perf_counter()
            res = x.post(
                path + "/frame",
                content=raw,
                params=dict(seq=i, stamp=now().isoformat()),
                headers={"content-type": "image/jpeg"},
            )
            res.raise_for_status()
            inf.append(res.json()["ms"])
            live.append((time.perf_counter() - start) * 1000)
        print("fps", round(20 / (time.perf_counter() - began), 2), "process CPU", proc.cpu_percent())
        x.delete(path).raise_for_status()
        summary("inference ms", inf)
        summary("frame API ms", live)
        with pool.connection() as c:
            print(
                "active after stop",
                c.execute("select count(*) n from sources where stopped is null").fetchall()[0]["n"],
            )
        print("final RSS", proc.memory_info().rss, "GPU", gpu())


if __name__ == "__main__":
    measure()
