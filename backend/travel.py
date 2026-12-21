import io
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from PIL import Image, UnidentifiedImageError
from pydantic import AwareDatetime, Field

from contracts import Frame
from core import Input, User, audit, cfg, current, fail, now, pool, rate
from records import base, distance, event, record
from vision import deployed, runtime

routes = APIRouter(prefix="/api/v1")


class Fix(Input):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy: float = Field(gt=0, le=100000)
    observed: AwareDatetime


def fresh(stamp, seconds):
    if not -1 <= (now() - stamp).total_seconds() <= seconds:
        fail(409, "Stale timestamp")


@routes.post("/trips")
def begin(user: User = Depends(current)):
    with pool.connection() as c:
        return c.execute(
            "insert into trips(uid) values(%s) on conflict(uid) where ended is null do update set uid=excluded.uid returning id,started",
            (user.id,),
        ).fetchone()


@routes.get("/trips/active")
def active(user: User = Depends(current)):
    with pool.connection() as c:
        return c.execute(
            "select id,started from trips where uid=%s and ended is null", (user.id,)
        ).fetchone()


@routes.post("/trips/{tid}/end", status_code=204)
def end(tid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        if not c.execute(
            "update trips set ended=coalesce(ended,now()) where uid=%s and id=%s", (user.id, tid)
        ).rowcount:
            fail(404, "Trip unavailable")
        c.execute("update sources set stopped=now() where trip=%s and stopped is null", (tid,))


@routes.delete("/trips/{tid}", status_code=204)
def remove(tid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        if not c.execute("delete from trips where uid=%s and id=%s", (user.id, tid)).rowcount:
            fail(404, "Trip unavailable")
        audit(c, user.id, "trip deleted")


@routes.post("/live")
def start(user: User = Depends(current)):
    rate("camera" + str(user.id), 10)
    with pool.connection() as c:
        model = deployed(c)
        if not runtime.ready(model):
            fail(503, "Detection unavailable")
        c.execute("select pg_advisory_xact_lock(hashtext('live'))")
        c.execute(
            "update sources set stopped=now() where kind='live' and stopped is null and touched<now()-interval '30 seconds'"
        )
        if (
            c.execute(
                "select count(*) n from sources where kind='live' and stopped is null and uid<>%s",
                (user.id,),
            ).fetchall()[0]["n"]
            >= cfg.live_limit
        ):
            fail(429, "Camera capacity reached")
        t = c.execute(
            "select id from trips where uid=%s and ended is null for update", (user.id,)
        ).fetchone()
        c.execute(
            "update sources set stopped=now() where uid=%s and kind='live' and stopped is null",
            (user.id,),
        )
        r = c.execute(
            "insert into sources(uid,trip,kind,model) values(%s,%s,'live',%s) returning id",
            (user.id, t["id"] if t else None, model["id"]),
        ).fetchone()
        if r is None:
            fail(503, "No camera session")
        audit(c, user.id, "camera opened")
        return dict(**r, fps=cfg.sample_fps, maxAge=cfg.age)


def live(c, sid, user):
    row = c.execute(
        """select * from sources where id=%s and uid=%s and kind='live' and stopped is null and touched>now()-interval '30 seconds' for update""",
        (sid, user.id),
    ).fetchone()
    if not row:
        fail(404, "Camera session expired")
    return row


@routes.delete("/live/{sid}", status_code=204)
def stop(sid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        c.execute(
            "update sources set stopped=now(),consent=false where id=%s and uid=%s and kind='live'",
            (sid, user.id),
        )


@routes.post("/live/{sid}/location", status_code=204)
def location(sid: UUID, data: Fix, user: User = Depends(current)):
    rate("fix" + str(user.id), 40)
    fresh(data.observed, cfg.sample_age)
    with pool.connection() as c:
        s = live(c, sid, user)
        if not s["consent"]:
            fail(403, "Enable location first")
        prev = c.execute(
            "select * from samples where source=%s order by observed desc limit 1", (sid,)
        ).fetchone()
        if prev and data.observed <= prev["observed"]:
            return
        c.execute(
            "insert into samples(source,lat,lng,accuracy,observed) values(%s,%s,%s,%s,%s)",
            (sid, data.lat, data.lng, data.accuracy, data.observed),
        )
        if prev and s["trip"]:
            elapsed = (data.observed - prev["observed"]).total_seconds()
            metres = distance(data.model_dump(), prev)
            if elapsed <= 30 and metres <= elapsed * 60 and max(data.accuracy, prev["accuracy"]) <= 50:
                c.execute(
                    "update trips set distance=coalesce(distance,0)+%s where id=%s", (metres, s["trip"])
                )


@routes.put("/live/{sid}/location", status_code=204)
def consent(sid: UUID, enabled: bool, user: User = Depends(current)):
    with pool.connection() as c:
        live(c, sid, user)
        c.execute("update sources set consent=%s where id=%s", (enabled, sid))
        audit(c, user.id, "location enabled" if enabled else "location disabled")


@routes.post("/live/{sid}/frame", response_model=Frame)
async def receive(
    sid: UUID,
    req: Request,
    stamp: AwareDatetime,
    seq: int = Query(ge=0, lt=2**31),
    user: User = Depends(current),
):
    from starlette.concurrency import run_in_threadpool

    if req.headers.get("content-type") != "image/jpeg":
        fail(415, "JPEG required")
    return await run_in_threadpool(process, sid, user, seq, stamp, await req.body())


def process(sid, user, seq, stamp, raw):
    fresh(stamp, cfg.age)
    with pool.connection() as c:
        s = live(c, sid, user)
        if s["seq"] >= seq:
            fail(409, "Duplicate frame")
        row = c.execute("select * from models where id=%s", (s["model"],)).fetchone()
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG"]) as frame:
            if max(frame.size) > 1920 or min(frame.size) < 32:
                fail(422, "Invalid dimensions")
            image = frame.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        fail(422, "Invalid frame")
    hits, ms = runtime.infer(row, image)
    fresh(stamp, cfg.age)
    with pool.connection() as c:
        s = live(c, sid, user)
        if s["seq"] >= seq:
            fail(409, "Stale frame")
        c.execute("update sources set seq=%s,touched=now() where id=%s", (seq, sid))
        return record(c, s, seq, image, hits, ms, stamp=stamp)


class Bounds(Input):
    center: Fix
    meters: int = Field(ge=1, le=50000)
    west: float = Field(ge=-180, le=180)
    east: float = Field(ge=-180, le=180)
    north: float = Field(ge=-90, le=90)
    south: float = Field(ge=-90, le=90)


@routes.post("/maps/nearby")
def nearby(b: Bounds, user: User = Depends(current)):
    if b.east < b.west or b.north < b.south:
        fail(422, "Split viewport at date line")
    with pool.connection() as c:
        query = base + " where s.uid=%s and point(g.lng,g.lat) <@ box(point(%s,%s),point(%s,%s))"
        args = [user.id, b.west, b.south, b.east, b.north]
        if c.execute(
            "select 1 from pg_attribute where attrelid='samples'::regclass and attname='geo'"
        ).fetchone():
            query += " and ST_DWithin(g.geo,ST_SetSRID(ST_MakePoint(%s,%s),4326)::geography,%s)"
            args.extend([b.center.lng, b.center.lat, b.meters])
        rows = c.execute(
            "select distinct on(tid) * from (" + query + ") r order by tid,created desc limit 501", args
        ).fetchall()
        items = [dict(event(r), observerDistance=distance(b.center.model_dump(), r)) for r in rows[:500]]
        return dict(
            truncated=len(rows) > 500,
            observations=sorted(
                [e for e in items if e["observerDistance"] <= b.meters],
                key=lambda e: e["observerDistance"],
            ),
        )
