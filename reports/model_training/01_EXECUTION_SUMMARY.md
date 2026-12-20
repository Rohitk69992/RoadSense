# RoadSense Model Training — Execution Summary

**Status: LOCAL TRAINING INFRASTRUCTURE READY · CLOUD DATASET READY · BLOCKED_PENDING_USER_ACTION** (Colab GPU execution pending)

Generated: `2026-12-20T10:08:43+00:00` | Branch: `main` | Commit: `1e37c0f`

| Item | Value |
| --- | --- |
| Dataset version | roadsense_pothole_v1 |
| Dataset fingerprint | `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948` |
| Primary images (train / val / test) | 7,978 (5,586 / 1,196 / 1,196) |
| Valid canonical pothole boxes | 11,179 |
| Author-designated negatives (H4, unaudited) | 2,000 |
| External eval images (isolated) | 4,188 (COC 2110, IT 2008, BN 70) |
| Primary cloud archive | `data/cloud_packages/roadsense_pothole_v1.tar` (13,243,187,200 bytes) |
| Primary archive SHA-256 | `03a6b7610233e4ebc589714ea6cbfbd145008137d0fd042476b02877eb4ef756` |
| External eval archive (separate) | `data/cloud_packages/roadsense_external_eval_v1.tar` (1,959,444,480 bytes) |
| Generated Colab notebooks | 14 (all nbformat + AST validated) |
| Local automated tests | 28 passed / 0 failed |
| Experiments trained on GPU | 0 (no authenticated Colab runtime accessible from local Windows host) |

## Exact Next User Action
1. Upload `data/cloud_packages/roadsense_pothole_v1.tar`, `.sha256`, and `extract_in_colab.py` to `/content/drive/MyDrive/RoadSense/datasets/` (note: ~13.2 GB; verify Google Drive free quota).
2. Open `notebooks/02_YOLO11n_Training.ipynb` in Google Colab, select **T4 GPU** (or L4/A100), and run all cells (2-epoch smoke test -> 100-epoch EXP-001 baseline).
3. Proceed sequentially to `03_YOLO11x`, `04_YOLO26x`, `05_RF_DETR_Large`, `06_D_FINE_Large`, and `07_RF_DETR_2XL` (use A100/L4 if 2XL OOMs on T4).
