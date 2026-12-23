# 12 — Live Camera Streaming

Transport selected: **sequential acknowledged HTTP `POST /api/v1/live/{sid}/frame`** (`image/jpeg`, `<= 1 MiB`) rather than WebSocket/WebRTC, because single-in-flight request/response gives natural backpressure with zero stale queue buildup, native cookie/CSRF middleware reuse, and exact frame/timestamp/dimension pairing in `Live.tsx`.

## Verified Safeguards (`travel.py`, `Live.tsx`)
- Requires authenticated session, ready deployed model, and explicit user button click (`Start camera`).
- Concurrency cap (`RS_LIVE_LIMIT=3`) enforced via PostgreSQL `pg_advisory_xact_lock(hashtext('live'))`.
- Strictly rejects duplicate/stale frames (`409`), non-JPEG (`415`), oversized payload (`413`), dimensions outside `32..1920` (`422`), and stale timestamps (`> RS_AGE=3s`).
- Client verifies `seq`, `source`, `width`, `height`, and `at` match before drawing canvas bounding boxes; drops stale replies (`> maxAge`) and releases `MediaStreamTrack` + geolocation watcher + `DELETE /live/{sid}` on stop/hidden/unmount.
- Verified in real headless Chromium (`integration.mjs`): `Frame 5 · 109 ms inference · 145 ms total · 4.9 FPS`, yellow bounding-box pixel check passed, `video.srcObject === null` after stop, `active after stop 0` in DB benchmark.
