# Frontend architecture

RoadSense is a browser SPA. Use Node for dependency installation, Vite, verification and formatting only. Deploy the static dist directory. The server owns model selection, inference, synchronization, durable storage, calibration, risk scoring and notification delivery.

## Code ownership

| Under frontend/src | Responsibility |
| --- | --- |
| main.tsx and app/App.tsx | BrowserRouter, route chunks, navigation, error boundary and page focus |
| app/state.tsx | Session preferences, TanStack Query, gateway selection and connection state |
| features | One route per module, local filters and session or job state |
| shared | Panels, forms, hazard details, JSON download, map, camera selector and overlay |
| styles | Tailwind, local Inter font, theme tokens and layout rules |
| domain/contracts.ts | Zod schemas and inferred domain types |
| api/client.ts and api/stream.ts | FastAPI transport and WebSocket lifecycle |
| services | Browser camera, audio, location, media validation and polling utilities |
| development | Dev-only in-memory gateway and sanitized data |
| verification.test.tsx and ../e2e | Vitest and Testing Library checks, Playwright browser flows |

## Data flow

A versioned overview response is decoded once per query. Consumers read a shared snapshot. The production query checks every 20 seconds while visible, refetches on focus and drops failed data from view. A source or origin change remounts the workspace, changes the query key and disposes active resources. Unobserved queries have zero retention time. There is no storage persister.

Session frames stay inside Live Drive. Job state stays inside Video Analysis. Acknowledgement refetches the overview. Simulation records a trip only on explicit Stop. Browser camera selection, the confidence threshold, alert switches and display settings are held in memory. The threshold filters displayed drive and analysis detections. Existing historical records remain complete.

## Extension points

Implement the transport contract in report 05. New experiment names come from the registry. No detector packages, ML file paths or model-specific conditions are needed in pages. Add new metrics to the typed metrics dictionary and validation rules. Replace the bounded overview with cursor-based history queries when archival navigation is needed.
