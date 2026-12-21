# 10 — Hazard Event Engine

Implemented in `backend/events/engine.py` (`HazardEventEngine`).

## Separation of Concerns
- Frame-level model detections are transient overlay items returned in `LiveFrameResult.detections`.
- Persisted hazard observations (`LiveHazardObservation` / `hazard_events` table) are generated only after:
  1. Confidence threshold filtering (`>= confThreshold`).
  2. Temporal consistency (`hits >= min_hits`, default `2` tracked frames).
  3. Track-based deduplication (subsequent hits on the same `track_id` update `lastSeenAt`, `hitCount`, and `maxConfidence` rather than inserting duplicates).
  4. Spatial Haversine deduplication (when fresh GPS exists, merges detections of the same class within `max(12 m, min(50 m, max(acc_a, acc_b)))`).

## Severity & Alert Integrity
- Detection confidence is **never** mapped to physical hazard severity (`High`/`Medium`/`Low`).
- `severity` is explicitly `null` and `severityStatus` is `"unassessed"` until a validated risk engine exists.
- In-app alerts (`AlertRow`) are created strictly when a new deduplicated hazard observation persists. Optional frontend audio chime fires once per unique observation ID.
