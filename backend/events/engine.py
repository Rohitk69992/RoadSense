"""Hazard Event Engine separating frame detections from persisted observations.

Key scientific integrity invariants:
- Detection confidence is NOT physical hazard severity. Severity stays 'unassessed' (None).
- Vehicle GPS is NOT exact pothole location. observations store locationAssociationMethod
  'camera_frame_gps_approximate' and explicit uncertainty until calibrated projection exists.
- Deduplication prevents registering the same pothole repeatedly across frames.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ..schemas import BoundingBox, GpsPoint, LiveGpsSampleIn, LiveHazardObservation
from ..tracking.bytetrack import TrackedDetection


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


@dataclass
class _TrackCandidate:
    track_id: str
    class_name: str
    hits: int
    first_seen_at: str
    last_seen_at: str
    max_conf: float
    last_conf: float
    last_box: BoundingBox
    promoted_event_id: str | None = None


@dataclass
class _PersistedEventState:
    obs: LiveHazardObservation
    lat: float | None
    lng: float | None
    accuracy_meters: float | None


@dataclass
class EventEngineOutcome:
    created: list[LiveHazardObservation] = field(default_factory=list)
    updated: list[LiveHazardObservation] = field(default_factory=list)
    gps_status: str = "unavailable"


class HazardEventEngine:
    """Per-session event generator with temporal consistency and spatial deduplication."""

    def __init__(
        self,
        session_id: str,
        processing_ref: str,
        min_hits: int = 2,
        min_conf: float = 0.25,
        spatial_dedup_meters: float = 12.0,
        gps_max_age_sec: float = 15.0,
    ) -> None:
        self.session_id = session_id
        self.processing_ref = processing_ref
        self.min_hits = max(1, int(min_hits))
        self.min_conf = float(min_conf)
        self.spatial_dedup_meters = float(spatial_dedup_meters)
        self.gps_max_age_sec = float(gps_max_age_sec)

        self._candidates: dict[str, _TrackCandidate] = {}
        self._track_to_event: dict[str, str] = {}
        self._events: dict[str, _PersistedEventState] = {}
        self._latest_gps: LiveGpsSampleIn | None = None

    def update_gps(self, sample: LiveGpsSampleIn) -> None:
        self._latest_gps = sample

    def gps_freshness(self, now_dt: datetime) -> tuple[str, LiveGpsSampleIn | None]:
        if self._latest_gps is None:
            return "unavailable", None
        try:
            obs_dt = datetime.fromisoformat(self._latest_gps.observedAt.replace("Z", "+00:00"))
        except Exception:
            return "unavailable", None
        age = (now_dt - obs_dt).total_seconds()
        if age < -5.0 or age > self.gps_max_age_sec:
            return "stale", None
        return "fresh", self._latest_gps

    def _find_spatial_duplicate(
        self, gps_sample: LiveGpsSampleIn, class_name: str
    ) -> _PersistedEventState | None:
        for state in self._events.values():
            if state.obs.className != class_name or state.lat is None or state.lng is None:
                continue
            dist = haversine_meters(gps_sample.lat, gps_sample.lng, state.lat, state.lng)
            radius = max(
                self.spatial_dedup_meters,
                min(
                    50.0,
                    max(
                        gps_sample.accuracyMeters or 0.0,
                        state.accuracy_meters or 0.0,
                    ),
                ),
            )
            if dist <= radius:
                return state
        return None

    def process(
        self, tracked: list[TrackedDetection], now_dt: datetime | None = None
    ) -> EventEngineOutcome:
        ts_dt = now_dt or datetime.now(timezone.utc)
        now_iso = ts_dt.isoformat()
        gps_status, fresh_gps = self.gps_freshness(ts_dt)
        outcome = EventEngineOutcome(gps_status=gps_status)

        for td in tracked:
            det = td.detection
            if det.confidence < self.min_conf:
                continue
            x, y, w, h = det.as_xywh_normalized()
            box = BoundingBox(x=x, y=y, w=w, h=h)

            cand = self._candidates.get(td.track_id)
            if cand is None:
                cand = _TrackCandidate(
                    track_id=td.track_id,
                    class_name=det.class_name,
                    hits=1,
                    first_seen_at=now_iso,
                    last_seen_at=now_iso,
                    max_conf=det.confidence,
                    last_conf=det.confidence,
                    last_box=box,
                )
                self._candidates[td.track_id] = cand
            else:
                cand.hits += 1
                cand.last_seen_at = now_iso
                cand.last_conf = det.confidence
                cand.max_conf = max(cand.max_conf, det.confidence)
                cand.last_box = box

            if cand.hits < self.min_hits:
                continue

            # Already mapped to a hazard event via track ID? Update metadata.
            existing_id = cand.promoted_event_id or self._track_to_event.get(td.track_id)
            if existing_id and existing_id in self._events:
                state = self._events[existing_id]
                prev = state.obs
                updated = prev.model_copy(
                    update={
                        "confidence": round(cand.last_conf, 4),
                        "maxConfidence": round(max(prev.maxConfidence, cand.max_conf), 4),
                        "hitCount": prev.hitCount + 1,
                        "lastSeenAt": now_iso,
                        "box": box,
                    }
                )
                state.obs = updated
                outcome.updated.append(updated)
                continue

            # Spatial dedup when fresh GPS exists
            if fresh_gps is not None:
                spatial_match = self._find_spatial_duplicate(fresh_gps, det.class_name)
                if spatial_match is not None:
                    self._track_to_event[td.track_id] = spatial_match.obs.id
                    cand.promoted_event_id = spatial_match.obs.id
                    prev = spatial_match.obs
                    updated = prev.model_copy(
                        update={
                            "confidence": round(cand.last_conf, 4),
                            "maxConfidence": round(max(prev.maxConfidence, cand.max_conf), 4),
                            "hitCount": prev.hitCount + 1,
                            "lastSeenAt": now_iso,
                            "box": box,
                        }
                    )
                    spatial_match.obs = updated
                    outcome.updated.append(updated)
                    continue

            # Create genuine hazard observation (severity explicitly unassessed!)
            event_id = f"hz-{uuid.uuid4().hex[:12]}"
            if fresh_gps is not None:
                gps_point = GpsPoint(
                    lat=fresh_gps.lat,
                    lng=fresh_gps.lng,
                    source="associated",
                    verified=True,
                    accuracyMeters=fresh_gps.accuracyMeters,
                    observedAt=fresh_gps.observedAt,
                )
                obs = LiveHazardObservation(
                    id=event_id,
                    sessionId=self.session_id,
                    trackId=td.track_id,
                    className=det.class_name,
                    confidence=round(cand.last_conf, 4),
                    maxConfidence=round(cand.max_conf, 4),
                    hitCount=cand.hits,
                    firstSeenAt=cand.first_seen_at,
                    lastSeenAt=now_iso,
                    severity=None,
                    severityStatus="unassessed",
                    locationStatus="approximate",
                    locationAssociationMethod="camera_frame_gps_approximate",
                    gps=gps_point,
                    locationUncertaintyMeters=fresh_gps.accuracyMeters,
                    headingDeg=fresh_gps.headingDeg,
                    speedMps=fresh_gps.speedMps,
                    processingRef=self.processing_ref,
                    box=box,
                )
                self._events[event_id] = _PersistedEventState(
                    obs=obs,
                    lat=fresh_gps.lat,
                    lng=fresh_gps.lng,
                    accuracy_meters=fresh_gps.accuracyMeters,
                )
            else:
                obs = LiveHazardObservation(
                    id=event_id,
                    sessionId=self.session_id,
                    trackId=td.track_id,
                    className=det.class_name,
                    confidence=round(cand.last_conf, 4),
                    maxConfidence=round(cand.max_conf, 4),
                    hitCount=cand.hits,
                    firstSeenAt=cand.first_seen_at,
                    lastSeenAt=now_iso,
                    severity=None,
                    severityStatus="unassessed",
                    locationStatus="unmapped",
                    locationAssociationMethod="none_gps_unavailable",
                    gps=None,
                    locationUncertaintyMeters=None,
                    headingDeg=None,
                    speedMps=None,
                    processingRef=self.processing_ref,
                    box=box,
                )
                self._events[event_id] = _PersistedEventState(
                    obs=obs,
                    lat=None,
                    lng=None,
                    accuracy_meters=None,
                )

            cand.promoted_event_id = event_id
            self._track_to_event[td.track_id] = event_id
            outcome.created.append(obs)

        return outcome
