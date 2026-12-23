# RoadSense — Training Archival Branch (`archive/local-training-exp002`)

**Archival date:** 2026-12-23
**Repository URL:** https://github.com/Rohitk69992/RoadSense
**Preserved branch:** `archive/local-training-exp002`
**Original local base commit:** `b52942a88aab802514903df99ca19742ad7a411b` (`Model Yolo11n`)
**WIP source commits preserved on this branch:**
- `368f0d1` — `scripts/training/evaluation/resolution_and_tiling.py` + `tests/model_training/test_local_training_infra.py`
- `ba24be2745b7b61531096bbd46822dd562ed787d` — `reports/local_training/` (EXP-001 100/100 & EXP-002 24/100, reports 15–18, `progress.json`)
**Recovery script:** [`scripts/recover_roadsense.ps1`](scripts/recover_roadsense.ps1)

> This branch preserves the exact uncommitted training evaluation code and experiment reports from the local training checkout (`C:\final_year_project`) without overwriting `main` (`1f962e5f` / PR #1 & #2 merges).

## 1. Current Training State

- **Completed:** `EXP-001-LOCAL-CONT` (YOLO11n, 640px, b=16, FP16) reached **100/100 epochs** (`mAP50=0.42477`, `mAP50-95=0.19749`; official re-val `mAP50=0.4264`, `mAP50-95=0.1977`; 63.18 FPS). Resolution sensitivity (640/768/960/1280px) and tiled inference reports complete.
- **Interrupted / Resumable:** `EXP-002` (YOLO11x, 640px, b=2, FP16, `workers=1`) stopped cleanly via `STOP.request` at **epoch 24/100** (0-based `epoch: 23`, `best_fitness: 0.10957`, `mAP50=0.25692`, `mAP50-95=0.10663`, 22,468.36 s).
- **Pending:** Epochs 25–100 of `EXP-002`, plus `EXP-003` (YOLO26x), `EXP-004` (RF-DETR Large), `EXP-005` (D-FINE Large), `EXP-006` (RF-DETR 2XL).
- **Dataset:** `roadsense_pothole_v1` fingerprint `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948` (5,586 train / 1,196 val / 1,196 test, 11,179 boxes, seed 42) + 4,188 external eval images.
- **Known issues:**
  - `reports/local_training/14_FINAL_VALIDATION.md` still reflects the pre-stop snapshot (`RUNNING`), whereas `progress.json`, `09_EXPERIMENT_REGISTRY.csv`, and `10_TRAINING_RESULTS.csv` record `EXP-002_INTERRUPTED_RESUMABLE` at epoch 24/100. Original files were preserved verbatim without retroactive edits.
  - `EXP-002/args.yaml` and `data_resolved.yaml` contain old absolute Windows paths; always use `--adapt-resume` when resuming elsewhere.
  - Ultralytics rebuilds the cosine LR schedule from saved args/epoch; standalone RNG/scheduler objects are not separately persisted.
  - Never confuse `artifacts/experiments/EXP-002/weights/last.pt` (stripped, 114 MB) with `artifacts/checkpoints/EXP-002/latest.pt` (full resumable state, 342 MB).

## 2. Fresh Windows Setup & Resume Workflow

```powershell
$TargetDir = Read-Host "Parent directory"
git clone --branch archive/local-training-exp002 https://github.com/Rohitk69992/RoadSense.git (Join-Path $TargetDir "RoadSense-Training")
Set-Location (Join-Path $TargetDir "RoadSense-Training")

# Restore dataset tars, manifests, checkpoints, profiling, logs, and optional .vscode JSON files first.
.\scripts\recover_roadsense.ps1 -Mode Check -Profile training
.\scripts\recover_roadsense.ps1 -Mode Bootstrap -Profile training -ApproveInstall
.\scripts\recover_roadsense.ps1 -Mode Verify -Profile training

$y = ".\.venv_yolo\Scripts\python.exe"
& $y -m scripts.training.local doctor
& $y -m scripts.training.local status
& $y -m scripts.training.local evaluate --experiment EXP-001-LOCAL-CONT --split val

# Only when ready to resume training on an approved GPU host:
& $y -m scripts.training.local resume --experiment EXP-002 --batch 2 --workers 1 --imgsz 640 --adapt-resume
```

## 3. Preserved External Checksums

- `roadsense_pothole_v1.tar` (`13243187200` B): `03a6b7610233e4ebc589714ea6cbfbd145008137d0fd042476b02877eb4ef756` (on Google Drive ID `19CB-f0fTIzSgin5xvfWjtSmW1x2T4CFB`)
- `roadsense_external_eval_v1.tar` (`1959444480` B): `b9717c54442e326f731a7362cf096f5bd7fa30dff4fefa533d22ced83679e313` (pending Drive upload)
- `EXP-001-LOCAL-CONT/best.pt` (`5516058` B): `ce704526b6ef044caaecf3feb612ff8c50a70e096a191379b97c565fe048f7ec`
- `EXP-001-LOCAL-CONT/latest.pt` (`26605795` B): `c39707d4af82720b7596196025ed02dde9389bd15988ca03f8370e5f8c5ba33a`
- `EXP-001-LOCAL-CONT/cloud_best.pt` (`26593699` B): `dd26c360bf5b1236295422fb16be7ebbdb7f79a341978b82dccb70ed0da2dcb2`
- `EXP-002/best.pt` (`114368921` B): `4028724400668ed361589d1f52aeff4d1392a02ab19dc7419536867ec2a29da1`
- `EXP-002/latest.pt` (`341955758` B): `c0e90adb17734f98817676ddbfe958c999eddfdc6615366de46d35b0e7134a6a`
- `EXP-002/latest.prev.pt` (`341955566` B): `e82cfcd57a75dd942ba1755efde41b25a424b7e03787d5bbe0720cc5ba10f45c`

## 4. Next Development Task & Verification Status

- **Next task:** Complete approved Google Drive upload of all pending checkpoints/manifests/external eval tar, verify read-back checksums, then run `EXP-002` resume on a GPU host.
- **Status:** Source WIP commits pushed & `gitleaks` verified (0 leaks). Full venv reinstall and GPU resume are **DOCUMENTED BUT NOT EXECUTED** (training intentionally not restarted).
