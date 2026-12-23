# 28 — Deployment and Infrastructure

Artifacts prepared under `C:\RoadSense-WebApp\backend\`:
- `Dockerfile`: multi-stage (`node:24-bookworm-slim` -> `uv` Python 3.11 -> slim runtime), non-root user `10001`, explicit `RS_STORAGE=/var/roadsense` and `RS_DIST=/opt/frontend/dist`.
- `compose.yaml`: `postgis/postgis:17-3.5` DB, `migrate` (`bootstrap.py`), `api` (`127.0.0.1:8123:8000`), `worker` (`worker.py`), `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `tmpfs: /tmp`, memory/CPU/PID limits, healthchecks, graceful `35s` stop.
- `Caddyfile`: HTTPS termination template with `max_size 68157440` (`~65 MB`) and `125 s` header timeout matching upload route.
- `deployment.example`: env variable template without secrets.

**External blocker:** Docker engine is **not** installed on this Windows workstation, so container image build and Compose runtime execution could not be executed locally (CI workflow runs `docker build -f backend/Dockerfile`).
