# 22 — Threat Model and Security Audit

## Key Threats & Verified Mitigations
| Threat | Mitigation Implemented | Evidence |
| --- | --- | --- |
| SQL Injection | 100% parameterized `psycopg` queries + `psycopg.sql.Identifier` | Code audit + `ruff` + `mypy` |
| XSS / Clickjacking | Strict CSP (`default-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`), `X-Frame-Options: DENY`, DOM `textContent` in `private.js` | `main.py:104-107`, `private.js` |
| CSRF & Cross-Origin | Mandatory `Host == netloc(RS_ORIGIN)`, `Origin == RS_ORIGIN`, `X-RoadSense: 1` on mutations, `SameSite=Strict` cookie | `test_identity` (`403`) |
| Mass Assignment / Privilege Escalation | `extra="forbid"` Pydantic inputs + DB column-level grants revoking `accounts.owner` write from `service` | Live PG privilege check `(False, False, False)`, `test_identity` (`422`) |
| IDOR / BOLA | `uid` ownership joins + composite FK `(trip, uid)` on every query | `test_trips`, `test_processing`, `test_security_idor_and_contract_boundaries` (`404`) |
| Unsafe Model Deserialization | Runtime loads SHA-256 verified ONNX only; offline `export.py` uses `weights_only=True` + explicit `safe_globals` | `vision.py`, `export.py`, `test_invalid_artifact_and_busy` |
| Malicious Uploads / DoS | Pre-parse auth, MIME + magic-byte check, streaming byte cap (`413`), PyAV `protocol_whitelist=pipe`, `enable_drefs=0`, Argon2id semaphore, atomic DB rate limits | `main.py`, `media.py`, `worker.py`, `test_expiry_and_throttle` |
| Path Traversal | UUID-derived media filenames only (`UUID(str(sid))`), `__file__`-relative `private.html`/`private.js` | `media.py:16`, `private.py:23` |
| Credential Leakage | SHA-256 hashed session tokens, `SecretStr` config, redacted JSON logs, disabled public OpenAPI | `core.py`, `main.py:87`, Gitleaks `0` leaks |

Remaining external security item: independent third-party penetration test & TLS/host hardening on target production infrastructure.
