# RoadSense web client

Run from this directory with Node 24 and npm.

```powershell
npm ci
npm run dev -- --host 127.0.0.1
```

Development opens in **Simulation**. Try Live Drive with the simulated road, then stop to inspect the resulting trip. Browser camera preview stays local. Switch to a trusted FastAPI origin in Settings.

Production builds use the API and display a disconnected state when unavailable. Run `npm run build` to generate dist. No environment file is needed.

- [Setup, verification and deployment](../reports/frontend/10_BACKEND_INTEGRATION_HANDOFF.md)
- [API contracts](../reports/frontend/05_API_CONTRACTS.md)
- [Simulation and evaluation provenance](../reports/frontend/06_SIMULATION_MODE.md)
- [Test report](../reports/frontend/08_TEST_EXECUTION_REPORT.md)
- [Security review](../reports/frontend/09_SECURITY_VERIFICATION.md)
