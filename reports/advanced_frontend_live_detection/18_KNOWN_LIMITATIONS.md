# 18 — Known Limitations

1. **Active GPU training limits live inference to CPU today:** `EXP-002` (YOLO11x) actively occupies `~3349 / 4096 MiB` on the RTX 3050 Laptop GPU. The backend competing-workload guard intentionally keeps live inference on CPU (`~4.26 FPS` at 640 px) until training completes.
2. **Physical camera & mobile GPS verification requires manual user hardware testing:** Automated browser tests run headless Chromium without a physical webcam or real outdoor GPS receiver. Exact manual test steps are in `19_STARTUP_AND_OPERATION_GUIDE.md`.
3. **Approximate camera-frame GPS only:** Without intrinsic/extrinsic camera calibration and ground-plane projection, mapped hazard coordinates represent the carrier device's GPS position at capture time (with explicit `accuracyMeters`), not exact world coordinates of the pothole.
4. **No calibrated physical depth or hazard severity engine:** Detection confidence is not physical severity; severity remains explicitly `unassessed` (`null`).
5. **PostGIS extension unavailable locally:** PostgreSQL 14 & 18 services are running on Windows, but PostGIS extension binaries are not installed in PostgreSQL 18. SQLite WAL (`.local/roadsense.sqlite3`) is used locally, with PostgreSQL/PostGIS migration SQL prepared at `backend/db/migrations/001_initial_postgis.sql`.
6. **Public OpenStreetMap tile usage:** OSM raster tiles are gated behind user consent and carry proper attribution, but production high-traffic deployment requires a self-hosted or commercial tile provider respecting tile usage policies.
7. **Owner authentication not yet provisioned:** `GET /internal/owner/registry` uses fail-closed optional token gating (`404` by default). Full multi-user OAuth/session MFA authentication remains future work per `reports/workspace_separation/05_FUTURE_AUTHORIZATION_CONTRACT.md`.
8. **Baseline YOLO11n detection accuracy:** `EXP-001-LOCAL-CONT` (`mAP50 = 0.424`, `AP_small = 0.013`) is an experimental baseline. Expect missed small potholes and occasional false positives (`negative_image_fpr = 7.3%`).
9. **Non-YOLO architectures pending:** RF-DETR Large, D-FINE Large, and RF-DETR 2XL adapters are interface-ready stubs awaiting isolated Python environments and training completion.
10. **MapLibre GL / Three.js bundle size:** Initial public landing loads lazy WebGL chunks; operational routes avoid mounting Three.js scenes.
