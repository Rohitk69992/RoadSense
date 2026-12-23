# 09 — Authorization and Owner Isolation

- **Role model:** `accounts.owner` boolean enforced exclusively by FastAPI dependency `owner()` (`core.py:128`) and database column-level privilege revocation (`service` cannot set or update `owner`).
- **Public/user boundaries verified in `test_service.py` & `integration.mjs`:**
  - Anonymous: `/private` -> `401`, `/private/app.js` -> `401`, `/api/v1/owner` -> `401`.
  - Regular user: `/private` -> `403`, `/private/app.js` -> `403`, `/api/v1/owner` -> `403`, mass-assignment `{"owner": true}` on register -> `422`.
  - Owner: `/private` -> `200`, `/api/v1/owner` -> `200`, `/api/v1/owner/openapi` -> `200`, after logout `/private/app.js` -> `401`.
- **IDOR / BOLA protections verified (`test_trips`, `test_processing`, `test_security_idor_and_contract_boundaries`):**
  - Cross-user `DELETE /trips/{tid}` -> `404`
  - Cross-user `GET /trips/{tid}/export` -> `404`
  - Cross-user `DELETE /sessions/{sid}` -> `404`
  - Cross-user `POST /alerts/{aid}/ack` -> `404`
  - Cross-user `GET /jobs/{id}` and `/jobs/{id}/download` -> `404`
- **Public API contract hygiene:** `contracts.py` uses `ConfigDict(extra="forbid")`, exposing only opaque UUID `processingRef` (`models.id`) — never experiment IDs, checkpoints, or metrics.
