# RoadSense — `EXP-002` (`YOLO11x`) Smoke Test & Configuration Selection Report

Tested on NVIDIA GeForce RTX 3050 Laptop GPU (`4,096 MiB` dedicated VRAM, `sm_86`), Ryzen 5 5600H, `13.86 GiB` usable RAM, `.venv_yolo` (`torch 2.14.1+cu126`, `ultralytics 8.4.250`), `PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:128`.

## Head-to-Head Real GPU Smoke Results
| Candidate | Epochs Tested | Real Peak VRAM (`nvidia-smi` free) | GPU Temp | Host RAM Free | Epoch 1 Time | Epoch 2 Time | Persist Errors | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `768px, b=2, AdamW, fp16, nbs=32, w=1` | 2 | `3.68 GiB` (`3,917 MiB` / **`49 MiB` free**) | **`81°C`** (WARN) | `0.93 GiB` (WARN) | `957.4 s` (15.96 min) | **`2,178.0 s` (36.3 min, 2.3× spike!)** | 0 | **REJECTED** (WDDM spillover / tight VRAM margin / thermal warn) |
| **`640px, b=2, AdamW, fp16, nbs=32, w=1`** | **1** | **`2.93 GiB`** (`3,149 MiB` / **`817 MiB` free**) | **`76°C` mid** (`79°C` peak, OK) | **`2.40–2.91 GiB` (OK)** | **`708.6 s` (11.81 min)** *(total w/ val+save: `770.0 s`)* | — | **0** | **SELECTED** (**16.7× more VRAM headroom, 3.1× faster than ep2 spillover**) |

## Memory Optimization Probes (Before Reducing Resolution)
Isolated subprocess forward+loss+backward+optimizer probes confirmed peak VRAM is driven by **activations**, NOT optimizer states:
- `768px, b=2, SGD`: `2,880.7 MiB` alloc / `3,102.0 MiB` res *(identical to AdamW `2,880.7 MiB`)* — SGD alone does NOT clear the `+1,036 MiB` real-run EMA/context overhead.
- `704px, b=2, AdamW / SGD`: `2,491.2 MiB` alloc / `2,638.0 MiB` res *(~`3,527 MiB` real estimated — borderline ~`438 MiB` free)*.
- `640px, b=2, AdamW / SGD`: **`2,100.2 MiB` alloc / `2,236.0 MiB` res** *(measured real `3,149 MiB`, **`817 MiB` free** — >2× our `384 MiB` safety margin)*.

## Scientific & Operational Justification
- Preserves **100% full-network capacity** (`YOLO11x`, `56,874,931` params / `56,874,915` gradients, `195.8 GFLOPs`).
- Preserves **`effective_batch_size = 32`** (`physical_batch=2`, `nbs=32`, `grad_accum=16`) matching `configs/experiments/yolo11x.yaml` verbatim; BatchNorm running-stats caveat (`physical=2`) is documented.
- Directly apples-to-apples comparable at `640px` against `EXP-001-LOCAL-CONT` (`YOLO11n`), while Stage 2 proved `960px` / `Tiled 1280+global640` inference recovers high-resolution 4K recall without upscaling distortion during training.
- Note on `epochs=1` smoke `cls_loss`: with `epochs=1`, Ultralytics ran `lr=0.002` immediately (no 3-epoch warmup) and disabled mosaic (`close_mosaic=15 >= 1`), producing initial `cls=152.8` (finite, falling cleanly). The full 100-epoch run uses `warmup_epochs=3.0` + `mosaic=1.0`, matching the smooth `768px` 2-epoch smoke loss (`3.96 → 3.43`).
- Checkpoint storage note: each full resumable `YOLO11x` checkpoint is **`569.9 MB`** (`save_period=5` -> ~13.7 GB total incl. `.prev` backups; safe on `68–81 GiB` free disk).
- Archived rejected `768px` smoke logs: `artifacts/profiling/EXP-002_smoke_768_rejected/`.
