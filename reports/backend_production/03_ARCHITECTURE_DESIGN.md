# 03 — Architecture Design

Modular monolith (`C:\RoadSense-WebApp\backend\`) with explicit module boundaries, zero circular imports, same-origin SPA hosting, and a separate durable worker process sharing PostgreSQL as the transactional source of truth.

```mermaid
flowchart LR
  Browser["React SPA + /private"] -->|"Same-origin HTTPS + HttpOnly Cookie + X-RoadSense:1"| API["FastAPI (main.py)"]
  API --> Auth["auth.py / confirmation.py"]
  API --> Travel["travel.py / records.py"]
  API --> Media["media.py"]
  API --> Private["private.py (owner only)"]
  API --> Vision["vision.py (ONNX Runtime CPU)"]
  API --> PG[("PostgreSQL 18 (18 tables, GiST / optional PostGIS)")]
  Worker["worker.py (PyAV + SMTP + Cleanup)"] --> PG
  Worker --> Vision
  Worker --> Storage[("Local .local/media UUID storage")]
  Media --> Storage
  Registry["registry.py (offline CLI)"] -->|"SHA-256 verified ONNX"| Storage
  Registry --> PG
```

## Module Map
- `core.py`: Pydantic `Settings` (`RS_*`), pooled `psycopg` connection pool, UTC clock, SHA-256 digest, `current`/`owner` deps, PostgreSQL atomic `rate()`.
- `main.py`: FastAPI bootstrap, Host/Origin/CSRF/size/timeout middleware, structured JSON logs, CSP/HSTS headers, `/health/live`, `/health/ready`, SPA routing.
- `auth.py`, `confirmation.py`: Argon2id identity, sessions, CSRF, email confirmation/recovery.
- `service.py`, `contracts.py`: strict public Pydantic projections matching frontend Zod schemas.
- `travel.py`, `records.py`: trips, live camera sessions, consent-gated GPS, IoU tracking, alert deduplication, nearby viewport queries.
- `media.py`, `worker.py`: magic-byte upload validation, idempotent job submission, `FOR UPDATE SKIP LOCKED` durable leases, PyAV transcoding, retry backoff + jitter, retention cleanup, SMTP queue.
- `vision.py`, `export.py`, `registry.py`: safe `weights_only=True` PyTorch->ONNX offline export, immutable SHA-256 ONNX loader, deployment history.
- `private.py`, `private.html`, `private.js`: owner-gated diagnostics, historical registry snapshot, deployment switching.
- `local.py`, `verify.py`, `backup.py`, `benchmark.py`, `bootstrap.py`, `serve.py`: ops, test isolation, Fernet backup verification, profiling.
