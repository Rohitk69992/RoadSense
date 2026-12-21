# RoadSense — Comparative Evaluation Report (`val` Split)

**Status: LOCAL BASELINE COMPLETE (`EXP-001-LOCAL-CONT`) · Remaining Architectures Pending**

Internal `test` split (1,196 imgs) and `roadsense_external_eval_v1` (4,188 imgs) remain strictly sealed until final model selection freezes.

| Experiment | Architecture | Split | Res | mAP50 | mAP50-95 | AP75 | AP_small | AP_med | AP_large | Recall@0.25 | FNR@0.25 | Neg FPR | ECE | Latency (RTX 3050) | Status |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `EXP-001` (cloud snapshot, ep37) | YOLO11n | val | 640 | 0.3545 | 0.15954 | — | — | — | — | — | — | — | — | — | INTERRUPTED_RECOVERED |
| **`EXP-001-LOCAL-CONT` (ep100, best.pt)** | **YOLO11n** | **val** | **640** | **0.42411** *(Ultra: 0.42642)* | **0.19735** *(Ultra: 0.19768)* | **0.15481** | **0.01338** | **0.12622** | **0.18886** | **0.38069** *(best F1 R: 0.40134)* | **0.61931** | **0.07333** *(22/300)* | **0.14345** | **15.83 ms (63.18 FPS)** | **COMPLETE** |
| `EXP-002` | YOLO11x | val | 768/960/640 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | TRAINABLE_OPTIMIZED |
| `EXP-003` | YOLO26x | val | 768/960/640 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | TRAINABLE_OPTIMIZED |
| `EXP-004` | RF-DETR Large | val | 704 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | BLOCKED_PENDING_COMPATIBILITY |
| `EXP-005` | D-FINE Large | val | 640 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | BLOCKED_PENDING_COMPATIBILITY |
| `EXP-006` | RF-DETR 2XL | val | 880 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | BLOCKED_PENDING_COMPATIBILITY |

## Per-Source Breakdown — `EXP-001-LOCAL-CONT` (`YOLO11n @ 640px`, `conf=0.25`)
| Source | Images | GT Boxes | AP50 | AP75 | mAP50-95 | AP_small | AP_med | AP_large | Best F1 | Recall@0.25 | FNR@0.25 | ECE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **WET** (Kent wet/dry) | 69 | 144 | **0.74007** | **0.46247** | **0.43509** | 0.02674 | 0.16555 | 0.44136 | 0.72401 | 0.70139 | 0.29861 | 0.11065 |
| **RDD20** (India) | 228 | 467 | 0.47314 | 0.07130 | 0.17543 | 0.02329 | 0.13915 | 0.10120 | 0.49686 | 0.41328 | 0.58672 | 0.18270 |
| **H4** (HRP4K 4K→640) | 899 | 1,036 | 0.35640 | 0.14957 | 0.17328 | **0.01088** | 0.12523 | 0.15685 | 0.43441 | 0.32143 | **0.67857** | 0.14147 |

## Key Diagnostic Insight
Downscaling 4K HRP4K frames (`3840×2160`) to `640px` crushes tiny/distant potholes (`H4 AP_small = 0.01088`, `FNR = 0.6786`), whereas wet/dry near-field potholes (`WET`) already reach `AP50 = 0.7401` and `mAP50-95 = 0.4351`. This directly motivates:
1. Higher-resolution training (`768px`/`960px` on `EXP-002` `YOLO11x` & `EXP-003` `YOLO26x`, plus a `YOLO11n @ 960/1280` follow-up).
2. Tiled training / sliced inference (SAHI-style) on 4K frames for small-object recall.
3. Transformer detectors (`RF-DETR Large`, `D-FINE Large`) once isolated venvs are installed.
