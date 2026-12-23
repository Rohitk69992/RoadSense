import datetime as dt
import hashlib
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import HTTPException, Request
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RS_", env_file=".local/dev.env", extra="ignore", hide_input_in_errors=True
    )
    db: SecretStr
    origin: str
    storage: Path = Path(".local")
    dist: Path = Path("../frontend/dist")
    threshold: float = Field(0.25, gt=0, lt=1)
    nms: float = Field(0.45, gt=0, lt=1)
    association: float = Field(0.3, gt=0, lt=1)
    persistence: int = Field(3, ge=2)
    cooldown: int = Field(15, ge=1)
    age: float = Field(3, gt=0, le=10)
    sample_age: int = Field(10, gt=0, le=60)
    upload_mb: int = Field(64, ge=1, le=256)
    video_seconds: int = Field(300, ge=1, le=1800)
    sample_fps: int = Field(5, ge=1, le=15)
    retention_days: int = Field(30, gt=0)
    media_hours: int = Field(24, gt=0)
    session_hours: int = Field(12, ge=1, le=48)
    registration: bool = True
    live_limit: int = Field(3, gt=0, le=16)
    smtp_host: str | None = None
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_port: int = Field(465, ge=1, le=65535)
    gpu: bool = False

    @model_validator(mode="after")
    def validate_origin(self):
        url = urlsplit(self.origin)
        if (
            not url.hostname
            or url.username
            or self.origin != f"{url.scheme}://{url.netloc}"
            or not (
                url.scheme == "https"
                or url.scheme == "http"
                and url.hostname in ("localhost", "127.0.0.1")
            )
        ):
            raise ValueError("Expected HTTPS origin or local loopback")
        return self

    @property
    def email(self):
        return bool(
            self.smtp_host and self.smtp_user and self.smtp_password and self.origin.startswith("https:")
        )


cfg = Settings()
pool: ConnectionPool[Connection[dict[str, Any]]] = ConnectionPool(
    cfg.db.get_secret_value(),
    min_size=1,
    max_size=8,
    max_waiting=16,
    timeout=4,
    open=False,
    kwargs={
        "row_factory": dict_row,
        "connect_timeout": 3,
        "options": "-c timezone=UTC -c statement_timeout=8000 -c lock_timeout=3000",
    },
)


def now():
    return dt.datetime.now(dt.UTC)


def envelope(**kwargs):
    return dict(version=1, asOf=now(), **kwargs)


def digest(value: str):
    return hashlib.sha256(value.encode()).hexdigest()


def fail(status: int, message: str) -> NoReturn:
    raise HTTPException(status, message)


def audit(c, uid, event):
    c.execute("insert into audit(uid,action) values(%s,%s)", (uid, event))


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=False)


class User(BaseModel):
    id: UUID
    email: str
    owner: bool
    sid: UUID
    buzzer: bool
    mail: bool


def current(request: Request) -> User:
    with pool.connection() as c:
        row = c.execute(
            "select a.id,email,owner,s.id sid,buzzer,mail from accounts a join sessions s on a.id=s.uid where digest=%s and expires>now()",
            (digest(request.cookies.get("rs", "")),),
        ).fetchone()
    if not row:
        fail(401, "Sign in required")
    return User.model_validate(row)


def owner(request: Request) -> User:
    u = current(request)
    if not u.owner:
        fail(403, "Restricted")
    return u


def rate(key, maximum, window=60):
    with pool.connection() as c:
        row = c.execute(
            """insert into limits values(%s,1,now()+%s*interval '1 second') on conflict(bucket) do update set
         hits=case when limits.expires<=now() then 1 else limits.hits+1 end,
         expires=case when limits.expires<=now() then excluded.expires else limits.expires end returning hits""",
            (digest(key), window),
        ).fetchone()
    if row is None:
        fail(503, "Rate check unavailable")
    if row["hits"] > maximum:
        fail(429, "Rate limit exceeded")
