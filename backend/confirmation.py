import secrets
import smtplib

from fastapi import APIRouter, Depends
from pydantic import Field

from auth import send
from core import Input, User, audit, cfg, current, digest, fail, pool, rate

routes = APIRouter(prefix="/api/v1/auth")


class Code(Input):
    token: str = Field(min_length=40, max_length=80)


@routes.post("/challenge", status_code=202)
def challenge(user: User = Depends(current)):
    if not cfg.email:
        fail(503, "Email unavailable")
    rate("recipient" + str(user.id), 3, 1800)
    token = secrets.token_urlsafe(36)
    with pool.connection() as c:
        c.execute(
            "update accounts set challenge=%s,challenge_until=now()+interval '15 minutes' where id=%s",
            (digest(token), user.id),
        )
    try:
        send(
            user.email,
            "Use this single-use code within 15 minutes to verify your RoadSense notification address.\n"
            + token,
        )
    except (OSError, smtplib.SMTPException):
        fail(503, "Could not submit verification email")
    return {"submitted": True}


@routes.post("/confirm", status_code=204)
def confirm(data: Code, user: User = Depends(current)):
    rate("recipient-confirm" + str(user.id), 8, 600)
    with pool.connection() as c:
        if not c.execute(
            "update accounts set confirmed=now(),challenge=null,challenge_until=null where id=%s and challenge=%s and challenge_until>now()",
            (user.id, digest(data.token)),
        ).rowcount:
            fail(422, "Code expired or invalid")
        audit(c, user.id, "recipient verified")
