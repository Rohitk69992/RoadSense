# 38 — Production Readiness Checklist

| Gate | Status | Notes |
| --- | --- | --- |
| Backend startup, `/health/live`, `/health/ready` | **PASS** | Real DB + ONNX + worker checks |
| Real PostgreSQL 18.4 + idempotent Alembic migrations (`r1 -> r2`) | **PASS** | Verified on live & disposable DBs |
| Least-privilege runtime DB role (`service`) | **PASS** | Verified `(False, False, False)` on `accounts` owner/insert |
| Argon2id auth, cookie flags, CSRF, rotation, revocation | **PASS** | `logout()` cookie flags fixed & verified |
| Owner isolation & IDOR protection | **PASS** | Verified anonymous `401`, user `403`, cross-user `404`, owner `200` |
| Real `YOLO11n` ONNX inference + SHA-256 verification | **PASS** | `10.6 MB` graph, `p50 159.55 ms` CPU |
| Live camera framing, GPS consent, tracking dedup | **PASS (fixture)** | Chromium `integration.mjs` passed; real webcam/GPS pending |
| Video upload magic-bytes, streaming cap, durable worker, download | **PASS** | `media.py` cap fixed; `test_processing` + browser verified |
| Encrypted backup & isolated restore manifest comparison | **PASS** | `18 tables, 12 rows, 41472 bytes, 1.8s` |
| Secret scanning (`gitleaks`) & dependency audits | **PASS** | `0` leaks, `0` pip/npm vulnerabilities |
| HTTPS domain, external SMTP, PostGIS host, Docker build | **BLOCKED / PENDING** | Required before unrestricted `PRODUCTION_READY` |
| Real mobile device webcam/GPS & AGPL/dataset license approval | **PENDING** | Required before public/commercial launch |
