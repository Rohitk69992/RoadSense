# 07 — Database Migration Report

- **Tool:** Alembic (`backend/alembic.ini`, `migrations/env.py`).
- **Revisions:**
  - `r1` (`migrations/versions/base.py`): revokes `CREATE` on `public`, creates 17 domain/ops tables, partial unique indexes, GiST spatial index, conditional PostGIS `geography(point, 4326)` column, and strict column-level grants for `service`.
  - `r2` (`migrations/versions/confirmation.py`): adds `confirmed`, `challenge`, `challenge_until` columns, disables legacy unconfirmed `mail`, adds `verified_recipient` check constraint, grants column updates to `service`, and adds targeted indexes on `sources(trip)`, `deliveries(due)`, and `alerts(created desc)`.
- **Verified execution:**
  - Live cluster `roadsense`: `alembic_version = [('r2',)]`.
  - Disposable DB (`verify.py --model`): ran `python -m alembic upgrade head` **twice consecutively** from an empty database — succeeded idempotently (`exit 0`).
- **Rollback policy:** `downgrade()` intentionally raises `RuntimeError("Restore verified prior snapshot in isolation before switching databases")` to prevent destructive schema drops. Restore via `backup.py`.
