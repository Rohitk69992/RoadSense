# 14 — Data Provenance Audit

| Data Category | Operational Source | Unknown / Missing Representation | Fabricated Data Present? |
| --- | --- | --- | --- |
| Live camera feed | `navigator.mediaDevices.getUserMedia()` | Explicit off/error/permission-denied placeholder | **No** |
| Detection boxes & confidences | FastAPI `UltralyticsYoloAdapter` (`EXP-001-LOCAL-CONT/best.pt`) | Empty array / stale box removal after `1500 ms` | **No** |
| Track IDs | Per-session `SessionByteTracker` | `null` / `Tracking: Inactive` | **No** |
| GPS coordinates & accuracy | `navigator.geolocation.watchPosition()` | `GPS unavailable` / `Stale` / `Denied` | **No** |
| Speed & heading | Browser `GeolocationCoordinates.speed/heading` | `Unavailable` | **No** |
| Map hazard markers | Persisted `HazardEventRow` with fresh verified GPS | Empty map prompt (no predefined pins) | **No** |
| Travelled route | Ordered `GpsSampleRow` points (`>=2` points) | No line drawn / `distanceKm: null` | **No** |
| Hazard severity | Explicitly uncalibrated | `severity: null`, `severityStatus: "unassessed"` | **No** |
| Distance / pothole depth | Explicitly uncalibrated | `depth: null`, `Distance unavailable` | **No** |
| Inference FPS / latency | Backend `perf_counter()` + client 5 s sliding window | `Unavailable` (never `0`) | **No** |
| 3D landing road / cavity / globe | Procedural geometry + Natural Earth `land.ts` | Clearly labelled decorative/explanatory only | **No operational records** |
| Legacy simulation / Live Drive | Removed | Routes redirect to `/workspace` | **No** |
