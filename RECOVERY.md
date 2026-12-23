# RoadSense — Complete Recovery & Archival Guide (`main`)

**Archival date:** 2026-12-23
**Repository URL:** https://github.com/Rohitk69992/RoadSense
**Default branch:** `main`
**Recoverable source commit (prior to archival doc/script update):** `1f962e5f02949c885ba2e06b658081d3f26c637f` (code parent `e1d34efa80e2e098f7cebf1ac026c99561f82115`, PR #2 merge)
**Recovery script:** [`scripts/recover_roadsense.ps1`](scripts/recover_roadsense.ps1) (PowerShell 5.1 & 7+, non-destructive, idempotent)

## 1. Branch & Archival Map

Do **not** treat a single branch as holding every workstream. Unfinished local work was preserved on dedicated archival branches without rewriting or overwriting `main`:

| Branch | Purpose | Source Commit / Base |
|---|---|---|
| `main` | Integrated web app + backend + training scripts (PR #1 + PR #2 merged) | `e1d34efa80e2e098f7cebf1ac026c99561f82115` |
| `archive/local-training-exp002` | Preserves all 12 uncommitted local training WIP files (`resolution_and_tiling.py`, updated infra test, EXP-001 100/100 & EXP-002 24/100 reports) | `ba24be2745b7b61531096bbd46822dd562ed787d` (from `b52942a88aab802514903df99ca19742ad7a411b`) |
| `archive/phase2-webapp-wip` | Preserves all 46 uncommitted Phase 2 webapp WIP files (7 backend security/IDOR fixes + 39 `reports/backend_production/00-39` docs) | `6dbd2138896271eda2daa427aa1d7d306f7b4e81` (from `2abde08fb9766ffdc166b5c56bfe3f0010af2dd8`) |
| `phase2-webapp` | Original Phase 2 web app branch (PostgreSQL 18 + FastAPI + React) | `2abde08fb9766ffdc166b5c56bfe3f0010af2dd8` (docs at `ce854bcc647e88c2a02b93016120eba369ea096f`) |
| `advanced_3d_frontend_roadsense` | 3D WebGL frontend + Live Detection + FastAPI inference backend | `951c88d55c88d260f32f71cbdcbf579cbf055162` |

## 2. Current Implementation State

- **Completed:**
  - Dataset curation & frozen split `roadsense_pothole_v1` (fingerprint `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948`: 5,586 train / 1,196 val / 1,196 test; 11,179 boxes; seed 42; 4,188 external eval images).
  - **EXP-001-LOCAL-CONT (YOLO11n, 640px, b=16, FP16):** Completed **100/100** epochs (`mAP50=0.42477`, `mAP50-95=0.19749`, official re-val `mAP50=0.4264`, `mAP50-95=0.1977`, 63.18 FPS on RTX 3050 Laptop 4 GB).
  - Resolution sensitivity (640/768/960/1280px) and tiled inference evaluation (`archive/local-training-exp002`).
  - FastAPI inference backend, ByteTrack session tracking, hazard event deduplication, 3D WebGL frontend, Phase 2 PostgreSQL backend & security hardening WIP (`archive/phase2-webapp-wip`).
- **Pending / In Progress:**
  - **EXP-002 (YOLO11x, 640px, b=2, FP16):** Gracefully stopped via `STOP.request` at **epoch 24/100** (0-based `epoch: 23`, `mAP50=0.25692`, `mAP50-95=0.10663`, `best_fitness=0.10957`, 22,468.36 s). Resumable checkpoint preserved locally (`artifacts/checkpoints/EXP-002/latest.pt`), **pending approved Google Drive upload**.
  - `EXP-003` (YOLO26x), `EXP-004` (RF-DETR Large), `EXP-005` (D-FINE Large), `EXP-006` (RF-DETR 2XL) not yet trained.
  - Full Google Drive backup of checkpoints, external eval tar, manifests, and Phase 2 backend `.local` secrets pending user approval.
- **Known Issues:**
  - Clean checkouts lack the external dataset and ignored `.vscode/{tasks,launch,settings}.json` files, so 2 tests in `tests/model_training/test_local_training_infra.py` fail without restored data/editor JSON.
  - `EXP-002/args.yaml` and `data_resolved.yaml` contain original Windows paths (`C:\final_year_project\...`). Always pass `--adapt-resume` when resuming in a new directory.
  - Installed Ultralytics trainer reconstructs the LR schedule from saved args and epoch; a separate standalone scheduler state and exact RNG stream replay are not serialized.
  - `artifacts/experiments/EXP-002/weights/last.pt` (114,368,921 B) is **stripped/inference-only**. Only `artifacts/checkpoints/EXP-002/latest.pt` (341,955,758 B) is resumable.
- **Next Development Task:**
  1. Complete approved transfer of RoadSense checkpoints + `roadsense_external_eval_v1.tar` + manifests to Google Drive.
  2. Verify uploaded sizes and SHA-256 checksums.
  3. On a GPU host, validate `EXP-002` in a copy and decide whether to resume epochs 25–100 or pivot to `EXP-003` / `RF-DETR`.

## 3. Software & Hardware Requirements

- **OS / Shell:** Windows 10/11, Windows PowerShell 5.1 or PowerShell 7.2+
- **Tools:** Git for Windows, Python 3.11.9 (`py -3.11`), Node.js LTS (24.x audited) + npm, PostgreSQL 18 (for `phase2-webapp`)
- **Training GPU baseline:** NVIDIA RTX 3050 Laptop GPU (4 GiB VRAM, driver 617.14), `torch 2.14.1+cu126`, `torchvision 0.29.1+cu126`, `ultralytics 8.4.250` (`requirements/yolo_windows_lock.txt`).

## 4. External Artifact Status (Google Drive)

Existing Google Drive folder: `RoadSense` (`1R6KwmcESU_6ZzXBF9ZCR3dh07LUT1lVm`)

| Artifact | Size (B) | SHA-256 | Drive Status |
|---|---|---|---|
| `data/cloud_packages/roadsense_pothole_v1.tar` | `13243187200` | `03a6b7610233e4ebc589714ea6cbfbd145008137d0fd042476b02877eb4ef756` | **Present on Drive** (ID `19CB-f0fTIzSgin5xvfWjtSmW1x2T4CFB`, size + `.sha256` sidecar match; full 13.2 GB read-back hash not performed) |
| `data/cloud_packages/roadsense_external_eval_v1.tar` | `1959444480` | `b9717c54442e326f731a7362cf096f5bd7fa30dff4fefa533d22ced83679e313` | Pending approved upload |
| `artifacts/checkpoints/EXP-001-LOCAL-CONT/best.pt` | `5516058` | `ce704526b6ef044caaecf3feb612ff8c50a70e096a191379b97c565fe048f7ec` | Pending approved upload (inference-only) |
| `artifacts/checkpoints/EXP-001-LOCAL-CONT/latest.pt` | `26605795` | `c39707d4af82720b7596196025ed02dde9389bd15988ca03f8370e5f8c5ba33a` | Pending approved upload (full state, ep 99) |
| `artifacts/checkpoints/EXP-001-LOCAL-CONT/cloud_best.pt` | `26593699` | `dd26c360bf5b1236295422fb16be7ebbdb7f79a341978b82dccb70ed0da2dcb2` | Pending approved upload (Colab ep 36) |
| `artifacts/checkpoints/EXP-002/best.pt` | `114368921` | `4028724400668ed361589d1f52aeff4d1392a02ab19dc7419536867ec2a29da1` | Pending approved upload (inference-only) |
| `artifacts/checkpoints/EXP-002/latest.pt` | `341955758` | `c0e90adb17734f98817676ddbfe958c999eddfdc6615366de46d35b0e7134a6a` | Pending approved upload (**resumable**, ep 23 = 24/100, optimizer+EMA+scaler) |
| `artifacts/checkpoints/EXP-002/latest.prev.pt` | `341955566` | `e82cfcd57a75dd942ba1755efde41b25a424b7e03787d5bbe0720cc5ba10f45c` | Pending approved upload (fallback ep 22) |
| `artifacts/pretrained/{yolo11n,yolo11x,yolo26x}.pt` | 238.9 MB total | verified locally | Pending approved upload (or re-download official Ultralytics weights) |
| `artifacts/experiments/`, `artifacts/logs/`, `artifacts/profiling/`, `artifacts/evaluation/`, `data/manifests/` | ~3.05 GiB | in hub manifests | Pending approved upload |

## 5. Fresh Windows Recovery Workflow

```powershell
$TargetDir = Read-Host "Parent directory for RoadSense checkout"
git clone https://github.com/Rohitk69992/RoadSense.git (Join-Path $TargetDir "RoadSense")
Set-Location (Join-Path $TargetDir "RoadSense")

# Select the branch matching your task:
git switch main                              # Integrated web app + backend + training
# OR: git switch archive/local-training-exp002   # Exact local training WIP
# OR: git switch archive/phase2-webapp-wip       # Exact Phase 2 backend WIP
# OR: git switch advanced_3d_frontend_roadsense  # 3D WebGL + Live Detection

# 1. Preflight check (read-only)
.\scripts\recover_roadsense.ps1 -Mode Check

# 2. Restore external dataset/checkpoints into this checkout (or set -ExternalArtifactsRoot)
# 3. Bootstrap environments (explicitly opt-in)
.\scripts\recover_roadsense.ps1 -Mode Bootstrap -ApproveInstall

# 4. Verify checksums and tests
.\scripts\recover_roadsense.ps1 -Mode Verify -ExternalArtifactsRoot "<PATH_TO_RESTORED_DATA>"
```

## 6. Model Resumption & Evaluation Commands

Do **not** restart training automatically. Run only on an approved GPU host after verifying checksums:

```powershell
$y = ".\.venv_yolo\Scripts\python.exe"
& $y -m scripts.training.local doctor
& $y -m scripts.training.local status

# Evaluate completed YOLO11n baseline:
& $y -m scripts.training.local evaluate --experiment EXP-001-LOCAL-CONT --split val

# Resume YOLO11x EXP-002 from epoch 24/100 in a relocated workspace (use --adapt-resume):
& $y -m scripts.training.local resume --experiment EXP-002 --batch 2 --workers 1 --imgsz 640 --adapt-resume
```

## 7. Application Startup & Verification

```powershell
# Backend (FastAPI)
.\.venv_backend\Scripts\python.exe -m pytest -q backend/tests
.\.venv_backend\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Frontend (second terminal)
Set-Location frontend
npm test
npm run dev
```

Required environment variable names (supply values privately, never commit): `ROADSENSE_DATABASE_URL`, `ROADSENSE_ALLOWED_ORIGINS`, `ROADSENSE_ML_ARTIFACTS_ROOT`, `ROADSENSE_REGISTRY_JSON`, `ROADSENSE_YOLO11N_WEIGHTS`, `ROADSENSE_YOLO11N_META`, `ROADSENSE_YOLO11N_EVAL`, `ROADSENSE_PROCESSING_SALT`, `ROADSENSE_OWNER_API_TOKEN` (optional).

## 8. Verification Status (2026-12-23)

- **VERIFIED:** Source branches/commits pushed & scanned (`gitleaks`: 0 leaks), checkpoint SHA-256 hashes verified locally, Google Drive `roadsense_pothole_v1.tar` byte size (`13,243,187,200`) and `.sha256` sidecar match local manifest, `scripts/recover_roadsense.ps1` AST-parsed and dry-run checked.
- **DOCUMENTED BUT NOT EXECUTED:** Fresh full venv/npm reinstall from scratch, Google Drive upload of pending artifacts, full 13.2 GB Drive read-back hash, and live GPU resume of `EXP-002` (deliberately not restarted).
