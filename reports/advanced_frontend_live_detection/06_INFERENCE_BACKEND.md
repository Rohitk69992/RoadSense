# 06 — Inference Backend

Implemented in `backend/` using Python 3.11 inside an isolated CPU-safe virtualenv (`.venv_backend`, provisioned with `uv` using `torch==2.16.0+cpu` so CUDA cannot collide with active `EXP-002` training).

## Endpoints
- `GET /api/v1/health` — strict `HealthResponse` (opaque `processingRef`, `capabilities`, `online`/`degraded`).
- `GET /api/v1/overview` — verified DB-backed `events`, `trips`, `alerts` (`[]` when empty, `null` when DB unavailable).
- `GET /api/v1/settings`, `PATCH /api/v1/settings/notifications`, `POST /api/v1/alerts/{id}/ack`.
- `POST /api/v1/jobs`, `GET /api/v1/jobs/{id}`, `DELETE /api/v1/jobs/{id}` — async MP4/WebM analysis using active adapter + per-job `SessionByteTracker`, deleting temp upload files in `finally` unless `ROADSENSE_PERSIST_RAW_VIDEO=true`.
- `GET /api/v1/live/status` — runtime capabilities, database kind, execution mode (`cpu`/`gpu`/`unavailable`), opaque `processingRef`.
- `POST /api/v1/live/sessions`, `GET /api/v1/live/sessions`, `GET /api/v1/live/sessions/{id}`, `POST /api/v1/live/sessions/{id}/gps`, `POST /api/v1/live/sessions/{id}/end`.
- `WS /api/v1/live/sessions/{id}/ws` — binary frame protocol (`>IQ` header: `uint32 frameId`, `uint64 timestampMs` + image bytes) plus JSON control messages (`gps`, `config`). Bounded single-slot `asyncio.Queue(maxsize=1)` drops stale frames and tracks `droppedFramesTotal`.
- `GET /internal/owner/registry` — fail-closed `404` unless `ROADSENSE_OWNER_API_ENABLED=true` and valid `Bearer` token (`>=24` chars, constant-time compare).

## Competing-Workload GPU Guard (`backend/models/gpu_guard.py`)
- Inspects `psutil` for running `scripts.training.local train` processes and `nvidia-smi` for free VRAM.
- Refuses CUDA allocation when training is active or free VRAM `< 1400 MiB`; cleanly executes on CPU when `ROADSENSE_ALLOW_CPU_FALLBACK=true` while reporting exact execution mode (`cpu`) and reason.
