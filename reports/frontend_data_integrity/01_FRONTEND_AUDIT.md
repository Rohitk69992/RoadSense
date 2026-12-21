# Frontend audit

## Baseline and isolation

The initial Codex directory was a detached checkout. All correction work is in the dedicated RoadSense-WebApp worktree on phase2-webapp at 6551756. Git reported a clean index and working tree synchronized with origin/phase2-webapp. Worktree inventory showed main separately at b52942a. No checkout, merge, model process, configuration, training artifact or active ML file was changed. A pre-existing Vite listener on port 5173 was left alone.

Inspected the tracked repository inventory including Python tooling, training orchestration, reports, experiments, notebooks and all 42 tracked frontend files. Reviewed the earlier frontend handoff, registry definitions, local training validation, package manifest/lockfile, Vite configuration, route imports, feature state, browser APIs, styling, assets and tests. No implemented FastAPI router or inference HTTP endpoint was found. Python code for training, evaluation and export is outside the web client. There is no Node application server.

## Findings

The prior development build booted a fixture gateway. It generated hazards, GPS, alerts, session durations, track IDs and job results. The previous production entry excluded that gateway but retained a proposed overview contract, ambiguous device and readiness claims, assumptions about missing fields and a drive-specific runtime. Analytics manually transcribed a measured evaluation row and mixed it into the fixture provider. Alerts iterated over hazards even when no notification existed.

The existing browser did have real file selection, media decoding, camera access, location permission checks, JSON download, filters and display preferences. A simulator did not establish the existence of real inference or delivery services. There were no persistent mock stores, service workers or application cache writes.

The CSV inventory enumerates 48 findings at the baseline. Reports 03–09 describe the changes. The older reports/frontend directory is historical evidence only. Current run instructions are in frontend/README.md.
