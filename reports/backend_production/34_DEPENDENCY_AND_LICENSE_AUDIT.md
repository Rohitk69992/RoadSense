# 34 — Dependency and License Audit

- **Python dependencies (`backend/pyproject.toml`, locked via `uv.lock`):** `fastapi`, `uvicorn`, `pydantic-settings`, `email-validator`, `argon2-cffi`, `psycopg[binary,pool]`, `alembic`, `sqlalchemy`, `python-multipart`, `numpy`, `onnxruntime`, `pillow`, `av`, `psutil`, `cryptography>=51.0.1`. `pip-audit --local`: **0 known vulnerabilities**.
- **Frontend production dependencies:** `npm audit --omit=dev --audit-level=moderate`: **0 vulnerabilities**.
- **Model licensing caution:** Baseline `YOLO11n` weights were trained with **Ultralytics (`AGPL-3.0 / Enterprise`)**. Commercial closed-source deployment requires either AGPL-3.0 compliance or an Ultralytics Enterprise license (or replacing weights with Apache 2.0 `RF-DETR Large` / `D-FINE Large` once trained).
- **Tile provider licensing:** OpenStreetMap public tile server enforces strict usage policies; commercial/high-traffic deployment requires self-hosted or commercial tiles.
