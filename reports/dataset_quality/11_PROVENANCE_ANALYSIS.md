# Dataset Provenance and Grouping Analysis

Verified source metadata is strictly separated from provisional numeric filename ordering hints. No route IDs or physical pothole IDs were fabricated.

| ID | Unique Session/Route Keys | Metadata Confidence Note |
| --- | ---: | --- |
| BN | 5 | Verified CSV/JSON |
| COC | 4 | Verified CSV/JSON |
| H4 | 1 | Official split only / clip ID unpublished |
| IT | 8 | High-conf filename convention |
| RDD20 | 1 | Provisional numeric order only (route unpublished) |
| WET | 1 | Provisional numeric order only (route unpublished) |

## Specific Provenance Findings

- **RDD2020 India:** 10 provisional contiguous numeric blocks (gap threshold > 5). Official route/session IDs are NOT published.
- **WET (Kent):** 1 provisional contiguous numeric blocks (gap threshold > 2). Two untagged MP4 dashcam clips remain unannotated.
- **BN (Bengkulu):** **18** documented physical pothole IDs (`validation_gt.csv`). Note Roboflow `.rf.` export hash suffixes exist on image filenames.
- **COC (CoGRCDD) prefix vs date cross-check:** `{"cframe:2024-09-21": 325, "dframe:2024-09-18": 1126, "dframe:2024-09-21": 1, "frame:2024-09-09": 658}` (note any prefix/date boundary discrepancy).
- **Phase 1.1 previously inspected samples (NOT blind):** **5** matched by exact file SHA-256.

| Sample ID | Dataset | Role | Phase 1.1 Reference |
| --- | --- | --- | --- |
| BN_aa374b4e7dd1 | BN | external_evaluation | BN.jpg |
| H4_75882e03d2e3 | H4 | primary_development | H41.jpg |
| IT_eebe17cf5fa8 | IT | external_evaluation | IT20250216_164325.jpg |
| WET_7c38f0382658 | WET | primary_development | WETPothole-001.jpg |
| WET_f4479ffbd773 | WET | primary_development | WETPothole-002.jpg |
