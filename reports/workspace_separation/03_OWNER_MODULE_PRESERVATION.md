# Owner module preservation

Located in frontend/owner/model-analytics, outside the public application source. No running owner application is provided.

| File | Responsibility |
| --- | --- |
| Analytics.tsx | Preserves reference and metric selectors, Recharts bars, comparison filtering, unavailable states, lifecycle and evaluation table, active identity and snapshot provenance. Takes an explicit service or snapshot payload. Rejects stale service input on render. No network requests or automatic fallback. |
| analytics.css | Original table presentation and metric highlighting. |
| models.ts | Identity, lifecycle, measurements, catalog, registry, archive, readiness rules, comparable and proposed selection contract. No mutation client. |
| registry.ts | Offline buildArchive reads the committed registry from HEAD via Git. project validates rows, handles completed continuations, skips smoke runs and projects allowed fields. No writes to training directories. Missing or invalid input returns unavailable through buildArchive. |

Recharts is development-only in this package. Vitest can exercise these modules directly. A future private host must fetch through a protected owner interface, explicitly expire stale state, cancel on session changes and keep archives in private storage. The offline reader requires Node and Git and must remain outside browser code. The historical archive provides no live deployment status.

## Continuous model integration

Plans include YOLO11n, YOLO11x, YOLO26x, RF-DETR Large, D-FINE Large and RF-DETR 2XL. Model registration is data-driven. Additional architectures can use the same normalized inference outputs and registry schema. Missing measurements stay unavailable. Comparisons require common dataset, split, resolution, configuration, protocol and hardware.

Training completion grants no promotion. The future backend must verify evaluated evidence, training completion, compatibility, adapter capabilities, safety and accuracy thresholds, runtime performance on target hardware, deployment acceptance and a viable rollback target. Require explicit authorized champion–challenger review and an auditable action bound to a specific version and acceptance report. Keep model identity, deployment operations and lineage entirely on that side. No new activation, rollback or administrative functionality is implemented.

