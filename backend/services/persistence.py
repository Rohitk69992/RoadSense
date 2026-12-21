"""Persistence helpers mapping ORM rows to strict public API schemas."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.models import AlertRow, GpsSampleRow, HazardEventRow, SessionRow
from ..events.engine import haversine_meters
from ..schemas import (
    AlertRecord,
    BoundingBox,
    DetectionEvent,
    GpsPoint,
    LiveHazardObservation,
    LiveRoutePoint,
    LiveSessionSummary,
    TrackingInfo,
    TripRecord,
)


def _row_to_detection_event(row: HazardEventRow) -> DetectionEvent:
    gps = None
    if row.gps_lat is not None and row.gps_lng is not None:
        gps = GpsPoint(
            lat=row.gps_lat,
            lng=row.gps_lng,
            source="associated" if row.gps_source == "associated" else "receiver",
            verified=bool(row.gps_verified),
            accuracyMeters=row.gps_accuracy_meters,
            observedAt=row.gps_observed_at,
        )
    box = None
    if (
        row.box_x is not None
        and row.box_y is not None
        and row.box_w is not None
        and row.box_h is not None
        and row.box_w > 0
        and row.box_h > 0
        and row.box_x + row.box_w <= 1.0 + 1e-5
        and row.box_y + row.box_h <= 1.0 + 1e-5
    ):
        box = BoundingBox(
            x=max(0.0, min(1.0, row.box_x)),
            y=max(0.0, min(1.0, row.box_y)),
            w=max(1e-6, min(1.0 - max(0.0, row.box_x), row.box_w)),
            h=max(1e-6, min(1.0 - max(0.0, row.box_y), row.box_h)),
        )
    tracking = None
    if row.track_id:
        tracking = TrackingInfo(id=row.track_id, ageFrames=max(1, row.hit_count))
    # Do NOT derive risk/severity from detection confidence!
    return DetectionEvent(
        id=row.id,
        sourceId=row.source_id,
        createdAt=row.created_at,
        verified=True,
        source="inference" if row.source == "inference" else "review",
        processingRef=row.processing_ref,
        tripId=row.session_id,
        at=row.first_seen_at,
        location=(
            "Approximate camera-frame GPS"
            if row.location_status == "approximate"
            else None
        ),
        gps=gps,
        box=box,
        confidence=row.max_confidence,
        tracking=tracking,
        depth=None,
        risk=None,
    )


def row_to_live_observation(row: HazardEventRow) -> LiveHazardObservation:
    gps = None
    if row.gps_lat is not None and row.gps_lng is not None:
        gps = GpsPoint(
            lat=row.gps_lat,
            lng=row.gps_lng,
            source="associated",
            verified=bool(row.gps_verified),
            accuracyMeters=row.gps_accuracy_meters,
            observedAt=row.gps_observed_at,
        )
    box = None
    if (
        row.box_x is not None
        and row.box_y is not None
        and row.box_w is not None
        and row.box_h is not None
        and row.box_w > 0
        and row.box_h > 0
    ):
        bx = max(0.0, min(1.0, row.box_x))
        by = max(0.0, min(1.0, row.box_y))
        box = BoundingBox(
            x=bx,
            y=by,
            w=max(1e-6, min(1.0 - bx, row.box_w)),
            h=max(1e-6, min(1.0 - by, row.box_h)),
        )
    loc_status = "approximate" if row.location_status == "approximate" and gps else "unmapped"
    assoc_method = (
        "camera_frame_gps_approximate"
        if loc_status == "approximate"
        else "none_gps_unavailable"
    )
    return LiveHazardObservation(
        id=row.id,
        sessionId=row.session_id or row.source_id,
        trackId=row.track_id,
        className=row.class_name,
        confidence=row.confidence,
        maxConfidence=row.max_confidence,
        hitCount=max(1, row.hit_count),
        firstSeenAt=row.first_seen_at,
        lastSeenAt=row.last_seen_at,
        severity=None,
        severityStatus="unassessed",
        locationStatus=loc_status,
        locationAssociationMethod=assoc_method,
        gps=gps,
        locationUncertaintyMeters=row.gps_accuracy_meters if loc_status == "approximate" else None,
        headingDeg=row.heading_deg,
        speedMps=row.speed_mps,
        processingRef=row.processing_ref,
        box=box,
    )


def compute_route_distance_km(points: list[GpsSampleRow]) -> float | None:
    """Compute genuinely travelled distance in km from ordered GPS samples.

    Returns None when fewer than 2 samples exist (never fabricates 0 km for no GPS).
    """
    if len(points) < 2:
        return None
    total_m = 0.0
    for prev, curr in zip(points, points[1:]):
        seg = haversine_meters(prev.lat, prev.lng, curr.lat, curr.lng)
        # Filter extreme GPS teleport noise (>100 m/s between consecutive timestamps)
        if seg > 0:
            try:
                t1 = datetime.fromisoformat(prev.observed_at.replace("Z", "+00:00"))
                t2 = datetime.fromisoformat(curr.observed_at.replace("Z", "+00:00"))
                dt = (t2 - t1).total_seconds()
                if dt > 0 and seg / dt > 100.0:
                    continue
            except Exception:
                pass
            total_m += seg
    return round(total_m / 1000.0, 4)


def upsert_hazard_event(db: Session, obs: LiveHazardObservation) -> None:
    existing = db.get(HazardEventRow, obs.id)
    now_iso = datetime.now(timezone.utc).isoformat()
    if existing is None:
        row = HazardEventRow(
            id=obs.id,
            session_id=obs.sessionId,
            source="inference",
            source_id=obs.sessionId,
            processing_ref=obs.processingRef,
            track_id=obs.trackId,
            class_name=obs.className,
            confidence=obs.confidence,
            max_confidence=obs.maxConfidence,
            hit_count=obs.hitCount,
            first_seen_at=obs.firstSeenAt,
            last_seen_at=obs.lastSeenAt,
            severity_level=None,
            severity_status="unassessed",
            location_status=obs.locationStatus,
            location_association_method=obs.locationAssociationMethod,
            gps_lat=obs.gps.lat if obs.gps else None,
            gps_lng=obs.gps.lng if obs.gps else None,
            gps_accuracy_meters=obs.gps.accuracyMeters if obs.gps else None,
            gps_observed_at=obs.gps.observedAt if obs.gps else None,
            gps_source=obs.gps.source if obs.gps else None,
            gps_verified=bool(obs.gps.verified) if obs.gps else False,
            heading_deg=obs.headingDeg,
            speed_mps=obs.speedMps,
            box_x=obs.box.x if obs.box else None,
            box_y=obs.box.y if obs.box else None,
            box_w=obs.box.w if obs.box else None,
            box_h=obs.box.h if obs.box else None,
            created_at=now_iso,
        )
        db.add(row)
        # Emit a genuine in-app alert strictly tied to this persisted observation.
        alert = AlertRow(
            id=f"al-{obs.id}",
            event_id=obs.id,
            source_id=obs.sessionId,
            channel="in-app",
            delivery="Delivered",
            acknowledged=False,
            created_at=now_iso,
        )
        db.add(alert)
    else:
        existing.confidence = obs.confidence
        existing.max_confidence = max(existing.max_confidence, obs.maxConfidence)
        existing.hit_count = obs.hitCount
        existing.last_seen_at = obs.lastSeenAt
        if obs.box:
            existing.box_x = obs.box.x
            existing.box_y = obs.box.y
            existing.box_w = obs.box.w
            existing.box_h = obs.box.h
    db.commit()


def build_session_summary(db: Session, row: SessionRow) -> LiveSessionSummary:
    hz_count = (
        db.scalar(
            select(func.count()).select_from(HazardEventRow).where(HazardEventRow.session_id == row.id)
        )
        or 0
    )
    gps_count = (
        db.scalar(
            select(func.count()).select_from(GpsSampleRow).where(GpsSampleRow.session_id == row.id)
        )
        or 0
    )
    mode = row.execution_mode if row.execution_mode in ("cpu", "gpu", "unavailable") else "unavailable"
    return LiveSessionSummary(
        id=row.id,
        status="ended" if row.status == "ended" else "active",
        title=row.title,
        startedAt=row.started_at,
        endedAt=row.ended_at,
        durationSeconds=row.duration_seconds,
        distanceKm=row.distance_km,
        framesProcessed=row.frames_processed,
        framesDropped=row.frames_dropped,
        detectionCount=row.detection_count,
        hazardEventCount=int(hz_count),
        gpsSamplesCount=int(gps_count),
        processingRef=row.processing_ref,
        executionMode=mode,  # type: ignore[arg-type]
    )


def build_overview_lists(
    db: Session,
) -> tuple[list[DetectionEvent], list[TripRecord], list[AlertRecord]]:
    event_rows = list(
        db.scalars(
            select(HazardEventRow).order_by(HazardEventRow.first_seen_at.desc()).limit(500)
        )
    )
    events = [_row_to_detection_event(r) for r in event_rows]
    events_by_session: dict[str, list[DetectionEvent]] = {}
    events_by_id: dict[str, DetectionEvent] = {}
    for ev in events:
        events_by_id[ev.id] = ev
        if ev.tripId:
            events_by_session.setdefault(ev.tripId, []).append(ev)

    session_rows = list(
        db.scalars(select(SessionRow).order_by(SessionRow.started_at.desc()).limit(100))
    )
    trips = [
        TripRecord(
            id=s.id,
            sourceId=s.id,
            createdAt=s.created_at,
            verified=True,
            source="session",
            title=s.title,
            started=s.started_at,
            seconds=s.duration_seconds,
            km=s.distance_km,
            events=events_by_session.get(s.id, []),
        )
        for s in session_rows
    ]

    alert_rows = list(
        db.scalars(select(AlertRow).order_by(AlertRow.created_at.desc()).limit(500))
    )
    alerts: list[AlertRecord] = []
    for ar in alert_rows:
        ev = events_by_id.get(ar.event_id)
        if ev is None:
            ev_row = db.get(HazardEventRow, ar.event_id)
            if ev_row is None:
                continue
            ev = _row_to_detection_event(ev_row)
        alerts.append(
            AlertRecord(
                id=ar.id,
                sourceId=ar.source_id,
                createdAt=ar.created_at,
                verified=True,
                source="notification",
                event=ev,
                acknowledged=ar.acknowledged,
                delivery=(
                    ar.delivery
                    if ar.delivery in ("Off", "Queued", "Failed", "Delivered")
                    else None
                ),
                channel=ar.channel if ar.channel in ("email", "buzzer", "in-app") else "in-app",  # type: ignore[arg-type]
            )
        )
    return events, trips, alerts


def get_session_route_points(db: Session, session_id: str) -> list[LiveRoutePoint]:
    rows = list(
        db.scalars(
            select(GpsSampleRow)
            .where(GpsSampleRow.session_id == session_id)
            .order_by(GpsSampleRow.observed_at.asc())
            .limit(5000)
        )
    )
    return [
        LiveRoutePoint(
            lat=r.lat,
            lng=r.lng,
            accuracyMeters=r.accuracy_meters,
            speedMps=r.speed_mps,
            headingDeg=r.heading_deg,
            observedAt=r.observed_at,
        )
        for r in rows
    ]
