# 35 — Hardcoding and Mock Data Audit

- **Database accounts:** `accounts_count = 0` on local cluster. No default owner/user password exists anywhere in source.
- **Locations & GPS:** Zero hardcoded city names or default coordinates in production backend or frontend code (`audit-public.mjs` enforces absence of `Bengaluru`/`MG Road`/`Live Drive`).
- **Detections & metrics:** All bounding boxes, confidences, timestamps, FPS, inference ms, DB counts, and latency percentiles originate from real `onnxruntime`, `perf_counter()`, `psutil`, `nvidia-smi`, and PostgreSQL queries.
- **Fixtures isolated:** `camera.y4m`, `frame.jpg`, and `check.mp4` reside strictly under gitignored `backend/.local/` and are used only by `verify.py` / `integration.mjs`.
- **Disabled services fail honestly:** Missing SMTP returns `503`; missing worker/model returns `degraded` / `503`; uncalibrated depth/distance/severity remain explicitly unknown.
