# 10 — API Contracts

OpenAPI schema is disabled publicly (`docs_url=None, redoc_url=None, openapi_url=None`) and exposed exclusively to authenticated owners at `GET /api/v1/owner/openapi`.

| Route | Method | Auth | Contract / Status |
| --- | --- | --- | --- |
| `/health/live`, `/health/ready` | GET | Public | Process liveness; real DB + ONNX + worker readiness (`503` when degraded) |
| `/api/v1/auth/register`, `login`, `logout`, `me`, `password`, `recover`, `reset`, `challenge`, `confirm` | POST/GET | Mixed | Argon2id + HttpOnly cookie + CSRF header |
| `/api/v1/sessions`, `/api/v1/sessions/{sid}` | GET/DELETE | User | List/revoke own sessions |
| `/api/v1/users/me` | DELETE | User | Password-confirmed deletion (owner blocked) |
| `/api/v1/health`, `/overview`, `/detections` | GET | User | Strict `contracts.py` (`version: 1`, `extra="forbid"`) |
| `/api/v1/trips`, `/trips/active`, `/trips/{tid}/end`, `/trips/{tid}`, `/trips/{tid}/export` | POST/GET/DELETE | User | Trip lifecycle & export with observer locations |
| `/api/v1/live`, `/live/{sid}`, `/live/{sid}/location`, `/live/{sid}/frame` | POST/PUT/DELETE | User | JPEG binary frame inference + consent-gated GPS |
| `/api/v1/jobs`, `/jobs/{sid}`, `/jobs/{sid}/download` | POST/GET/DELETE | User | Idempotent (`Idempotency-Key`) async video jobs |
| `/api/v1/maps/nearby` | POST | User | Viewport bounding box (`GiST`) + optional PostGIS radius |
| `/api/v1/alerts/{aid}/ack`, `/notifications`, `/settings`, `/settings/notifications` | GET/POST/PATCH | User | Alert ack, honest delivery states, verified email prefs |
| `/private`, `/private/app.js`, `/api/v1/owner`, `/api/v1/owner/deploy/{mid}`, `/api/v1/owner/openapi` | GET/POST | Owner | Private ops dashboard & advisory-locked deployment switch |
