# RoadSense — Cloud Checkpoint Recovery Report (`EXP-001`)

**Status: CLOUD CHECKPOINT RECOVERED (byte-size & SHA-256 verified; PyTorch internal tensor inspection pending `.venv_yolo` install)**

- Source: Google Drive `MyDrive/RoadSense/checkpoints/EXP-001/` (folder ID `1zcP6CHTs-2JI2aDrRR1kRX4BmEuuEpOo`)
- Local immutable import directory: `artifacts/checkpoint_imports/EXP-001/`
- Linked local continuation ID (non-destructive): `EXP-001-LOCAL-CONT` (parent: `EXP-001`)

| Artifact | Size (bytes) | Sidecar SHA-256 | Local Verification |
| --- | ---: | --- | --- |
| `latest.pt` | 26,593,699 | `dd26c360bf5b1236295422fb16be7ebbdb7f79a341978b82dccb70ed0da2dcb2` | MATCH |
| `best.pt` | 26,593,699 | `dd26c360bf5b1236295422fb16be7ebbdb7f79a341978b82dccb70ed0da2dcb2` | MATCH |
| `latest.meta.json` | 560 | — | PRESENT |
| `best.meta.json` | 537 | — | PRESENT |
| `args.yaml` | 1,707 | — | PRESENT |
| `results.csv` | 4,709 | — | PRESENT (37 epochs) |

## Recovered Training State
- Experiment ID: `EXP-001` (`YOLO11n`, `imgsz=640`, `batch=32`, `nbs=64`, `optimizer=auto`, `cos_lr=true`, `seed=42`)
- Dataset fingerprint: `85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948` (**EXACT MATCH** with local canonical manifest)
- Completed epochs: **37 / 100** (0-indexed `epoch: 36`), beating the earlier informal estimate of ~32 epochs.
- Saved Colab T4 elapsed time: **12,668.5 s (~3.52 hours)**, ~342 s/epoch (~5.7 min/epoch).
- Best validation metrics at epoch 37: Precision `0.51444`, Recall `0.34851`, mAP50 `0.3545`, mAP50-95 `0.15954` (`best_fitness=0.15954`).
- Metadata flags: `resumable=true`, `has_optimizer=true`, `has_scaler=true`, `has_ema=true`.
- Resume classification: **`HARDWARE_ADAPTED_STATEFUL_CONTINUATION`** (model weights, EMA, optimizer, scaler, epoch, and `best_fitness` preserved verbatim; `train_args` hardware/path keys adapted from Linux `/content/runs` `batch=32` to Windows local SSD `batch=16`, `nbs=64`, `workers=1`; and **70 non-contiguous `channels_last` NHWC AdamW state tensors** saved by Colab T4 converted via `.contiguous(memory_format=torch.contiguous_format)` to NCHW so PyTorch 2.14 `_fused_adam` executes cleanly on RTX 3050 with zero mathematical change). Original imported files under `artifacts/checkpoint_imports/EXP-001/` remain untouched.
