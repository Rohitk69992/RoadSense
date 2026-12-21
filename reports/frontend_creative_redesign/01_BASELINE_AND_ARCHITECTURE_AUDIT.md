# Recoverable baseline

C:/RoadSense-WebApp was clean on phase2-webapp at 7ab2b5ab3abd30972ce28f731e4e6a27d9a65124, matching origin. No branch switch. The separate main worktree at b52942a is outside scope. The existing commit is the recovery point.

Read the frontend README, integrity architecture and validation, and workspace separation contract and tests. React Router previously placed Command Center at /. TanStack Query holds transient responses by origin and expires stale values. One REST gateway checks origins, shape, timeouts and job identity. Zod checks nested provenance. Owner UI and offline reader live outside src. Vite denies those imports and the production build inspects emitted assets.

Keep file checks, playback and cleanup, explicit upload, cancellation, result association and seeking, verified-only mapping with tile consent, filtered histories, downloads, notifications and confirmation, preferences and device location permission. Retain missing, unavailable, stale and failed distinctions. No persistence or login.

The v3 npm lock and npm ls agreed on installed top-level packages. Motion, Inter, Lucide, Leaflet and the existing React stack are sufficient. Recharts stays development-only. Baseline rerun passed 24 Vitest and 12 development Chromium cases. Seven baseline images are in ignored frontend/test-results/baseline-7ab2b5a/ including Command Center.png and mobile.png.
