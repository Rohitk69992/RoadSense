# Proposed FastAPI v1 contract

No service implementation exists in this checkout. These are client expectations for future integration. Set the origin explicitly in Settings. Use canonical HTTPS or loopback HTTP. Paths below are relative to /api/v1. Return application/json except for explicit no-content responses. All response envelopes require version 1 and an ISO asOf timestamp with timezone. Reject unexpected envelope fields. Use opaque ASCII identifiers of 1–80 letters, digits, underscores or hyphens.

| Request | Expected response |
| --- | --- |
| GET /health | status online or degraded, nullable detector with model identity, loaded and inferenceReady, and boolean capabilities video, notifications and acknowledgement |
| GET /overview | events, trips, alerts. Each is a required array or null if unavailable. Newest first. Return complete nested trip event collections or null. |
| GET /models | catalog with models and nullable active identity. See report 08. |
| GET /settings | notifications null or current emailConfigured and buzzer booleans |
| PATCH /settings/notifications | Optional address and buzzer fields. Omit unchanged fields. Return settings with applied true and changed field names. Do not send notifications during configuration. |
| POST /alerts/{notificationId}/ack | 204, followed by an overview read. Only the returned record establishes acknowledgement. |
| POST /jobs | Multipart video with generic filename. Return job envelope. Validate uploaded content, authorization, limits and decoder safety on the server. |
| GET /jobs/{id} | Same job ID, status queued, running, complete, failed or cancelled. Progress is an optional ratio. |
| DELETE /jobs/{id} | 204. Jobs also need server-side expiry if a request ends before receiving an ID. |

## Records

All persisted events, trips and notifications have id, sourceId, createdAt and verified true. Event source is inference or review. Inference requires model id and version. Optional fields include experimentId, tripId, observation at, location, gps, box, confidence, tracking, depth and risk. No client-side ranking or calibration occurs.

GPS requires in-range lat and lng, metadata, receiver or associated source, and a verification flag. Preserve optional accuracyMeters and observedAt. Only verified coordinates become markers. Track identity can include positive ageFrames. Risk level is High, Medium or Low with optional reason. Depth has meters and calibration validated, unvalidated or unknown. Validated calibration requires calibrationId. Normalized top-left x, y and positive w, h must fit within the original frame. Remove inference padding before returning coordinates.

Trips sourced from session or import can have title, started, seconds, km and events. Nested events must match their trip. A notification has source notification, event, acknowledgement boolean or null, email, buzzer or in-app channel and optional delivery Off, Queued, Failed or Delivered. Limit trips to 100, other lists to 500 and keep IDs unique.

A complete job must carry the processing model and an actual event array. Each result has an offset in seconds and may have an endOffset. The source ID must match the job and the model must match the submission-time health response. The client allows 35 ms of seek rounding around a sample. Processing duration, FPS or performance are never derived from UI timing.

Reads time out after eight seconds and upload after 120 seconds. Job status is polled 750 ms after each previous response. Non-JSON, redirects and invalid versions fail closed. Implement server-side authentication, per-user authorization, retention, CORS and secure deployment separately. No credential entry or client-side secret is required by this phase.
