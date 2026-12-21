# 09 — GPS and Geospatial Association

## Client Tracking (`frontend/src/services/gpsWatch.ts`)
- Explicit permission button (`Enable GPS`); never requests location on mount.
- Uses `navigator.geolocation.watchPosition({ enableHighAccuracy: true, maximumAge: 3000, timeout: 10000 })`.
- Captures latitude, longitude, `accuracyMeters`, `speedMps` (when genuinely provided), `headingDeg` (when genuinely provided), and ISO timestamp.
- Marks state explicitly as `idle`, `requesting`, `active`, `stale` (`>15s` since last reading), `denied`, `unavailable`, or `error`.
- Clears watcher via `clearWatch()` on stop or unmount.
- No hardcoded fallback cities, no IP geolocation substitution, and full support for running camera inference unmapped without GPS.

## Geographical Correctness Invariant
- Device GPS is the camera carrier's position, **not** the exact pothole world coordinate.
- Backend `HazardEventEngine` associates only **fresh** (`<= 15 s` old) GPS readings and records:
  - `locationStatus`: `"approximate"` or `"unmapped"`
  - `locationAssociationMethod`: `"camera_frame_gps_approximate"` or `"none_gps_unavailable"`
  - `locationUncertaintyMeters`: receiver `accuracyMeters`
  - `gps.source`: `"associated"`, `gps.observedAt`, `headingDeg`, `speedMps`
- Zero fabricated distance, physical pothole width/depth, or time-to-collision estimates.

## Map Rendering (`frontend/src/shared/LiveMap.tsx`, `Geo.tsx`)
- Genuine **MapLibre GL JS 6.23.0** interactive map with monochrome-styled OpenStreetMap raster tiles, proper attribution (`© OpenStreetMap contributors`), explicit user tile-loading consent button, zoom/bearing/3D-tilt/follow-user controls, GeoJSON accuracy circle polygon, actual travelled `LineString` route, and GeoJSON clustering + clickable `.pin` markers.
