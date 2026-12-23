# 23 — Privacy and Data Governance

- **Permission & consent:** Camera (`Start camera`) and GPS (`Record device location during capture`) are strictly opt-in; location recording is separately gated server-side via `PUT /live/{sid}/location?enabled=true`.
- **Minimization:** Live frames are **never** saved to disk. Video uploads and annotated outputs are purged after `RS_MEDIA_HOURS=24`.
- **Retention & deletion:** `worker.cleanup()` deletes trips/sources past `RS_RETENTION_DAYS=30`. Users can delete trips (`DELETE /trips/{tid}`), export trip data (`GET /trips/{tid}/export`), or delete their entire account (`DELETE /users/me`, cascade deletes DB rows; worker sweeps orphaned media).
- **Log redaction:** Structured HTTP logs emit only `{request, method, status, ms}` — never cookies, emails, passwords, GPS coordinates, or frame data.
- **Compliance note:** No GDPR, DPDP, or SOC 2 certification is claimed; legal/policy review is required before public user launch.
