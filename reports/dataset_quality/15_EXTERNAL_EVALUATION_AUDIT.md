# Independent External Evaluation Audit

**Isolation Policy:** COC, IT, and BN MUST remain excluded from training, hyperparameter tuning, augmentation selection, early stopping, confidence threshold calibration, and ensemble weighting.

## BN — Bengkulu Nighttime Pothole Dataset

- **Protocol:** Real nighttime tripod test (18 physical potholes on one 2 km route). Report BOTH image-level and physical-pothole-ID-level recall with connected pothole_id grouping. Exclude Phase 1.1 inspected image and its physical-hole group from strict blind reporting. Review 1 empty-label frame before scoring.

| Evaluation Suitability Bucket | Images |
| --- | ---: |
| EMPTY_LABEL_NEEDS_REVIEW | 1 |
| NIGHTTIME_PHYSICAL_POTHOLE_EVAL | 68 |
| NIGHTTIME_PHYSICAL_POTHOLE_EVAL_PREV_INSPECTED | 1 |

## COC — CoGRCDD

- **Protocol:** DO NOT score raw C04 directly as pure pothole mAP without adjudicating erosion vs cavity potholes. Use Type=0 (325 defect-free) and C01-C03 crack-only frames + Manhole/Shadow/Painting tags for false-positive stress evaluation. Group strictly by capture Date/prefix session.

| Evaluation Suitability Bucket | Images |
| --- | ---: |
| AMBIGUOUS_C04_HOLE_OR_EROSION_NEEDS_ADJUDICATION | 740 |
| HARD_NEGATIVE_DEFECT_FREE_FP_EVAL | 325 |
| NON_POTHOLE_CRACK_FP_STRESS_EVAL | 1045 |

## IT — Italian Road Damage Dataset

- **Protocol:** 9-field quad polygon labels (verify rectangularity before AABB conversion). Class 0 (pothole) supports cross-dataset mAP; Class 1 (crack) and Class 2 (manhole) support confounder false-positive analysis. Exclude previously inspected sample 20250216_164325.jpg and its session from strict blind claims. Report moving GoPro HERO7 vs stationary Galaxy A14 separately.

| Evaluation Suitability Bucket | Images |
| --- | ---: |
| CONFOUNDER_MANHOLE_CRACK_FP_EVAL | 1213 |
| POTHOLE_DETECTION_EVAL | 162 |
| POTHOLE_DETECTION_PLUS_CONFOUNDER_EVAL | 632 |
| POTHOLE_DETECTION_PLUS_CONFOUNDER_EVAL_PREV_INSPECTED | 1 |
