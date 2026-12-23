# 18 — Notification Infrastructure

Implemented in `backend/auth.py`, `backend/confirmation.py`, `backend/service.py`, and `backend/worker.py`.

- Delivery statuses explicitly distinguish: `Queued`, `Attempting`, `Accepted` (provider SMTP accepted, **not** claimed end-user inbox delivered), and `Failed`.
- Worker claims queued deliveries with `FOR UPDATE OF d SKIP LOCKED`, retries transient SMTP/OS errors with exponential backoff + jitter (`attempts < 2` / non-5xx), marks stale `Attempting` rows as `Failed (outcome unknown)`, and logs audit entries.
- Email enrollment requires both `cfg.email` (`https:` + `RS_SMTP_HOST/USER/PASSWORD`) **and** verified confirmation token (`confirmed is not null`).
- Disabling email automatically transitions pending `Queued` deliveries to `Failed (disabled)`.
- Current local environment has no SMTP server configured — returns honest `503` on enrollment/recovery (verified by `test_identity` and `test_security_idor_and_contract_boundaries`). No external test emails were sent.
