# 08 — Authentication and Session Security

Implemented in `backend/auth.py`, `backend/confirmation.py`, and `backend/core.py`.

## Controls Verified
- **Password hashing:** `argon2-cffi` (`PasswordHasher(parallelism=1)`), concurrency capped via `BoundedSemaphore(2)` to protect CPU/RAM from DoS. Minimum passphrase length `15`, max `256`. Constant-time dummy hash check prevents timing user enumeration.
- **Sessions:** `secrets.token_urlsafe(40)` stored only as SHA-256 hex digest in `sessions`; rotated on login (deletes prior cookie digest before inserting new session); server-side expiry (`RS_SESSION_HOURS=12`, range `1–48`).
- **Cookies:** `HttpOnly=True`, `SameSite="strict"`, `Secure=True` when `RS_ORIGIN` is `https:`. Fixed `logout()` to pass matching attributes on `delete_cookie("rs")` (verified by `test_security_idor_and_contract_boundaries`).
- **CSRF & Origin protection:** Every non-`GET`/`HEAD` request must pass `Host == netloc(RS_ORIGIN)`, `Origin == RS_ORIGIN`, and `X-RoadSense: 1`.
- **Rate limits (PostgreSQL atomic buckets):** `/api/*` `750/60s`, register `6/600s` per IP (triggered `429` in real pytest!), login `30/300s` per IP & `10/300s` per account, confirm `8/300s`, recovery `4/600s` per IP & `3/1800s` per account, reset `8/300s`.
- **Owner provisioning:** Interactive CLI `python -m auth` using `RS_ADMIN` + `getpass`; zero default credentials (`accounts_count = 0` on local cluster).
- **Email recovery & confirmation:** Honest `503` when `RS_SMTP_*` / HTTPS is not configured.
