# Execution evidence

Tests ran sequentially on Windows in the isolated worktree, with one Vitest worker, one Playwright worker and Chromium GPU acceleration disabled. An existing local Vite session on port 5173 was left running. Browser tests used a distinct dependency cache, loopback 5182 and production preview 4182. The dev harness uses Vite's separate-instance flag only with this isolated cache and port.

| Gate | Final result |
| --- | --- |
| npm run typecheck | PASS, strict TypeScript including tests and build helper |
| npm run lint | PASS, ESLint |
| npm test | PASS, 22 tests in two files |
| npm run build | PASS, static Vite build, 1.48 s bundling, 158.51 kB gzip main JS |
| npm run e2e | PASS, 10 of 10 in 37.0 s |
| PREVIEW=1 with npm run e2e | PASS, same 10 of 10 on production output in 30.0 s |
| Accessibility | PASS for automated axe checks on all seven routes in both runs, WCAG A/AA tags for 2.0 and 2.1. Keyboard drawer and enlarged dark-mode settings exercised. |
| Responsive layout | PASS, page-width assertions at 820, 360 and 320 px, desktop at 1280 px |
| Browser and network | PASS, clean startup and normal route traversal without page/console errors, unexpected API or tile requests, failed requests or HTTP error responses |
| Production contents | PASS, see report 11 |

## Coverage

Unit and component cases cover aspect ratios and pixel density, real file checks, switches, severity, source IDs, invalid records, nullable values, measured zero, confidence, depth validation, GPS provenance, health readiness, job association, expired timestamps, HTML errors, dynamic registry input, active identity, partial metrics and protocol compatibility. The previous provider-specific and live camera/socket expectations were retired with those features. Retained regression cases moved to frontend/tests.

Browser scenarios cover a removed-route redirect, storage preservation, negative data checks, navigation, accessibility, loading, successful empty responses, null collections, unavailable services, invalid payloads, 500 and 503 responses, stale data, newly discovered models, map consent and provider failure, unknown risk, trip search and export, real notification association, acknowledgement, rejected preferences and device permission denial. Local browser playback used an ephemeral WebM. A separate per-test interceptor exercised explicit upload, pending cancellation, verified completion and seeking. No actual service, training, email, buzzer or private recording was used.

The network assertions initially matched the development source module under src/api. They now monitor request types, root API paths and the map host. Reload waits for the prior page to settle. A selector shared by instructions and an upload button was scoped to the button. The analytics label was shortened after inspection, with experiment identity retained in the selector, tooltip and table. Targeted repeats and full reruns passed.

Inspected actual Chromium captures including desktop and narrow Command Center, local Video Analysis, the unavailable Hazard Map and the generated registry. No fabricated chart or placeholder illustration was added. Screenshots and test output are ignored local artifacts. Automated checks do not constitute formal accessibility certification or real backend validation.

See frontend/README.md for reproducible PowerShell commands.
