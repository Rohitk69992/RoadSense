# 30 — Test Execution Report

All tests executed genuinely on `2026-12-21` in `C:\RoadSense-WebApp`.

| Suite / Command | Outcome | Key Evidence |
| --- | --- | --- |
| `uv run --offline ruff format --check .` | **PASS** | `25 files already formatted` |
| `uv run --offline ruff check .` | **PASS** | `All checks passed!` |
| `uv run --offline mypy .` | **PASS** | `Success: no issues found in 25 source files` |
| `uv run --offline pip-audit --local` | **PASS** | `No known vulnerabilities found` |
| `uv run --offline python verify.py --model` | **PASS** | `10 passed, 1 warning in 16.81s` (disposable PG 18.4, Alembic `upgrade head` × 2, real YOLO11n ONNX, IDOR/owner/auth/MIME/rate-limit/video checks) |
| `uv run --offline python verify.py --model --benchmark` | **PASS** | See `31_PERFORMANCE_BENCHMARKS.csv` |
| `uv run --offline python verify.py --model --browser` | **PASS** | `integration.mjs` passed all assertions (`Frame 5 · 109 ms inference · 145 ms total · 4.9 FPS`, video download, `/private` owner view) |
| `uv run --offline python backup.py` | **PASS** | `Round trip verified 18 tables 12 rows 41472 dump bytes 1.8 seconds` |
| `frontend npm run typecheck / lint / build` | **PASS** | `build` in `1.88s`, `Public artifact audit passed for 33 files` |
| `frontend npm test` (Vitest) | **PASS** | `3/3` files, `25/25` tests |
| `frontend npm audit --omit=dev --audit-level=moderate` | **PASS** | `found 0 vulnerabilities` |

*Test note:* Initial run of the newly added `test_security_idor_and_contract_boundaries` returned `429 Too Many Requests` on `/auth/register`, directly confirming the PostgreSQL `6/600s` per-IP registration throttle works; clearing `limits` in the disposable `rs_verify_*` DB resolved test ordering and passed `10/10`.
