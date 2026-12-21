# Security verification

## Scope and findings

Gitleaks 8.30.1 scanned the tracked and unignored working files, all seven reachable Git commits and the production distribution with full redaction. No leaks were reported. npm audit reported zero known vulnerabilities at verification time. These are point-in-time checks limited to the tools' detection rules.

Reviewed the untracked inventory and the tracked diff. Only frontend/, reports/frontend/ and the two root ignore files were changed. Confirmed that all 27 files in frontend/src are visible to Git. The original tokens* rule remains in place. The design stylesheet is named theme.css. The Docker context uses a deny-by-default policy with a narrow static build allowlist. No image or container was built.

The ignore checks covered local environment files, npm configuration, dependencies, build and Playwright output, recordings, GPS, exports, data, weights, logs and backups. Bundle checks found no fixture street names, measured experiment ID or private Windows user paths. Source review found no browser storage persistence, raw HTML assignment or unsafe React HTML rendering. Marker HTML uses a single character from a validated severity enum. API values are rendered as text.

## Privacy boundaries

- Never supply secrets through Vite variables. The app needs no environment file. An API origin must be canonical HTTPS or loopback HTTP, with no credentials, path, query or fragment.
- REST requests reject redirects and bypass browser caching. The service must enforce authorization, session ownership, upload quotas, content checks, retention and deletion. Restrict allowed origins, protect mutations and validate WebSocket origins before accepting real data.
- The browser camera stays local. A recorded video leaves the browser only after the explicit API upload action, under a generic filename. The video may contain sensitive embedded metadata. The backend should strip metadata and expire abandoned uploads.
- Geolocation is requested on an explicit action. No continuous watch or position persistence is used. Real map tiles require a load action that explains the area disclosure to OpenStreetMap. Consider self-hosted tiles for sensitive deployments.
- A submitted notification address is cleared after success. The simulator sends nothing. JSON exports may include trip and GPS data and are labeled by source. Test output and exports should remain private.
- No commits, pushes, checkouts, merges or ML operations were performed.

## Reproduce from the repository root

```powershell
git ls-files --cached --others --exclude-standard | ForEach-Object { Get-Content -LiteralPath $_ -Raw -Encoding UTF8 } | gitleaks stdin --redact=100 --no-banner
gitleaks git --log-opts="--all" --redact=100 --no-banner .
gitleaks dir frontend/dist --redact=100 --no-banner
git check-ignore frontend/.env.local frontend/node_modules/ frontend/test-results/ frontend/dist/ recordings/private.webm exports/trips.json data/raw.jpg weights/detector.pt logs/private.log backups/private.bak gps/history.json frontend/.npmrc
git diff --check
git status --short --branch
Set-Location frontend
npm audit --audit-level=moderate
```

Review findings in a private environment. Keep raw findings, credentials and private paths out of reports.
