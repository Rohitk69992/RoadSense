# 17 — Risk and Alert Engine

- **Separation of signals:** Detection confidence, tracking persistence (`hits >= 3`), freshness (`<= 3 s`), and cooldown (`>= 15 s`) are kept explicitly separate from physical pothole severity/depth (which remain **unknown / unassessed**).
- **Alert deduplication:** `alerts.track` unique constraint guarantees one alert per persistent track.
- **Advisory channels:**
  - In-app alert feed (`GET /overview`, `POST /alerts/{aid}/ack`).
  - Browser notifications (optional, explicit permission, deduplicated via `tag: response.alert`).
  - Web Audio tone chime (optional, respects `settings.notifications.buzzer`).
  - Email advisory queue (disabled unless `RS_SMTP_*` + `https:` + verified account confirmation exist).
- **Safety framing:** `Live.tsx` displays `Advisory only. Set up while parked... Distance, depth and physical severity are unknown.` Zero autonomous vehicle control exists.
