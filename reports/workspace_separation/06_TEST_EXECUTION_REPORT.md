# Test execution

Final checks ran in the isolated frontend directory using Node 24.16.0, npm 12.0.1, Vitest with jsdom and single-worker Playwright Chromium on loopback with GPU disabled. The temporary test servers stopped. No inference service, model loading, training or live data was needed.

| Command | Result |
| --- | --- |
| npm run typecheck | PASS. Strict TypeScript for public and owner source, configuration and tests. |
| npm run lint | PASS. ESLint including owner and audit script. |
| npm test | PASS. 24 tests across 3 files. |
| npm run build | PASS. Public TypeScript project, Vite and 26-file audit. |
| npm run e2e | PASS. 12 of 12 on development server in 37.0 s. |
| PREVIEW=1 with npm run e2e | PASS. 12 of 12 against the built application in 30.9 s. |
| Additional build probes | PASS. [Output and module checks](04_PUBLIC_BUILD_EXPOSURE_AUDIT.md). |
| Security checks | PASS for executed checks. See [scope and open exposure](07_SECURITY_AND_GIT_HYGIENE.md). |

## Regression coverage

- Verified the exact six desktop and drawer links, mobile Settings navigation, redirects for old paths and query variants, and absence of owner content even when a browser claims the owner role. These checks establish frontend behavior only.
- Verified no data requests on clean startup, no Live Drive, no synthetic markers or records, ignored legacy state, explicit unavailable and empty data, invalid and stale responses, missing geolocation and map opt-in.
- Exercised trip search including the removed page title, alert acknowledgement, failed notification confirmation, settings, local video preview, explicit upload, cancellation, result seeking and downloaded trip and job JSON. The connected negative test rejects private fields and sees only health and overview reads.
- The six pages passed the configured axe checks and width assertions at 820, 360 and 320 pixels with desktop checks at 1280 pixels. Reviewed desktop and mobile Command Center screenshots. Automated checks do not cover all accessibility needs.
- Owner tests directly mount the preserved component with explicit input, exercise metric selection, provenance, unavailable measurements, new architectures and invalid or stale input. Domain tests retain comparison and deployment eligibility checks. The Git reader was also run independently so absence of Git could not silently skip projection verification.

## Issues resolved during execution

The first artifact check rejected the existing hashed logo until its exact name pattern was allowed. A browser test initially intercepted the development client source together with API calls. It now intercepts paths starting at /api/. An early redirect test could cancel pending CSS requests during back-to-back visits. It now waits for the loaded view while retaining request failure checks. Both full browser suites subsequently passed.

Network interceptions, recorded test video and synthetic inputs exist only in tests. No live FastAPI, server authorization, cross-user isolation or administrative actions were tested.

