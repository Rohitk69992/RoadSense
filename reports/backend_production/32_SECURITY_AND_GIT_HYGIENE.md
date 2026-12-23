# 32 — Security and Git Hygiene

- **Gitleaks full history scan (`gitleaks detect --source . --no-banner --redact`):** `12 commits scanned`, `~2.85 MB` in `1.29s` — **0 leaks found**.
- **Ignored sensitive paths verified (`git check-ignore -v`):**
  - `backend/.local/dev.env` -> ignored by `backend/.gitignore:1:.local/`
  - `backend/.local/backup.key` -> ignored by `backend/.gitignore:1:.local/`
  - `backend/.local/pgdata` -> ignored by `backend/.gitignore:1:.local/`
  - `backend/.local/backups` -> ignored by `backend/.gitignore:1:.local/`
  - `backend/.venv` -> ignored by `backend/.gitignore:2:.venv/`
  - `backend/.local/2da3f312...onnx` -> ignored by `backend/.gitignore:1:.local/`
  - `frontend/dist` -> ignored by `.gitignore:78:dist/`
- **Public bundle audit:** `Public artifact audit passed for 33 files`.
- **Vulnerability audits:** `pip-audit --local` -> `No known vulnerabilities found`; `npm audit --omit=dev --audit-level=moderate` -> `found 0 vulnerabilities`.
- **Worktree hygiene:** `C:\final_year_project` (`main`) untouched; edits confined strictly to `C:\RoadSense-WebApp`; no commit or push executed after hardening edits.
