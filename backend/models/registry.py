"""Server-side model registry preserving lifecycle states and provenance.

Reads ML artifacts strictly READ-ONLY. Never promotes models automatically.
Public API endpoints receive ONLY an opaque processingRef — never raw registry rows.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from ..config import Settings
from .base import (
    AdapterHealth,
    InferenceAdapter,
    ModelLifecycleStatus,
    ModelMetadata,
)
from .planned_adapters import PlannedArchitectureAdapter
from .yolo_adapter import UltralyticsYoloAdapter


def _load_json_readonly(path: Path) -> dict[str, Any] | list[Any] | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _count_csv_epochs(path: Path) -> int | None:
    if not path.is_file():
        return None
    try:
        with path.open("r", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        return len(rows) if rows else 0
    except Exception:
        return None


class ModelRegistry:
    """Maintains all known architectures and the single active inference adapter."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.adapters: dict[str, InferenceAdapter] = {}
        self.active_model_id: str | None = None
        self._build_catalog()

    def _build_catalog(self) -> None:
        meta_json = _load_json_readonly(self.settings.default_checkpoint_meta_path)
        eval_json = _load_json_readonly(self.settings.default_eval_path)
        reg_json = _load_json_readonly(self.settings.default_registry_path)

        expected_sha: str | None = None
        dataset_fp: str | None = None
        imgsz = self.settings.inference_imgsz
        if isinstance(meta_json, dict):
            expected_sha = meta_json.get("sha256")
            dataset_fp = meta_json.get("dataset_fingerprint")
            if isinstance(meta_json.get("imgsz"), int):
                imgsz = int(meta_json["imgsz"])

        eval_metrics: dict[str, float | int | None] = {}
        if isinstance(eval_json, dict):
            overall = eval_json.get("common_metrics_overall")
            if isinstance(overall, dict):
                for key in (
                    "ap50",
                    "ap75",
                    "map50_95",
                    "ap_small",
                    "ap_medium",
                    "ap_large",
                    "best_f1",
                    "op_precision",
                    "op_recall",
                    "op_f1",
                    "negative_image_fpr",
                    "ece",
                ):
                    if key in overall:
                        eval_metrics[key] = overall[key]

        ckpt_exists = self.settings.default_checkpoint_path.is_file()
        yolo11n_meta = ModelMetadata(
            model_id="yolo11n-exp001",
            architecture="YOLO11n",
            experiment_id="EXP-001-LOCAL-CONT",
            adapter_id="ultralytics-yolo",
            lifecycle_status=(
                ModelLifecycleStatus.EVALUATED if eval_metrics else ModelLifecycleStatus.TRAINED
            )
            if ckpt_exists
            else ModelLifecycleStatus.UNAVAILABLE,
            version="exp001-local-cont-ep99",
            checkpoint_sha256=expected_sha,
            dataset_fingerprint=dataset_fp,
            imgsz=imgsz,
            class_mapping={0: "pothole"},
            evaluation_metrics=eval_metrics,
            checkpoint_exists=ckpt_exists,
            checkpoint_verified=False,
            notes="Validated local YOLO11n checkpoint (read-only mount).",
        )
        self.adapters[yolo11n_meta.model_id] = UltralyticsYoloAdapter(
            metadata=yolo11n_meta,
            weights_path=self.settings.default_checkpoint_path,
            imgsz=imgsz,
            expected_sha256=expected_sha,
            requested_device=self.settings.inference_device,
            allow_cpu_fallback=self.settings.allow_cpu_fallback,
            min_free_vram_mib=self.settings.min_free_vram_mib,
        )

        # Inspect EXP-002 status read-only (NEVER select partially trained model as default)
        exp002_csv = (
            self.settings.ml_artifacts_root / "checkpoints" / "EXP-002" / "results.csv"
        )
        exp002_epochs = _count_csv_epochs(exp002_csv)
        exp002_status = ModelLifecycleStatus.TRAINING
        if isinstance(reg_json, list):
            for row in reg_json:
                if isinstance(row, dict) and row.get("experiment_id") == "EXP-002":
                    raw_status = str(row.get("status", "")).upper()
                    if raw_status == "COMPLETE":
                        exp002_status = ModelLifecycleStatus.TRAINED
                    elif raw_status == "RUNNING":
                        exp002_status = ModelLifecycleStatus.TRAINING
                    break

        planned_specs = [
            (
                "yolo11x-exp002",
                "YOLO11x",
                "EXP-002",
                "ultralytics-yolo",
                exp002_status,
                640,
                f"Active training run ({exp002_epochs if exp002_epochs is not None else 'unknown'} epochs logged); excluded from default inference pending completion and comparative evaluation.",
            ),
            (
                "yolo26x-exp003",
                "YOLO26x",
                "EXP-003",
                "ultralytics-yolo",
                ModelLifecycleStatus.PLANNED,
                960,
                "Planned architecture; training not started.",
            ),
            (
                "rf-detr-large-exp004",
                "RF-DETR Large",
                "EXP-004",
                "rfdetr",
                ModelLifecycleStatus.COMPATIBILITY_PENDING,
                704,
                "Isolated rfdetr environment not yet provisioned.",
            ),
            (
                "d-fine-large-exp005",
                "D-FINE Large",
                "EXP-005",
                "dfine",
                ModelLifecycleStatus.COMPATIBILITY_PENDING,
                640,
                "Isolated dfine environment not yet provisioned.",
            ),
            (
                "rf-detr-2xl-exp006",
                "RF-DETR 2XL",
                "EXP-006",
                "rfdetr-plus",
                ModelLifecycleStatus.COMPATIBILITY_PENDING,
                880,
                "Isolated rfdetr_plus environment not yet provisioned.",
            ),
        ]
        for mid, arch, exp, adapter_id, status, res, note in planned_specs:
            self.adapters[mid] = PlannedArchitectureAdapter(
                ModelMetadata(
                    model_id=mid,
                    architecture=arch,
                    experiment_id=exp,
                    adapter_id=adapter_id,
                    lifecycle_status=status,
                    dataset_fingerprint=dataset_fp,
                    imgsz=res,
                    notes=note,
                )
            )

    def load_default(self) -> AdapterHealth:
        adapter = self.adapters.get("yolo11n-exp001")
        if adapter is None:
            return AdapterHealth(
                ready=False,
                loaded=False,
                device=None,
                execution_mode="unavailable",
                reason="Default inference adapter not registered",
            )
        health = adapter.load()
        if health.ready:
            self.active_model_id = adapter.metadata.model_id
        else:
            self.active_model_id = None
        return health

    def active_adapter(self) -> InferenceAdapter | None:
        if not self.active_model_id:
            return None
        return self.adapters.get(self.active_model_id)

    def active_health(self) -> AdapterHealth:
        adapter = self.active_adapter()
        if adapter is None:
            default = self.adapters.get("yolo11n-exp001")
            if default is not None:
                return default.health()
            return AdapterHealth(
                ready=False,
                loaded=False,
                device=None,
                execution_mode="unavailable",
                reason="No active inference runtime",
            )
        return adapter.health()

    def public_processing_ref(self) -> str | None:
        """Opaque, non-identifying reference scoped to active ready runtime."""
        adapter = self.active_adapter()
        if adapter is None or not adapter.health().ready:
            return None
        sha = adapter.metadata.checkpoint_sha256 or "unhashed"
        digest = hashlib.sha256(
            f"{self.settings.public_processing_salt}:{sha}:{adapter.metadata.imgsz}".encode("utf-8")
        ).hexdigest()
        return f"rs-{digest[:12]}"

    def unload_all(self) -> None:
        for adapter in self.adapters.values():
            adapter.unload()
        self.active_model_id = None

    def owner_catalog(self) -> dict[str, Any]:
        """Private server-only view (NEVER returned on public routes)."""
        models = []
        for adapter in self.adapters.values():
            m = adapter.metadata
            h = adapter.health()
            models.append(
                {
                    "id": m.model_id,
                    "architecture": m.architecture,
                    "experimentId": m.experiment_id,
                    "adapterId": m.adapter_id,
                    "status": m.lifecycle_status.value,
                    "version": m.version,
                    "datasetFingerprint": m.dataset_fingerprint,
                    "checkpointSha256": m.checkpoint_sha256,
                    "checkpointExists": m.checkpoint_exists,
                    "checkpointVerified": m.checkpoint_verified,
                    "imgsz": m.imgsz,
                    "classMapping": m.class_mapping,
                    "evaluationMetrics": m.evaluation_metrics,
                    "ready": h.ready,
                    "executionMode": h.execution_mode,
                    "device": h.device,
                    "reason": h.reason,
                    "notes": m.notes,
                }
            )
        return {"activeModelId": self.active_model_id, "models": models}
