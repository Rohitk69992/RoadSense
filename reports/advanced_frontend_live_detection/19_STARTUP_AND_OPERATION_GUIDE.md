# 19 — Startup and Operation Guide

All commands assume Windows PowerShell 5.1 from:
`C:\Users\rohit\.gemini\antigravity\worktrees\final_year_project\advanced_3d_frontend_roadsense`

## 1. Start the FastAPI Inference Backend (CPU-safe while EXP-002 runs)
```powershell
$env:ROADSENSE_INFERENCE_DEVICE = 'cpu'
.\.venv_backend\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
- Wait ~8 seconds for SHA-256 verification and warmup of `EXP-001-LOCAL-CONT\best.pt` (read-only).
- Verify readiness (no internal model names exposed):
```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/live/status
```
- **Note:** To allow automatic GPU switching once `EXP-002` finishes and exits, set `$env:ROADSENSE_INFERENCE_DEVICE = 'auto'` (the default). The competing-workload guard will only allocate CUDA when zero training processes are running and `>= 1400 MiB` VRAM is free.

## 2. Start the Frontend Dev Server
In a second PowerShell terminal:
```powershell
Set-Location 'C:\Users\rohit\.gemini\antigravity\worktrees\final_year_project\advanced_3d_frontend_roadsense\frontend'
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```
Open: `http://127.0.0.1:5173/`

## 3. Connect Frontend to Backend
1. Navigate to **Settings** (`http://127.0.0.1:5173/settings`).
2. Enter `http://127.0.0.1:8000` in **FastAPI origin** and click **Connect to API**.
3. Verify System diagnostics reports `online` and `Video analysis: Ready`.

## 4. Test Live Camera, Real Inference & GPS
1. Open **Live Detection** (`http://127.0.0.1:5173/live`).
2. Verify status bar shows `Inference: Ready (CPU)` and `Database: sqlite`.
3. Click **Start session** and approve the browser camera permission prompt.
4. Click **Enable GPS** and approve the location permission prompt (optional — camera inference works unmapped if denied).
5. Point the camera at a real road surface or pothole photo/video on another screen. Genuine YOLO11n bounding boxes, track IDs, confidence scores, and measured latency/FPS appear over the feed.
6. After `>= 2` tracked hits, a deduplicated hazard observation persists to `.local/roadsense.sqlite3` and displays in **Observations** and on the **Live geospatial map** (click **Load map** to consent to OpenStreetMap tile loading).
7. Click **Stop session** to release the camera, stop frame transmission, close the WebSocket, and persist final session duration & travelled distance.
8. Visit **Trip History**, **Hazard Map**, and **Alert Center** (or restart backend + refresh) to confirm persistence survives restarts.

## 5. Graceful Shutdown
- Press `Ctrl+C` in both the frontend and backend PowerShell terminals.
- If camera indicator stays active, click **Stop session** or close the browser tab.
- To reset local test history without touching Git, stop the backend and delete `.local\roadsense.sqlite3*`.
