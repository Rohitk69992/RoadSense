# Public entry points

| Surface | Change and evidence |
| --- | --- |
| Desktop sidebar, mobile drawer, page title and router | Removed the shared route record, chart icon and dynamic import in src/app/App.tsx. Group headings follow paths so Alert Center still begins System. |
| Old links | The existing wildcard redirects /analytics and nested unknown routes to Command Center with history replacement. No hidden or role-gated route remains. |
| Command Center and Settings | Removed engine identity and version. Only service connectivity, user capabilities and video availability remain. |
| Analysis, hazard details, alerts and trip exports | Removed processing model text and public experiment fields. Retained source association, measurement checks, verified status and user-facing result details. |
| Search and shortcuts | Trip History filters loaded trip titles, IDs and dates. No global search, command palette, breadcrumb, dashboard shortcut or notification link to the removed page was found. |
| Data access | Removed the models client method and registry import. Invalid payloads fail with a generic service error. The public app retains no owner query or fallback. |
| Layout | Moved table, sticky header, scroll container and highlighted metric styles with the owner component. Preserved public list and selection styles. No UI redesign. |

The public destinations are /, /video, /map, /trips, /alerts and /settings. Live Drive remains absent. [Browser coverage](06_TEST_EXECUTION_REPORT.md) includes both menus, user routes and legacy URLs.

