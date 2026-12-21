# RoadSense — Local Training Final Validation Gates

**Status: LOCAL INFRASTRUCTURE READY · LOCAL GPU VERIFIED · LOCAL SMOKE TRAINING COMPLETE · CLOUD CHECKPOINT RECOVERED · LOCAL BASELINE COMPLETE**

Date: `2026-12-20` | Base commit: `9cc3f3411c592715f8202ec857902901a12bd013` | Branch: `main`

| Acceptance Gate | Status | Evidence |
| --- | --- | --- |
| Existing repository preserved | PASS | Branch `main`, commit `9cc3f34`, zero deletions/resets |
| Existing datasets preserved | PASS | Zero edits to `data/raw`, `data/processed`, `data/archives`, `data/external_evaluation` |
| Existing Colab backend preserved | PASS | All 14 notebooks intact; `ColabRuntime` retained |
| Local hardware detected | PASS | `artifacts/profiling/hardware_report.json` (Ryzen 5 5600H, RTX 3050 4 GB `sm_86`, 13.86 GiB RAM) |
| Local CUDA environment verified | PASS | `.venv_yolo` Python 3.11.9, `torch 2.14.1+cu126`, `cuDNN 91002`, `ultralytics 8.4.250` |
| Dataset fingerprint verified | PASS | `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948` (5,586 / 1,196 / 1,196; 11,179 boxes) |
| Local runtime backend implemented | PASS | `scripts/training/runtime/local_windows.py` (default `LOCAL_WINDOWS`) |
| Local checkpoint storage verified | PASS | Atomic copy, SHA-256 verify, `.prev` backup, disk-space guard |
| Cloud checkpoint import implemented | PASS | `scripts/training/recovery/checkpoint_import.py` |
| Existing cloud training recovery evaluated | PASS | Recovered `EXP-001` **epoch 37/100** (3.52 hrs, `mAP50-95=0.15954`, SHA-256 match) |
| YOLO11n memory profiling executed | PASS | `640px, b=16, fp16`: `2,055.2 MiB`, `158.39 ms/step` |
| Real GPU forward pass executed | PASS | Verified in CUDA smoke, profiler, smoke train, and live run |
| Real GPU backward pass executed | PASS | Verified in CUDA smoke, profiler, smoke train, and live run |
| Real optimizer step executed | PASS | Verified AdamW step in profiler, smoke train, and live run |
| Real smoke training executed | PASS | `EXP-001_SMOKE` 2 epochs (`2.11 GiB` peak VRAM, `208.5s` ep2, `mAP50=0.1404`) |
| Real interruption recovery verified | PASS | `STOP.request` graceful stop ep0 -> real GPU `resume=True` ep1 -> `COMPLETE` |
| Local full training started | PASS | `EXP-001-LOCAL-CONT` **COMPLETE** (100/100 epochs, `18,948.8s`, `2.13 GiB` peak VRAM, 0 persist errors) |
| All six architecture candidates retained | PASS | EXP-001..EXP-006 all preserved in configs, feasibility CSV, and registry |
| Architecture-specific feasibility measured | PASS (YOLO) / BLOCKED (Transformers) | EXP-001/002/003 `TRAINABLE_OPTIMIZED`; EXP-004/005/006 `BLOCKED_PENDING_COMPATIBILITY` (venvs not yet provisioned) |
| Resource monitoring verified | PASS | `telemetry.jsonl` caught RAM drop to `0.38 GiB` during `workers=2` smoke -> switched live run to `workers=1` |
| VS Code tasks verified | PASS | `.vscode/{tasks,launch,settings}.json` JSON-valid, workspace-relative only (no personal absolute paths) |
| Automated tests executed | PASS | 44/44 passed (Py 3.11) + 25/25 `tests/model_training` passed (`.venv_yolo`) |
| Repository security verified | PASS | `gitleaks` exit=0 on history + 7 dirs; 0 tracked `data/` or `artifacts/` |
| Licensing limitations documented | PASS | CC BY-NC 3.0 (RDD2020), AGPL-3.0 (YOLO), Apache 2.0 (RF-DETR L / D-FINE L), PML 1.0 (RF-DETR 2XL) |
| Actual evaluation metrics recorded when available | PASS (Baseline) / PENDING (Others) | `EXP-001-LOCAL-CONT` val: `mAP50=0.4241` (`Ultra 0.4264`), `mAP50-95=0.1974` (`Ultra 0.1977`), `AP_small=0.0134`, `neg_FPR=0.0733`, `63.18 FPS` (`test` & external sealed) |
