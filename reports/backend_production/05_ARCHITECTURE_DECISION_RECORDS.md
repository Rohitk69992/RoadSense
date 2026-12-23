# 05 — Architecture Decision Records

## ADR-001: Modular Monolith + Separate Worker Process
- **Decision:** Run FastAPI API (`serve.py`/`uvicorn`) and durable job/maintenance worker (`worker.py`) from one codebase over PostgreSQL.
- **Why:** Eliminates microservice overhead and message brokers (Redis/Kafka/RabbitMQ) while keeping long-running PyAV video inference and SMTP retries restart-safe via `FOR UPDATE SKIP LOCKED` leases.

## ADR-002: PostgreSQL 18 Native GiST + Conditional PostGIS Migration
- **Decision:** Use `point(lng,lat)` GiST indexing unconditionally and conditionally add `GEOGRAPHY(POINT, 4326)` + `ST_DWithin` when `postgis` is available (`migrations/versions/base.py`).
- **Why:** Local Windows PostgreSQL 18.4 lacks PostGIS binaries (`pg_available_extensions` count `0`), while Docker Compose uses `postgis/postgis:17-3.5`.

## ADR-003: Same-Origin Cookie Sessions + Header CSRF Guard
- **Decision:** Use opaque 40-byte server-side DB sessions (SHA-256 hashed at rest) in `HttpOnly`, `SameSite=Strict`, HTTPS-`Secure` cookies plus mandatory `Origin == RS_ORIGIN` and `X-RoadSense: 1` on mutating requests.
- **Why:** Eliminates JWT secret rotation complexity and token theft via XSS/localStorage; instant server-side revocation.

## ADR-004: Safe Offline ONNX Export Instead of Runtime PyTorch Pickle Loading
- **Decision:** Export validated YOLO11n checkpoint offline (`export.py`, `weights_only=True` + explicit `safe_globals`) to content-addressed SHA-256 `.onnx`, served via `onnxruntime` CPU provider.
- **Why:** Prevents arbitrary pickle execution at runtime, avoids PyTorch CUDA contention with ML training, and keeps runtime image lean (`~183 MB` warm RSS).

## ADR-005: Strict Column-Level PostgreSQL Privileges for `service` Role
- **Decision:** Runtime API connects as `service`, NOT cluster superuser; `service` cannot insert/update `accounts.owner`, `accounts.id`, or delete `audit`/`deployments`.
- **Why:** Database-enforced defense-in-depth against mass assignment and audit tampering.
