# 02 — Backend Requirements

## Functional Requirements
- Account registration (configurable via `RS_REGISTRATION`), Argon2id login, logout, password change, session listing/revocation, SMTP-gated recovery/confirmation, and regular-user deletion (`owner` deletion blocked until transfer).
- Strict separation between public SPA routes (`/`, `/workspace`, `/live`, `/video`, `/map`, `/trips`, `/alerts`, `/settings`) and private owner workspace (`/private`, `/api/v1/owner`, `/api/v1/owner/deploy/{mid}`, `/api/v1/owner/openapi`).
- Real `YOLO11n` ONNX inference on live JPEG frames (`POST /api/v1/live/{sid}/frame`) and uploaded MP4/WebM recordings (`POST /api/v1/jobs`).
- Explicit consent-gated observer GPS (`PUT/POST /api/v1/live/{sid}/location`) with freshness checks and honest `verified: false` observer provenance.
- Durable trip lifecycle, hazard observation tracking/persistence deduplication, alert acknowledgement, notification delivery tracking, and authorized JSON/MP4 export.

## Non-Functional Requirements
- Zero hardcoded credentials, coordinates, metrics, detections, or mock fallbacks.
- Least-privilege PostgreSQL runtime role (`service`) with column-level `accounts` grants.
- Loopback-safe development cluster (`local.py`) with isolated disposable verification DBs (`verify.py`).
- Bounded CPU/memory execution (`intra_op_num_threads=2`, `limit_concurrency=48`, statement timeout `8s`, lock timeout `3s`).
