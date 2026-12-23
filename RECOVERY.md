# RoadSense — 3D WebGL & Live Detection Branch (`advanced_3d_frontend_roadsense`)

**Archival date:** 2026-12-23
**Repository URL:** https://github.com/Rohitk69992/RoadSense
**Branch:** `advanced_3d_frontend_roadsense`
**Recoverable source commit:** `951c88d55c88d260f32f71cbdcbf579cbf055162` (`Add 3D WebGL frontend, Live Detection, and FastAPI inference backend`)
**Recovery script:** [`scripts/recover_roadsense.ps1`](scripts/recover_roadsense.ps1)

> This branch was merged into `main` via PR #2 (`e1d34efa80e2e098f7cebf1ac026c99561f82115`). Local ignored state (`.local/roadsense.sqlite3`, `.local/uploads/`) is not tracked in Git.

## Fresh Windows Recovery Workflow

```powershell
$TargetDir = Read-Host "Parent directory"
git clone --branch advanced_3d_frontend_roadsense https://github.com/Rohitk69992/RoadSense.git (Join-Path $TargetDir "RoadSense-3D")
Set-Location (Join-Path $TargetDir "RoadSense-3D")
.\scripts\recover_roadsense.ps1 -Mode Check -Profile advanced3d
.\scripts\recover_roadsense.ps1 -Mode Bootstrap -Profile advanced3d -ApproveInstall
# Backend: .\.venv_backend\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
# Frontend: Set-Location frontend; npm run dev
```

For full dataset/checkpoint checksums and training continuation, see [`RECOVERY.md` on `main`](https://github.com/Rohitk69992/RoadSense/blob/main/RECOVERY.md) and branch `archive/local-training-exp002`.
