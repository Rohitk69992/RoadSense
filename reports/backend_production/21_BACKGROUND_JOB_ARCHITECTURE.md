# 21 — Background Job Architecture

Implemented in `backend/worker.py` (dedicated standalone OS process surviving API restarts).

- **Job claiming:** `UPDATE jobs ... WHERE id = (SELECT id FROM jobs WHERE status IN ('queued','running') AND due <= now() AND attempts < 3 ORDER BY due FOR UPDATE SKIP LOCKED LIMIT 1)`.
- **Lease management:** `60 s` expiring lease renewed on every processed frame via `hold(c, j)`; lost leases raise `Cancelled` immediately.
- **Retries & backoff:** Up to `3` attempts with `2**attempts + random()` jitter; terminal errors (`ValueError`, `InvalidDataError`, or attempt 3) transition directly to `failed`.
- **Periodic maintenance (every `30 s`):** purges expired `limits`/`sessions`/`workers`, stops stale live sources (`> 30 s`), enforces `RS_RETENTION_DAYS=30` and `RS_MEDIA_HOURS=24`, transitions orphaned `Attempting` deliveries to `Failed (outcome unknown)`, and deletes orphan `.input`/`.mp4` files.
- **Worker heartbeat:** Upserts `workers(id, touched, model)` every loop / `8 s` during transcoding; `/health/ready` checks worker freshness (`<= 30 s`).
- **Graceful shutdown:** `SIGINT`/`SIGTERM` handlers set `stop` event and close connection pool cleanly.
