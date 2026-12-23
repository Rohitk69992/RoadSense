# RoadSense — Remaining Architecture Readiness Report

All six original candidate architectures are preserved intact. **No simultaneous GPU training experiments are permitted on the 4 GB RTX 3050.**

| ID | Architecture | License (Code / Weights) | Dedicated Env | Pretrained Artifact | Local Feasibility / Status | Planned Optimization Strategy |
| --- | --- | --- | --- | --- | --- | --- |
| `EXP-001-LOCAL-CONT` | YOLO11n (2.6M) | AGPL-3.0 / Ent. | `.venv_yolo` (ready) | `yolo11n.pt` (cached) | **`COMPLETE`** (100/100 ep) | Real-time baseline (`mAP50=0.4264`, `63.18 FPS` unsliced; `0.4468` tiled) |
| `EXP-002` | YOLO11x (56.87M) | AGPL-3.0 / Ent. | `.venv_yolo` (ready) | `yolo11x.pt` (cached) | **`TRAINABLE_OPTIMIZED`** *(smoke testing)* | `768px, b=2, nbs=32, workers=1, fp16` (`2,880.7 MiB` profile); `960px b=1` also feasible |
| `EXP-003` | YOLO26x (58.81M, E2E) | AGPL-3.0 / Ent. | `.venv_yolo` (ready) | `yolo26x.pt` (cached) | **`TRAINABLE_OPTIMIZED`** *(queued after EXP-002)* | `640px b=2` (`2,291.6 MiB`) or `768px b=2` (`3,160.9 MiB` tight) or `960px b=1` (`2,590.6 MiB`); evaluate both `nms=True` and NMS-free `nms=False` |
| `EXP-004` | RF-DETR Large | Apache 2.0 / Apache 2.0 | `.venv_rfdetr` (pending) | Auto official (`rfdetr>=1.13.2`) | **`BLOCKED_PENDING_COMPATIBILITY`** | Python 3.11 venv (`.\tools\setup_local.ps1 -EnvName rfdetr`); **constructor-only `gradient_checkpointing=True`**, `batch_size=1`, `grad_accum_steps=16`, FP16 AMP, zero-copy `artifacts/temporary/dataset_views/rfdetr` |
| `EXP-005` | D-FINE Large | Apache 2.0 / Apache 2.0 | `.venv_dfine` (pending) | `dfine_l_obj2coco.pth` via HF (`huggingface.co/Peterande/D-FINE/resolve/main/dfine_l_obj2coco.pth`) | **`BLOCKED_PENDING_COMPATIBILITY`** | Python 3.11 venv + clone `Peterande/D-FINE`; adapter invokes single-GPU `python train.py` on Windows (avoids `torchrun` DDP bugs) + forward-slash YAML + zero-copy `artifacts/temporary/dataset_views/coco` |
| `EXP-006` | RF-DETR 2XL | Apache 2.0 / **PML 1.0** | `.venv_rfdetr_plus` (pending) | Auto official `rfdetr[plus]` | **`BLOCKED_PENDING_COMPATIBILITY`** | Python 3.11 venv (`.\tools\setup_local.ps1 -EnvName rfdetr_plus`); high VRAM demand expected on 4 GB — profile `gradient_checkpointing=True`, `b=1`, lower resolutions (`704/576/448`), and backbone freezing before declaring memory-blocked. **Note:** PML 1.0 commercial self-hosting requires Roboflow Enterprise add-on. |

## Authoritative Verification Notes (2026-12-21)
- `rfdetr` latest PyPI verified as **`1.13.2`** (`Python >= 3.10`, 3.11 recommended, native Windows supported).
- `Peterande/D-FINE` checkpoints (`dfine_l_obj2coco.pth`) are hosted on **Hugging Face** (`huggingface.co/Peterande/D-FINE`), not GitHub Releases.
- Provisioning `.venv_rfdetr`, `.venv_dfine`, and `.venv_rfdetr_plus` is deferred while `EXP-002` trains to avoid consuming limited host RAM (`2.2–3.0 GiB` free) and disk I/O during active training.
