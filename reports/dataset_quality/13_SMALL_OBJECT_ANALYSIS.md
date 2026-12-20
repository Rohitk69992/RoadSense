# Small and Distant Pothole Analysis

> **Caveat:** Bounding box pixel size is NOT a direct measurement of physical distance (depends on camera focal length, mounting height, pitch, and pothole physical size). COC C04 mixes holes and surface erosion and is analyzed separately.

## Primary Corpus Letterbox Simulation (Aspect-Ratio Preserving)

| Input Res | Short <4px | Short <8px | Short <12px | Short <16px | 16–32px | >=32px | COCO Small (<32²) | COCO Med | COCO Large |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 640 | 2486 (21.51%) | 4511 (39.02%) | 5572 (48.2%) | 6141 (53.12%) | 1802 (15.59%) | 3617 (31.29%) | 6937 (60.01%) | 2954 (25.55%) | 1669 (14.44%) |
| 768 | 1979 (17.12%) | 4018 (34.76%) | 5144 (44.5%) | 5782 (50.02%) | 1632 (14.12%) | 4146 (35.87%) | 6437 (55.68%) | 3079 (26.63%) | 2044 (17.68%) |
| 960 | 1397 (12.08%) | 3337 (28.87%) | 4511 (39.02%) | 5303 (45.87%) | 1488 (12.87%) | 4769 (41.25%) | 5834 (50.47%) | 3084 (26.68%) | 2642 (22.85%) |
| 1024 | 1244 (10.76%) | 3138 (27.15%) | 4326 (37.42%) | 5144 (44.5%) | 1507 (13.04%) | 4909 (42.47%) | 5666 (49.01%) | 3080 (26.64%) | 2814 (24.34%) |
| 1280 | 758 (6.56%) | 2486 (21.51%) | 3689 (31.91%) | 4511 (39.02%) | 1630 (14.1%) | 5419 (46.88%) | 5080 (43.94%) | 3045 (26.34%) | 3435 (29.71%) |
| 1536 | 438 (3.79%) | 1979 (17.12%) | 3138 (27.15%) | 4018 (34.76%) | 1764 (15.26%) | 5778 (49.98%) | 4522 (39.12%) | 3096 (26.78%) | 3942 (34.1%) |

## Per-Source Native Box Size Summary

| Source | Valid Boxes | Pos Images | Short Side p05/p50/p95 (px) | Area p50 (px²) | Rel Area p50 (%) | Obj/Img p50/max | H4/Source 640px <16px |
| --- | ---: | ---: | --- | ---: | ---: | --- | ---: |
| BN | 100 | 69 | 131.24 / 338.52 / 1062.27 | 197481.45 | 1.32 | 1.0 / 4.0 | 2.0% |
| COC_C04_ambiguous | 1465 | 740 | 17.34 / 54.39 / 206.81 | 7070.65 | 0.34 | 1.0 / 10.0 | 43.14% |
| H4 | 7217 | 4003 | 9.34 / 35.0 / 195.0 | 3634.84 | 0.04 | 1.0 / 28.0 | 84.38% |
| IT | 1261 | 795 | 9.0 / 20.0 / 56.0 | 875.02 | 0.38 | 1.0 / 11.0 | 34.1% |
| RDD20 | 3187 | 1530 | 22.0 / 49.0 / 173.0 | 4505.0 | 0.87 | 2.0 / 13.0 | 1.29% |
| WET | 1156 | 712 | 23.0 / 109.0 / 286.5 | 20650.5 | 8.02 | 1.0 / 16.0 | 0.87% |

## HRP4K 4K (3840×2160) Letterbox Downsampling

| Input Res | Short <8px | Short <12px | Short <16px | COCO Small (<1024px²) | Short p50 (px) |
| --- | --- | --- | --- | --- | ---: |
| 640 | 4511 (62.51%) | 5564 (77.1%) | 6090 (84.38%) | 6459 (89.5%) | 5.83 |
| 768 | 4018 (55.67%) | 5144 (71.28%) | 5766 (79.89%) | 6218 (86.16%) | 7.0 |
| 960 | 3337 (46.24%) | 4511 (62.51%) | 5303 (73.48%) | 5782 (80.12%) | 8.75 |
| 1024 | 3138 (43.48%) | 4326 (59.94%) | 5144 (71.28%) | 5638 (78.12%) | 9.33 |
| 1280 | 2486 (34.45%) | 3689 (51.12%) | 4511 (62.51%) | 5078 (70.36%) | 11.67 |
| 1536 | 1979 (27.42%) | 3138 (43.48%) | 4018 (55.67%) | 4522 (62.66%) | 14.0 |

## HRP4K Tiled Training / SAHI Inference Feasibility (20% Overlap)

| Tile Size | Grid | Tiles / 4K Img | Fully Contained | Split Across Edge | Larger Than Tile |
| --- | --- | ---: | --- | --- | --- |
| 640 | 8×4 | 32 | 6444 (89.29%) | 556 (7.7%) | 217 (3.01%) |
| 960 | 5×3 | 15 | 6876 (95.28%) | 243 (3.37%) | 98 (1.36%) |
| 1024 | 5×3 | 15 | 6937 (96.12%) | 204 (2.83%) | 76 (1.05%) |
| 1280 | 4×2 | 8 | 7066 (97.91%) | 117 (1.62%) | 34 (0.47%) |

Context-loss tradeoff: smaller tiles (`640`) maximize tiny-object pixel fidelity but risk splitting wide near-field potholes and reducing road-plane context cues (horizon, lane lines, curbs); `1024`–`1280` tiles or mixed full-frame + tile training preserve both context and distant detail.
