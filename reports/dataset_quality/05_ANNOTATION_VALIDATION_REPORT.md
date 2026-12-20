# Annotation Parsing and Validation Report

Source-specific adapters parsed all native representations without altering original annotation files. Dual representations (`H4` COCO JSON vs YOLO TXT; `WET` Pascal VOC XML vs YOLO TXT) were cross-checked rather than double-counted.

## Parse Discrepancies & Errors

Total parse/consistency discrepancy records: **180**

| Error / Discrepancy Type | Count |
| --- | ---: |
| CROSS_REPR_BOX_ALIGNMENT_MISMATCH | 179 |
| JSON_DIMENSION_MISMATCH | 1 |

## Dual-Representation Cross-Check Summary

| Dataset | Primary vs Secondary | Images Checked | Exact Match | Minor Rounding/Shift | Count/Align/Class Mismatch | Max Coord Diff (px) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| H4 | coco_json vs yolo_txt | 6003 | 6002 | 0 | 1 | 0.0 |
| WET | pascal_voc_xml vs yolo_txt | 713 | 535 | 0 | 178 | 1.0 |

## Bounding Box Validation Status by Source

| ID | Total Boxes | VALID | VALID_WITH_WARNING | REPAIRABLE | AMBIGUOUS | NEEDS_REVIEW | INVALID |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BN | 100 | 100 | 0 | 0 | 0 | 0 | 0 |
| COC | 7722 | 5746 | 507 | 0 | 1465 | 4 | 0 |
| H4 | 7217 | 6966 | 249 | 0 | 0 | 2 | 0 |
| IT | 4737 | 4617 | 68 | 34 | 0 | 17 | 1 |
| RDD20 | 8203 | 8161 | 4 | 0 | 0 | 9 | 29 |
| WET | 1157 | 904 | 0 | 0 | 0 | 252 | 1 |

Repair candidates logged non-destructively in `data/quality/manifests/proposed_box_repairs.json`: **34** (zero original files modified).

## Critical Dataset Format & Integrity Discoveries

- **Kent (`WET`) `TXT/` vs `XML/` off-by-one shift:** Direct cross-check proved **71+ consecutive images (`Pothole-430.jpg`..`Pothole-578.jpg`)** have `XML[i]` matching `TXT[i+1]`, plus 103 further misaligned pairs (178 total mismatched images out of 713). **NEVER train directly on `data/raw/kent_potholes/TXT/`**; Phase 1.3 uses `XML/` as primary and flags all affected records for audit. One XML box carries class typo `"o"` (`WET_ccd8db5411d0`).
- **HRP4K (`H4`) EXIF orientation=8 mismatch:** `valid/images/20103.jpg` (`H4_c1870122e6ad`) stores raw `3840x2160` pixels matching `valid.json` with EXIF Orientation `8` (display `2160x3840`). Training loaders that auto-apply `exif_transpose` without transforming coordinates will corrupt this box.
- **RDD2020 India (`RDD20`) undocumented legacy classes:** Actual extracted XMLs contain **1,372 boxes** across 6 labels omitted from `train/label_map.pbtxt`: `D44` (1,062), `D01` (179), `D43` (57), `D11` (45), `D50` (28), and typo `D0w0` (1). `D01/D11/D43/D44` are mapped to non-pothole (legacy RDD2018) while `D50` and `D0w0` remain strictly `UNKNOWN`/`INVALID` pending visual check.
- **Italian (`IT`) polygon representation:** 4,736 of 4,737 9-field quad annotations are axis-aligned rectangles; 1 crack annotation (`IT_17568e9b7747_yolo_polygon_9field_0002`) is a degenerate zero-height line (`y=0.786111`).
