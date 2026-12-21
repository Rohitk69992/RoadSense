# 01 — Existing Architecture Audit

## Git Worktrees & Repository State
- **Active worktree:** `C:/Users/rohit/.gemini/antigravity/worktrees/final_year_project/advanced_3d_frontend_roadsense`
- **Active branch:** `advanced_3d_frontend_roadsense` (branched from `phase2-webapp` at `cfd91ca`)
- **Reference web worktree:** `C:/RoadSense-WebApp` (`phase2-webapp` at `cfd91ca`, contains untracked `reports/frontend_creative_redesign/` — left untouched)
- **Main ML worktree:** `C:/final_year_project` (`main` at `b52942a` — read-only, completely untouched)

## Active ML Training Observation (EXP-002)
- Read-only process inspection (`Get-CimInstance Win32_Process` + `nvidia-smi`) detected active training:
  - Command: `python.exe -m scripts.training.local train --experiment EXP-002 --imgsz 640 --batch 2 --nbs 32 --workers 1 --epochs 100`
  - PIDs: `13244`, `7656`, `5280`, `27336`, `12760`
  - GPU memory observed: `3349 MiB / 4096 MiB` on NVIDIA GeForce RTX 3050 Laptop GPU
  - Epochs logged in `EXP-002/results.csv`: 23 epochs
- Policy enforced: EXP-002 was never modified, paused, resumed, stopped, or contested for CUDA memory.

## Validated Baseline Model Artifact (Read-Only)
- **Experiment:** `EXP-001-LOCAL-CONT` (`YOLO11n`, completed epoch 99/100)
- **Path:** `C:\final_year_project\artifacts\checkpoints\EXP-001-LOCAL-CONT\best.pt` (`5,516,058` bytes)
- **SHA-256 verified:** `ce704526b6ef044caaecf3feb612ff8c50a70e096a191379b97c565fe048f7ec` (exact match with `best.meta.json`)
- **Dataset fingerprint:** `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948`
- **Validation summary (`common_eval_val.json`):** `mAP50 = 0.42411`, `mAP50-95 = 0.19735`, `AP_small = 0.01338`, `op_precision = 0.63015`, `op_recall = 0.38069`, `op_f1 = 0.47464`, `negative_image_fpr = 0.07333` (RTX 3050 in-memory baseline recorded `15.827 ms` mean / `63.18 FPS`).

## Existing Frontend Baseline
- React 19.3.1, Vite 8.4.4, TypeScript 6.0.3, Tailwind CSS 4.3.5, React Router 7.18.8, TanStack Query 5.108.9, Zod 4.6.7, Motion 15.0.3, Lucide icons, Leaflet + MarkerCluster.
- Strict public/owner isolation via `frontend/vite.config.ts` (`public-dependencies-only` plugin) and `frontend/scripts/audit-public.mjs`.
- Prior landing page used Canvas 2D (`Surface.tsx`, `Globe.tsx`); upgraded to genuine Three.js / React Three Fiber WebGL scenes while preserving static SVG fallbacks.
- Prior repository contained zero FastAPI backend (`scripts/inference/detector.py` and `video.py` were standalone CLI helpers only).
