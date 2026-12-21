# RoadSense workspace architecture

## Scope and baseline

Work took place in the isolated phase2-webapp worktree at 6551756. The starting tree had 55 pending files from the data integrity phase. This is a local change on top of that work. The ML worktree stayed on main at b52942a. The tracked registry was previously read from Git at application startup and build time. The public client also had a models request and carried engine identity through normal data structures.

## Dependency direction

- The browser starts at frontend/index.html and frontend/src/main.tsx. App.tsx registers only the six user pages. The public build has no owner entry point, registry loader or host-side Git requirement.
- frontend/owner/model-analytics contains reusable offline projection, validation, presentation and chart code. It can import shared primitives from src. Imports back into it from the user app are prohibited. Only tests currently consume it.
- A future separate private host will need authenticated delivery, its own session and protected backend data. No host, credentials, role toggle or authorization endpoint exists in this phase. See [future contract](05_FUTURE_AUTHORIZATION_CONTRACT.md).
- Deploy only audited frontend/dist. Never serve the checkout, reports, development server, test results or build cache. Source repository exposure is tracked [separately](07_SECURITY_AND_GIT_HYGIENE.md).

## FastAPI public contract changes

These changes supersede the affected fields in the [previous proposed v1 API](../frontend_data_integrity/07_BACKEND_API_CONTRACTS.md). No backend implementation was found or changed. The proposed service must perform filtering **before serialization**, including errors, nested objects and response headers. Browser validation only rejects data that has already crossed the network.

| Resource under /api/v1 | Public behavior |
| --- | --- |
| GET /health | Keep version, asOf, status and capabilities. Replace detector details with processingRef, either null or an opaque, non-secret identifier. Issue a reference only after the loaded service passes readiness checks. Video upload requires fresh online health, video capability and a reference. |
| GET /overview | Return only verified user-scoped records. Inference events require processingRef alongside sourceId. Omit experiment and model fields throughout trips, alerts and events. Keep measurement validation and use only opaque calibration references. |
| POST /jobs and GET /jobs/{id} | Bind the job to the caller and the actual processing context on the server. Complete results require a reference matching submission-time health and a real event array. Each result must match both job ID and processing reference. Preserve media bounds checks. No checkpoint or engine selection input. |
| Settings, acknowledgement and job cancellation | Preserve existing paths and confirmation semantics. Scope every resource to the authenticated user when implemented. |
| GET /models | Retired from the user client. Do not publish this endpoint on the public API. |

The service should generate a caller-scoped reference independent of model names, versions, report locations and secrets. Keep it stable for compatible health reads and the associated job. Rotate it on incompatible changes and keep the private provenance mapping server-side. It confers no permissions. Never put engineering data into IDs, reason strings, titles or other user-visible fields. Public schemas reject unknown keys including nested metadata. Downloads use validated data and can contain personal records. Clients connected to an older schema will show unavailable or invalid data until updated.

