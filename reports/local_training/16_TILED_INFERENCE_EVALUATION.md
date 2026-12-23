# RoadSense — Tiled / Sliced Inference Evaluation (`EXP-001-LOCAL-CONT` / `YOLO11n`)

SAHI-style adaptive slicing (`tile_size=1280`, `overlap=0.25`, `tile_imgsz=640`, greedy NMS merge `iou=0.55`, `max_det=300`) evaluated on the frozen `EXP-001-LOCAL-CONT/best.pt` `val` split (`1,196` images, `899` 4K `H4` images sliced into `7,489` total tiles; smaller `RDD20`/`WET` images passed unsliced at `640px`).

Sources:
- `artifacts/evaluation/EXP-001-LOCAL-CONT/ablation/tiled_1280_global.json`
- `artifacts/evaluation/EXP-001-LOCAL-CONT/ablation/tiled_1280_only.json`

## Comparison vs Unsliced Baselines
| Mode | mAP50 | mAP50-95 | AP75 | AP_small | AP_medium | AP_large | Best F1 | R@0.25 | FNR@0.25 | Neg FPR (300) | Mean Latency (ms) | FPS | Peak VRAM (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unsliced `640px` | 0.42336 | 0.19723 | 0.15517 | 0.01337 | 0.12624 | **0.18790** | 0.47899 | 0.38069 | 0.61931 | **0.07333** | 25.16 | 39.74 | 230.1 |
| Unsliced `960px` | 0.44159 | 0.20947 | 0.16471 | 0.01801 | **0.14494** | 0.15364 | **0.48340** | 0.41105 | 0.58895 | 0.10000 | 25.74 | 38.84 | 253.1 |
| Tiled `1280` (no global) | 0.41231 | 0.19785 | 0.15892 | **0.02885** | 0.13547 | 0.14044 | 0.45150 | 0.44202 | 0.55798 | 0.31333 | 61.52 | 16.25 | 241.4 |
| **Tiled `1280` + global `640`** | **0.44681** | **0.21650** | **0.18108** | 0.02636 | 0.13671 | 0.17309 | 0.48330 | **0.49423** | **0.50577** | 0.33000 | 64.45 | 15.52 | 262.9 |

## Per-Source Breakdown — Tiled `1280` + Global `640`
| Source | mAP50 | mAP50-95 | AP_small | AP_large | Best F1 | FNR@0.25 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **H4** (899 sliced) | `0.42134` | `0.21453` | **`0.03015`** *(+177% vs 640!)* | `0.13396` *(vs `0.08044` w/o global)* | `0.47078` | **`0.49324`** *(-18.5 pts vs 640!)* |
| **RDD20** (228 unsliced) | **`0.49596`** | `0.17403` | `0.02370` | `0.10125` | **`0.51996`** | `0.58887` |
| **WET** (69 unsliced) | `0.73866` | `0.42795` | `0.02705` | `0.43352` | `0.72143` | `0.32639` |

## Findings & Deployment Trade-offs
- **Best overall accuracy so far without retraining:** `Tiled 1280 + global 640` achieved **`mAP50=0.44681` (+2.35 pts)**, **`mAP50-95=0.21650` (+1.93 pts)**, **`AP75=0.18108` (+2.59 pts)**, **`AP_small=0.02636` (+97%)**, and cut **`FNR@0.25` from `0.6193 → 0.5058` (-11.35 pts)**.
- **Global context is essential:** Adding the single full-frame `640px` pass lifted `mAP50-95` by **`+1.86 pts`** (`0.1979 → 0.2165`) and restored `H4 AP_large` from `0.0804 → 0.1340`.
- **False-positive trade-off:** Running 6–7 crops per empty 4K image drove `neg_image_fpr` from **`0.0733 → 0.3300`** at raw `conf=0.25`. Follow-up work should evaluate higher operating confidence thresholds, WBF consensus filtering, and a stronger detector (`YOLO11x` / `YOLO26x` / transformers) to reduce background false alarms.
- **Latency:** `64.45 ms/frame` (`15.52 FPS`) on RTX 3050 (vs `15.8–25.2 ms` unsliced) — feasible for ~15 Hz driver warning pipelines; real-time 30+ FPS mode uses unsliced inference.
