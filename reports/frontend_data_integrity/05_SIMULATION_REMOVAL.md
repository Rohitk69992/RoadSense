# Simulation removal and test isolation

Development and production use the same service client. Startup has no configured API origin. There is no provider flag, synthetic success branch, city fallback, seeded alert list or replay clock. No HTTP request is made to a service until the user selects an origin. Losing a configured service does not revert to the Git snapshot.

Tests live under frontend/tests and frontend/e2e. The Vite application resolver rejects imports from test paths outside test mode. Vitest loads isolated test inputs. Playwright uses disposable browser contexts, generated canvas video and per-test request interception. No sample provider is accessible to pages. The browser tests' minimal extension, test-only hazard, notification, position and job values check contracts only. The tile failure test intercepts the provider before any external request.

Browser state probes check a clean context and introduce records only in that disposable test context. Tests never open a regular browser profile. Playwright-managed output remains ignored. Neither npm scripts nor the production app start a mock server.
