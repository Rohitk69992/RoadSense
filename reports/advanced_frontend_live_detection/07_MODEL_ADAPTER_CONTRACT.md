# 07 — Model Adapter Contract

Defined in `backend/models/base.py`, implemented by `yolo_adapter.py` and `planned_adapters.py`, managed by `registry.py`.

## Protocol (`InferenceAdapter`)
- `metadata: ModelMetadata` (internal server-side only; never serialized to `/api/v1/*`)
- `load() -> AdapterHealth` (verifies SHA-256 checksum before loading; raises on hash mismatch)
- `unload() -> None` (releases model handles and clears CUDA cache if used)
- `preprocess(frame_rgb) -> np.ndarray` (validates `(H, W, 3)` `uint8`, converts RGB→BGR cleanly)
- `predict(frame_rgb, conf_threshold) -> PredictionResult` (returns unpadded normalized `[0, 1]` boxes + genuine `perf_counter` duration)
- `health() -> AdapterHealth`

## Registered Lifecycle States
| Model | Experiment | Adapter | Lifecycle State | Notes |
| --- | --- | --- | --- | --- |
| YOLO11n | `EXP-001-LOCAL-CONT` | `ultralytics-yolo` | `Evaluated` / `Available for inference` | SHA-256 verified read-only default (`best.pt`). |
| YOLO11x | `EXP-002` | `ultralytics-yolo` | `Training` | Active run detected (23 epochs in CSV); excluded from default inference. |
| YOLO26x | `EXP-003` | `ultralytics-yolo` | `Planned` | Training not started. |
| RF-DETR Large | `EXP-004` | `rfdetr` | `Compatibility pending` | Isolated env not provisioned. |
| D-FINE Large | `EXP-005` | `dfine` | `Compatibility pending` | Isolated env not provisioned. |
| RF-DETR 2XL | `EXP-006` | `rfdetr-plus` | `Compatibility pending` | Isolated env not provisioned. |

Adding or promoting future architectures requires zero changes to frontend camera, overlay, tracking, GPS, mapping, or event persistence code.
