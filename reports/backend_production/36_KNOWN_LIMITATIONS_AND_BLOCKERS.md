# 36 — Known Limitations and Blockers

1. **Docker engine unavailable locally:** `Dockerfile` and `compose.yaml` cannot be built/executed on this workstation; CI validates container build remotely.
2. **PostGIS absent on local Windows PostgreSQL 18.4:** `pg_available_extensions` reports `0` PostGIS entries; native GiST `point(lng,lat)` + Haversine filter operates locally while `compose.yaml` ships `postgis/postgis:17-3.5`.
3. **No HTTPS domain / reverse proxy live:** Local server uses loopback `http://127.0.0.1`. `Caddyfile` is provided as deployment template.
4. **No live SMTP credentials configured:** Email confirmation, password recovery, and email alert delivery honestly return `503` / stay unavailable until `RS_SMTP_*` and HTTPS origin are configured.
5. **Physical webcam & outdoor mobile GPS field verification pending:** Automated browser verification used Chromium fake-device fixtures (`camera.y4m` + synthetic geolocation).
6. **Model limitations & licensing:** Only `YOLO11n` (`EXP-001-LOCAL-CONT`) is validated (`AGPL-3.0 / Enterprise`). `EXP-002` (`YOLO11x`) is `INTERRUPTED`; remaining architectures are unprovisioned.
7. **Single-frame observer GPS only:** Without calibrated camera intrinsics/extrinsics, mapped coordinates are observer positions (`verified: false`), not exact physical pothole locations.
8. **No Redis / multi-host load balancer / OpenTelemetry collector:** Appropriately deferred for single-host scope.
