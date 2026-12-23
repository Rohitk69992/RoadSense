import os
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, UploadFile
from fastapi.responses import FileResponse

from contracts import Job
from core import User, cfg, current, envelope, fail, pool, rate
from records import events
from vision import deployed, runtime

routes = APIRouter(prefix="/api/v1/jobs")


def file(sid, suffix):
    return cfg.storage / "media" / (str(UUID(str(sid))) + "." + suffix)


def worker_ready(c, model):
    return bool(
        model
        and c.execute(
            "select 1 from workers where touched>now()-interval '30 seconds' and model=%s",
            (model["id"],),
        ).fetchone()
    )


def owned(c, user, sid):
    row = c.execute(
        "select j.*,s.model from jobs j join sources s on j.id=s.id where j.id=%s and s.uid=%s",
        (sid, user.id),
    ).fetchone()
    if not row:
        fail(404, "Job unavailable")
    return row


@routes.get("/{sid}", response_model=Job)
def status(sid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        j = owned(c, user, sid)
        items = events(c, user.id, sid) if j["status"] == "complete" else None
        return envelope(
            id=sid, status=j["status"], progress=j["progress"], processingRef=j["model"], events=items
        )


@routes.post("", status_code=202, response_model=Job)
def submit(
    video: UploadFile, user: User = Depends(current), idempotency_key: UUID | None = Header(None)
):
    rate("upload" + str(user.id), 5, 300)
    head = video.file.read(16)
    if not (
        video.content_type == "video/mp4"
        and head[4:8] == b"ftyp"
        or video.content_type == "video/webm"
        and head.startswith(b"\x1aE\xdf\xa3")
    ):
        fail(415, "Expected MP4 or WebM")
    if not video.size or video.size > cfg.upload_mb * 1024**2:
        fail(413, "Clip too large")
    sid = uuid4()
    target = file(sid, "input")
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with pool.connection() as c:
            c.execute("select id from accounts where id=%s for update", (user.id,))
            if idempotency_key:
                existing = c.execute(
                    "select id from sources where uid=%s and request_key=%s", (user.id, idempotency_key)
                ).fetchone()
                if existing:
                    return status(existing["id"], user)
            model = deployed(c)
            if not worker_ready(c, model) or not runtime.ready(model):
                fail(503, "Processing unavailable")
            if (
                c.execute(
                    "select count(*) n from jobs j join sources s on j.id=s.id where s.uid=%s and j.status in ('queued','running')",
                    (user.id,),
                ).fetchall()[0]["n"]
                >= 2
            ):
                fail(429, "Finish pending jobs first")
            max_bytes = cfg.upload_mb * 1024**2
            written = len(head)
            with target.open("xb") as f:
                f.write(head)
                while block := video.file.read(65536):
                    written += len(block)
                    if written > max_bytes:
                        fail(413, "Clip too large")
                    f.write(block)
                f.flush()
                os.fsync(f.fileno())
            c.execute(
                "insert into sources(id,uid,kind,model,request_key) values(%s,%s,'video',%s,%s)",
                (sid, user.id, model["id"], idempotency_key),
            )
            c.execute("insert into jobs(id) values(%s)", (sid,))
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return status(sid, user)


@routes.delete("/{sid}", status_code=204)
def cancel(sid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        owned(c, user, sid)
        c.execute(
            "update jobs set status='cancelled',lease=null where id=%s and status in ('queued','running')",
            (sid,),
        )


@routes.get("/{sid}/download")
def download(sid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        j = owned(c, user, sid)
        if j["status"] != "complete":
            fail(409, "Result unavailable")
        path = file(j["lease"], "mp4")
        if not path.is_file():
            fail(410, "Result expired")
        return FileResponse(path, media_type="video/mp4", filename="annotated.mp4")
