# 26 — Backup and Restore Verification

Implemented in `backend/backup.py`.

## Actual Execution Evidence (2026-12-21)
Command: `uv run --offline python backup.py` (with PostgreSQL 18.4 `pg_dump` / `pg_restore`)
- **Output:** `Round trip verified 18 tables 12 rows 41472 dump bytes 1.8 seconds` (`BACKUP=0`)
- **Procedure executed:**
  1. Dumped live `roadsense` database via `pg_dump -Fc --no-owner --no-password`.
  2. Encrypted archive with Fernet (`RS_BACKUP_KEY` at `.local/backup.key`, gitignored).
  3. Decrypted and restored into isolated disposable database `restore_<uuid>` with `--exit-on-error --single-transaction`.
  4. Computed per-table row count + SHA-256 digest of ordered `to_jsonb(t)::text` across all `18` public tables and confirmed **exact equality** with the source database.
  5. Dropped temporary restore database cleanly.
- **Note:** Offsite encrypted backup replication, automated cron scheduling, and media volume backup testing remain open deployment tasks.
