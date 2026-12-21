# Backend integration handoff

## Local development

Start in the dedicated phase2-webapp worktree root. Use Node 24 and npm with the supplied lockfile in frontend. No environment file or Python process is required.

```powershell
Set-Location frontend
npm ci
npx playwright install chromium --only-shell
npm run dev -- --host 127.0.0.1
```

Open the local Vite URL. Development starts in Simulation mode. Select Settings to enter a trusted API origin such as http://127.0.0.1:8000 and select Connect to API. Reloading clears the override. Stop Vite with Ctrl+C.

## Sequential verification and production build

Run from frontend. The browser harness starts and closes its own loopback Vite servers on ports 5182 and 4182. Leave these ports free. Confirm sufficient available memory before browser tests.

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm run e2e
$env:PREVIEW = '1'
try { npm run e2e } finally { Remove-Item Env:PREVIEW }
npm audit --audit-level=moderate
```

Use `npm run preview -- --host 127.0.0.1` for a manual local check of dist. Production expects the API at the same origin by default. Serve static assets with HTTPS and route SPA navigation to index.html. Forward /api/v1 separately, including WebSocket upgrades and media streaming. A static preview without the service should display Backend unavailable.

## First integration steps

1. Mirror the Zod contract from report 05 in FastAPI models. Start with GET /api/v1/overview and the empty response example. Add registry measurements only with dataset, split, hardware and protocol provenance.
2. Implement authenticated sessions and a compatible browser video stream. Pair the preview and events by session and time. Enforce timestamps, sequence ordering, heartbeat and expiry. Validate end-to-end overlay alignment at different aspect ratios and under network delay. Browser camera remains preview-only. Transmitting browser frames would require a separate explicit consent and transport design.
3. Implement upload storage, decoder sandboxing, progress, cancellation and cleanup. Use event offsets relative to the uploaded clip. Add service-side limits and expiration even if an abort or tab closure loses the job ID.
4. Integrate tracking, calibrated depth, severity, validated coordinates, trip retention and notifications behind the API. Confirm notification consent and delivery through a test provider before enabling real delivery.
5. Verify application authentication, access isolation, retention and accessibility with the deployed stack. Exercise service restarts and camera loss. Confirm active detector selection outside the frontend.

The browser never starts training, reads model files or selects a detection architecture. Integration readiness covers the client and proposed contracts. On-road validation is a separate activity.

