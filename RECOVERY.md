# RoadSense — Phase 2 WebApp Archival Branch (`archive/phase2-webapp-wip`)

**Archival date:** 2026-12-23
**Repository URL:** https://github.com/Rohitk69992/RoadSense
**Preserved branch:** `archive/phase2-webapp-wip`
**Original local base commit:** `2abde08fb9766ffdc166b5c56bfe3f0010af2dd8` (`phase2-webapp`)
**WIP source commits preserved on this branch:**
- `a8d5074` — 7 backend hardening fixes & IDOR/contract tests (`Dockerfile`, `auth.py`, `core.py`, `media.py`, `private.py`, `registry.py`, `tests/test_service.py`)
- `6dbd213` — 39 `reports/backend_production/` engineering documents (00–39 + `progress.json`)
**Recovery script:** [`scripts/recover_roadsense.ps1`](scripts/recover_roadsense.ps1)

## 1. Private External Assets Required (Never Committed to Git)

Back up `backend/.local/` to approved encrypted storage separately from Git:
- `backend/.local/dev.env` (secret config — never commit)
- `backend/.local/backup.key` (44 B Fernet key — store in separate key escrow!)
- `backend/.local/backups/*.fernet` (3 encrypted DB backups)
- `backend/.local/pgdata/` (PostgreSQL 18 cluster, configured port `64391`, DB `roadsense`; prefer `pg_dump -Fc` once started cleanly)
- `backend/.local/2da3f312ee1fa1dad008b4d18ccd86cd4697265f0722ed916f10999656ca395b.onnx` (10.6 MB exported ONNX model)
- Test media (`camera.y4m`, `check.mp4`, `frame.jpg`)

## 2. Fresh Windows Recovery Workflow

```powershell
$TargetDir = Read-Host "Parent directory"
git clone --branch archive/phase2-webapp-wip https://github.com/Rohitk69992/RoadSense.git (Join-Path $TargetDir "RoadSense-WebApp")
Set-Location (Join-Path $TargetDir "RoadSense-WebApp")

.\scripts\recover_roadsense.ps1 -Mode Check -Profile phase2-webapp
.\scripts\recover_roadsense.ps1 -Mode Bootstrap -Profile phase2-webapp -ApproveInstall
# Restore backend/.local/dev.env, ONNX model, and PostgreSQL 18 DB separately
.\scripts\recover_roadsense.ps1 -Mode Verify -Profile phase2-webapp
```

## 3. Verification & Next Task

- **Tests (run only against disposable PostgreSQL 18 target):** `.\.venv_backend\Scripts\python.exe -m pytest -q backend/tests`
- **Start API:** `.\.venv_backend\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`
- **Next task:** Verify `.fernet` backup decryptability with `backup.key` in an isolated PostgreSQL 18 rehearsal cluster, reconcile `archive/phase2-webapp-wip` with `main`, and verify full frontend-backend integration.
- **Status:** Source WIP commits pushed & `gitleaks` verified (0 leaks). Database restore & `.fernet` decryption **NOT YET EXECUTED**.
