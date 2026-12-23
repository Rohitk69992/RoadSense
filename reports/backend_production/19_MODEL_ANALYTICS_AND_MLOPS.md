# 19 — Model Analytics and MLOps

Implemented in `backend/registry.py`, `backend/private.py`, `backend/private.html`, and `backend/private.js`.

- Live PostgreSQL `experiments` table imports historical CSV snapshots (`EXP-001` through `EXP-006`) distinguishing `COMPLETE`, `INTERRUPTED` (`EXP-002`), `TRAINABLE_OPTIMIZED`, and `BLOCKED_PENDING_COMPATIBILITY`.
- `models` table tracks verified SHA-256 ONNX digests, source checkpoint SHA-256, input size, and byte size.
- `deployments` table records append-only model selection history with actor UUID and advisory-locked atomic switching (`POST /api/v1/owner/deploy/{mid}`).
- `/private` clearly states: *"Registry values are historical validation results. Compare only matching splits, fingerprints, resolutions and evaluation protocols."*
- Only verified `EXP-001-LOCAL-CONT` (`YOLO11n`, `640px`, digest `2da3f312ee1f...`) is deployed.
