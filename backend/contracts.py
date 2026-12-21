"""HTTP projections mirror the strict public Zod decoder. Reject unintended response fields."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Envelope(Output):
    version: Literal[1]
    asOf: datetime


class Box(Output):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)


class Track(Output):
    id: UUID
    ageFrames: int = Field(gt=0)


class Observer(Output):
    lat: float
    lng: float
    accuracyMeters: float
    observedAt: datetime
    verified: Literal[False]
    source: Literal["receiver"]


class Record(Output):
    id: UUID
    sourceId: UUID
    createdAt: datetime
    verified: Literal[True]


class Event(Record):
    source: Literal["inference"]
    at: datetime | None
    processingRef: UUID
    tripId: UUID | None
    confidence: float = Field(ge=0, le=1)
    box: Box
    tracking: Track
    observer: Observer | None = None


class Timed(Event):
    offset: float = Field(ge=0)


class Trip(Record):
    started: datetime
    source: Literal["session"]
    seconds: float
    km: float | None
    events: list[Event]


class Alert(Record):
    source: Literal["notification"]
    event: Event
    acknowledged: bool
    channel: Literal["in-app"]


class Overview(Envelope):
    events: list[Event]
    trips: list[Trip]
    alerts: list[Alert]


class Job(Envelope):
    id: UUID
    processingRef: UUID
    events: list[Timed] | None
    progress: float | None
    status: Literal["queued", "running", "complete", "cancelled", "failed"]


class Prediction(Output):
    id: UUID
    tracking: Track
    label: Literal["pothole"]
    box: Box
    confidence: float = Field(ge=0, le=1)


class Position(Output):
    id: UUID
    lat: float
    lng: float
    accuracy: float
    observed: datetime


class Frame(Output):
    frame: UUID
    seq: int
    source: UUID
    processingRef: UUID
    at: datetime
    width: int
    height: int
    ms: float
    detections: list[Prediction]
    observer: Position | None
    alert: UUID | None


class Identity(Output):
    email: str
    workspace: Literal["/private"] | None
    smtp: bool
