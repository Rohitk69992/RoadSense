# RoadSense — Security, Git Hygiene, and Licensing Report

**Security Scan Status: PASS**

| Check | Result |
| --- | --- |
| `gitleaks detect` (full git history, 5 commits, redacted) | `exit=0` (0 leaks) |
| `gitleaks dir scripts` | `exit=0` (0 leaks) |
| `gitleaks dir configs` | `exit=0` (0 leaks) |
| `gitleaks dir tools` | `exit=0` (0 leaks) |
| `gitleaks dir tests` | `exit=0` (0 leaks) |
| `gitleaks dir reports/local_training` | `exit=0` (0 leaks) |
| `gitleaks dir requirements` | `exit=0` (0 leaks) |
| `gitleaks dir .vscode` | `exit=0` (0 leaks) |
| Tracked files under `data/` or `artifacts/` | **0** |
| `.gitignore` probes (`/artifacts/`, checkpoints, `.sqlite`, logs, `.env`, `.venv_yolo/`, `token.json`, `.vscode/`, `events.out.tfevents*`) | **10/10 ignored=True** |
| Git commits / pushes executed | NONE (not authorized) |
| System security / TDR / BIOS / fan / overclock changes | NONE |

## Licensing Constraints (Authoritative Sources Verified)
- **Dataset (`roadsense_pothole_v1`):** Contains **RDD2020 India (CC BY-NC 3.0)** -> **noncommercial academic use only**. Do NOT claim unrestricted commercial rights for weights trained on this dataset. (HRP4K v1.01 and Kent Wet/Dry XML are CC BY 4.0.)
- **YOLO11n / YOLO11x / YOLO26x:** Ultralytics **AGPL-3.0** (code and trained weights) or **Ultralytics Enterprise License** for closed-source/proprietary commercial deployment.
- **RF-DETR Large:** **Apache 2.0** (code and weights).
- **D-FINE Large:** **Apache 2.0** (code and weights).
- **RF-DETR 2XL (`rfdetr[plus]`):** **Roboflow PML 1.0** (included for Roboflow cloud deployment; commercial self-hosting requires a Roboflow Enterprise add-on).
