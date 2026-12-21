# RoadSense frontend

From this directory, use Node 24 and npm.

```powershell
npm ci
npm run dev -- --host 127.0.0.1
```

Open the URL printed by Vite. With dependencies already installed, only the second command is needed. No environment file is required.

Video Analysis validates and previews MP4 and WebM files in the browser. Upload requires an explicit action and a connected, ready service. In Settings, enter a trusted API origin only when the proposed FastAPI contracts are implemented. Preferences and the connection last until reload.

Open / for the editorial landing. Command Center has moved to /workspace. Video Analysis, Hazard Map, Trip History, Alert Center and Settings remain at /video, /map, /trips, /alerts and /settings. Click the wordmark to return to the story. The production build uses only the public entry point and its imports. It does not require Git, ML files, environment variables or a backend. Serve only the audited contents of dist. Keep the development server on loopback.

## Verification

```powershell
npx playwright install chromium --only-shell
npm run typecheck
npm run lint
npm test
npm run build
npm run e2e
$env:PREVIEW = '1'
try { npm run e2e } finally { Remove-Item Env:PREVIEW }
```

Run browser tests sequentially on loopback. Only test code intercepts requests. Deploy static dist with an SPA history fallback.

[Current API changes and boundaries](../reports/workspace_separation/01_WORKSPACE_ARCHITECTURE.md) · [Redesign verification](../reports/frontend_creative_redesign/14_TEST_EXECUTION_REPORT.md)

The earlier reports describe previous phases. The workspace separation contract supersedes their readiness, registry and inference fields.
