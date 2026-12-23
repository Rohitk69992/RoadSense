# RoadSense — Test & Security Execution Report (Stages 1–5)

| Test / Check | Environment | Category | Result |
| --- | --- | --- | --- |
| Full repo suite (`tests/data_quality` + `tests/model_training`) | System Python 3.11.9 | Unit + mocked integration + dataset + notebooks | **45 passed, 1 skipped (torch-gated), 0 failed** (`30.43s`) |
| Model training suite (`tests/model_training`) | `.venv_yolo` (`torch 2.14.1+cu126`) | Unit + real `torch` NHWC→NCHW + tiling/NMS + infra | **27 passed / 0 failed** (`10.80s`) |
| Stage 1 CUDA smoke | `.venv_yolo` (RTX 3050 4 GB) | **Real GPU test** | **PASS** (`17.13 MiB` peak) |
| Stage 2 resolution sensitivity (`640/768/960/1280px`) | `.venv_yolo` (frozen `EXP-001-LOCAL-CONT/best.pt`) | **Real GPU val eval** | **PASS** (`960px` best unsliced: `mAP50=0.4416`, `mAP50-95=0.2095`) |
| Stage 2 tiled inference (`1280px`, w/ & w/o global `640px`) | `.venv_yolo` (frozen `EXP-001-LOCAL-CONT/best.pt`) | **Real GPU val eval** | **PASS** (`Tiled+global`: `mAP50=0.4468`, `mAP50-95=0.2165`, `FNR=0.5058`) |
| Stage 3 `EXP-002_SMOKE` (`768px, b=2, AdamW, 2 ep`) | `.venv_yolo` (RTX 3050 4 GB) | **Real GPU smoke test** | **REJECTED** (`3,917 MiB` / `49 MiB` free, `81°C`, ep2 `2,178s` 2.3× spillover) |
| Stage 3 `EXP-002` probes (`SGD` / `704px` / `640px`) | `.venv_yolo` (isolated subprocesses) | **Real GPU fwd+loss+bwd+step** | **PASS** (`640px b=2`: `2,100.2 MiB` alloc, `225.95 ms/step`) |
| Stage 3 `EXP-002_SMOKE` (`640px, b=2, AdamW, 1 ep`) | `.venv_yolo` (RTX 3050 4 GB) | **Real GPU smoke + val + persist** | **PASS** (`2.93 GiB` / `817 MiB` free, `76°C`, `708.6s` ep1, 0 errors) |
| Stage 4 `EXP-002` live production launch | `.venv_yolo` (PID `13244` / lock PID `7656`) | **Real GPU full training (100 ep)** | **RUNNING** (verified batch `195/2,793`, `2.92G` VRAM / `859 MiB` free, `78°C`, `box=2.397`, `cls=5.485`, `dfl=1.743`) |
| `gitleaks detect` (8 commits, redacted) | Host CLI | Secret scan | **`exit=0`** (0 leaks) |
| `gitleaks dir` (`scripts`, `tests`, `reports/local_training`, `configs`, `tools`) | Host CLI | Working-tree secret scan | **`exit=0`** on all 5 dirs (0 leaks) |
| Tracked `data/` or `artifacts/` files | Git | Hygiene check | **`0`** |
| `.dockerignore` | Repo | Check | N/A (no Dockerfile in repository) |
