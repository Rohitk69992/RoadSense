# 27 — Frontend-Backend Integration

- **Same-origin delivery:** FastAPI serves audited `frontend/dist/` assets and injects `<meta name="rs-integrated" content="1">` into `index.html`, activating cookie-based auth in `frontend/src/api/session.ts` and `Access.tsx` while keeping standalone dev mode cleanly unconfigured.
- **Verified frontend checks (`C:\RoadSense-WebApp\frontend\`):**
  - `npm run typecheck`: PASS (`exit 0`)
  - `npm run lint`: PASS (`exit 0`)
  - `npm run build`: PASS (`1.88s`, `Public artifact audit passed for 33 files`)
  - `npm test`: PASS (`3/3` files, `25/25` tests)
  - `npm audit --omit=dev --audit-level=moderate`: **`found 0 vulnerabilities`**
- **Verified end-to-end browser flow (`verify.py --model --browser` / `integration.mjs`):**
  - Registration -> login -> reload session restoration -> `/private` `403` for driver -> notification preference update -> trip start -> camera consent + GPS consent -> real YOLO11n ONNX inference (`Frame 5 · 109 ms inference · 145 ms total · 4.9 FPS`) -> yellow canvas bounding box verified -> stop camera releases `video.srcObject` -> end trip -> map observer marker renders with OSM aborted -> alert ack -> trip export -> video upload/processing/download -> sign out -> owner login -> `/private` dashboard renders `artifacts`.
