# RoadSense — Comparative Evaluation Report

**Status: PENDING (awaiting completion of `EXP-001-LOCAL-CONT` and subsequent architectures)**

Evaluation protocol preserved in `scripts/training/evaluation/metrics.py` (`AP50`, `AP75`, `mAP50-95`, `AP_small`, `AP_medium`, `AP_large`, `F1`, `FNR`, `negative_image_fpr`, `ECE`, latency/FPS, plus sealed external evaluation `roadsense_external_eval_v1`).

| Experiment | Architecture | Split | Res | mAP50 | mAP50-95 | AP_small | Recall | FNR | Latency (ms) | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `EXP-001` (cloud snapshot) | YOLO11n | val | 640 | 0.3545 | 0.15954 | PENDING | 0.34851 | PENDING | 3.0 ms inf (RTX 3050 smoke) | INTERRUPTED_RECOVERED |
| `EXP-001-LOCAL-CONT` | YOLO11n | val | 640 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | RUNNING |
| `EXP-002` | YOLO11x | val | 768/960/640 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | TRAINABLE_OPTIMIZED |
| `EXP-003` | YOLO26x | val | 768/960/640 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | TRAINABLE_OPTIMIZED |
| `EXP-004` | RF-DETR Large | val | 704 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | BLOCKED_PENDING_COMPATIBILITY |
| `EXP-005` | D-FINE Large | val | 640 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | BLOCKED_PENDING_COMPATIBILITY |
| `EXP-006` | RF-DETR 2XL | val | 880 | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | BLOCKED_PENDING_COMPATIBILITY |

Do NOT declare any winning model or ensemble before held-out validation metrics are measured.
