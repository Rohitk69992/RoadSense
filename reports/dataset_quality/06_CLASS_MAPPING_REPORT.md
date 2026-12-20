# Class Semantics and Taxonomy Report

RoadSense primary target: **`pothole` -> canonical class ID `0`**.

## Observed Instance and Image Counts

| ID | Total Boxes | Orig Class Instances | Orig Class Images | Canonical Mapping Counts | Unknown Classes |
| --- | ---: | --- | --- | --- | --- |
| BN | 100 | {"0": 100} | {"0": 69} | {"pothole": 100} | NONE |
| COC | 7722 | {"C01": 2459, "C02": 1417, "C03": 2381, "C04": 1465} | {"C01": 1236, "C02": 834, "C03": 1404, "C04": 740} | {"ambiguous_pothole": 1465, "non_pothole": 6257} | NONE |
| H4 | 7217 | {"0": 7217} | {"0": 4003} | {"pothole": 7217} | NONE |
| IT | 4737 | {"0": 1261, "1": 2519, "2": 957} | {"0": 795, "1": 1375, "2": 759} | {"non_pothole": 3476, "pothole": 1261} | NONE |
| RDD20 | 8203 | {"D00": 1555, "D01": 179, "D0w0": 1, "D10": 68, "D11": 45, "D20": 2021, "D40": 3187, "D43": 57, "D44": 1062, "D50": 28} | {"D00": 1109, "D01": 118, "D0w0": 1, "D10": 60, "D11": 36, "D20": 1758, "D40": 1530, "D43": 57, "D44": 869, "D50": 28} | {"non_pothole": 4987, "pothole": 3187, "unknown": 29} | D0w0, D50 |
| WET | 1157 | {"o": 1, "pothole": 1156} | {"o": 1, "pothole": 712} | {"pothole": 1156, "unknown": 1} | o |

## Source-Level Evidence & Semantic Protocols

### BN (Bengkulu Nighttime Pothole Dataset)
- **Official source:** GitHub Bumbii12/Bengkulu-Nighttime-Pothole-Dataset README.md + validation_gt.csv
- **Non-pothole confounders labeled:** False
- **Exhaustive pothole protocol:** UNKNOWN (1 empty label file requires manual review)
  - `0` (pothole) -> **pothole (class 0)** (ambiguity: LOW): Single-class nighttime pothole test set (18 physical potholes across 2 km Jl. Bencoolen route).

### COC (CoGRCDD)
- **Official source:** Mendeley snyyfknw56/1 instances.json + additional_info.json + dataset documentation
- **Non-pothole confounders labeled:** True
- **Exhaustive pothole protocol:** PARTIAL (325 Type=0 frames explicitly flagged defect-free in additional_info.json)
  - `C01` (Crack (type 1)) -> **EXCLUDE (non_pothole)** (ambiguity: LOW): Non-pothole crack class; usable for false-positive stress analysis.
  - `C02` (Crack (type 2)) -> **EXCLUDE (non_pothole)** (ambiguity: LOW): Non-pothole crack class.
  - `C03` (Crack (type 3)) -> **EXCLUDE (non_pothole)** (ambiguity: LOW): Non-pothole crack class.
  - `C04` (Holes and erosion) -> **AMBIGUOUS (mixed pothole/erosion)** (ambiguity: HIGH): NOT pure pothole-only. Standard pothole mAP requires adjudicating surface erosion vs true cavity potholes.

### H4 (HRP4K)
- **Official source:** Zenodo 21941931 train/valid/test.json categories + Nature Scientific Data paper
- **Non-pothole confounders labeled:** False
- **Exhaustive pothole protocol:** YES (author-reported human filtering; independent audit pending)
  - `0` (pothole) -> **pothole (class 0)** (ambiguity: LOW): Single-class pothole detection; author-reviewed perspective-view frames; 2,000 intentional empty-label negatives.

### IT (Italian Road Damage Dataset)
- **Official source:** Zenodo 17834373 metadata description + Nature Scientific Reports paper (Giordani et al.)
- **Non-pothole confounders labeled:** True
- **Exhaustive pothole protocol:** UNKNOWN (do not assume frames without class 0 are verified pothole-free)
  - `0` (Pothole) -> **pothole (class 0)** (ambiguity: LOW): 9-field quad/polygon representation; convert to AABB only after verifying rectangularity.
  - `1` (Crack) -> **EXCLUDE (non_pothole)** (ambiguity: LOW): Useful for crack false-positive stress testing.
  - `2` (Manhole) -> **EXCLUDE (non_pothole confounder)** (ambiguity: LOW): High-value manhole confounder class for false-positive evaluation.

### RDD20 (RDD2020 India)
- **Official source:** train/label_map.pbtxt + RDD2020/RDD2022 papers (Arya et al., 2021/2022)
- **Non-pothole confounders labeled:** True
- **Exhaustive pothole protocol:** UNKNOWN / NOT GUARANTEED (frames without D40 are NOT verified negatives)
  - `D00` (Longitudinal crack) -> **EXCLUDE (non_pothole)** (ambiguity: LOW): Must NOT be mapped to pothole. Useful as hard-negative context if pothole absence verified.
  - `D10` (Transverse crack) -> **EXCLUDE (non_pothole)** (ambiguity: LOW): Must NOT be mapped to pothole.
  - `D20` (Alligator crack) -> **EXCLUDE (non_pothole)** (ambiguity: MODERATE): Severe fatigue cracking can visually resemble shallow raveling/potholes; NOT mapped to pothole.
  - `D40` (Pothole) -> **pothole (class 0)** (ambiguity: MODERATE): Official RDD2020 D40 class (3,187 boxes in 1,530 India images — exact match to RDD22 paper chart!). Crowd/smartphone perspective labeling warrants human QA.
  - `D01 / D11 / D43 / D44 (legacy undocumented in pbtxt)` (RDD2018 legacy codes (D01 long. joint, D11 trans. joint, D43 crosswalk blur, D44 white line blur)) -> **EXCLUDE (non_pothole, legacy RDD2018)** (ambiguity: MODERATE): PRESENT in actual India XMLs despite omission from train/label_map.pbtxt! Mapped to non_pothole per Maeda et al. (2018) definitions so co-occurring valid D40 pothole images are preserved.
  - `D50 / D0w0 (unlisted in pbtxt & RDD2018)` (D50 (28 boxes; unverified in official label_map.pbtxt) and D0w0 (1 typo)) -> **UNKNOWN (held INVALID pending visual check)** (ambiguity: HIGH): Kept strictly UNKNOWN pending visual verification rather than guessing semantics.

### WET (Kent Wet/Dry Potholes)
- **Official source:** Mendeley tp95cdvgm8/1 ReadMe.txt + XML object names + Dib et al. (2023)
- **Non-pothole confounders labeled:** False
- **Exhaustive pothole protocol:** NOT APPLICABLE (all 713 images are annotated positive pothole frames)
  - `0 / pothole` (pothole) -> **pothole (class 0)** (ambiguity: LOW-MODERATE): Water-filled and dry potholes share one class. Water extent vs cavity rim ambiguity noted in Phase 1.1 sample inspection (WET 002).

## Embedded RDD2020 `label_map.pbtxt`

```text
item {
  id: 1
  name: 'D00'
}

item {
  id: 2
  name: 'D10'
}

item {
  id: 3
  name: 'D20'
}

item {
  id: 4
  name: 'D40'
}
```
