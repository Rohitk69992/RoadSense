# RoadSense — Local Python & CUDA Environment Report

| Item | Value |
| --- | --- |
| Primary Environment | `.venv_yolo` (isolated Python 3.11.9 venv managed by `uv 0.12.2`) |
| System Pythons Present | 3.14.5 (default, excluded for ML wheel compat), 3.11.9 (selected), 3.9 |
| PyTorch | `2.14.1+cu126` (official `https://download.pytorch.org/whl/cu126`) |
| torchvision | `0.29.1+cu126` |
| CUDA Build / cuDNN | `12.6` / `91002` |
| CUDA FP16 Forward+Backward Smoke | PASS (`30.25 MiB` peak) |
| Ultralytics | `8.4.250` (exact match to Colab `EXP-001` checkpoint!) |
| OpenCV | `5.1.0.95` |
| NumPy | `2.4.6` |
| ONNX / ONNX Runtime GPU | `1.24.0` / `1.32.0` |
| TensorBoard / Optuna / Supervision | `2.22.0` / `5.1.0` / `0.34.1` |
| PyArrow / PyCOCOTools / Pytest | `26.0.1` / `2.0.11` / `9.2.0` |
| Pinned Lockfile | `requirements/yolo_windows_lock.txt` (91 packages) |
| WSL / Docker Required | **NO** (native Windows PowerShell execution verified) |

## Optional Transformer Environments (Not Yet Provisioned)
- `.venv_rfdetr` (`requirements/rfdetr.txt`, Apache 2.0 `RFDETRLarge`) — provision via `.\tools\setup_local.ps1 -EnvName rfdetr`.
- `.venv_rfdetr_plus` (`requirements/rfdetr_plus.txt`, PML 1.0 `RFDETR2XLarge`) — provision via `.\tools\setup_local.ps1 -EnvName rfdetr_plus`.
- `.venv_dfine` (`requirements/dfine.txt` + `Peterande/D-FINE` clone, Apache 2.0) — provision via `.\tools\setup_local.ps1 -EnvName dfine`.

**Minor hygiene note:** Both `opencv-python` and `opencv-python-headless` are present at `5.1.0.95` (pulled transitively by `ultralytics` and `albumentations`/`supervision`); verified compatible during real GPU training.
