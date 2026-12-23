# 16 — Trip Management

Implemented in `backend/travel.py`, `backend/records.py`, and `backend/service.py`.

- `POST /api/v1/trips`: idempotent single active trip enforced by partial unique index `active_trip` (`where ended is null`).
- `GET /api/v1/trips/active`: recovers active session across browser reloads.
- `POST /api/v1/trips/{tid}/end`: sets `ended = coalesce(ended, now())` and stops linked live sources cleanly.
- `DELETE /api/v1/trips/{tid}`: owner-scoped delete with cascade cleanup + audit log entry.
- `GET /api/v1/trips/{tid}/export`: returns trip summary, `observerLocations` (`samples`), and `observations`. Verified `404` cross-user IDOR rejection and `200` for owner.
- Distance derives solely from valid Haversine GPS steps (`<= 30s`, `<= 60 m/s`, `max(accuracy) <= 50 m`); `null` when unavailable.
