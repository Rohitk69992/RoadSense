# Public build exposure audit

## Before separation

The previous working tree imported registry.ts from vite.config.ts. The build read the committed training CSV with Git, serialized the projection into __REGISTRY_ARCHIVE__ and included it in a lazy route. A scan of the old dist found a match in assets/Analytics-oEW4tARv.js. Anyone receiving that asset could read the embedded snapshot. The owner UI also queried a models endpoint when connected. Other public response shapes included engine and experiment fields.

## Current controls

- Vite no longer reads the registry or embeds its projection. It rejects owner, chart-library and test modules during public resolution and loading. Unit tests have a separate configuration. Public TypeScript checking starts in src. Tailwind scans the user source.
- Environment file loading and prefixed client environment projection are disabled. No owner flags or credentials. A clean output directory and disabled source maps prevent stale local chunks and generated source maps in normal builds.
- Static public directory copying is disabled. The existing mark moved to src and is explicitly imported. Development middleware and filesystem restrictions exclude owner sources, reports, tests and other local artifacts. The development server is for local work only.
- npm run build ends with scripts/audit-public.mjs. It checks filenames, file types, directories and content markers across emitted assets. Unexpected files, symlinks, snapshot markers, known architecture strings, test markers and source map references fail the command. Deploy only after success. A pattern check cannot establish absence of every possible sensitive string.
- Strict client schemas and a generic error prevent rendering and exporting unexpected engineering fields. See [wire changes](01_WORKSPACE_ARCHITECTURE.md) for required backend filtering. In-memory preferences and queries do not persist an archive. No service worker was introduced.

## Verification results

| Inspection | Observed result |
| --- | --- |
| npm run build | PASS. 26 files comprising 1 HTML, 15 JS, 2 CSS, 1 mark SVG, 7 WOFF2. Zero JSON, CSV, map, test or owner assets. |
| Independent registry check | PASS. Read the committed projection offline through buildArchive. Across all output bytes, zero matches for 16 unique strings covering six records' experiment IDs, architecture names, datasets, full and short revision and source path. No snapshot file was written. |
| Vite build with write disabled | PASS. Inspected emitted chunk module IDs across 15 chunks. Zero owner, registry, Recharts or test hits among 382 distinct IDs. |
| Negative module checks | PASS. Four independent no-write builds rejected the owner component, registry reader, integrity tests and Recharts as explicit inputs with the non-public dependency error. |
| Direct HTTP probes | PASS. 15 paths tested on dev and local production preview, including raw owner modules, prior sources and chunk URL, report, prior screenshot, registry JSON, audit script, tests and former API. Only denials, missing files or a clean SPA shell allowed. |
| Storage | PASS. Fresh Chromium context reported empty local and session storage, IndexedDB, Cache Storage and service-worker registration lists. Legacy fixture storage was ignored without deleting unrelated preferences. |

## Limits

Results cover the local output and loopback tests. No external deployment, CDN purge, previously downloaded file removal, browser cache eviction or remote backend inspection was performed. Publish by replacing the entire old asset set and invalidating old caches, including retired hashed files. Historical copies can persist independently. The [remote repository](07_SECURITY_AND_GIT_HYGIENE.md) remains a separate exposure.

