# 11 — Model Inference Integration

Implemented in `backend/export.py`, `backend/registry.py`, and `backend/vision.py`.

## Active Deployed Artifact (Verified in Local PostgreSQL)
- **Experiment:** `EXP-001-LOCAL-CONT` (`YOLO11n`, status `COMPLETE`, `640px` square input)
- **ONNX graph:** `.local/2da3f312ee1fa1dad008b4d18ccd86cd4697265f0722ed916f10999656ca395b.onnx` (`10,631,006` bytes, SHA-256 verified at load time)
- **Deployment row:** `deployments.id = 1` (`model = 07d4ec76-815f-4480-8a25-b6c1068fa9b2`)
- **Excluded artifacts:** `EXP-002` (`YOLO11x`, `INTERRUPTED`), `EXP-003` (`YOLO26x`, not trained), `EXP-004`/`005`/`006` (`RF-DETR Large`, `D-FINE Large`, `RF-DETR 2XL`, `BLOCKED_PENDING_COMPATIBILITY`).

## Safety & Model-Agnostic Controls
- `export.py` loads PyTorch checkpoints offline using `torch.load(..., weights_only=True)` inside explicit `safe_globals([...])` and exports static opset-17 ONNX (`external_data=False`).
- `vision.py` defines `Detector` Protocol (`predict(im) -> list[dict]`), verifies SHA-256 before session creation, validates `[1, 3, N, N]` input and `[1, 5, ...]` output shapes, applies 4-second `RunOptions.terminate` timeout, validates `np.isfinite(out)`, runs deterministic letterbox inverse transform + NMS, and fails closed on corrupt artifacts (`test_invalid_artifact_and_busy` PASSED).
- `registry.py` tightened in this audit to require exact 64-character hexadecimal SHA-256 graph digest.
- No model weights are downloadable via any public endpoint.
