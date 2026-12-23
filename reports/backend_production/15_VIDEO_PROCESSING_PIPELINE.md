# 15 — Video Processing Pipeline

Implemented in `backend/media.py` and `backend/worker.py`.

## Security & Durability
- Authenticated **before** multipart parsing (`main.py:77`) so anonymous callers cannot spool files to disk.
- Validates MIME **and** container magic bytes (`ftyp` for MP4, `\x1aE\xdf\xa3` for WebM), rate-limited `5/300s` per user, max `2` pending jobs per user, optional `Idempotency-Key` UUID header.
- Hard streaming byte cap added in `media.py` (`written > cfg.upload_mb * 1024**2` -> `413`).
- `worker.py` claims jobs atomically via `FOR UPDATE SKIP LOCKED` with `60 s` expiring leases (`attempts < 3`, exponential backoff `2**n + jitter`), verifies PyAV `protocol_whitelist=pipe`, `enable_drefs=0`, `use_absolute_path=0`, allowed codecs (`h264/vp8/vp9/hevc/av1/mpeg4`), dimensions `32..1920`, duration `<= 300 s`, updates measured `progress`, encodes annotated H.264 MP4, and cleans orphan `.input`/`.mp4` files past `RS_MEDIA_HOURS=24`.
- Verified in `test_processing` (cancel, lease retry `attempts == 2`, complete events, owner-scoped MP4 download returning `ftyp`, cross-user `404`) and `integration.mjs` (`Video inference rendered`).
