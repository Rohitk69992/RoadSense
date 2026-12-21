"""RoadSense FastAPI application — real-time pothole detection & geospatial persistence."""
from __future__ import annotations

import asyncio
import io
import json
import struct
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import (
    Depends,
    FastAPI,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .db.database import Database
from .db.models import AlertRow, GpsSampleRow, HazardEventRow, NotificationSettingRow, SessionRow, VideoJobRow
from .events.engine import HazardEventEngine
from .models.base import ModelUnavailableError
from .models.registry import ModelRegistry
from .schemas import (
    HealthCapabilities,
    HealthResponse,
    JobDetectionEvent,
    JobResponse,
    LiveDetectionFrameItem,
    LiveErrorFrame,
    LiveFrameResult,
    LiveGpsSampleIn,
    LiveRuntimeCapabilities,
    LiveSessionCreate,
    LiveSessionDetailResponse,
    LiveSessionResponse,
    LiveStatusResponse,
    NotificationChange,
    NotificationSettings,
    OverviewResponse,
    SettingsReceipt,
    SettingsResponse,
    BoundingBox,
    utc_now_iso,
)
from .services.auth import require_owner_access
from .services.persistence import (
    build_overview_lists,
    build_session_summary,
    compute_route_distance_km,
    get_session_route_points,
    row_to_live_observation,
    upsert_hazard_event,
)
from .services.rate_limit import SlidingWindowRateLimiter
from .services.video_jobs import VideoJobRunner
from .tracking.bytetrack import SessionByteTracker

Image.MAX_IMAGE_PIXELS = 4096 * 4096

WS_HEADER_STRUCT = struct.Struct(">IQ")  # uint32 frameId, uint64 frameTimestampMs


def _decode_image_bytes(payload: bytes, max_dim: int) -> np.ndarray:
    if not payload or len(payload) < 16:
        raise ValueError("Empty or truncated image payload")
    try:
        with Image.open(io.BytesIO(payload)) as img:
            w, h = img.size
            if w < 16 or h < 16 or w > max_dim or h > max_dim:
                raise ValueError("Image dimensions out of allowed bounds")
            rgb = img.convert("RGB")
            return np.asarray(rgb, dtype=np.uint8)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Unsupported or corrupt image payload") from exc


def _valid_session_id(session_id: str) -> bool:
    if not session_id or len(session_id) > 80:
        return False
    return all(ch.isalnum() or ch in "_-" for ch in session_id)


def _is_origin_allowed(origin: str | None, allowed: tuple[str, ...]) -> bool:
    if origin is None:
        return True
    return origin.rstrip("/") in {o.rstrip("/") for o in allowed}


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    db = Database(cfg.database_url)
    registry = ModelRegistry(cfg)
    limiter = SlidingWindowRateLimiter(max_requests=cfg.rate_limit_requests_per_min)
    job_runner = VideoJobRunner(db=db, registry=registry, persist_raw_video=cfg.persist_raw_video)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init_schema()
        cfg.temp_upload_dir.mkdir(parents=True, exist_ok=True)
        if cfg.autoload_model:
            try:
                registry.load_default()
            except Exception:
                # Explicit unavailable state — never crash startup or fake inference.
                registry.active_model_id = None
        app.state.active_ws_count = 0
        yield
        registry.unload_all()
        db.dispose()

    app = FastAPI(
        title=cfg.app_name,
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.db = db
    app.state.registry = registry
    app.state.limiter = limiter
    app.state.job_runner = job_runner
    app.state.active_ws_count = 0
    app.state.ws_engines = {}  # session_id -> HazardEventEngine (active WS push sync)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Accept", "Content-Type", "Authorization"],
        max_age=600,
    )

    @app.middleware("http")
    async def security_and_rate_limit(request: Request, call_next):
        client_key = request.client.host if request.client else "unknown"
        if request.url.path.startswith(cfg.api_prefix) and not limiter.allow(client_key):
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Exception)
    async def safe_exception_handler(_request: Request, _exc: Exception):
        # Never expose stack traces, local paths, credentials, or model names.
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    def get_db() -> Session:
        yield from db.session()

    # ------------------------------------------------------------------
    # Existing public REST contract (/api/v1/*)
    # ------------------------------------------------------------------
    @app.get(f"{cfg.api_prefix}/health", response_model=HealthResponse)
    def api_health() -> HealthResponse:
        db_ok = db.ping()
        model_health = registry.active_health()
        proc_ref = registry.public_processing_ref() if model_health.ready else None
        status = "online" if (db_ok and model_health.ready) else "degraded"
        return HealthResponse(
            version=1,
            asOf=utc_now_iso(),
            status=status,
            processingRef=proc_ref,
            capabilities=HealthCapabilities(
                video=bool(model_health.ready and proc_ref),
                notifications=db_ok,
                acknowledgement=db_ok,
            ),
        )

    @app.get(f"{cfg.api_prefix}/overview", response_model=OverviewResponse)
    def api_overview(s: Session = Depends(get_db)) -> OverviewResponse:
        if not db.ping():
            return OverviewResponse(version=1, asOf=utc_now_iso(), events=None, trips=None, alerts=None)
        events, trips, alerts = build_overview_lists(s)
        return OverviewResponse(version=1, asOf=utc_now_iso(), events=events, trips=trips, alerts=alerts)

    @app.get(f"{cfg.api_prefix}/settings", response_model=SettingsResponse)
    def api_settings(s: Session = Depends(get_db)) -> SettingsResponse:
        if not db.ping():
            return SettingsResponse(version=1, asOf=utc_now_iso(), notifications=None)
        row = s.get(NotificationSettingRow, 1)
        if row is None:
            return SettingsResponse(
                version=1,
                asOf=utc_now_iso(),
                notifications=NotificationSettings(
                    emailConfigured=cfg.smtp_configured,
                    buzzer=False,
                ),
            )
        return SettingsResponse(
            version=1,
            asOf=utc_now_iso(),
            notifications=NotificationSettings(
                emailConfigured=bool(row.email_address) or cfg.smtp_configured,
                buzzer=bool(row.buzzer_enabled),
            ),
        )

    @app.patch(f"{cfg.api_prefix}/settings/notifications", response_model=SettingsReceipt)
    def api_patch_notifications(
        change: NotificationChange, s: Session = Depends(get_db)
    ) -> SettingsReceipt:
        changed: list[str] = []
        row = s.get(NotificationSettingRow, 1)
        if row is None:
            row = NotificationSettingRow(
                id=1, email_address=None, buzzer_enabled=False, updated_at=utc_now_iso()
            )
            s.add(row)
        fields_set = change.model_fields_set
        if "address" in fields_set:
            row.email_address = str(change.address) if change.address else None
            changed.append("address")
        if "buzzer" in fields_set and change.buzzer is not None:
            row.buzzer_enabled = bool(change.buzzer)
            changed.append("buzzer")
        if not changed:
            raise HTTPException(status_code=400, detail="No setting changes supplied")
        row.updated_at = utc_now_iso()
        s.commit()
        return SettingsReceipt(
            version=1,
            asOf=utc_now_iso(),
            applied=True,
            changed=changed,  # type: ignore[arg-type]
            notifications=NotificationSettings(
                emailConfigured=bool(row.email_address) or cfg.smtp_configured,
                buzzer=bool(row.buzzer_enabled),
            ),
        )

    @app.post(f"{cfg.api_prefix}/alerts/{{alert_id}}/ack", status_code=204)
    def api_ack_alert(alert_id: str, s: Session = Depends(get_db)) -> Response:
        if not _valid_session_id(alert_id):
            raise HTTPException(status_code=400, detail="Invalid identifier")
        row = s.get(AlertRow, alert_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        row.acknowledged = True
        s.commit()
        return Response(status_code=204)

    @app.post(f"{cfg.api_prefix}/jobs", response_model=JobResponse)
    async def api_create_job(video: UploadFile = File(...)) -> JobResponse:
        if not registry.public_processing_ref():
            raise HTTPException(status_code=503, detail="Inference runtime unavailable")
        ctype = (video.content_type or "").lower()
        if ctype not in {"video/mp4", "video/webm"}:
            raise HTTPException(status_code=400, detail="Unsupported video type")
        suffix = ".mp4" if ctype == "video/mp4" else ".webm"
        cfg.temp_upload_dir.mkdir(parents=True, exist_ok=True)
        temp_path = cfg.temp_upload_dir / f"{uuid.uuid4().hex}{suffix}"
        total = 0
        try:
            with temp_path.open("wb") as out:
                while True:
                    chunk = await video.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > cfg.max_video_upload_bytes:
                        raise HTTPException(status_code=413, detail="Video exceeds size limit")
                    out.write(chunk)
            if total == 0:
                raise HTTPException(status_code=400, detail="Empty video upload")
        except HTTPException:
            temp_path.unlink(missing_ok=True)
            raise
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail="Upload failed")

        try:
            job_id = job_runner.submit(temp_path, conf_threshold=cfg.default_conf_threshold)
        except ModelUnavailableError:
            raise HTTPException(status_code=503, detail="Inference runtime unavailable")

        return JobResponse(
            version=1,
            asOf=utc_now_iso(),
            id=job_id,
            status="queued",
            progress=0.0,
            processingRef=registry.public_processing_ref(),
            events=None,
        )

    @app.get(f"{cfg.api_prefix}/jobs/{{job_id}}", response_model=JobResponse)
    def api_get_job(job_id: str, s: Session = Depends(get_db)) -> JobResponse:
        if not _valid_session_id(job_id):
            raise HTTPException(status_code=400, detail="Invalid job identifier")
        row = s.get(VideoJobRow, job_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Job not found")
        events = None
        if row.status == "complete":
            raw_events = json.loads(row.events_json or "[]")
            events = [JobDetectionEvent.model_validate(item) for item in raw_events]
        return JobResponse(
            version=1,
            asOf=utc_now_iso(),
            id=row.id,
            status=row.status,  # type: ignore[arg-type]
            progress=row.progress,
            processingRef=row.processing_ref,
            events=events,
        )

    @app.delete(f"{cfg.api_prefix}/jobs/{{job_id}}", status_code=204)
    def api_delete_job(job_id: str) -> Response:
        if not _valid_session_id(job_id):
            raise HTTPException(status_code=400, detail="Invalid job identifier")
        if not job_runner.cancel(job_id):
            raise HTTPException(status_code=404, detail="Job not found")
        return Response(status_code=204)

    # ------------------------------------------------------------------
    # Live Detection REST & WebSocket API (/api/v1/live/*)
    # ------------------------------------------------------------------
    @app.get(f"{cfg.api_prefix}/live/status", response_model=LiveStatusResponse)
    def live_status() -> LiveStatusResponse:
        db_ok = db.ping()
        mh = registry.active_health()
        proc_ref = registry.public_processing_ref() if mh.ready else None
        exec_mode = mh.execution_mode if mh.execution_mode in ("cpu", "gpu", "unavailable") else "unavailable"
        db_kind = db.kind if db_ok else "unavailable"
        status = "ready" if (db_ok and mh.ready and proc_ref) else ("degraded" if db_ok else "unavailable")
        return LiveStatusResponse(
            version=1,
            asOf=utc_now_iso(),
            status=status,
            runtime=LiveRuntimeCapabilities(
                liveStream=bool(mh.ready and proc_ref),
                tracking=bool(mh.ready),
                database=db_kind,  # type: ignore[arg-type]
                executionMode=exec_mode,  # type: ignore[arg-type]
                processingRef=proc_ref,
                trackerMethod="ByteTrack-Kalman-SciPy" if mh.ready else None,
                statusReason=mh.reason,
                inputSizePx=mh.extra.get("imgsz") if isinstance(mh.extra.get("imgsz"), int) else None,
            ),
        )

    @app.post(f"{cfg.api_prefix}/live/sessions", response_model=LiveSessionResponse)
    def create_live_session(
        body: LiveSessionCreate, s: Session = Depends(get_db)
    ) -> LiveSessionResponse:
        mh = registry.active_health()
        proc_ref = registry.public_processing_ref() if mh.ready else None
        now_iso = utc_now_iso()
        session_id = f"ses-{uuid.uuid4().hex[:12]}"
        exec_mode = mh.execution_mode if mh.execution_mode in ("cpu", "gpu", "unavailable") else "unavailable"
        row = SessionRow(
            id=session_id,
            status="active",
            source="session",
            title=body.title,
            started_at=now_iso,
            ended_at=None,
            duration_seconds=None,
            distance_km=None,
            frames_processed=0,
            frames_dropped=0,
            detection_count=0,
            processing_ref=proc_ref,
            execution_mode=exec_mode,
            conf_threshold=body.confThreshold,
            save_evidence_frames=bool(body.saveEvidenceFrames and cfg.persist_evidence_frames),
            created_at=now_iso,
        )
        s.add(row)
        s.commit()
        return LiveSessionResponse(
            version=1, asOf=utc_now_iso(), session=build_session_summary(s, row)
        )

    @app.get(f"{cfg.api_prefix}/live/sessions", response_model=list[LiveSessionResponse])
    def list_live_sessions(s: Session = Depends(get_db)) -> list[LiveSessionResponse]:
        rows = list(s.scalars(select(SessionRow).order_by(desc(SessionRow.started_at)).limit(50)))
        now = utc_now_iso()
        return [
            LiveSessionResponse(version=1, asOf=now, session=build_session_summary(s, r))
            for r in rows
        ]

    @app.get(f"{cfg.api_prefix}/live/sessions/{{session_id}}", response_model=LiveSessionDetailResponse)
    def get_live_session(session_id: str, s: Session = Depends(get_db)) -> LiveSessionDetailResponse:
        if not _valid_session_id(session_id):
            raise HTTPException(status_code=400, detail="Invalid session identifier")
        row = s.get(SessionRow, session_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Session not found")
        hz_rows = list(
            s.scalars(
                select(HazardEventRow)
                .where(HazardEventRow.session_id == session_id)
                .order_by(HazardEventRow.first_seen_at.desc())
                .limit(500)
            )
        )
        return LiveSessionDetailResponse(
            version=1,
            asOf=utc_now_iso(),
            session=build_session_summary(s, row),
            route=get_session_route_points(s, session_id),
            hazards=[row_to_live_observation(r) for r in hz_rows],
        )

    @app.post(f"{cfg.api_prefix}/live/sessions/{{session_id}}/gps", status_code=204)
    def record_session_gps(
        session_id: str, sample: LiveGpsSampleIn, s: Session = Depends(get_db)
    ) -> Response:
        if not _valid_session_id(session_id):
            raise HTTPException(status_code=400, detail="Invalid session identifier")
        row = s.get(SessionRow, session_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Session not found")
        s.add(
            GpsSampleRow(
                session_id=session_id,
                lat=sample.lat,
                lng=sample.lng,
                accuracy_meters=sample.accuracyMeters,
                speed_mps=sample.speedMps,
                heading_deg=sample.headingDeg,
                source=sample.source,
                observed_at=sample.observedAt,
            )
        )
        s.commit()
        engine: HazardEventEngine | None = app.state.ws_engines.get(session_id)
        if engine is not None:
            engine.update_gps(sample)
        return Response(status_code=204)

    @app.post(f"{cfg.api_prefix}/live/sessions/{{session_id}}/end", response_model=LiveSessionResponse)
    def end_live_session(session_id: str, s: Session = Depends(get_db)) -> LiveSessionResponse:
        if not _valid_session_id(session_id):
            raise HTTPException(status_code=400, detail="Invalid session identifier")
        row = s.get(SessionRow, session_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Session not found")
        now_dt = datetime.now(timezone.utc)
        row.status = "ended"
        if row.ended_at is None:
            row.ended_at = now_dt.isoformat()
        try:
            start_dt = datetime.fromisoformat(row.started_at.replace("Z", "+00:00"))
            row.duration_seconds = round(max(0.0, (now_dt - start_dt).total_seconds()), 2)
        except Exception:
            row.duration_seconds = None
        gps_rows = list(
            s.scalars(
                select(GpsSampleRow)
                .where(GpsSampleRow.session_id == session_id)
                .order_by(GpsSampleRow.observed_at.asc())
            )
        )
        row.distance_km = compute_route_distance_km(gps_rows)
        s.commit()
        return LiveSessionResponse(
            version=1, asOf=utc_now_iso(), session=build_session_summary(s, row)
        )

    @app.websocket(f"{cfg.api_prefix}/live/sessions/{{session_id}}/ws")
    async def live_inference_ws(websocket: WebSocket, session_id: str) -> None:
        origin = websocket.headers.get("origin")
        if not _is_origin_allowed(origin, cfg.allowed_origins):
            await websocket.close(code=1008, reason="Origin not allowed")
            return
        if not _valid_session_id(session_id):
            await websocket.close(code=1008, reason="Invalid session")
            return
        if app.state.active_ws_count >= cfg.max_concurrent_ws_sessions:
            await websocket.close(code=1013, reason="Too many active sessions")
            return

        with db.SessionLocal() as s:
            sess_row = s.get(SessionRow, session_id)
            if sess_row is None:
                await websocket.close(code=1008, reason="Session not found")
                return
            conf_threshold = float(sess_row.conf_threshold)

        await websocket.accept()
        app.state.active_ws_count += 1

        mh = registry.active_health()
        proc_ref = registry.public_processing_ref() if mh.ready else None
        if not mh.ready or not proc_ref:
            await websocket.send_json(
                LiveErrorFrame(
                    code="MODEL_UNAVAILABLE",
                    message=mh.reason or "Inference runtime is unavailable",
                ).model_dump()
            )
            app.state.active_ws_count -= 1
            await websocket.close(code=1011, reason="Inference unavailable")
            return

        # Isolated per-session tracker & hazard event engine
        tracker = SessionByteTracker(
            session_id=session_id,
            track_high_thresh=max(0.15, conf_threshold),
            track_low_thresh=0.10,
            new_track_thresh=max(0.25, conf_threshold),
        )
        event_engine = HazardEventEngine(
            session_id=session_id,
            processing_ref=proc_ref,
            min_hits=cfg.event_min_hits,
            min_conf=conf_threshold,
            spatial_dedup_meters=cfg.event_spatial_dedup_meters,
            gps_max_age_sec=cfg.gps_max_age_sec,
        )
        app.state.ws_engines[session_id] = event_engine

        # Seed latest GPS if session already recorded points
        with db.SessionLocal() as s:
            latest = s.scalars(
                select(GpsSampleRow)
                .where(GpsSampleRow.session_id == session_id)
                .order_by(GpsSampleRow.observed_at.desc())
                .limit(1)
            ).first()
            if latest is not None:
                try:
                    event_engine.update_gps(
                        LiveGpsSampleIn(
                            lat=latest.lat,
                            lng=latest.lng,
                            accuracyMeters=latest.accuracy_meters,
                            speedMps=latest.speed_mps,
                            headingDeg=latest.heading_deg,
                            observedAt=latest.observed_at,
                            source="receiver" if latest.source == "receiver" else "metadata",
                        )
                    )
                except Exception:
                    pass

        # Bounded single-slot queue: always drop stale frames under backpressure!
        frame_queue: asyncio.Queue[tuple[int, int, bytes, float]] = asyncio.Queue(
            maxsize=cfg.ws_queue_maxsize
        )
        stop_event = asyncio.Event()
        dropped_frames = 0
        processed_frames = 0
        total_detections = 0
        last_enqueue_ms = 0.0

        async def worker() -> None:
            nonlocal processed_frames, total_detections
            adapter = registry.active_adapter()
            while not stop_event.is_set():
                try:
                    frame_id, ts_ms, img_bytes, recv_t = await asyncio.wait_for(
                        frame_queue.get(), timeout=0.5
                    )
                except asyncio.TimeoutError:
                    continue

                if adapter is None:
                    await websocket.send_json(
                        LiveErrorFrame(
                            code="MODEL_UNAVAILABLE",
                            message="Inference adapter unloaded",
                            frameId=frame_id,
                        ).model_dump()
                    )
                    continue

                try:
                    frame_rgb = await asyncio.to_thread(
                        _decode_image_bytes, img_bytes, cfg.max_image_dim
                    )
                except ValueError as exc:
                    await websocket.send_json(
                        LiveErrorFrame(
                            code="INVALID_FRAME",
                            message=str(exc),
                            frameId=frame_id,
                        ).model_dump()
                    )
                    continue

                try:
                    pred = await asyncio.to_thread(
                        adapter.predict, frame_rgb, conf_threshold
                    )
                except ModelUnavailableError:
                    await websocket.send_json(
                        LiveErrorFrame(
                            code="MODEL_UNAVAILABLE",
                            message="Inference runtime unavailable",
                            frameId=frame_id,
                        ).model_dump()
                    )
                    continue
                except Exception:
                    await websocket.send_json(
                        LiveErrorFrame(
                            code="INFERENCE_ERROR",
                            message="Inference failed for frame",
                            frameId=frame_id,
                        ).model_dump()
                    )
                    continue

                tracked = tracker.update(pred.detections)
                outcome = event_engine.process(tracked)

                processed_frames += 1
                total_detections += len(tracked)

                if outcome.created or outcome.updated or processed_frames % 10 == 0:
                    with db.SessionLocal() as s:
                        for obs in outcome.created:
                            upsert_hazard_event(s, obs)
                        for obs in outcome.updated:
                            upsert_hazard_event(s, obs)
                        sess_row = s.get(SessionRow, session_id)
                        if sess_row is not None:
                            sess_row.frames_processed = processed_frames
                            sess_row.frames_dropped = dropped_frames
                            sess_row.detection_count = total_detections
                            s.commit()

                det_items: list[LiveDetectionFrameItem] = []
                for td in tracked:
                    x, y, w, h = td.detection.as_xywh_normalized()
                    det_items.append(
                        LiveDetectionFrameItem(
                            box=BoundingBox(x=x, y=y, w=w, h=h),
                            confidence=round(td.detection.confidence, 4),
                            classId=td.detection.class_id,
                            className=td.detection.class_name,
                            trackId=td.track_id,
                            trackAgeFrames=td.age_frames,
                        )
                    )

                latency_ms = round((time.perf_counter() - recv_t) * 1000.0, 2)
                exec_mode = "gpu" if pred.device not in ("cpu", None) else "cpu"
                payload = LiveFrameResult(
                    sessionId=session_id,
                    frameId=frame_id,
                    frameTimestampMs=ts_ms,
                    processedAt=utc_now_iso(),
                    processingRef=proc_ref,
                    executionMode=exec_mode,  # type: ignore[arg-type]
                    sourceWidth=pred.source_width,
                    sourceHeight=pred.source_height,
                    inferenceMs=pred.inference_ms,
                    latencyMs=latency_ms,
                    droppedFramesTotal=dropped_frames,
                    trackerActive=True,
                    detections=det_items,
                    newHazardEvents=outcome.created,
                    updatedHazardEvents=outcome.updated,
                    gpsStatus=outcome.gps_status,  # type: ignore[arg-type]
                )
                try:
                    await websocket.send_json(payload.model_dump(mode="json"))
                except Exception:
                    stop_event.set()
                    break

        worker_task = asyncio.create_task(worker())
        try:
            while True:
                msg = await websocket.receive()
                if msg.get("type") == "websocket.disconnect":
                    break
                if "bytes" in msg and msg["bytes"] is not None:
                    raw: bytes = msg["bytes"]
                    if len(raw) > cfg.max_ws_frame_bytes:
                        await websocket.send_json(
                            LiveErrorFrame(
                                code="PAYLOAD_TOO_LARGE",
                                message="Frame exceeds maximum allowed size",
                            ).model_dump()
                        )
                        continue
                    if len(raw) <= WS_HEADER_STRUCT.size:
                        await websocket.send_json(
                            LiveErrorFrame(
                                code="INVALID_FRAME",
                                message="Frame missing binary header",
                            ).model_dump()
                        )
                        continue
                    frame_id, ts_ms = WS_HEADER_STRUCT.unpack_from(raw, 0)
                    img_bytes = raw[WS_HEADER_STRUCT.size :]
                    now_ms = time.perf_counter() * 1000.0
                    if now_ms - last_enqueue_ms < cfg.ws_min_frame_interval_ms:
                        dropped_frames += 1
                        continue
                    last_enqueue_ms = now_ms
                    if frame_queue.full():
                        try:
                            frame_queue.get_nowait()
                            dropped_frames += 1
                        except asyncio.QueueEmpty:
                            pass
                    frame_queue.put_nowait((frame_id, ts_ms, img_bytes, time.perf_counter()))
                elif "text" in msg and msg["text"] is not None:
                    txt: str = msg["text"]
                    if len(txt.encode("utf-8")) > cfg.max_ws_text_bytes:
                        continue
                    try:
                        data = json.loads(txt)
                    except json.JSONDecodeError:
                        await websocket.send_json(
                            LiveErrorFrame(code="INVALID_JSON", message="Malformed control message").model_dump()
                        )
                        continue
                    mtype = data.get("type")
                    if mtype == "gps":
                        try:
                            sample = LiveGpsSampleIn.model_validate(data.get("sample"))
                            event_engine.update_gps(sample)
                            with db.SessionLocal() as s:
                                s.add(
                                    GpsSampleRow(
                                        session_id=session_id,
                                        lat=sample.lat,
                                        lng=sample.lng,
                                        accuracy_meters=sample.accuracyMeters,
                                        speed_mps=sample.speedMps,
                                        heading_deg=sample.headingDeg,
                                        source=sample.source,
                                        observed_at=sample.observedAt,
                                    )
                                )
                                s.commit()
                        except Exception:
                            await websocket.send_json(
                                LiveErrorFrame(code="INVALID_GPS", message="Rejected malformed GPS sample").model_dump()
                            )
                    elif mtype == "config":
                        new_conf = data.get("confThreshold")
                        if isinstance(new_conf, (int, float)) and 0.05 <= float(new_conf) <= 0.95:
                            conf_threshold = float(new_conf)
                            event_engine.min_conf = conf_threshold
                            tracker.track_high_thresh = max(0.15, conf_threshold)
                            with db.SessionLocal() as s:
                                sess_row = s.get(SessionRow, session_id)
                                if sess_row:
                                    sess_row.conf_threshold = conf_threshold
                                    s.commit()
        except WebSocketDisconnect:
            pass
        finally:
            stop_event.set()
            worker_task.cancel()
            try:
                await worker_task
            except (asyncio.CancelledError, Exception):
                pass
            app.state.ws_engines.pop(session_id, None)
            app.state.active_ws_count = max(0, app.state.active_ws_count - 1)
            tracker.reset()
            with db.SessionLocal() as s:
                sess_row = s.get(SessionRow, session_id)
                if sess_row is not None:
                    sess_row.frames_processed = processed_frames
                    sess_row.frames_dropped = dropped_frames
                    sess_row.detection_count = total_detections
                    s.commit()

    # ------------------------------------------------------------------
    # Private Owner Endpoint (DISABLED / 404 by default — fail closed)
    # ------------------------------------------------------------------
    @app.get("/internal/owner/registry", dependencies=[Depends(require_owner_access)])
    def owner_registry() -> dict[str, Any]:
        return {"version": 1, "asOf": utc_now_iso(), "catalog": registry.owner_catalog()}

    return app


app = create_app()
