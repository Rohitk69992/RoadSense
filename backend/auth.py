import getpass
import os
import secrets
import smtplib
import ssl
import threading
from email.message import EmailMessage
from uuid import UUID

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, Request, Response
from pydantic import EmailStr, Field

from contracts import Identity
from core import Input, User, audit, cfg, current, digest, fail, pool, rate

routes = APIRouter(prefix="/api/v1")
hasher = PasswordHasher(parallelism=1)
slots = threading.BoundedSemaphore(2)
dummy = hasher.hash(secrets.token_urlsafe())


class Address(Input):
    email: EmailStr


class Credentials(Address):
    password: str = Field(min_length=15, max_length=256)


class Confirm(Input):
    password: str = Field(min_length=15, max_length=256)


class Change(Confirm):
    replacement: str = Field(min_length=15, max_length=256)


class Reset(Confirm):
    token: str = Field(min_length=40, max_length=100)


def password(value, stored=None):
    if not slots.acquire(timeout=1):
        fail(429, "Try again later")
    try:
        return hasher.verify(stored, value) if stored else hasher.hash(value)
    except VerifyMismatchError:
        return False
    finally:
        slots.release()


def identity(u):
    return dict(email=u["email"], workspace="/private" if u["owner"] else None, smtp=cfg.email)


@routes.get("/auth/me", response_model=Identity)
def me(user: User = Depends(current)):
    return identity(user.model_dump())


@routes.post("/auth/register", status_code=201)
def register(data: Credentials, req: Request):
    if not cfg.registration:
        fail(403, "Registration disabled")
    rate("join" + (req.client[0] if req.client else "unknown"), 6, 600)
    with pool.connection() as c:
        row = c.execute(
            "insert into accounts(email,password) values(%s,%s) on conflict do nothing returning id",
            (data.email.lower(), password(data.password)),
        ).fetchone()
        if not row:
            fail(409, "Cannot register this address")
        audit(c, row["id"], "registration")
    return dict(registered=True)


@routes.post("/auth/login", response_model=Identity)
def login(data: Credentials, req: Request, res: Response):
    email = data.email.lower()
    rate("login" + (req.client[0] if req.client else "unknown"), 30, 300)
    rate("account" + email, 10, 300)
    with pool.connection() as c:
        u = c.execute("select * from accounts where email=%s for update", (email,)).fetchone()
        valid = password(data.password, u["password"] if u else dummy)
        if not (valid and u):
            audit(c, None, "login denied")
        else:
            token = secrets.token_urlsafe(40)
            c.execute("delete from sessions where digest=%s", (digest(req.cookies.get("rs", "")),))
            c.execute(
                "insert into sessions(uid,digest,device,expires) values(%s,%s,%s,now()+%s*interval '1 hour')",
                (u["id"], digest(token), req.headers.get("user-agent", "")[:90], cfg.session_hours),
            )
            audit(c, u["id"], "sign in")
    if not valid or not u:
        fail(401, "Credentials rejected")
    res.set_cookie(
        "rs",
        token,
        max_age=cfg.session_hours * 3600,
        httponly=True,
        secure=cfg.origin.startswith("https:"),
        samesite="strict",
    )
    return identity(u)


@routes.get("/sessions")
def sessions(user: User = Depends(current)):
    with pool.connection() as c:
        return c.execute(
            "select id,device,created,expires,id=%s as current from sessions where uid=%s and expires>now() order by created desc",
            (user.sid, user.id),
        ).fetchall()


@routes.delete("/sessions/{sid}", status_code=204)
def revoke(sid: UUID, user: User = Depends(current)):
    with pool.connection() as c:
        if not c.execute("delete from sessions where id=%s and uid=%s", (sid, user.id)).rowcount:
            fail(404, "Unknown session")
        audit(c, user.id, "session revoked")


@routes.post("/auth/logout", status_code=204)
def logout(res: Response, user: User = Depends(current)):
    revoke(user.sid, user)
    res.delete_cookie(
        "rs",
        httponly=True,
        secure=cfg.origin.startswith("https:"),
        samesite="strict",
    )


def confirm(c, user, data):
    rate("confirm" + str(user.id), 8, 300)
    row = c.execute("select password from accounts where id=%s for update", (user.id,)).fetchone()
    if not row or not password(data.password, row["password"]):
        fail(403, "Confirmation failed")


def replace(c, uid, new):
    c.execute(
        "update accounts set password=%s,recovery=null,deadline=null where id=%s", (password(new), uid)
    )
    c.execute("delete from sessions where uid=%s", (uid,))
    audit(c, uid, "password replaced")


@routes.post("/auth/password", status_code=204)
def change(data: Change, user: User = Depends(current)):
    with pool.connection() as c:
        confirm(c, user, data)
        replace(c, user.id, data.replacement)


def send(address, text):
    if not (cfg.email and cfg.smtp_user and cfg.smtp_host and cfg.smtp_password):
        raise RuntimeError("SMTP unavailable")
    message = EmailMessage()
    message["From"] = cfg.smtp_user
    message["To"] = address
    message["Subject"] = "RoadSense account notice"
    message.set_content(text)
    with smtplib.SMTP_SSL(
        cfg.smtp_host, cfg.smtp_port, timeout=6, context=ssl.create_default_context()
    ) as smtp:
        smtp.login(cfg.smtp_user, cfg.smtp_password.get_secret_value())
        smtp.send_message(message)


@routes.post("/auth/recover", status_code=202)
def recover(data: Address, req: Request):
    if not cfg.email:
        fail(503, "Recovery unavailable")
    rate("recovery" + (req.client[0] if req.client else "unknown"), 4, 600)
    rate("recovery" + data.email.lower(), 3, 1800)
    code = secrets.token_urlsafe(40)
    with pool.connection() as c:
        u = c.execute(
            "update accounts set recovery=%s, deadline=now()+interval '15 minutes' where email=%s and not owner returning id",
            (digest(code), data.email.lower()),
        ).fetchone()
    if u:
        try:
            send(
                data.email,
                "Enter this single-use recovery code within 15 minutes on your RoadSense sign-in screen.\n"
                + code,
            )
        except (OSError, smtplib.SMTPException):
            with pool.connection() as c:
                audit(c, u["id"], "recovery email failed")
    return dict(requested=True)


@routes.post("/auth/reset", status_code=204)
def reset(data: Reset, req: Request):
    rate("reset" + (req.client[0] if req.client else "unknown"), 8, 300)
    with pool.connection() as c:
        u = c.execute(
            "select id from accounts where recovery=%s and deadline>now() for update",
            (digest(data.token),),
        ).fetchone()
        if not u:
            fail(400, "Invalid recovery code")
        replace(c, u["id"], data.password)


@routes.delete("/users/me", status_code=204)
def delete(data: Confirm, user: User = Depends(current)):
    if user.owner:
        fail(403, "Transfer administration first")
    with pool.connection() as c:
        confirm(c, user, data)
        audit(c, user.id, "account deletion")
        c.execute("delete from accounts where id=%s", (user.id,))
    # Media outside the database is reclaimed by the worker's orphan sweep.


def provision(c, data: Credentials):
    uid = c.execute(
        "insert into accounts(email,password,owner) values(%s,%s,true) returning id",
        (data.email.lower(), password(data.password)),
    ).fetchone()[0]
    audit(c, uid, "owner provisioned")


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv(".local/dev.env")
    address = input("New owner email: ")
    secret = getpass.getpass("New passphrase (15–256 characters): ")
    if secret != getpass.getpass("Repeat: "):
        raise SystemExit("Mismatch")
    try:
        with psycopg.connect(os.environ["RS_ADMIN"]) as conn:
            provision(conn, Credentials(email=address, password=secret))
    except (ValueError, psycopg.Error):
        raise SystemExit(
            "Provisioning failed. Check address, uniqueness, length and database."
        ) from None
    print("Owner created")
