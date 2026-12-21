import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Error
from psycopg_pool import PoolTimeout, TooManyRequests
from starlette.concurrency import run_in_threadpool

import auth
import confirmation
import media
import private
import service
import travel
from core import cfg, current, pool, rate


@asynccontextmanager
async def lifespan(app):
    pool.open()
    cfg.storage.mkdir(exist_ok=True, mode=0o700)
    yield
    pool.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
for module in (auth, confirmation, private, media, travel, service):
    app.include_router(module.routes)


def error(status, msg):
    return JSONResponse({"error": msg}, status_code=status)


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return error(422, "Invalid input")


@app.exception_handler(HTTPException)
async def rejected(req, exc):
    return error(exc.status_code, exc.detail)


@app.middleware("http")
async def protect(req: Request, call_next):
    start = time.monotonic()
    rid = str(uuid4())
    path = req.url.path

    async def check():
        if req.headers.get("host") != urlsplit(cfg.origin).netloc:
            return error(400, "Invalid host")
        if req.method not in ("GET", "HEAD"):
            if req.headers.get("origin") != cfg.origin or req.headers.get("x-roadsense") != "1":
                return error(403, "Origin rejected")
            limit = (
                (cfg.upload_mb + 1) * 1024**2
                if path == "/api/v1/jobs"
                else 1024**2
                if path.endswith("/frame")
                else 16384
            )
            length = req.headers.get("content-length", "0")
            if "transfer-encoding" in req.headers or not length.isdigit() or int(length) > limit:
                return error(413, "Request too large")
        if path.startswith("/api/"):
            await run_in_threadpool(rate, "api" + (req.client[0] if req.client else "unknown"), 750)
        if path == "/api/v1/jobs" and req.method == "POST":
            # Authenticate before the multipart parser can spool any media to disk.
            await run_in_threadpool(current, req)
        return await call_next(req)

    try:
        response = await asyncio.wait_for(check(), timeout=120 if path == "/api/v1/jobs" else 15)
    except HTTPException as exc:
        response = error(exc.status_code, exc.detail)
    except Exception as exc:
        logging.error(json.dumps(dict(request=rid, error=type(exc).__name__)))
        response = (
            error(503, "Service unavailable")
            if isinstance(exc, (TimeoutError, Error, PoolTimeout, TooManyRequests, OSError))
            else error(500, "Request failed")
        )
    ms = (time.monotonic() - start) * 1000
    with private.guard:
        private.measurements.append((ms, response.status_code, start))
    logging.getLogger("uvicorn.error").info(
        json.dumps(dict(request=rid, method=req.method, status=response.status_code, ms=round(ms, 1)))
    )
    response.headers.update(
        {
            "X-Request-ID": rid,
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "camera=(self), geolocation=(self), microphone=()",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://tile.openstreetmap.org; media-src 'self' blob:; worker-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        }
    )
    if cfg.origin.startswith("https:"):
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@app.get("/health/live")
async def live():
    return dict(running=asyncio.get_running_loop().is_running())


@app.get("/health/ready")
def ready():
    if service.health()["status"] != "online":
        return error(503, "Not ready")
    return dict(ready=True)


app.mount("/assets", StaticFiles(directory=cfg.dist / "assets", check_dir=False))


@app.get("/{page:path}", include_in_schema=False)
def spa(page: str):
    if page.strip("/") not in ("", "workspace", "video", "map", "trips", "alerts", "settings", "live"):
        return error(404, "Unavailable")
    html = (cfg.dist / "index.html").read_text(encoding="utf8")
    return HTMLResponse(html.replace("<head>", '<head><meta name="rs-integrated" content="1">'))
