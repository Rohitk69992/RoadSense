# 08 — Object Tracking

Implemented in `backend/tracking/bytetrack.py` (`SessionByteTracker`).

## Design
- Genuine per-session implementation following ByteTrack (Zhang et al., ECCV 2022) using:
  - 8-state constant-velocity Kalman filter `[cx, cy, a, h, vx, vy, va, vh]`
  - Vectorized IoU cost matrices
  - Two-stage association (high-confidence detections first, then low-confidence detections recovering occluded tracks) solved via `scipy.optimize.linear_sum_assignment`
- Chosen over `ultralytics` built-in ByteTrack because `.venv_yolo` lacked the `lap` package and isolating tracking behind `SessionByteTracker` avoids hidden global tracker state and couples cleanly to any future model adapter (RF-DETR, D-FINE, YOLO26x).

## Isolation & Lifecycle
- One fresh `SessionByteTracker` per WebSocket session and per video job.
- Track IDs scoped by session prefix (e.g., `ses-abc123-t1`).
- Stale tracks expire after `max_time_lost = 18` unmatched frames.
- `tracker.reset()` runs explicitly in the WebSocket `finally` teardown block.
- Never fabricates track IDs when tracking is inactive (`trackerActive` boolean reported explicitly).
