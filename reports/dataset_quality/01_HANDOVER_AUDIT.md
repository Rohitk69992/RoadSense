# RoadSense Phase 1.3 — Handover Audit

Generated: `2026-12-20T09:53:50+00:00` (all paths repo-relative; sanitized)

## Repository Baseline

| Field | Observed value |
| --- | --- |
| Repository root | RoadSense workspace root (verified via `git rev-parse --show-toplevel`) |
| Remote origin | https://github.com/Rohitk69992/RoadSense.git |
| Active branch | main |
| Latest commit (baseline) | 59f64ae Added dataset |
| Working tree at start | MODIFIED (4 entries) |
| Tracked files at baseline | 39 |
| Python runtime | 3.11.9 |
| Installed CV/data libraries | PIL 12.2.0, numpy 2.4.4, pandas 2.3.3, scipy 1.17.1, skimage 0.26.0, sklearn 1.8.0, networkx 3.6.1, defusedxml 0.7.1, yaml 6.0.3, pyarrow 24.0.0, psutil 7.2.2, orjson 3.11.9, pytest 9.1.1 |
| Missing optional libs (replaced cleanly) | cv2, imagehash, pywt, ujson (replaced with Pillow + NumPy + SciPy + scikit-image + orjson) |
| Free disk space at preflight | 104.66 GB |
| System RAM / logical CPUs | 13.86 GB / 12 |
| Gitleaks baseline scan | PASS (exit=0, 0 leaks) |

## Phase 1.1 and Phase 1.2 Findings Reconciled

- Phase 1.1 (`15_FINAL_DATASET_RECOMMENDATION.md`, `17_PHASE_1_1_VALIDATION_REPORT.md`): Selected Pool B (`H4` + `RDD20` India + `WET`) for noncommercial academic development and isolated `COC`, `IT`, `BN` for external evaluation. Documented 5 inspected convenience samples (`sample_hashes.csv`).
- Phase 1.2 (`01_ACQUISITION_SUMMARY.md`, `04_ARCHIVE_CHECKSUMS.csv`, `05_EXTRACTION_INVENTORY.csv`, `08_INTEGRITY_ISSUES.md`, `09_LICENSING_AND_ATTRIBUTION.md`, `10_PHASE_1_2_VALIDATION_REPORT.md`, `progress.json`): All 6 archives verified (`H4`/`IT` Zenodo MD5, `RDD20`/`WET`/`COC` SHA-256, `BN` 145 Git blobs). Archive payload **16,499,445,858 bytes**, extracted **15,797,556,086 bytes**, total `data/` logical bytes before Phase 1.3 **32,308,614,679 bytes**.
- No completed datasets were redownloaded. No expensive archive checksum verification was unnecessarily repeated because Phase 1.2 digests and local file counts/bytes reconciled 100%.

## Physical Reconciliation Summary

| ID | Role | Expected Images | Actual Images | Actual Files | Actual Bytes | Reconciled |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| BN | external_evaluation | 70 | 70 | 145 | 156,722,018 | PASS |
| COC | external_evaluation | 2110 | 2110 | 2112 | 1,603,599,119 | PASS |
| H4 | primary_development | 6003 | 6003 | 12009 | 13,030,534,440 | PASS |
| IT | external_evaluation | 2009 | 2009 | 4018 | 193,198,949 | PASS |
| RDD20 | primary_development | 7706 | 7706 | 15413 | 522,941,967 | PASS |
| WET | primary_development | 713 | 713 | 2142 | 290,559,593 | PASS |
