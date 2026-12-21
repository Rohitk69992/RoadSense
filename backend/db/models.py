"""SQLAlchemy ORM schema compatible with SQLite (local default) and PostgreSQL/PostGIS."""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class SessionRow(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="session")
    title: Mapped[str | None] = mapped_column(String(160), nullable=True)
    started_at: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ended_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    frames_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    frames_dropped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    detection_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processing_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    execution_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="unavailable")
    conf_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=0.25)
    save_evidence_frames: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class GpsSampleRow(Base):
    __tablename__ = "gps_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(80), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    speed_mps: Mapped[float | None] = mapped_column(Float, nullable=True)
    heading_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="receiver")
    observed_at: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    __table_args__ = (Index("ix_gps_session_time", "session_id", "observed_at"),)


class HazardEventRow(Base):
    __tablename__ = "hazard_events"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    session_id: Mapped[str | None] = mapped_column(
        String(80), ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="inference")
    source_id: Mapped[str] = mapped_column(String(80), nullable=False)
    processing_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    track_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    class_name: Mapped[str] = mapped_column(String(64), nullable=False, default="pothole")
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    max_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    hit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    first_seen_at: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    last_seen_at: Mapped[str] = mapped_column(String(64), nullable=False)
    severity_level: Mapped[str | None] = mapped_column(String(24), nullable=True)
    severity_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unassessed")
    location_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unmapped")
    location_association_method: Mapped[str] = mapped_column(
        String(64), nullable=False, default="none_gps_unavailable"
    )
    gps_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_observed_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    gps_source: Mapped[str | None] = mapped_column(String(24), nullable=True)
    gps_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    heading_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    speed_mps: Mapped[float | None] = mapped_column(Float, nullable=True)
    box_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    box_y: Mapped[float | None] = mapped_column(Float, nullable=True)
    box_w: Mapped[float | None] = mapped_column(Float, nullable=True)
    box_h: Mapped[float | None] = mapped_column(Float, nullable=True)
    offset_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    end_offset_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_path: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)

    __table_args__ = (
        Index("ix_hazard_geo", "gps_lat", "gps_lng"),
        Index("ix_hazard_session_time", "session_id", "first_seen_at"),
    )


class AlertRow(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        String(80), ForeignKey("hazard_events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[str] = mapped_column(String(80), nullable=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False, default="in-app")
    delivery: Mapped[str | None] = mapped_column(String(24), nullable=True, default="Delivered")
    acknowledged: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False, index=True)


class VideoJobRow(Base):
    __tablename__ = "video_jobs"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    progress: Mapped[float | None] = mapped_column(Float, nullable=True)
    processing_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    events_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)


class NotificationSettingRow(Base):
    __tablename__ = "notification_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    email_address: Mapped[str | None] = mapped_column(String(254), nullable=True)
    buzzer_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)
