# Google Colab Cloud Execution Guide

Local Google Drive for Desktop is **not mounted** on this Windows machine. Complete this one-time upload, then launch Colab notebooks directly:

## 1. One-Time Google Drive Upload
- Upload local file `data/cloud_packages/roadsense_pothole_v1.tar` (~13.24 GB) -> `/content/drive/MyDrive/RoadSense/datasets/roadsense_pothole_v1.tar`
- Upload `data/cloud_packages/roadsense_pothole_v1.tar.sha256` -> `/content/drive/MyDrive/RoadSense/datasets/`
- Upload `data/cloud_packages/extract_in_colab.py` -> `/content/drive/MyDrive/RoadSense/datasets/`
- **Later (only for final frozen test):** upload `data/cloud_packages/roadsense_external_eval_v1.tar` (~1.96 GB) separately.
- Check free quota first at `https://drive.google.com/drive/quota` (free Google Drive tier is 15 GB total).

## 2. First Runnable Experiment (EXP-001 — YOLO11n)
1. Open `notebooks/02_YOLO11n_Training.ipynb` in Google Colab (or `notebooks/RoadSense_Master_Training.ipynb` with `SELECTED_EXPERIMENT = 'EXP-001'`).
2. Select **Runtime -> Change runtime type -> T4 GPU**.
3. Run cells top-to-bottom: verifies CUDA/FP16, mounts Drive, copies+verifies `.tar` onto local `/content/roadsense_data/` SSD, creates zero-copy symlinks, runs 2-epoch smoke training, then 100-epoch baseline.
4. Checkpoints persist atomically to `/content/drive/MyDrive/RoadSense/checkpoints/EXP-001/` (`best.pt`, `latest.pt`, `.meta.json` SHA-256 sidecars). To resume after a disconnect, set `RESUME_RUN = True`.
