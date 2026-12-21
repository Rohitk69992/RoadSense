# 15 — Security and Git Hygiene

## Secret Scanning (Gitleaks)
- Git history scan (`gitleaks detect --source . --no-banner --redact`): `10 commits scanned`, `~2.15 MB`, **0 leaks found**.
- New backend source scan (`gitleaks detect --no-git --source backend --no-banner --redact`): `~424 KB`, **0 leaks found**.
- Frontend source scan (`gitleaks detect --no-git --source frontend/src --no-banner --redact`): `~231 KB`, **0 leaks found**.

## Dependency & Public Artifact Audits
- `npm audit --omit=dev --audit-level=moderate`: **`found 0 vulnerabilities`**.
- `node scripts/audit-public.mjs`: **`Public artifact audit passed for 68 files`** (zero internal model names, experiment IDs, checkpoint paths, `.pt`/`.onnx`, `recharts`, `owner/`, `sourceMappingURL`, or legacy simulation terms).
- Backend runtime environment `.venv_backend/` and local database/uploads `.local/` are ignored by `.gitignore` (`.venv*/`, `.local/`, `*.sqlite3*`).

## Application Security Controls
- Strict CORS origin allowlist (no wildcard `*` with credentials).
- WebSocket Origin header check, max concurrent session cap (`4`), frame byte limit (`2 MB`), text control limit (`16 KB`), PIL decompression bomb / dimension guard (`<= 4096 px`).
- Bounded single-slot frame queue preventing memory exhaustion from stalled inference.
- Security response headers on all API routes: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`.
- Global exception handler strips tracebacks, filesystem paths, and internal metadata.
- Rate limiter (`180 req/min` default sliding window on `/api/v1/*`).
- Owner endpoint `/internal/owner/registry` fails closed (`404` when disabled, `401`/`403` constant-time Bearer token check when enabled).
- Raw video files are deleted unconditionally in `finally` unless explicitly opted in server-side.
- Zero commits, pushes, or branch merges executed. Main ML worktree `C:\final_year_project` and reference worktree `C:\RoadSense-WebApp` remain untouched.
