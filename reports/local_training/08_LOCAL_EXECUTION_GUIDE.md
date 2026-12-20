# RoadSense — Local Windows Execution Guide

All commands run natively in Windows PowerShell from `C:\final_year_project`. No Google Colab, Google Drive mounting, WSL, or Docker is required for local YOLO training.

## 1. Environment & Hardware Check
```powershell
.\tools\check_hardware.ps1
# or directly:
.\.venv_yolo\Scripts\python.exe -m scripts.training.local doctor
```

## 2. Import & Stage Recovered Cloud Checkpoint (`EXP-001`)
```powershell
.\.venv_yolo\Scripts\python.exe -m scripts.training.local import-checkpoint --experiment EXP-001 --stage --batch <PROFILED_BATCH> --workers 2
```

## 3. Profile Hardware-Adaptive Memory & Batch Sizes
```powershell
.\.venv_yolo\Scripts\python.exe -m scripts.training.local profile --experiment EXP-001
.\.venv_yolo\Scripts\python.exe -m scripts.training.local profile --experiment EXP-002
.\.venv_yolo\Scripts\python.exe -m scripts.training.local profile --experiment EXP-003
```

## 4. Launch / Resume Detached Training (Survives VS Code Closing)
```powershell
# Continue recovered EXP-001 from epoch 37 -> 100 as EXP-001-LOCAL-CONT
.\tools\resume_local.ps1 -Experiment EXP-001-LOCAL-CONT -AdaptResume -Detached -Batch <PROFILED_BATCH> -Workers 2

# Fresh local run (e.g., EXP-002)
.\tools\train_local.ps1 -Experiment EXP-002 -Detached -Batch <PROFILED_BATCH> -Workers 2
```

## 5. Monitor, Stop Gracefully, and Resume
```powershell
.\tools\monitor_training.ps1 -Experiment EXP-001-LOCAL-CONT
.\.venv_yolo\Scripts\python.exe -m scripts.training.local status
tensorboard --logdir artifacts\experiments --port 6006

# Graceful stop (completes current epoch, persists resumable latest.pt, exits cleanly)
.\tools\stop_training.ps1 -Experiment EXP-001-LOCAL-CONT

# Resume after stop, reboot, or power loss
.\tools\resume_local.ps1 -Experiment EXP-001-LOCAL-CONT -Detached
```

## 6. Evaluation & Automated Tests
```powershell
.\.venv_yolo\Scripts\python.exe -m scripts.training.local evaluate --experiment EXP-001-LOCAL-CONT --split val
.\.venv_yolo\Scripts\python.exe -m pytest -q
```

## 7. VS Code Tasks
Open Command Palette (`Ctrl+Shift+P`) -> `Tasks: Run Task`:
- `RoadSense: Hardware Check`
- `RoadSense: Setup Training Environment`
- `RoadSense: Import Cloud Checkpoint`
- `RoadSense: Profile YOLO11n`
- `RoadSense: Resume YOLO11n`
- `RoadSense: Train Selected Architecture`
- `RoadSense: Monitor Training`
- `RoadSense: Stop Training Gracefully`
- `RoadSense: Run Evaluation`
- `RoadSense: Run Tests`

## 8. Optional Isolated Transformer Environments
```powershell
.\tools\setup_local.ps1 -EnvName rfdetr
.\tools\setup_local.ps1 -EnvName rfdetr_plus
.\tools\setup_local.ps1 -EnvName dfine
```
