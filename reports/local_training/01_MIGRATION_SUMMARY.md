# RoadSense — Cloud-to-Local Migration Summary

**Status: LOCAL INFRASTRUCTURE READY · LOCAL GPU VERIFIED · LOCAL SMOKE TRAINING COMPLETE · CLOUD CHECKPOINT RECOVERED · LOCAL BASELINE COMPLETE**

Date: `2026-12-20` | Repo: `https://github.com/Rohitk69992/RoadSense` | Branch: `main` | Base commit: `9cc3f3411c592715f8202ec857902901a12bd013`

## What Was Accomplished
1. **Cloud Checkpoint Recovered (Non-Destructive):** Retrieved the complete `MyDrive/RoadSense/checkpoints/EXP-001/` directory (`latest.pt`, `best.pt`, sidecars, `args.yaml`, `results.csv`) into `artifacts/checkpoint_imports/EXP-001/` with exact SHA-256 verification (`dd26c360bf5b1236295422fb16be7ebbdb7f79a341978b82dccb70ed0da2dcb2`). Actual completed progress was **37/100 epochs** (`epoch=36`, **3.52 hrs** saved, `best mAP50-95=0.15954`).
2. **Backend-Independent Architecture & Zero-Copy Dataset Reuse:** Added `scripts/training/runtime/` (`LOCAL_WINDOWS` default, `GOOGLE_COLAB` preserved with all 14 notebooks intact). Reused `data/processed/roadsense_pothole_v1` directly (fingerprint `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948`).
3. **Windows CUDA Environment:** Provisioned `.venv_yolo` (Python 3.11.9) via `uv` with official `torch==2.14.1+cu126`, `torchvision==0.29.1+cu126`, `ultralytics==8.4.250`, `onnxruntime-gpu==1.32.0`, `tensorboard==2.22.0`, and pinned `requirements/yolo_windows_lock.txt`.
4. **Live Bugs Caught & Fixed:** Removed invalid `'nc'` arg in `memory_profiler.py`, fixed `DETACHED_PROCESS | CREATE_NO_WINDOW` and UTF-8 BOM handling in `scheduler.py`, switched live workers to `workers=1` for RAM safety, and added zero-loss **NHWC -> NCHW** AdamW optimizer-state normalization in `checkpoint_import.py` (70 tensors normalized for RTX 3050 `_fused_adam`).
5. **Local Baseline Completed (`EXP-001-LOCAL-CONT`):** Finished all **100/100 epochs** on the RTX 3050 4 GB GPU (`18,948.8 s` = **5.26 hrs**, ~272 s/epoch — **21% faster than Colab T4's 342 s/epoch**), `2.13 GiB` peak VRAM, `58–59°C`, **0 checkpoint errors** (`19` best saves, `42` latest saves).
6. **Measured `best.pt` Validation Baseline (`val`, 1,196 imgs / 1,647 boxes, `640px`):**
   - Official Ultralytics: **`mAP50=0.4264`**, **`mAP50-95=0.1977`**, **`P=0.5626`**, **`R=0.4007`** (up from ep37 `mAP50=0.3545`, `mAP50-95=0.1595`).
   - Common pure-NumPy evaluator: **`mAP50=0.4241`**, **`mAP50-95=0.1974`**, **`AP75=0.1548`**, **`AP_small=0.0134`**, **`AP_medium=0.1262`**, **`AP_large=0.1889`**, `best_F1=0.4799`, `FNR@0.25=0.6193`, `neg_image_FPR=0.0733` (22/300), `ECE=0.1435`.
   - Per-source: **WET `mAP50=0.7401` (`mAP50-95=0.4351`)**, **RDD20 `mAP50=0.4731` (`mAP50-95=0.1754`)**, **H4 `mAP50=0.3564` (`mAP50-95=0.1733`, `AP_small=0.0109`)**.
   - Batch-1 in-memory latency (RTX 3050): **`15.83 ms` (`63.18 FPS`)**, p50 `14.05 ms`, p95 `25.34 ms`.
7. **All Six Architectures Retained:** `EXP-002` (`YOLO11x`, 56.87M) and `EXP-003` (`YOLO26x`, 58.81M) profiled **`TRAINABLE_OPTIMIZED` (`FULL_FINE_TUNE`)**; `EXP-004` (`RF-DETR Large`), `EXP-005` (`D-FINE Large`), and `EXP-006` (`RF-DETR 2XL`) remain preserved as `BLOCKED_PENDING_COMPATIBILITY` pending isolated venv provisioning.
