# 13 — Tracking and Hazard Deduplication

Implemented in `backend/records.py` (`associate`, `record`, `events`).

- Associates frame detections to active tracks within the last `2 s` and `<= 3` sequence steps using greedy maximum IoU (`>= RS_ASSOCIATION=0.3`).
- Separates frame `observations` from `tracks` and `alerts` (`alerts.track` unique constraint guarantees at most one alert per tracked object).
- Alert creation requires `hits >= RS_PERSISTENCE` (`3`), fresh frame (`<= RS_AGE=3s`), and per-source cooldown (`>= RS_COOLDOWN=15s`).
- Verified in `test_math` (`associate` IoU link test) and `test_processing` (4 identical live JPEG frames produce exactly **`1` event and `1` alert**).
- Future enhancement: replace greedy IoU with Kalman-filtered ByteTrack when multi-object fast-motion road sequences warrant it.
