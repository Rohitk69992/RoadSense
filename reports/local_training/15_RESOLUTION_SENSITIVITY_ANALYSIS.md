# RoadSense — Resolution Sensitivity Analysis (`EXP-001-LOCAL-CONT` / `YOLO11n`)

Evaluation-only on frozen `artifacts/checkpoints/EXP-001-LOCAL-CONT/best.pt` (`val` split, 1,196 images / 1,647 boxes, 300 H4 author-negatives, `conf_raw=0.001`, `iou_nms=0.7`, `operating_conf=0.25`, `max_det=300`). Zero retraining; `test` and `roadsense_external_eval_v1` remain sealed.

Source JSON: `artifacts/evaluation/EXP-001-LOCAL-CONT/ablation/resolution_sensitivity.json`

## Overall Validation Metrics
| Resolution | mAP50 | mAP50-95 | AP75 | AP_small | AP_medium | AP_large | Best F1 | P@0.25 | R@0.25 | FNR@0.25 | Neg FPR (300) | ECE | Latency (ms) | FPS | Peak VRAM (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 640 px | 0.42336 | 0.19723 | 0.15517 | 0.01337 | 0.12624 | **0.18790** | 0.47899 | **0.62826** | 0.38069 | 0.61931 | **0.07333** (22/300) | 0.14153 | 25.16 | 39.74 | **230.1** |
| 768 px | 0.42260 | 0.19690 | 0.15227 | 0.01415 | 0.12763 | 0.16833 | 0.47107 | 0.58108 | 0.39162 | 0.60838 | 0.11667 (35/300) | 0.10032 | 24.00 | 41.67 | 312.1 |
| **960 px** | **0.44159** | **0.20947** | **0.16471** | 0.01801 | 0.14494 | 0.15364 | **0.48340** | 0.57814 | **0.41105** | **0.58895** | 0.10000 (30/300) | 0.09942 | 25.74 | 38.84 | 253.1 |
| 1280 px | 0.40968 | 0.19631 | 0.16004 | **0.02384** | **0.14716** | 0.11071 | 0.44437 | 0.49286 | 0.39830 | 0.60170 | 0.15000 (45/300) | **0.07270** | **19.42** | **51.49** | 418.3 |

## Per-Source Breakdown (`mAP50 / mAP50-95 / AP_small / FNR@0.25`)
| Source | 640 px | 768 px | 960 px | 1280 px |
| --- | --- | --- | --- | --- |
| **H4** (899 imgs, 4K native) | `0.3564 / 0.1732 / 0.0109 / 0.6786` | `0.3696 / 0.1776 / 0.0119 / 0.6554` | `0.4247 / 0.2098 / 0.0158 / 0.6062` | **`0.4252 / 0.2171 / 0.0229 / 0.5801`** |
| **RDD20** (228 imgs) | **`0.4732 / 0.1754`** `/ 0.0233 / 0.5867` | `0.4407 / 0.1645 / 0.0227 / 0.6081` | `0.4092 / 0.1572 / 0.0273 / 0.6531` | `0.3423 / 0.1220 / 0.0313 / 0.7259` |
| **WET** (69 imgs) | **`0.7333 / 0.4341`** `/ 0.0265 / 0.2986` | `0.7327 / 0.4328 / 0.0305 / 0.2708` | `0.6961 / 0.3917 / 0.0308 / 0.2569` | `0.5640 / 0.3011 / 0.0357 / 0.3542` |

*(Latency note: per-resolution single-frame timing was run back-to-back with GPU clock ramp-up and shared laptop desktop load; `640px` previously measured `15.83 ms` at peak boost.)*

## Conclusions
1. **Resolution strongly drives distant/small 4K pothole recall:** On `H4`, moving from `640 → 1280px` more than **doubled `AP_small` (`0.0109 → 0.0229`, +110%)**, raised `mAP50` by **`+6.87 pts`**, and lowered `FNR@0.25` by **`-9.85 pts`**.
2. **Resolution is NOT the only cause:** Upsampling smaller-native `WET` and `RDD20` images to `1280px` without retraining degraded `WET` (`-13.3 pts` `mAP50-95`) and `RDD20` (`-5.3 pts` `mAP50-95`) and doubled negative-image FPR (`0.0733 → 0.1500`). Receptive-field scale mismatch and lightweight model capacity (`2.6M` params) also limit accuracy.
3. **Actionable implication:** Train higher-capacity **`EXP-002` (`YOLO11x`, 56.87M)** at native **`768px`** (balancing `H4` detail against `WET`/`RDD20` scale stability and 4 GB VRAM safety), and combine with adaptive tiled inference for 4K frames.
