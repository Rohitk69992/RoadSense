# Future Model Training Recommendations (Evidence-Based)

No models were trained, downloaded, or ranked in Phase 1.3. Before training, verify official repository availability, pretrained weights, framework compatibility, and licensing for each candidate architecture.

## Candidate Architectures to Benchmark (Controlled Comparison)

| Architecture | Recommended Initial Resolutions | Key Experimental Hypotheses |
| --- | --- | --- |
| RF-DETR 2XL | 784–1008+ (multi-scale, verify official patch-multiple constraint) | High-capacity transformer accuracy & small-object context; check cloud VRAM & latency |
| RF-DETR Large | 784–1008+ (patch-multiple compliant) | Strong accuracy/latency Pareto candidate vs 2XL |
| D-FINE Large | 640, 960, 1280 | Fine-grained distribution refinement for distant pothole boundaries |
| YOLO26x | 640, 960, 1280, 1536 | Verify official release, NMS-free/end-to-end head, weights & license before benchmarking |
| YOLO11x | 640, 960, 1280, 1536 | Strong high-capacity CNN baseline for small-object ablation & tiling |
| YOLO11n | 640, 960 | Edge/web real-time deployment ceiling & speed baseline |

## Dataset & Training Strategy Grounded in Phase 1.3 Findings

- **Resolution & small objects:** Examine `13_SMALL_OBJECT_ANALYSIS.md` — a substantial fraction of `H4` 4K potholes shrink below 16 px (and <32² COCO-small) at `640` letterbox. Run controlled ablations at `640` vs `960`/`1280` vs **mixed full-frame + `1024`/`1280` tiled training (20% overlap)** and **SAHI tiled inference**.
- **Source balancing & Pool A vs Pool B ablation:** Start with a clean `RDD20` + `WET` baseline (Pool A) vs adding `H4` (Pool B) to quantify transfer gain onto Indian roads.
- **Hard negatives & uncertain negatives:** Audit `H4` empty labels before claiming verified negatives; run controlled ablations comparing (a) `H4` negatives only vs (b) adding audited `RDD20` crack-only frames (`D00`/`D10`/`D20`) as hard negatives.
- **Domain gap remediation (future authorized phase):** Authentic **Indian nighttime** and **monsoon/wet-road dashcam** captures remain the #1 blocker for safety-critical deployment claims. Photometric darkening/rain augmentations help robustness testing but cannot substitute for real night/wet validation data.
- **Confidence calibration & tracking metrics:** Track `mAP50`, `mAP50-95`, precision, recall, F1, small-object recall (`<16 px`, `16–32 px`), nighttime recall (`BN` image + physical-hole level), wet-road performance, false positives per video minute / audited negative frame, inference latency (ms), and ByteTrack stability.
- **Independent evaluation freeze:** Never tune hyperparameters, confidence thresholds, augmentations, early stopping, or ensemble weights on `COC`, `IT`, or `BN`.
