-- RoadSense SQLite WAL initial schema (matches SQLAlchemy ORM)
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'session',
    title TEXT,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    duration_seconds REAL,
    distance_km REAL,
    frames_processed INTEGER NOT NULL DEFAULT 0,
    frames_dropped INTEGER NOT NULL DEFAULT 0,
    detection_count INTEGER NOT NULL DEFAULT 0,
    processing_ref TEXT,
    execution_mode TEXT NOT NULL DEFAULT 'unavailable',
    conf_threshold REAL NOT NULL DEFAULT 0.25,
    save_evidence_frames INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_sessions_status ON sessions(status);
CREATE INDEX IF NOT EXISTS ix_sessions_started ON sessions(started_at);

CREATE TABLE IF NOT EXISTS gps_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    accuracy_meters REAL,
    speed_mps REAL,
    heading_deg REAL,
    source TEXT NOT NULL DEFAULT 'receiver',
    observed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_gps_session_time ON gps_samples(session_id, observed_at);

CREATE TABLE IF NOT EXISTS hazard_events (
    id TEXT PRIMARY KEY,
    session_id TEXT REFERENCES sessions(id) ON DELETE SET NULL,
    source TEXT NOT NULL DEFAULT 'inference',
    source_id TEXT NOT NULL,
    processing_ref TEXT NOT NULL,
    track_id TEXT,
    class_name TEXT NOT NULL DEFAULT 'pothole',
    confidence REAL NOT NULL,
    max_confidence REAL NOT NULL,
    hit_count INTEGER NOT NULL DEFAULT 1,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    severity_level TEXT,
    severity_status TEXT NOT NULL DEFAULT 'unassessed',
    location_status TEXT NOT NULL DEFAULT 'unmapped',
    location_association_method TEXT NOT NULL DEFAULT 'none_gps_unavailable',
    gps_lat REAL,
    gps_lng REAL,
    gps_accuracy_meters REAL,
    gps_observed_at TEXT,
    gps_source TEXT,
    gps_verified INTEGER NOT NULL DEFAULT 0,
    heading_deg REAL,
    speed_mps REAL,
    box_x REAL,
    box_y REAL,
    box_w REAL,
    box_h REAL,
    offset_sec REAL,
    end_offset_sec REAL,
    evidence_path TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_hazard_geo ON hazard_events(gps_lat, gps_lng);
CREATE INDEX IF NOT EXISTS ix_hazard_session_time ON hazard_events(session_id, first_seen_at);

CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES hazard_events(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'in-app',
    delivery TEXT,
    acknowledged INTEGER,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS video_jobs (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    progress REAL,
    processing_ref TEXT,
    events_json TEXT,
    error_code TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_settings (
    id INTEGER PRIMARY KEY,
    email_address TEXT,
    buzzer_enabled INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
