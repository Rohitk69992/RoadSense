# Phase 1.3 Acceptance Gate and Validation Report

**PHASE 1.3 COMPLETE WITH LIMITATIONS**

Generated: `2026-12-20T09:53:50+00:00`

| Gate | Result | Evidence |
| --- | --- | --- |
| Correct repository verified | PASS | https://github.com/Rohitk69992/RoadSense.git |
| Existing work preserved | PASS | Baseline Phase 1.1 and 1.2 files untouched |
| Phase 1.2 evidence reconciled | PASS | 18,611 images matched |
| All acquired image files accounted for | PASS | 18,611 rows in canonical inventory |
| All applicable annotations inventoried | PASS | 29,136 canonical boxes parsed |
| Original data remains unchanged | PASS | Read-only processing; zero writes to data/raw, data/external_evaluation, or data/archives |
| Class mappings documented | PASS | 06_CLASS_MAPPING_REPORT.md with source evidence |
| Invalid annotations identified | PASS | 31 invalid, 34 repairable, 284 review |
| Empty-label semantics investigated | PASS | 2325 author-designated (unaudited), 7392 uncertain, 0 claimed independently verified |
| Exact duplicates analyzed | PASS | 41 groups across SHA-256 + raw/oriented pixel hashes |
| Near-duplicate candidates analyzed | PASS | 963362 candidates, 25000 SSIM-verified |
| Cross-source overlaps investigated | PASS | Exact cross-source=0, near confirmed cross-source=0 |
| Leakage risks documented | PASS | 0 hard conflicts in NetworkX leakage graph |
| External evaluation isolation preserved | PASS | COC/IT/BN tagged EXTERNAL_EVALUATION and excluded from primary training & visual review sheets |
| Small-object analysis completed | PASS | Letterbox projections 640..1536 + HRP4K 4K tiling feasibility |
| Domain diversity analysis completed | PASS | Verified metadata separated from heuristic proxies + gap matrix |
| Eligibility manifests generated | PASS | canonical_inventory.parquet + 16_DATASET_ELIGIBILITY_SUMMARY.csv |
| Quarantine reasons recorded | PASS | 6444 logical entries (no deletions) |
| Proposed split strategy generated | PASS | 0 cross-split leaks in proposal |
| Automated tests executed | PASS | passed=19, failed=0 |
| Checkpoint recovery verified | PASS | Idempotent resume verified across saved checkpoints |
| Reports internally reconciled | PASS | 16/16 assertions passed |
| Repository security verified | PASS | Gitleaks exit=0 |
| No unauthorized model training | PASS | Zero model definitions, training loops, or CUDA jobs run |
| No unauthorized dataset downloads | PASS | Zero external HTTP requests made in Phase 1.3 |
| No unauthorized Git commits or pushes | PASS | Zero git commit/push commands executed |

## Internal Reconciliation Assertions

| Check | LHS | RHS | Pass |
| --- | ---: | ---: | --- |
| total_images_recon_vs_elig | 18611 | 18611 | PASS |
| primary_plus_ext_eq_total | 18611 | 18611 | PASS |
| valid_plus_invalid_eq_total | 18611 | 18611 | PASS |
| elig_status_sum_eq_total | 18611 | 18611 | PASS |
| neg_category_sum_eq_total | 18611 | 18611 | PASS |
| bbox_status_sum_eq_total_boxes | 29136 | 29136 | PASS |
| class_map_boxes_eq_bbox_val_boxes | 29136 | 29136 | PASS |
| exact_dup_groups_nonnegative | True | True | PASS |
| near_dup_verified_le_candidates | True | True | PASS |
| no_cross_split_leak_in_proposal | 0 | 0 | PASS |
| H4_expected_eq_actual_images | 6003 | 6003 | PASS |
| RDD20_expected_eq_actual_images | 7706 | 7706 | PASS |
| WET_expected_eq_actual_images | 713 | 713 | PASS |
| COC_expected_eq_actual_images | 2110 | 2110 | PASS |
| IT_expected_eq_actual_images | 2009 | 2009 | PASS |
| BN_expected_eq_actual_images | 70 | 70 | PASS |

## Limitations Explaining Status

- **Human visual review pending:** Contact sheets and offline HTML viewer are generated locally (`data/quality/review/index.html`), but independent human inspection of H4 empty labels (2,000), RDD20 no-D40 frames, COC C04 erosion-vs-pothole boxes, and flagged/duplicate pairs has NOT yet occurred.
- **Verified negatives = 0:** Automated checks cannot certify pothole absence.
- **Unpublished route/clip IDs:** H4 clip IDs, RDD20 India routes, and WET sessions are unpublished; proposed RDD20/WET splits are explicitly PROVISIONAL.
- **Critical real-world domain gap:** Authentic Indian nighttime and monsoon/wet-road imagery remain absent from the acquired corpus.
- **Previously inspected external samples:** 2 Phase 1.1 external samples (`IT` 1, `BN` 1) are explicitly tagged and must be excluded from strict blind reporting.
