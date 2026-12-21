"""Asynchronous bounded video file inference service using active model adapter."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..db.database import Database
from ..db.models import VideoJobRow
from ..models.base import ModelUnavailableError
from ..models.registry import ModelRegistry
from ..schemas import BoundingBox, JobDetectionEvent, TrackingInfo
from ..tracking.bytetrack import SessionByteTracker


class VideoJobRunner:
    """Runs uploaded MP4/WebM analysis with cancellation and immediate temp cleanup."""

    def __init__(self, db: Database, registry: ModelRegistry, persist_raw_video: bool = False) -> None:
        self.db = db
        self.registry = registry
        self.persist_raw_video = persist_raw_video
        self._lock = threading.Lock()
        self._cancel_flags: dict[str, threading.Event] = {}

    def submit(self, video_path: Path, conf_threshold: float = 0.25) -> str:
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        processing_ref = self.registry.public_processing_ref()
        if not processing_ref:
            video_path.unlink(missing_ok=True)
            raise ModelUnavailableError("Inference runtime is not ready")

        now_iso = datetime.now(timezone.utc).isoformat()
        with self.db.SessionLocal() as s:
            s.add(
                VideoJobRow(
                    id=job_id,
                    status="queued",
                    progress=0.0,
                    processing_ref=processing_ref,
                    events_json=None,
                    error_code=None,
                    created_at=now_iso,
                    updated_at=now_iso,
                )
            )
            s.commit()

        cancel_evt = threading.Event()
        with self._lock:
            self._cancel_flags[job_id] = cancel_evt

        t = threading.Thread(
            target=self._run_worker,
            args=(job_id, video_path, processing_ref, conf_threshold, cancel_evt),
            daemon=True,
            name=f"roadsense-job-{job_id}",
        )
        t.start()
        return job_id

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            evt = self._cancel_flags.get(job_id)
            if evt:
                evt.set()
        with self.db.SessionLocal() as s:
            row = s.get(VideoJobRow, job_id)
            if row is None:
                return False
            if row.status in ("queued", "running"):
                row.status = "cancelled"
                row.updated_at = datetime.now(timezone.utc).isoformat()
                s.commit()
            return True

    def _run_worker(
        self,
        job_id: str,
        video_path: Path,
        processing_ref: str,
        conf_threshold: float,
        cancel_evt: threading.Event,
    ) -> None:
        adapter = self.registry.active_adapter()
        if adapter is None:
            self._mark_failed(job_id, "MODEL_UNAVAILABLE")
            video_path.unlink(missing_ok=True)
            return

        cap = None
        try:
            import cv2

            with self.db.SessionLocal() as s:
                row = s.get(VideoJobRow, job_id)
                if row is None or cancel_evt.is_set():
                    return
                row.status = "running"
                row.updated_at = datetime.now(timezone.utc).isoformat()
                s.commit()

            cap = cv2.VideoCapture(str(video_path))
            if not cap.isOpened():
                self._mark_failed(job_id, "VIDEO_DECODE_FAILED")
                return

            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            if fps <= 0 or fps > 240:
                fps = 30.0
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            # Sample at ~3 fps for responsive CPU/bounded processing
            stride = max(1, int(round(fps / 3.0)))
            max_processed = 600
            tracker = SessionByteTracker(session_id=job_id, track_high_thresh=conf_threshold)

            events: list[dict[str, object]] = []
            frame_idx = 0
            processed = 0
            while not cancel_evt.is_set() and processed < max_processed:
                ok, frame_bgr = cap.read()
                if not ok:
                    break
                if frame_idx % stride == 0:
                    frame_rgb = frame_bgr[:, :, ::-1].copy()
                    pred = adapter.predict(frame_rgb, conf_threshold=conf_threshold)
                    tracked = tracker.update(pred.detections)
                    offset = round(frame_idx / fps, 3)
                    end_offset = round((frame_idx + stride) / fps, 3)
                    for idx, td in enumerate(tracked):
                        if len(events) >= 500:
                            break
                        x, y, w, h = td.detection.as_xywh_normalized()
                        ev = JobDetectionEvent(
                            id=f"{job_id}-f{frame_idx}-d{idx}",
                            sourceId=job_id,
                            createdAt=datetime.now(timezone.utc).isoformat(),
                            verified=True,
                            source="inference",
                            processingRef=processing_ref,
                            at=None,
                            location=None,
                            gps=None,
                            box=BoundingBox(x=x, y=y, w=w, h=h),
                            confidence=round(td.detection.confidence, 4),
                            tracking=TrackingInfo(id=td.track_id, ageFrames=td.age_frames),
                            depth=None,
                            risk=None,
                            offset=offset,
                            endOffset=end_offset if end_offset > offset else offset + 0.05,
                        )
                        events.append(ev.model_dump(mode="json"))
                    processed += 1
                    if total_frames > 0 and processed % 5 == 0:
                        prog = min(0.99, frame_idx / total_frames)
                        with self.db.SessionLocal() as s:
                            row = s.get(VideoJobRow, job_id)
                            if row and row.status == "running":
                                row.progress = round(prog, 3)
                                row.updated_at = datetime.now(timezone.utc).isoformat()
                                s.commit()
                frame_idx += 1

            with self.db.SessionLocal() as s:
                row = s.get(VideoJobRow, job_id)
                if row is None:
                    return
                if cancel_evt.is_set() or row.status == "cancelled":
                    row.status = "cancelled"
                else:
                    row.status = "complete"
                    row.progress = 1.0
                    row.events_json = json.dumps(events)
                row.updated_at = datetime.now(timezone.utc).isoformat()
                s.commit()
        except Exception:
            self._mark_failed(job_id, "INFERENCE_FAILED")
        finally:
            if cap is not None:
                cap.release()
            if not self.persist_raw_video:
                video_path.unlink(missing_ok=True)
            with self._lock:
                self._cancel_flags.pop(job_id, None)

    def _mark_failed(self, job_id: str, code: str) -> None:
        with self.db.SessionLocal() as s:
            row = s.get(VideoJobRow, job_id)
            if row and row.status not in ("cancelled", "complete"):
                row.status = "failed"
                row.error_code = code
                row.updated_at = datetime.now(timezone.utc).isoformat()
                s.commit()
