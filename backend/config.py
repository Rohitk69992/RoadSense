"""Environment-driven backend configuration with safe local defaults."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

WORKTREE_ROOT = Path(__file__).resolve().parent.parent


def _csv_env(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def _bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings loaded from ROADSENSE_* environment variables."""

    app_name: str = "RoadSense API"
    api_prefix: str = "/api/v1"
    host: str = field(default_factory=lambda: os.getenv("ROADSENSE_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("ROADSENSE_PORT", "8000")))

    # Strict CORS allowlist (never wildcard in production or with credentials)
    allowed_origins: tuple[str, ...] = field(
        default_factory=lambda: _csv_env(
            "ROADSENSE_ALLOWED_ORIGINS",
            (
                "http://127.0.0.1:5173",
                "http://localhost:5173",
                "http://127.0.0.1:4173",
                "http://localhost:4173",
                "http://127.0.0.1:5182",
                "http://localhost:5182",
                "http://127.0.0.1:4182",
                "http://localhost:4182",
            ),
        )
    )

    # Database: SQLite WAL under .local/ by default; PostgreSQL/PostGIS supported via URL.
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "ROADSENSE_DATABASE_URL",
            f"sqlite:///{(WORKTREE_ROOT / '.local' / 'roadsense.sqlite3').as_posix()}",
        )
    )

    # Read-only ML checkpoint location (never modified by backend)
    ml_artifacts_root: Path = field(
        default_factory=lambda: Path(
            os.getenv("ROADSENSE_ML_ARTIFACTS_ROOT", r"C:\final_year_project\artifacts")
        )
    )
    default_checkpoint_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "ROADSENSE_YOLO11N_WEIGHTS",
                r"C:\final_year_project\artifacts\checkpoints\EXP-001-LOCAL-CONT\best.pt",
            )
        )
    )
    default_checkpoint_meta_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "ROADSENSE_YOLO11N_META",
                r"C:\final_year_project\artifacts\checkpoints\EXP-001-LOCAL-CONT\best.meta.json",
            )
        )
    )
    default_eval_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "ROADSENSE_YOLO11N_EVAL",
                r"C:\final_year_project\artifacts\evaluation\EXP-001-LOCAL-CONT\common_eval_val.json",
            )
        )
    )
    default_registry_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "ROADSENSE_REGISTRY_JSON",
                r"C:\final_year_project\artifacts\experiments\registry.json",
            )
        )
    )

    # Inference runtime settings
    inference_device: str = field(
        default_factory=lambda: os.getenv("ROADSENSE_INFERENCE_DEVICE", "auto").lower()
    )
    allow_cpu_fallback: bool = field(
        default_factory=lambda: _bool_env("ROADSENSE_ALLOW_CPU_FALLBACK", True)
    )
    min_free_vram_mib: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_MIN_FREE_VRAM_MIB", "1400"))
    )
    inference_imgsz: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_INFERENCE_IMGSZ", "640"))
    )
    default_conf_threshold: float = field(
        default_factory=lambda: float(os.getenv("ROADSENSE_DEFAULT_CONF", "0.25"))
    )
    autoload_model: bool = field(
        default_factory=lambda: _bool_env("ROADSENSE_AUTOLOAD_MODEL", True)
    )

    # Real-time transport & payload safety limits
    max_ws_frame_bytes: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_MAX_WS_FRAME_BYTES", str(2 * 1024 * 1024)))
    )
    max_ws_text_bytes: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_MAX_WS_TEXT_BYTES", str(16 * 1024)))
    )
    max_video_upload_bytes: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_MAX_VIDEO_BYTES", str(500 * 1024 * 1024)))
    )
    max_image_dim: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_MAX_IMAGE_DIM", "4096"))
    )
    ws_queue_maxsize: int = 1
    ws_min_frame_interval_ms: float = field(
        default_factory=lambda: float(os.getenv("ROADSENSE_WS_MIN_INTERVAL_MS", "50"))
    )
    rate_limit_requests_per_min: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_RATE_LIMIT_RPM", "180"))
    )
    max_concurrent_ws_sessions: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_MAX_WS_SESSIONS", "4"))
    )

    # Event engine & geospatial policy
    event_min_hits: int = field(
        default_factory=lambda: int(os.getenv("ROADSENSE_EVENT_MIN_HITS", "2"))
    )
    event_min_conf: float = field(
        default_factory=lambda: float(os.getenv("ROADSENSE_EVENT_MIN_CONF", "0.25"))
    )
    event_spatial_dedup_meters: float = field(
        default_factory=lambda: float(os.getenv("ROADSENSE_EVENT_DEDUP_METERS", "12.0"))
    )
    gps_max_age_sec: float = field(
        default_factory=lambda: float(os.getenv("ROADSENSE_GPS_MAX_AGE_SEC", "15.0"))
    )

    # Retention controls: raw video is NOT persisted by default
    persist_raw_video: bool = field(
        default_factory=lambda: _bool_env("ROADSENSE_PERSIST_RAW_VIDEO", False)
    )
    persist_evidence_frames: bool = field(
        default_factory=lambda: _bool_env("ROADSENSE_PERSIST_EVIDENCE_FRAMES", False)
    )
    temp_upload_dir: Path = field(
        default_factory=lambda: WORKTREE_ROOT / ".local" / "uploads"
    )

    # Optional private owner API gate (disabled by default — fail closed)
    owner_api_enabled: bool = field(
        default_factory=lambda: _bool_env("ROADSENSE_OWNER_API_ENABLED", False)
    )
    owner_api_token_env: str = "ROADSENSE_OWNER_API_TOKEN"

    # Notification channels (external SMTP/buzzer intentionally unconfigured unless set)
    smtp_configured: bool = field(
        default_factory=lambda: bool(os.getenv("ROADSENSE_SMTP_HOST", "").strip())
    )

    # Opaque caller-scoped public processing reference seed (rotates on incompatible change)
    public_processing_salt: str = field(
        default_factory=lambda: os.getenv("ROADSENSE_PROCESSING_SALT", "roadsense-v1-public")
    )

    def owner_token(self) -> str | None:
        token = os.getenv(self.owner_api_token_env, "").strip()
        return token if len(token) >= 24 else None


def get_settings() -> Settings:
    return Settings()
