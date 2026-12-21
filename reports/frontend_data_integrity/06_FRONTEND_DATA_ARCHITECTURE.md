# Data architecture

- frontend/src/domain/contracts.ts defines Zod wire schemas for health, detection, GPS, trips, notifications, configuration and jobs. Domain types are inferred from validated schemas.
- domain/models.ts defines model discovery, evaluation compatibility, lifecycle, deployment and a proposed selection request. frontend/registry.ts is a Node build helper used by Vite only.
- api/client.ts centralizes origin checks, requests, validation, HTTP status mapping, job ID checks, timeout, abort and freshness. No network client is created for inference outside this boundary.
- app/state.tsx owns runtime origin and local preferences. TanStack Query keys include resource name and origin. Origin changes remount the page subtree and end prior resource use. No query persistence is enabled.
- shared/format.ts formats fields without substituting plausible values. shared/ui.tsx handles availability, risk, detail and export controls. Geo and Overlay handle only verified coordinates or actual supplied boxes.
- Features own ephemeral selection, filtering and media state. Polling never manufactures progress. Unmount or replacement revokes the object URL and aborts outstanding work. If a job ID is known, cancellation also attempts remote deletion.

| State | Meaning |
| --- | --- |
| Unconfigured | No origin chosen, no backend traffic |
| Loading | A configured request is pending without a usable result |
| Unavailable | Capability absent, null collection, network failure, timeout or HTTP 404/501/503 |
| Failed | Other non-success HTTP status, unexpected content, malformed or invalid payload |
| Stale | Service time is at least 60 seconds old or more than five seconds in the future |
| Ready | Current validated response. An explicit empty collection alone establishes an empty history. |

Active queries refresh every 20 seconds while visible. An expiry timer withdraws a snapshot even when no fresh response arrives. Historical observation dates remain separate from response freshness. The service owns retention, identity, access, calibration, verification and truth of the payload. Client validation checks consistency and cannot independently prove an observation.
