# Security, Git Hygiene, and Licensing Report

**Security Scan Status: PASS**

| Check | Result |
| --- | --- |
| Gitleaks full repository scan (redacted) | exit=0 |
| Gitleaks directory scans | {"scripts/training": 0, "scripts/inference": 0, "scripts/data": 0, "configs": 0, "notebooks": 0, "requirements": 0, "tests": 0, "reports/model_training": 0} |
| Tracked files under `data/` | 0 |
| `.gitignore` probe checks | {"data/processed/roadsense_pothole_v1/yolo/data.yaml": true, "data/cloud_packages/roadsense_pothole_v1.tar": true, "weights/best.pt": true, ".env": true, "events.out.tfevents.1": true, "test.sqlite": true} |
| Git commits/pushes executed | NONE (not authorized) |

## Licensing Constraints
- **Dataset:** `roadsense_pothole_v1` includes **RDD2020 India (CC BY-NC 3.0)** -> **noncommercial academic use only**! Do NOT claim unrestricted commercial deployment rights for weights trained on this dataset.
- **Models:** Ultralytics YOLO11/YOLO26 (**AGPL-3.0 / Enterprise**), RF-DETR Large (**Apache 2.0**), D-FINE Large (**Apache 2.0**), RF-DETR 2XL (**PML 1.0** — commercial self-hosting requires Roboflow Enterprise add-on).
