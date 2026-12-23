# RoadSense — Final Validation Gates (`EXP-002_LOCAL_TRAINING_ACTIVE`)

Date: `2026-12-21` | Base commit: `b52942a88aab802514903df99ca19742ad7a411b` | Branch: `main`

| Gate | Status | Evidence |
| --- | --- | --- |
| Baseline preserved unmodified | PASS | `best.pt` (`5,516,058` B) & `latest.pt` (`26,605,795` B) SHA-256 matched; zero edits |
| Dataset fingerprint & split integrity | PASS | `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948`; `test` & external eval sealed |
| Resolution sensitivity evaluated (`640/768/960/1280px`) | PASS | `reports/local_training/15_RESOLUTION_SENSITIVITY_ANALYSIS.md` |
| Tiled/sliced inference evaluated (`1280px` w/ & w/o global) | PASS | `reports/local_training/16_TILED_INFERENCE_EVALUATION.md` |
| `EXP-002` initial `768px b=2` smoke tested & safety-gated | PASS (REJECTED) | Caught `49 MiB` free VRAM, `81°C`, 2.3× ep2 slowdown -> rejected |
| Memory optimizations probed (`SGD`, `704px`, `640px`) | PASS | Confirmed activation-bound; `640px b=2 AdamW` selected (`817 MiB` free) |
| `EXP-002` selected `640px b=2` real GPU smoke passed | PASS | `2.93 GiB` peak, `76°C`, `708.6s` ep1, 0 persist errors |
| `EXP-002` full 100-epoch training launched & verified live | PASS | PID `13244` (lock PID `7656`), `195/2,793` ep1, `2.92G` VRAM, `859 MiB` free, `78°C`, `cls=5.485` |
| Atomic checkpointing & exclusive lock verified | PASS | `gpu_training.lock` active; `persist_every_epochs=1` + `.prev` backups |
| Remaining 4 architectures preserved & documented | PASS | `17_REMAINING_ARCHITECTURE_READINESS.md` (`YOLO26x`, `RF-DETR L`, `D-FINE L`, `RF-DETR 2XL`) |
| Automated tests passed | PASS | `45 passed, 1 skipped` (Py 3.11) + `27/27 passed` (`.venv_yolo`) |
| Security & git hygiene verified | PASS | `gitleaks` exit `0` (history + 5 dirs); 0 tracked `data/` or `artifacts/`; no commit/push |
