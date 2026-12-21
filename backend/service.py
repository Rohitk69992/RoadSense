from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, EmailStr

from contracts import Overview
from core import Input, User, cfg, current, envelope, fail, pool
from media import worker_ready
from records import alerts, events, history
from vision import deployed, runtime

routes = APIRouter(prefix="/api/v1")


class Capabilities(BaseModel):
    video: bool
    notifications: bool
    acknowledgement: bool


class Health(BaseModel):
    version: Literal[1]
    asOf: datetime
    status: Literal["online", "degraded"]
    processingRef: UUID | None
    capabilities: Capabilities


def health():
    with pool.connection() as c:
        m = deployed(c)
        available = runtime.ready(m)
        video = available and worker_ready(c, m)
        return envelope(
            status="online" if video else "degraded",
            processingRef=m["id"] if available else None,
            capabilities=dict(video=video, acknowledgement=True, notifications=True),
        )


@routes.get("/health", response_model=Health)
def state(user: User = Depends(current)):
    return health()


@routes.get("/overview", response_model=Overview)
def overview(user: User = Depends(current)):
    with pool.connection() as c:
        c.execute("set transaction isolation level repeatable read read only")
        items = events(c, user.id)
        return envelope(events=items, alerts=alerts(c, user.id), trips=history(c, user.id, items))


@routes.get("/detections")
def page(offset: int = Query(0, ge=0, le=100000), user: User = Depends(current)):
    with pool.connection() as c:
        return envelope(events=events(c, user.id, offset=offset))


@routes.get("/trips/{tid}/export")
def export(tid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        row = c.execute(
            "select id,started,ended,distance from trips where uid=%s and id=%s", (user.id, tid)
        ).fetchone()
        if not row:
            fail(404, "Trip unavailable")
        fixes = c.execute(
            "select lat,lng,accuracy,observed from samples g join sources s on g.source=s.id where s.trip=%s order by observed",
            (tid,),
        ).fetchall()
        evidence = c.execute(
            "select o.id,track,seen,confidence,box,model from observations o join frames f on o.frame=f.id join sources s on s.id=f.source where s.trip=%s order by seen",
            (tid,),
        ).fetchall()
        return envelope(trip=row, observerLocations=fixes, observations=evidence)


@routes.post("/alerts/{aid}/ack", status_code=204)
def ack(aid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        if not c.execute(
            "update alerts a set ack=coalesce(ack,now()) from tracks t join sources s on s.id=t.source where a.track=t.id and a.id=%s and s.uid=%s",
            (aid, user.id),
        ).rowcount:
            fail(404, "Unknown alert")


@routes.get("/notifications")
def deliveries(user: User = Depends(current)):
    with pool.connection() as c:
        return c.execute(
            "select d.alert,d.status,d.attempts from deliveries d join alerts a on a.id=d.alert join tracks t on t.id=a.track join sources s on s.id=t.source where s.uid=%s order by a.created desc limit 100",
            (user.id,),
        ).fetchall()


@routes.get("/settings")
def settings(user: User = Depends(current)):
    return envelope(notifications=dict(emailConfigured=user.mail and cfg.email, buzzer=user.buzzer))


class Preference(Input):
    address: EmailStr | None = None
    buzzer: bool | None = None


@routes.patch("/settings/notifications")
def update(data: Preference, user: User = Depends(current)):
    fields = data.model_fields_set
    if not fields or ("buzzer" in fields and data.buzzer is None):
        fail(422, "Missing preference")
    if data.address and not cfg.email:
        fail(503, "Email provider unavailable")
    if data.address and data.address.lower() != user.email:
        fail(422, "Use the account address")
    with pool.connection() as c:
        if (
            data.address
            and not c.execute(
                "select 1 from accounts where id=%s and confirmed is not null", (user.id,)
            ).fetchone()
        ):
            fail(403, "Verify your email first")
        state = c.execute(
            "update accounts set buzzer=coalesce(%s,buzzer),mail=coalesce(%s,mail) where id=%s returning buzzer,mail",
            (data.buzzer, bool(data.address) if "address" in fields else None, user.id),
        ).fetchone()
        if state is None:
            fail(401, "Account unavailable")
        if not state["mail"]:
            c.execute(
                "update deliveries d set status='Failed',error='disabled' from alerts a join tracks t on a.track=t.id join sources s on t.source=s.id where d.alert=a.id and s.uid=%s and d.status='Queued'",
                (user.id,),
            )
    return envelope(
        applied=True,
        changed=sorted(fields),
        notifications=dict(emailConfigured=state["mail"] and cfg.email, buzzer=state["buzzer"]),
    )
