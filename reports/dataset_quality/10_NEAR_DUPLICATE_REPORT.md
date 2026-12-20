# Near-Duplicate Detection Report

Method: Exact-recall chunked uint64 XOR-popcount (dHash64, pHash64, wHash64, hflip-dHash64); BKTree API also provided

> **Calibration note:** Thresholds: confirmed SSIM>=0.92 & MAE<=12.0 (or NCC>=0.97 & SSIM>=0.88), suspected SSIM>=0.8, related SSIM>=0.65. Perceptual similarity alone does NOT prove two images depict the same physical pothole.

| Metric | Value |
| --- | ---: |
| Indexed valid images | 18,611 |
| Dense pHash buckets (>50 images) | 0 |
| Candidate pairs after hash/thumbnail prefilter | 963,362 |
| Candidate pairs verified at 256px SSIM/MAE/NCC | 25,000 |
| Skipped candidates over verification cap | 938,362 |
| Near-duplicate groups (confirmed+suspected) | 446 |
| Groups with >=1 CONFIRMED edge | 10 |
| Confirmed cross-source pairs | 0 |
| Suspected cross-source pairs | 0 |
| Confirmed primary-vs-external pairs | 0 |
| Suspected primary-vs-external pairs | 0 |
| Confirmed cross-partition pairs | 0 |
| Suspected cross-partition pairs | 0 |
| Horizontal-flip confirmed/suspected pairs | 0 |
| Stage elapsed time (s) | 242.34 |

## Pair Tier Counts

| Tier | Verified Pairs |
| --- | ---: |
| CONFIRMED_NEAR_DUPLICATE | 10 |
| REJECTED_CANDIDATE | 20365 |
| RELATED_SCENE_OR_ADJACENT_FRAME | 3605 |
| SUSPECTED_NEAR_DUPLICATE | 1020 |

Detailed pair records and connected groups are stored in ignored `data/quality/manifests/near_duplicate_pairs.parquet` and `near_duplicate_groups.json`.
