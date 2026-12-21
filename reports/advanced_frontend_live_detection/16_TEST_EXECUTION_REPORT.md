# 16 — Test Execution Report

All tests executed genuinely on this machine; zero skipped core verification gates.

## Backend (`pytest backend/tests/test_backend.py -v`)
- **Result:** **`6 passed in 25.06s`** (`.venv_backend\Scripts\python.exe`)
  1. `test_gpu_guard_never_allocates_during_training` — PASSED (protects active GPU training PIDs, forces CPU execution mode safely)
  2. `test_bytetrack_session_isolation_and_expiration` — PASSED (unique per-session IDs, 2-stage low-confidence recovery, expiration after `max_time_lost`)
  3. `test_hazard_event_engine_dedup_and_unassessed_severity` — PASSED (temporal hit confirmation, dedup, approximate GPS provenance, `severity: None` / `unassessed`, stale GPS rejection)
  4. `test_public_contract_owner_isolation_and_persistence` — PASSED (strict `/api/v1/health` & `/overview`, `404` on `/api/v1/models` and `/internal/owner/registry`, session GPS route distance, restart persistence across SQLite WAL reload)
  5. `test_real_yolo11n_inference_on_legitimate_validation_image` — PASSED (live SHA-256 verification of `EXP-001-LOCAL-CONT\best.pt`, WebSocket binary frame real CPU inference, `INVALID_FRAME` rejection without fake detections, zero model/path leakage)
  6. `test_security_boundaries_owner_token_origin_and_uploads` — PASSED (`401`/`403`/`200` constant-time owner token gate, disallowed WebSocket Origin rejection, non-video upload rejection)

## Frontend Static, Build & Unit Verification
- `npm run typecheck` (`tsc --noEmit`): **PASS (`exit 0`)**
- `npm run lint` (`eslint src owner scripts tests e2e *.ts`): **PASS (`exit 0`)**
- `npm run build` (`tsc -p tsconfig.public.json && vite build && node scripts/audit-public.mjs`): **PASS (`2.33s`, `Public artifact audit passed for 68 files`)**
- `npm test` (`vitest run`): **PASS (`4/4` files, `30/30` tests)**

## End-to-End Browser & Accessibility Tests (Playwright Chromium, `--disable-gpu`)
- **Dev server (`npm run e2e`):** **PASS (`15/15` tests in `1.9m`)**
- **Production preview (`PREVIEW=1 npm run e2e`):** **PASS (`15/15` tests in `2.0m`)**
- Covered: clean startup, removed `/drive` redirect, retired owner/analytics routes + localStorage role claim rejection, source/asset leak checks, all 7 navigation routes responsive widths `320px–1920px`, WCAG 2.2 AA Axe checks (**0 violations** after fixing `Overlay` `role="region"`), WebGL fallback & reduced motion, video local preview + intercepted job contract + cancellation + export, MapLibre coordinate/pin fallback & tile-error handling, Live Detection clean unavailable states.

## Physical Hardware Testing Status (Requires User)
- Physical webcam stream capture and outdoor mobile GPS `watchPosition()` were **not** exercised in headless Chromium; exact manual test steps are provided in `19_STARTUP_AND_OPERATION_GUIDE.md`.
