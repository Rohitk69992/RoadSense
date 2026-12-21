"""Strict, versioned public API schemas matching frontend/src/domain/contracts.ts.

SECURITY RULE: All public models use extra='forbid' and omit internal model names,
experiment IDs, checkpoint paths, hardware telemetry, and stack traces.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

ID_PATTERN = r"^[a-zA-Z0-9_-]{1,80}$"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Envelope(StrictModel):
    version: Literal[1] = 1
    asOf: str = Field(default_factory=utc_now_iso)


class GpsPoint(StrictModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    source: Literal["metadata", "receiver", "associated"]
    verified: bool
    accuracyMeters: float | None = Field(default=None, ge=0.0)
    observedAt: str | None = None


class BoundingBox(StrictModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    w: float = Field(gt=0.0, le=1.0)
    h: float = Field(gt=0.0, le=1.0)

    @model_validator(mode="after")
    def _within_unit_square(self) -> "BoundingBox":
        if self.x + self.w > 1.0 + 1e-6 or self.y + self.h > 1.0 + 1e-6:
            raise ValueError("Bounding box exceeds normalized frame bounds")
        return self


class TrackingInfo(StrictModel):
    id: str = Field(pattern=ID_PATTERN)
    ageFrames: int | None = Field(default=None, ge=1)


class DepthInfo(StrictModel):
    meters: float = Field(ge=0.0)
    calibration: Literal["validated", "unvalidated", "unknown"]
    calibrationId: str | None = Field(default=None, pattern=ID_PATTERN)

    @model_validator(mode="after")
    def _validated_needs_id(self) -> "DepthInfo":
        if self.calibration == "validated" and not self.calibrationId:
            raise ValueError("Validated depth requires calibrationId")
        return self


class RiskInfo(StrictModel):
    level: Literal["High", "Medium", "Low"]
    reason: str | None = Field(default=None, min_length=1, max_length=160)


class DetectionEvent(StrictModel):
    id: str = Field(pattern=ID_PATTERN)
    sourceId: str = Field(pattern=ID_PATTERN)
    createdAt: str
    verified: Literal[True] = True
    source: Literal["inference", "review"]
    processingRef: str | None = Field(default=None, pattern=ID_PATTERN)
    tripId: str | None = Field(default=None, pattern=ID_PATTERN)
    at: str | None = None
    location: str | None = Field(default=None, min_length=1, max_length=160)
    gps: GpsPoint | None = None
    box: BoundingBox | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    tracking: TrackingInfo | None = None
    depth: DepthInfo | None = None
    risk: RiskInfo | None = None

    @model_validator(mode="after")
    def _inference_needs_ref(self) -> "DetectionEvent":
        if self.source == "inference" and not self.processingRef:
            raise ValueError("Inference event requires opaque processingRef")
        return self


class JobDetectionEvent(DetectionEvent):
    offset: float = Field(ge=0.0)
    endOffset: float | None = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def _offset_order(self) -> "JobDetectionEvent":
        if self.endOffset is not None and self.endOffset <= self.offset:
            raise ValueError("endOffset must be greater than offset")
        return self


class TripRecord(StrictModel):
    id: str = Field(pattern=ID_PATTERN)
    sourceId: str = Field(pattern=ID_PATTERN)
    createdAt: str
    verified: Literal[True] = True
    source: Literal["session", "import"]
    title: str | None = Field(default=None, min_length=1, max_length=160)
    started: str | None = None
    seconds: float | None = Field(default=None, ge=0.0)
    km: float | None = Field(default=None, ge=0.0)
    events: list[DetectionEvent] | None = Field(default=None, max_length=500)


class AlertRecord(StrictModel):
    id: str = Field(pattern=ID_PATTERN)
    sourceId: str = Field(pattern=ID_PATTERN)
    createdAt: str
    verified: Literal[True] = True
    source: Literal["notification"] = "notification"
    event: DetectionEvent
    acknowledged: bool | None
    delivery: Literal["Off", "Queued", "Failed", "Delivered"] | None = None
    channel: Literal["email", "buzzer", "in-app"]


class OverviewResponse(Envelope):
    events: list[DetectionEvent] | None = Field(default=None, max_length=500)
    trips: list[TripRecord] | None = Field(default=None, max_length=100)
    alerts: list[AlertRecord] | None = Field(default=None, max_length=500)


class HealthCapabilities(StrictModel):
    video: bool
    notifications: bool
    acknowledgement: bool


class HealthResponse(Envelope):
    status: Literal["online", "degraded"]
    processingRef: str | None = Field(default=None, pattern=ID_PATTERN)
    capabilities: HealthCapabilities


class NotificationSettings(StrictModel):
    emailConfigured: bool
    buzzer: bool


class NotificationChange(StrictModel):
    address: EmailStr | None = Field(default=None, max_length=254)
    buzzer: bool | None = None


class SettingsResponse(Envelope):
    notifications: NotificationSettings | None


class SettingsReceipt(SettingsResponse):
    applied: Literal[True] = True
    changed: list[Literal["address", "buzzer"]] = Field(min_length=1)


class JobResponse(Envelope):
    id: str = Field(pattern=ID_PATTERN)
    status: Literal["queued", "running", "complete", "failed", "cancelled"]
    progress: float | None = Field(default=None, ge=0.0, le=1.0)
    processingRef: str | None = Field(default=None, pattern=ID_PATTERN)
    events: list[JobDetectionEvent] | None = Field(default=None, max_length=500)


# --- Live Detection public schemas (architecture-neutral, zero internal leak) ---

class LiveRuntimeCapabilities(StrictModel):
    """Public capability descriptor without exposing model names or checkpoint paths."""

    liveStream: bool
    tracking: bool
    database: Literal["sqlite", "postgresql", "unavailable"]
    executionMode: Literal["cpu", "gpu", "unavailable"]
    processingRef: str | None = Field(default=None, pattern=ID_PATTERN)
    trackerMethod: str | None = None
    statusReason: str | None = None
    inputSizePx: int | None = Field(default=None, ge=32, le=4096)


class LiveStatusResponse(Envelope):
    status: Literal["ready", "unavailable", "degraded"]
    runtime: LiveRuntimeCapabilities


class LiveSessionCreate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    confThreshold: float = Field(default=0.25, ge=0.05, le=0.95)
    saveEvidenceFrames: bool = False


class LiveSessionSummary(StrictModel):
    id: str = Field(pattern=ID_PATTERN)
    status: Literal["active", "ended"]
    title: str | None = None
    startedAt: str
    endedAt: str | None = None
    durationSeconds: float | None = Field(default=None, ge=0.0)
    distanceKm: float | None = Field(default=None, ge=0.0)
    framesProcessed: int = Field(ge=0)
    framesDropped: int = Field(ge=0)
    detectionCount: int = Field(ge=0)
    hazardEventCount: int = Field(ge=0)
    gpsSamplesCount: int = Field(ge=0)
    processingRef: str | None = Field(default=None, pattern=ID_PATTERN)
    executionMode: Literal["cpu", "gpu", "unavailable"]


class LiveSessionResponse(Envelope):
    session: LiveSessionSummary


class LiveGpsSampleIn(StrictModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    accuracyMeters: float | None = Field(default=None, ge=0.0)
    speedMps: float | None = Field(default=None, ge=0.0)
    headingDeg: float | None = Field(default=None, ge=0.0, le=360.0)
    observedAt: str
    source: Literal["receiver", "metadata"] = "receiver"

    @field_validator("observedAt")
    @classmethod
    def _parse_iso(cls, v: str) -> str:
        dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            raise ValueError("observedAt must include timezone offset")
        return dt.isoformat()


class LiveRoutePoint(StrictModel):
    lat: float
    lng: float
    accuracyMeters: float | None = None
    speedMps: float | None = None
    headingDeg: float | None = None
    observedAt: str


class LiveHazardObservation(StrictModel):
    id: str = Field(pattern=ID_PATTERN)
    sessionId: str = Field(pattern=ID_PATTERN)
    trackId: str | None = Field(default=None, pattern=ID_PATTERN)
    className: str = Field(min_length=1, max_length=64)
    confidence: float = Field(ge=0.0, le=1.0)
    maxConfidence: float = Field(ge=0.0, le=1.0)
    hitCount: int = Field(ge=1)
    firstSeenAt: str
    lastSeenAt: str
    severity: None = None  # Explicit: unassessed until a validated risk engine exists
    severityStatus: Literal["unassessed"] = "unassessed"
    locationStatus: Literal["approximate", "unmapped"]
    locationAssociationMethod: Literal["camera_frame_gps_approximate", "none_gps_unavailable"]
    gps: GpsPoint | None = None
    locationUncertaintyMeters: float | None = Field(default=None, ge=0.0)
    headingDeg: float | None = Field(default=None, ge=0.0, le=360.0)
    speedMps: float | None = Field(default=None, ge=0.0)
    processingRef: str = Field(pattern=ID_PATTERN)
    box: BoundingBox | None = None


class LiveSessionDetailResponse(Envelope):
    session: LiveSessionSummary
    route: list[LiveRoutePoint]
    hazards: list[LiveHazardObservation]


class LiveDetectionFrameItem(StrictModel):
    box: BoundingBox
    confidence: float = Field(ge=0.0, le=1.0)
    classId: int = Field(ge=0)
    className: str = Field(min_length=1, max_length=64)
    trackId: str | None = Field(default=None, pattern=ID_PATTERN)
    trackAgeFrames: int | None = Field(default=None, ge=1)


class LiveFrameResult(StrictModel):
    """Versioned real-time WebSocket inference result (zero internal model leakage)."""

    version: Literal[1] = 1
    type: Literal["result"] = "result"
    sessionId: str = Field(pattern=ID_PATTERN)
    frameId: int = Field(ge=0)
    frameTimestampMs: int = Field(ge=0)
    processedAt: str
    processingRef: str = Field(pattern=ID_PATTERN)
    executionMode: Literal["cpu", "gpu"]
    sourceWidth: int = Field(gt=0)
    sourceHeight: int = Field(gt=0)
    inferenceMs: float = Field(ge=0.0)
    latencyMs: float = Field(ge=0.0)
    droppedFramesTotal: int = Field(ge=0)
    trackerActive: bool
    detections: list[LiveDetectionFrameItem]
    newHazardEvents: list[LiveHazardObservation] = Field(default_factory=list)
    updatedHazardEvents: list[LiveHazardObservation] = Field(default_factory=list)
    gpsStatus: Literal["fresh", "stale", "unavailable"]


class LiveErrorFrame(StrictModel):
    version: Literal[1] = 1
    type: Literal["error"] = "error"
    code: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=240)
    frameId: int | None = None
