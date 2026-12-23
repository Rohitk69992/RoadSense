# 06 — Database Schema and ER Diagram

Verified live on `PostgreSQL 18.4 on x86_64-windows` (`18` public tables including `alembic_version` at `r2`).

```mermaid
erDiagram
  accounts ||--o{ sessions : has
  accounts ||--o{ trips : owns
  accounts ||--o{ sources : owns
  accounts ||--o{ audit : logs
  accounts ||--o{ deployments : triggers
  experiments ||--o{ models : produces
  models ||--o{ deployments : selected_as
  models ||--o{ sources : infers
  trips ||--o{ sources : groups
  sources ||--o| jobs : processes
  sources ||--o{ samples : records
  sources ||--o{ frames : captures
  sources ||--o{ tracks : associates
  samples ||--o{ frames : anchors
  frames ||--o{ observations : contains
  tracks ||--o{ observations : groups
  tracks ||--o| alerts : triggers
  observations ||--o{ alerts : evidences
  alerts ||--o| deliveries : dispatches
```

## Tables (18)
`accounts`, `alembic_version`, `alerts`, `audit`, `deliveries`, `deployments`, `experiments`, `frames`, `jobs`, `limits`, `models`, `observations`, `samples`, `sessions`, `sources`, `tracks`, `trips`, `workers`.

## Key Integrity & Index Controls
- Partial unique index `active_trip` on `trips(uid) where ended is null` (one active trip per user).
- Partial unique index `live_source` on `sources(uid) where kind='live' and stopped is null`.
- Composite foreign key `(trip, uid) -> trips(id, uid)` preventing cross-user trip attachment.
- `check(not mail or confirmed is not null)` (`verified_recipient`) enforcing verified email before email alerting.
- GiST index `viewport` on `samples using gist(point(lng, lat))` (plus `nearby` geography index when PostGIS is present).
- Least-privilege grants verified live: `service` has `INSERT=False` on `accounts` table (column grant on `email, password` only) and `UPDATE/INSERT=False` on `accounts.owner`.
