# Security and Git hygiene

## Checks and outcomes

- Gitleaks 8.30.1 with full redaction found no leaks in working files, eight reachable commits or the generated distribution. The history scan included all local refs. No history rewrite or credential action was taken.
- npm audit reported zero known vulnerabilities. The dependency lockfile and dependency declarations are unchanged. No new package, license or external runtime was introduced. The existing local font, chart and map libraries remain in use.
- 25 of 25 ignore probes passed. They covered environment files, local configuration, npm credentials, keys, frames, uploads, GPS, detections, checkpoints, datasets, databases, PostgreSQL, logs, backups, exports, virtual environments, caches, distribution and browser results. The tracked filename check for sensitive environment, credential, media, weight and database patterns returned no matches.
- Git ignore rules now cover additional private capture, inference and cache paths. The Docker context defaults to exclusion, permits static distribution files and additionally denies runtime and private formats. No container was run.
- Reviewed the built file inventory and scanned for old city records, obsolete comparison constants, test-only labels, removed routes, mock entry points, private Windows user paths, checkpoint names and paths. No matches. The analytics chunk intentionally includes the approved public registry projection. Deployment must never place sensitive files in public or dist.
- Source checks found no browser persistence calls, unsafe React HTML injection, random record generators, hardcoded architecture names or copied experiment values in the runtime. Leaflet marker content is constrained to a severity initial or question mark. Tile loading requires consent. The explicit device location check discards coordinates.
- No frontend secrets or credential fields are required. Client requests use validated origins, no-store, no-referrer, redirect rejection, bounded IDs, sanitized upload names, abort and timeout handling. Settings changes require an explicit receipt. Exported JSON may contain legitimate GPS and should be stored privately.

## Reproduction at the repository root

```powershell
git ls-files --cached --others --exclude-standard | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | ForEach-Object { Get-Content -Raw -Encoding UTF8 -LiteralPath $_ } | gitleaks stdin --redact=100 --no-banner
gitleaks git --redact=100 --log-opts="--all" --no-banner .
gitleaks dir frontend/dist --redact=100 --no-banner
git diff --check
git status --short --branch
Set-Location frontend
npm audit --audit-level=moderate
```

Scans are bounded by available refs and detection rules. No claim is made about unreachable history, external systems or the active training directory. Future backend deployment requires access controls, server-side validation, secure storage and deletion policies.
