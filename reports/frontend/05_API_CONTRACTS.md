# FastAPI v1 contracts

The executable specification is frontend/src/domain/contracts.ts. Use the path prefix /api/v1, JSON except where stated, UTC ISO timestamps ending in Z and opaque IDs of 1–80 ASCII letters, digits, underscores or hyphens. Time offsets and durations are seconds. Ratios are in [0,1]. Use null for missing nullable data.

| Method and path | Request | Response |
| --- | --- | --- |
| GET /overview | None | Snapshot containing version 1, health, models, trips, events, alerts |
| POST /sessions | JSON with device set to server | Session with id and running state |
| PATCH /sessions/{id} | JSON state running, paused or stopped | Updated session |
| GET /sessions/{id}/preview | Browser media request | Browser-decodable synchronized stream such as fragmented MP4 |
| WS /sessions/{id}/events | Server push | UTF-8 JSON frame per message |
| POST /jobs | Multipart video field, generic filename | Job |
| GET /jobs/{id} | None | Job |
| DELETE /jobs/{id} | None | 204 |
| POST /alerts/{id}/ack | Event ID in path | 204 |
| PUT /notifications | JSON address as email or null, buzzer as boolean | 204 |

## Minimal connected response

```json
{
  "version": 1,
  "health": {"status":"online","detector":null,"stream":false,"location":false},
  "models": [], "events": [], "trips": [], "alerts": []
}
```

Health status can also be degraded. The detector is a display string or null. Stream and location indicate service capabilities. Use non-2xx responses for failures. The interface hides raw error payloads. The client rejects redirects, times out ordinary REST calls after 8 seconds and uploads after 120 seconds. Polling occurs every 750 ms after the last response. Cancellation aborts local requests and attempts deletion once a job ID exists.

## Records

- A detection carries id, nullable tripId, at, offset, location, nullable gps, box, confidence, nullable tracking, nullable depth and risk. The current domain is potholes. Use stable IDs across repeated frames of the same hazard.
- GPS uses lat in [-90,90] and lng in [-180,180]. A box has x, y, w and h normalized to the upper-left origin of the displayed source frame before UI scaling. Remove detector input padding first. Both extents must be positive and wholly inside the frame.
- Tracking has id and positive integer ageFrames. Depth has nonnegative meters and calibrated. Risk has level High, Medium or Low and a human-readable reason. The client never computes calibrated depth or severity.
- A frame has version 1, sessionId, at, fps, latency in ms and up to 60 events. Send empty frames during quiet periods. The socket discards mismatched sessions, out-of-order timestamps and frames over three seconds from local time. Keep messages under 128,000 characters.
- A job has id, status, progress and events. Valid states are queued, running, complete, cancelled and failed. Completed offsets must correspond to the original video. The overlay highlights event samples for up to one second. Continuous tracking playback would require a time-indexed track stream.
- A trip has id, title, started, seconds, nullable km and events. Alerts have eventId, acknowledged and delivery of Off, Queued, Failed or Delivered. Return recent records first. Limit the overview to 100 trips, 100 experiments, 500 events and 500 alerts. Limit each trip or job to 500 events.

## Model registry

Supply id, name, dataset, split, status, source and metrics for each experiment. Include evaluation protocol, threshold and hardware in source. Keys are precision, recall, f1, map50, map5095, small, medium, large, fnr, fpr, latency, fps and size. Use ratios except milliseconds, frames per second and megabytes for the last three. Numeric metrics require kind Measured, Estimated or Simulated and a nonnegative value. Pending and Unavailable carry only kind. Prefer explicit kind for each missing field. Omitted entries default to Unavailable for Complete experiments and Pending otherwise.
