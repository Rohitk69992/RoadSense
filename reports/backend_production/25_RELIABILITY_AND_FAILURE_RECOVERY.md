# 25 — Reliability and Failure Recovery

- **Timeouts:** HTTP `15 s` (`120 s` for uploads), DB connect `3 s`, statement `8 s`, lock `3 s`, pool acquire `4 s`, ONNX inference `4 s`, SMTP `6 s`, client fetch `10 s`.
- **Backpressure & load shedding:** `limit_concurrency=48`, Argon2id `BoundedSemaphore(2)`, `runtime.lock.acquire(timeout=0.2)` -> `503`, `RS_LIVE_LIMIT=3`, sequential single-in-flight camera frames.
- **Graceful degradation:** Missing model/worker returns `status: "degraded"` on `/api/v1/health` and `503` on `/health/ready`; unconfigured SMTP returns `503` on recovery/email enrollment; denied GPS continues live detection unmapped; transient DB/OS errors return `503`.
- **Restart recovery:** Durable `jobs` table leases expire in `60 s` and re-queue up to `3` attempts (`test_processing` verified attempt 2 reclaim). `GET /api/v1/trips/active` restores ongoing trips after browser refresh.
- **Graceful shutdown:** `uvicorn --timeout-graceful-shutdown 15/20` and worker `SIGINT`/`SIGTERM` handlers cleanly stop loops and close pool connections.
