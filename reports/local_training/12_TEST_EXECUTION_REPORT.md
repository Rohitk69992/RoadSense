# RoadSense — Test Execution Report

| Test Suite | Interpreter | Test Category | Result |
| --- | --- | --- | --- |
| Full repo suite (`tests/data_quality` + `tests/model_training`) | System Python 3.11.9 | Unit + mocked integration + dataset integrity + notebooks | **44 passed / 0 failed** (`37.12s`) |
| Model training suite (`tests/model_training`) | `.venv_yolo` (`torch 2.14.1+cu126`, `ultralytics 8.4.250`) | Unit + mocked integration + dataset + local infra | **25 passed / 0 failed** (`13.35s`) |
| CUDA FP16 forward/backward smoke | `.venv_yolo` (RTX 3050 4 GB) | **Real GPU test** | **PASS** (`30.25 MiB` peak) |
| `EXP-001` YOLO11n GPU memory profile | `.venv_yolo` (isolated subprocess) | **Real GPU forward + loss + backward + AdamW step** | **PASS** (`2,055.2 MiB`, `158.39 ms/step`) |
| `EXP-002` YOLO11x GPU memory profile | `.venv_yolo` (isolated subprocess) | **Real GPU forward + loss + backward + AdamW step** | **PASS** (`960@b1: 2,360.4 MiB`, `768@b2: 2,880.7 MiB`, `640@b2: 2,100.2 MiB`; `960@b2` rejected due to WDDM spillover) |
| `EXP-003` YOLO26x GPU memory profile | `.venv_yolo` (isolated subprocess) | **Real GPU forward + loss + backward + AdamW step** | **PASS** (`960@b1: 2,590.6 MiB`, `768@b2: 3,160.9 MiB`, `640@b2: 2,291.6 MiB`; `960@b2` rejected due to WDDM spillover) |
| `EXP-001_SMOKE` epoch 0 -> `STOP.request` -> resume epoch 1/2 | `.venv_yolo` (RTX 3050 4 GB) | **Real GPU smoke + real interruption + real stateful resume** | **PASS** (`254.0s` ep0, `208.5s` ep1, `2.11 GiB` peak VRAM, `mAP50=0.1404`, `mAP50-95=0.0451`) |
| `scheduler.py` detached launcher probe | `.venv_yolo` (Win32) | **Real process launch + stdout capture** | **PASS** (`stdout='123\n456\n'`, `stderr=''`) |
| `EXP-001-LOCAL-CONT` live continuation launch | `.venv_yolo` (RTX 3050 4 GB, PID `17100`) | **Real GPU resumed training (epoch 38->100)** | **RUNNING** |
| Cross-GPU NHWC->NCHW `_fused_adam` state normalization | `.venv_yolo` (RTX 3050 4 GB) | **Real CUDA optimizer step test** | **PASS** (70 tensors normalized, `opt.step()` succeeded) |

**Note:** `tests/data_quality/test_quality_pipeline.py` requires `scikit-image`, which is present in system Python 3.11.9 (not added to `.venv_yolo` to avoid unnecessary bloat). Mocked unit tests are strictly separated from real GPU tests above.
