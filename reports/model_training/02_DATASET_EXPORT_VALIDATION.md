# Dataset Export Validation (`roadsense_pothole_v1`)

Dataset fingerprint: `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948` | Random seed: `42`

| Partition | Images | Positive | H4 Author-Neg | YOLO Boxes | COCO Anns | Max Coord Diff (px) | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| train | 5586 | 4186 | 1400 | 7982 | 7982 | 0.01 | PASS |
| val | 1196 | 896 | 300 | 1647 | 1647 | 0.01 | PASS |
| test | 1196 | 896 | 300 | 1550 | 1550 | 0.01 | PASS |

## Safety Exclusions & Leakage Verification
- Excluded primary images: **6,444** (`{"PHASE13_STATUS_REQUIRES_REVIEW": 6377, "PHASE13_STATUS_DUPLICATE_NONCANONICAL": 36, "PHASE13_STATUS_INVALID_ANNOTATION": 30, "EXIF_ORIENTATION_COORDINATE_MISMATCH": 1}`)
- `H4_c1870122e6ad` (EXIF orientation=8 mismatch) excluded explicitly.
- `H4_f0a7e17871b9` (duplicate box inside image) excluded explicitly.
- Kent `WET` exported strictly from **Pascal VOC XML** (shifted `TXT/` excluded).
- Leakage checks: `exact_sha=0`, `hard_leakage_group=0`, `conservative_near_dup=0` (`related_adjacent_frame_cross_split_pairs=87` due to unpublished route IDs in RDD20/WET).
- Derived non-destructive repairs in `roadsense_external_eval_v1`: **34** minor OOB IT boxes clamped in derived export only (0 source edits).
