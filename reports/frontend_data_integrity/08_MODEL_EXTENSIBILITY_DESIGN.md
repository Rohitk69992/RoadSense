# Registry provenance and continuous model integration

## Evidence at 6551756

| Source in this worktree | Inspection and use |
| --- | --- |
| scripts/training/registry.py | Defines the SQLite, JSON and CSV training registry and its measurement fields. Inspected only. |
| reports/local_training/09_EXPERIMENT_REGISTRY.csv | 41 columns and eight experiments. The only build input for analytics. Source fields and selection are specified below. |
| reports/local_training/10_TRAINING_RESULTS.csv | 17 columns including experiment_id, parent_experiment_id, architecture, resolution, epochs_completed, val_precision, val_recall, val_map50, val_map50_95, val_f1, peak_vram_gib, status and notes. Used to cross-check completed training, not merged into the UI. |
| reports/local_training/11_COMPARATIVE_EVALUATION.md | Separate common validation and alternate evaluator figures including scale AP and timing. They differ from the training registry. No manual copying, extraction from narrative or metric mixing. |
| reports/local_training/14_FINAL_VALIDATION.md and progress.json | Historical infrastructure and baseline status, process-related metadata and continuation instructions. Unsuitable for live status. |
| reports/model_training/06_EXPERIMENT_REGISTRY.csv and 07_TRAINING_RESULTS.csv | Earlier training schema and evaluation fields including val_ap50, val_map50_95, val_ap_small, val_fnr, mean_latency_ms and fps. Not the local continuation source. |
| configs/experiments and configs/dataset_training.yaml | Candidate and dataset definitions. No checkpoints, manifest blobs, runtime databases, paths or active training workspaces were imported. |

## Projection rules

frontend/registry.ts uses the exact Git revision and git show to read the committed local registry only. The Vite configuration runs the projection at startup or build. It validates single-line CSV structure, duplicate columns, identifiers, public labels, timestamps, numeric ranges and the full projected schema. Unreadable Git state, an empty registry or unsupported schema yields an unavailable snapshot. No output file with raw records is created.

The client receives the source-relative report name, revision and generation timestamp. Each record has the experiment ID, model_architecture, dataset_version, updated_at and mapped lifecycle. The technical experiment ID is the snapshot row key. Unknown model versions stay null. The snapshot never claims activation. Missing evaluation time stays missing. The registry update time is not an evaluation timestamp.

Exclude smoke experiments. A completed child supersedes its parent via parent_experiment_id. EXP-001-LOCAL-CONT is therefore shown for YOLO11n. The earlier EXP-001 has inconsistent local registry and historical cloud status and is not counted twice. TRAINABLE_OPTIMIZED maps to Planned in the snapshot and BLOCKED_PENDING_COMPATIBILITY to Compatibility pending. These are historical states for YOLO11x, YOLO26x, RF-DETR Large, D-FINE Large and RF-DETR 2XL. They cannot tell whether training is now running elsewhere.

Only completed rows with image_resolution and actual values expose training validation data. The projection uses val_precision, val_recall, val_f1, val_map50, val_map50_95, peak_gpu_memory_gib and training_duration_sec. The val prefix supplies the split. Peak memory and duration are training context. Profiling memory from untrained candidates is excluded. The earlier hand-entered mAP series used another evaluator. A different displayed number now reflects the source change. No performance improvement is implied.

## Future service

1. Issue a stable model ID, independent version and experiment ID for each candidate. The backend owns adapters, preprocessing, calibration, checkpoint formats, compatible runtimes and normalization. Report capabilities, compatibility, adapter ID, acceptance, readiness and rollback identity separately.
2. Supply optional evaluation sourceId, dataset, split, configuration, resolution, evaluatedAt, protocolId, hardware and named measurements. Omit unknown keys. Numeric zero means measured zero. Precision, recall, F1, mAP50, mAP50–95, scale AP, FNR and FPR use ratios. Report latency in ms, throughput in FPS, size in MB, peak memory in GiB and duration in seconds.
3. Compare a challenger with the serving champion only on matched protocol, hardware, dataset, split, configuration and input resolution. Include calibration, threshold, runtime, batch and timing conventions in the protocol. Missing comparability metadata prevents extra bars. The chart selector changes only the reference experiment.
4. The service lifecycle supports Planned, Compatibility pending, Training, Interrupted, Training completed, Evaluation pending, Evaluated, Registered, Deployment candidate, Active, Retired and Failed. A candidate or active model requires completed training, version, measured results, compatibility, acceptance and explicit readiness. The active identity must match exactly one active row. A model may complete training without passing evaluation.
5. Version the acceptance report and retain the previous serving identity. The selection schema describes champion, challenger, acceptanceReportId and action. There is no activation or rollback method, endpoint binding or success UI. Implement authorization, atomic switching, health verification and audit logging in a separate backend phase.

The new-model tests pass an additional registry row and an intercepted discovery response through the same schema and page. No fixed list of architecture names exists in production source. Updating the service registry requires no page edits. For offline snapshots, commit a compatible registry separately and rebuild. No weekly task or training automation was scheduled.
