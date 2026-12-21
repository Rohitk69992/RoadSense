import logging
import random
import signal
import smtplib
import threading
import time
from fractions import Fraction
from uuid import uuid4

import av
from PIL import ImageDraw
from psycopg import Error
from psycopg.types.json import Jsonb
from psycopg_pool import PoolTimeout, TooManyRequests

from auth import send
from core import audit, cfg, pool
from media import file
from records import record
from vision import deployed, runtime

stop = threading.Event()
wid = uuid4()


class Cancelled(Exception):
    pass


def heartbeat():
    with pool.connection() as c:
        model = deployed(c)
        c.execute(
            "insert into workers(id,model) values(%s,%s) on conflict(id) do update set touched=now(),model=excluded.model",
            (wid, model["id"] if runtime.ready(model) else None),
        )


def claim():
    with pool.connection() as c:
        j = c.execute(
            """update jobs set status='running',progress=null,due=now()+interval '60 seconds',attempts=attempts+1,lease=%s where id=(
        select id from jobs where status in ('queued','running') and due<=now() and attempts<3 order by due for update skip locked limit 1) returning *""",
            (uuid4(),),
        ).fetchone()
        if j:
            c.execute("delete from frames where source=%s", (j["id"],))
            c.execute("delete from tracks where source=%s", (j["id"],))
        return j


def hold(c, j):
    if not c.execute(
        "update jobs set due=now()+interval '60 seconds' where id=%s and lease=%s and status='running'",
        (j["id"], j["lease"]),
    ).rowcount:
        raise Cancelled


def process(j):
    sid = j["id"]
    with pool.connection() as c:
        source = c.execute("select * from sources where id=%s", (sid,)).fetchone()
        if source is None:
            raise Cancelled
        model = c.execute("select * from models where id=%s", (source["model"],)).fetchone()
    start = tick = time.monotonic()
    path = file(sid, "input")
    with path.open("rb") as raw:
        fmt = "mov" if raw.read(8)[4:] == b"ftyp" else "matroska"
        raw.seek(0)
        with (
            av.open(
                raw,
                format=fmt,
                options={"protocol_whitelist": "pipe", "enable_drefs": "0", "use_absolute_path": "0"},
            ) as src,
            av.open(str(file(j["lease"], "mp4")), "w") as dst,
        ):
            if not src.streams.video:
                raise ValueError("No video")
            video = src.streams.video[0]
            video.thread_count = 1
            w, h = video.width, video.height
            duration = (
                float(video.duration * video.time_base)
                if video.duration
                else src.duration / av.time_base
                if src.duration
                else None
            )
            if (
                video.codec_context.name not in ("h264", "vp8", "vp9", "hevc", "av1", "mpeg4")
                or min(w, h) < 32
                or max(w, h) > 1920
                or (duration and not 0 < duration <= cfg.video_seconds)
            ):
                raise ValueError("Unsupported media")
            stream = dst.add_stream("libx264", rate=cfg.sample_fps)
            stream.width, stream.height = w, h
            stream.pix_fmt = "yuv420p"
            stream.thread_count = 1
            stream.options = {"preset": "veryfast"}
            stream.codec_context.time_base = Fraction(1, 1000)
            count = 0
            first = None
            next_sample = 0.0
            for i, frame in enumerate(src.decode(video)):
                if stop.is_set() or time.monotonic() - start > 1800:
                    raise TimeoutError()
                if (
                    frame.time is None
                    or frame.rotation
                    or (frame.width, frame.height) != (w, h)
                    or i > cfg.video_seconds * 90
                ):
                    raise ValueError("Unsupported frame")
                if first is None:
                    first = frame.time
                sec = frame.time - first
                if sec > cfg.video_seconds:
                    raise ValueError("Duration limit")
                if sec + 0.0001 < next_sample:
                    continue
                next_sample = sec + 1 / cfg.sample_fps
                im = frame.to_image()
                results, ms = runtime.infer(model, im)
                with pool.connection() as c:
                    hold(c, j)
                    record(c, source, count, im, results, ms, offset=sec)
                    if duration:
                        c.execute(
                            "update jobs set progress=%s where id=%s", (min(0.999, sec / duration), sid)
                        )
                draw = ImageDraw.Draw(im)
                for d in results:
                    b = d["box"]
                    x, y = b["x"] * w, b["y"] * h
                    draw.rectangle((x, y, x + w * b["w"], y + h * b["h"]), outline="yellow", width=3)
                    draw.text(
                        (x, max(0, y - 15)),
                        f"Pothole {d['confidence']:.1%}",
                        fill="yellow",
                        stroke_width=1,
                        stroke_fill="black",
                    )
                annotated = av.VideoFrame.from_image(im)
                annotated.pts = round(sec * 1000)
                annotated.time_base = Fraction(1, 1000)
                for packet in stream.encode(annotated):
                    dst.mux(packet)
                count += 1
                if time.monotonic() - tick > 8:
                    heartbeat()
                    tick = time.monotonic()
            if not count:
                raise ValueError("No frames")
            for packet in stream.encode():
                dst.mux(packet)
    with pool.connection() as c:
        hold(c, j)
        c.execute(
            "update jobs set status='complete',progress=1,meta=%s,error=null where id=%s",
            (Jsonb(dict(width=w, height=h, duration=duration, frames=count)), sid),
        )
        c.execute("update sources set stopped=now() where id=%s", (sid,))


def backoff(n):
    return 2**n + random.random()


def work(j):
    try:
        process(j)
    except Cancelled:
        return
    except Exception as ex:
        category = type(ex).__name__
        logging.error("video %s", category)
        terminal = isinstance(ex, (av.error.InvalidDataError, ValueError)) or j["attempts"] >= 3
        with pool.connection() as c:
            c.execute(
                "update jobs set status=%s,error=%s,due=now()+%s*interval '1 second' where id=%s and lease=%s",
                (
                    "failed" if terminal else "queued",
                    category,
                    backoff(j["attempts"]),
                    j["id"],
                    j["lease"],
                ),
            )


def notify():
    if not cfg.email:
        return
    with pool.connection() as c:
        row = c.execute(
            """select d.alert,d.attempts,a.email,a.id from deliveries d join alerts l on l.id=d.alert join tracks t on t.id=l.track join sources s on s.id=t.source join accounts a on s.uid=a.id where a.mail and d.status='Queued' and d.due<=now() for update of d skip locked limit 1"""
        ).fetchone()
        if not row:
            return
        c.execute(
            "update deliveries set status='Attempting',attempts=attempts+1,due=now()+interval '1 minute' where alert=%s",
            (row["alert"],),
        )
    status, error = "Accepted", None
    try:
        send(row["email"], "A new advisory is available in your RoadSense alert history.")
    except (OSError, smtplib.SMTPException) as ex:
        error = type(ex).__name__
        status = "Failed" if row["attempts"] >= 2 or getattr(ex, "smtp_code", 0) >= 500 else "Queued"
    with pool.connection() as c:
        c.execute(
            "update deliveries set status=%s,error=%s,due=now()+%s*interval '1 second' where alert=%s",
            (status, error, backoff(row["attempts"] + 1), row["alert"]),
        )
        audit(c, row["id"], "mail " + status)


def cleanup():
    with pool.connection() as c:
        c.execute("delete from limits where expires<now()")
        c.execute("delete from sessions where expires<now()")
        c.execute("delete from workers where touched<now()-interval '2 minutes'")
        c.execute(
            "update sources set stopped=now(),consent=false where kind='live' and stopped is null and touched<now()-interval '30 seconds'"
        )
        c.execute(
            "delete from trips where coalesce(ended,started)<now()-%s*interval '1 day'",
            (cfg.retention_days,),
        )
        c.execute("delete from sources where created<now()-%s*interval '1 day'", (cfg.retention_days,))
        c.execute(
            "update jobs set status='failed',error='lease expired' where status='running' and attempts>=3 and due<now()"
        )
        c.execute(
            "update deliveries set status='Failed',error='outcome unknown' where status='Attempting' and due<now()"
        )
        keep = set()
        for r in c.execute(
            """select j.* from jobs j join sources s on s.id=j.id where j.status in ('running','queued') or (j.status='complete' and stopped>now()-%s*interval '1 hour')""",
            (cfg.media_hours,),
        ):
            if r["status"] != "complete":
                keep.add(file(r["id"], "input"))
            if r["lease"]:
                keep.add(file(r["lease"], "mp4"))
    for p in (cfg.storage / "media").glob("*"):
        if p not in keep and p.suffix in (".input", ".mp4") and time.time() - p.stat().st_mtime > 60:
            p.unlink(missing_ok=True)


def run():
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    pool.open()
    maintenance = 0.0
    try:
        while not stop.is_set():
            try:
                heartbeat()
                if time.monotonic() > maintenance:
                    cleanup()
                    maintenance = time.monotonic() + 30
                notify()
                j = claim()
                if j:
                    work(j)
                else:
                    stop.wait(1)
            except (Error, OSError, TimeoutError, PoolTimeout, TooManyRequests) as ex:
                logging.error("worker %s", type(ex).__name__)
                stop.wait(3)
    finally:
        pool.close()


if __name__ == "__main__":
    run()
