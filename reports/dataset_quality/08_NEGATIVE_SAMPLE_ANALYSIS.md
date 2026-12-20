# Negative Sample and Empty-Label Analysis

> **Audit caution:** Automated statistics CANNOT prove absence of potholes. Independent human verification has NOT been completed in Phase 1.3; verified_negatives_independently_audited is strictly 0.

## Summary Distinctions

| Category | Count |
| --- | ---: |
| Author-designated negatives (total, unaudited) | 2325 |
| Author-designated negatives (H4 primary) | 2000 |
| Author-declared defect-free (COC Type=0 external) | 325 |
| Independently verified negatives | 0 |
| Uncertain negatives (total, not exhaustive) | 7392 |
| Uncertain negatives (primary: RDD20 no-D40) | 6177 |
| Uncertain negatives (external: IT/BN) | 1215 |
| Hard-negative proxy candidates | 5558 |
| Stratified primary review sample generated | 75 |

## All Categories (Corpus-Wide)

| Negative / Label Category | Images |
| --- | ---: |
| AMBIGUOUS_C04_EROSION_OR_HOLE | 740 |
| AUTHOR_DECLARED_DEFECT_FREE_UNAUDITED | 325 |
| AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED | 2000 |
| EMPTY_LABEL_REQUIRES_REVIEW | 1 |
| HAS_POTHOLE_LABEL | 7109 |
| NON_POTHOLE_CRACKS_ONLY_DEFECT_SCENE | 1045 |
| UNCERTAIN_NEGATIVE_CRACKS_ONLY | 2241 |
| UNCERTAIN_NEGATIVE_CRACKS_OR_MANHOLES_ONLY | 1214 |
| UNCERTAIN_NEGATIVE_EMPTY_XML | 3921 |
| UNCERTAIN_NEGATIVE_OTHER | 15 |

## Per-Source Breakdown

| Dataset | Category | Images |
| --- | --- | ---: |
| BN | EMPTY_LABEL_REQUIRES_REVIEW | 1 |
| BN | HAS_POTHOLE_LABEL | 69 |
| COC | AMBIGUOUS_C04_EROSION_OR_HOLE | 740 |
| COC | AUTHOR_DECLARED_DEFECT_FREE_UNAUDITED | 325 |
| COC | NON_POTHOLE_CRACKS_ONLY_DEFECT_SCENE | 1045 |
| H4 | AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED | 2000 |
| H4 | HAS_POTHOLE_LABEL | 4003 |
| IT | HAS_POTHOLE_LABEL | 795 |
| IT | UNCERTAIN_NEGATIVE_CRACKS_OR_MANHOLES_ONLY | 1214 |
| RDD20 | HAS_POTHOLE_LABEL | 1530 |
| RDD20 | UNCERTAIN_NEGATIVE_CRACKS_ONLY | 2241 |
| RDD20 | UNCERTAIN_NEGATIVE_EMPTY_XML | 3921 |
| RDD20 | UNCERTAIN_NEGATIVE_OTHER | 14 |
| WET | HAS_POTHOLE_LABEL | 712 |
| WET | UNCERTAIN_NEGATIVE_OTHER | 1 |

## Key Policy

- `RDD20` images without `D40` annotations are **NOT** promoted to verified negatives; they are held as `REQUIRES_REVIEW` (`UNCERTAIN_NEGATIVE_CRACKS_ONLY` or `UNCERTAIN_NEGATIVE_EMPTY_XML`).
- `H4` empty-label files (2,000 total: 1,400 train, 300 valid, 300 test) are author-designated intentional negatives, flagged `AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED` until stratified human spot-checking is completed.
- `BN` contains 1 empty-label file flagged `EMPTY_LABEL_REQUIRES_REVIEW`.
