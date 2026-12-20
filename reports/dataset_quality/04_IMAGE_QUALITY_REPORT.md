# Image Integrity and Quality Report

Hard structural failures are separated strictly from heuristic quality warnings. Dark, blurry, or wet road frames are **flagged for awareness**, NOT automatically discarded — RoadSense requires robustness in difficult driving conditions.

## Per-Source Quality Summary

| ID | Total | Valid | Hard Fail | EOF Susp | EXIF!=1 | Blank | Luma p50 | Lap640 p50 | Lap640 p02 | Dark* | Overexp* | LowSharp* | Motion* | Comp* | Glare* | Shadow* |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BN | 70 | 70 | 0 | 0 | 0 | 0 | 89.2 | 1388.5 | 10.5 | 18 | 0 | 4 | 0 | 8 | 0 | 0 |
| COC | 2110 | 2110 | 0 | 0 | 0 | 0 | 171.8 | 724.7 | 377.1 | 2 | 130 | 0 | 0 | 0 | 0 | 8 |
| H4 | 6003 | 6003 | 0 | 0 | 1 | 0 | 106.9 | 425.4 | 158.2 | 4 | 1 | 0 | 7 | 1 | 188 | 336 |
| IT | 2009 | 2009 | 0 | 0 | 0 | 0 | 106.1 | 1348.8 | 410.9 | 0 | 0 | 0 | 0 | 0 | 254 | 319 |
| RDD20 | 7706 | 7706 | 0 | 0 | 2 | 0 | 133.7 | 196.0 | 40.6 | 2 | 2 | 186 | 4 | 291 | 905 | 371 |
| WET | 713 | 713 | 0 | 0 | 0 | 0 | 141.8 | 1599.3 | 155.1 | 0 | 1 | 1 | 5 | 0 | 71 | 57 |

*Columns marked `*` are heuristic proxies, NOT ground-truth defect or weather labels.

## Flag Prevalence (All Images)

| Quality Flag | Count |
| --- | ---: |
| WET_GLARE_HEURISTIC | 1418 |
| STRONG_SHADOW_CONTRAST_HEURISTIC | 1091 |
| WATERMARK_OR_OVERLAY_CANDIDATE | 1051 |
| SOURCE_RELATIVE_LOW_SHARPNESS | 377 |
| COMPRESSION_ARTIFACT_CANDIDATE | 300 |
| LOW_LAPLACIAN_SHARPNESS | 191 |
| OVEREXPOSED_HEURISTIC | 134 |
| NEAR_GRAYSCALE | 90 |
| LOW_CONTRAST | 31 |
| DARK_IMAGE | 25 |
| HIGH_SATURATION | 16 |
| MOTION_BLUR_CANDIDATE | 16 |
| LETTERBOX_BARS_CANDIDATE | 9 |
| EXIF_ORIENTATION_NON_IDENTITY | 3 |
| UNDEREXPOSED_HEURISTIC | 2 |
| VERY_DARK_IMAGE | 1 |

## EXIF Privacy & Format Hygiene

| ID | Formats | Modes | EXIF Has GPS (bool count) | Letterbox Cand | Watermark Cand |
| --- | --- | --- | ---: | ---: | ---: |
| BN | {'JPEG': 70} | {'RGB': 70} | 0 | 0 | 1 |
| COC | {'JPEG': 2110} | {'RGB': 2110} | 0 | 0 | 101 |
| H4 | {'JPEG': 6003} | {'RGB': 6003} | 0 | 0 | 273 |
| IT | {'JPEG': 2009} | {'RGB': 2009} | 0 | 0 | 140 |
| RDD20 | {'JPEG': 7706} | {'RGB': 7706} | 0 | 3 | 534 |
| WET | {'JPEG': 713} | {'RGB': 713} | 0 | 6 | 2 |

Note: Raw GPS coordinates or personal EXIF strings are never exported into reports or committed metadata.
