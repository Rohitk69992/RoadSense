# 14 — Geospatial and GPS Engineering

- Explicit per-session consent toggle (`PUT /api/v1/live/{sid}/location?enabled=true`) required before `POST /location` accepts samples (`403` otherwise).
- Strict coordinate/accuracy bounds (`lat -90..90`, `lng -180..180`, `accuracy > 0`, `observed` fresh within `RS_SAMPLE_AGE=10s`).
- Observer provenance strictly marked **`verified: false, source: "receiver"`** (`contracts.Observer`), never presented as exact pothole coordinates.
- Trip distance accumulates via Haversine (`distance()` in `records.py`) only when consecutive samples are `<= 30 s` apart, imply speed `<= 60 m/s`, and have `max(accuracy) <= 50 m`.
- Viewport map queries (`POST /api/v1/maps/nearby`) use PostgreSQL GiST index `point(lng,lat) <@ box(...)`, plus `ST_DWithin(g.geo, ...)` automatically when PostGIS is installed (local PG 18.4 currently has `postgis_available = 0`, using native GiST + exact Haversine radius post-filter).
- Verified in `test_processing` (`nearby` returned `1` observation with `observer.verified is False`) and `integration.mjs` (observer circle rendered with tiles aborted).
