-- RoadSense PostgreSQL + PostGIS migration path
-- Requires PostgreSQL 14+ with PostGIS extension installed on the target server.
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS sessions (
    id VARCHAR(80) PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    source VARCHAR(24) NOT NULL DEFAULT 'session',
    title VARCHAR(160),
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    duration_seconds DOUBLE PRECISION,
    distance_km DOUBLE PRECISION,
    frames_processed INTEGER NOT NULL DEFAULT 0,
    frames_dropped INTEGER NOT NULL DEFAULT 0,
    detection_count INTEGER NOT NULL DEFAULT 0,
    processing_ref VARCHAR(80),
    execution_mode VARCHAR(24) NOT NULL DEFAULT 'unavailable',
    conf_threshold DOUBLE PRECISION NOT NULL DEFAULT 0.25,
    save_evidence_frames BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS gps_samples (
    id BIGSERIAL PRIMARY KEY,
    session_id VARCHAR(80) NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    geom GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography
    ) STORED,
    accuracy_meters DOUBLE PRECISION,
    speed_mps DOUBLE PRECISION,
    heading_deg DOUBLE PRECISION,
    source VARCHAR(24) NOT NULL DEFAULT 'receiver',
    observed_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_gps_samples_geom ON gps_samples USING GIST (geom);
CREATE INDEX IF NOT EXISTS ix_gps_samples_session_time ON gps_samples (session_id, observed_at);

CREATE TABLE IF NOT EXISTS hazard_events (
    id VARCHAR(80) PRIMARY KEY,
    session_id VARCHAR(80) REFERENCES sessions(id) ON DELETE SET NULL,
    source VARCHAR(24) NOT NULL DEFAULT 'inference',
    source_id VARCHAR(80) NOT NULL,
    processing_ref VARCHAR(80) NOT NULL,
    track_id VARCHAR(80),
    class_name VARCHAR(64) NOT NULL DEFAULT 'pothole',
    confidence DOUBLE PRECISION NOT NULL,
    max_confidence DOUBLE PRECISION NOT NULL,
    hit_count INTEGER NOT NULL DEFAULT 1,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    severity_level VARCHAR(24),
    severity_status VARCHAR(24) NOT NULL DEFAULT 'unassessed',
    location_status VARCHAR(24) NOT NULL DEFAULT 'unmapped',
    location_association_method VARCHAR(64) NOT NULL DEFAULT 'none_gps_unavailable',
    gps_lat DOUBLE PRECISION,
    gps_lng DOUBLE PRECISION,
    geom GEOGRAPHY(POINT, 4326),
    gps_accuracy_meters DOUBLE PRECISION,
    gps_observed_at TIMESTAMPTZ,
    gps_source VARCHAR(24),
    gps_verified BOOLEAN NOT NULL DEFAULT FALSE,
    heading_deg DOUBLE PRECISION,
    speed_mps DOUBLE PRECISION,
    box_x DOUBLE PRECISION,
    box_y DOUBLE PRECISION,
    box_w DOUBLE PRECISION,
    box_h DOUBLE PRECISION,
    offset_sec DOUBLE PRECISION,
    end_offset_sec DOUBLE PRECISION,
    evidence_path VARCHAR(256),
    created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_hazard_events_geom ON hazard_events USING GIST (geom);
