# 12 — Owner Workspace Isolation

## Public Frontend Guarantees
- `frontend/src/app/App.tsx` registers only 7 public routes: `/`, `/workspace`, `/live`, `/video`, `/map`, `/trips`, `/alerts`, `/settings`.
- Zero links, routes, or localStorage role flags expose `frontend/owner/model-analytics/`.
- `frontend/vite.config.ts` blocks importing `owner/`, `recharts`, `tests/`, `e2e/`, `scripts/`, `reports/`, and `public/` at resolve/load/dev-server time.
- `frontend/scripts/audit-public.mjs` scans every compiled artifact in `frontend/dist/` for forbidden internal tokens (`YOLO11`, `EXP-001`, `recharts`, `map50`, `best_checkpoint_path`, `.pt`, `.onnx`, `Bengaluru`, `MG Road`, `Live Drive`, `sourceMappingURL`, etc.).

## Public Backend Guarantees
- Public `/api/v1/*` Pydantic schemas use `ConfigDict(extra="forbid")`.
- Public health/live/session/job responses emit only an opaque `processingRef` (`rs-<12 hex>`), never model names, experiment IDs, checkpoint paths, dataset fingerprints, or raw error tracebacks.
- `GET /api/v1/models` is not registered (returns `404`).

## Private Owner Endpoint Boundary
- `GET /internal/owner/registry` is disabled by default (`ROADSENSE_OWNER_API_ENABLED=false`) and returns `404`.
- When explicitly enabled with a server-side token `>=24` characters (`ROADSENSE_OWNER_API_TOKEN`), requests require `Authorization: Bearer <token>` verified via constant-time `hmac.compare_digest` (`401` missing, `403` invalid).
- No fake login screen or client-side role toggle exists.
