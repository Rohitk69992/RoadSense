# 11 — Database and Persistence

Implemented in `backend/db/` using SQLAlchemy 2.1 ORM with schema migrations in `backend/db/migrations/`.

## Default Local Engine
- **SQLite 3 WAL mode** at `.local/roadsense.sqlite3` (gitignored by `.local/` and `*.sqlite3`), configured with `PRAGMA journal_mode=WAL;`, `PRAGMA foreign_keys=ON;`, and `PRAGMA busy_timeout=5000;`.
- Survives application restarts (verified by `test_public_contract_owner_isolation_and_persistence`).

## PostgreSQL + PostGIS Migration Path
- Set `ROADSENSE_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/roadsense`.
- `backend/db/migrations/001_initial_postgis.sql` provides the equivalent PostgreSQL schema with `CREATE EXTENSION IF NOT EXISTS postgis;`, generated `GEOGRAPHY(POINT, 4326)` columns, and `GIST` spatial indexes.
- Note: Local PostgreSQL 14 & 18 services were detected running on Windows, but PostGIS extension files were not installed in PostgreSQL 18 (`share/extension/*postgis*` empty); SQLite WAL is therefore honestly used as the default active store without pretending PostGIS is connected.

## Retention & Privacy Controls
- Raw camera video is **never** persisted by default (`ROADSENSE_PERSIST_RAW_VIDEO=false`).
- Evidence frame storage defaults to `false` (`ROADSENSE_PERSIST_EVIDENCE_FRAMES=false`).
- Uploaded video files for `/api/v1/jobs` are written to `.local/uploads/` and deleted unconditionally in `finally`.
- Route distance (`compute_route_distance_km`) returns `None` when fewer than 2 GPS points exist and filters teleport outliers (`>100 m/s`).
