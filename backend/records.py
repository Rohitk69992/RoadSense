import math
from uuid import uuid4

from psycopg.types.json import Jsonb

from core import cfg, now
from vision import overlap


def distance(a, b):
    x, y = math.radians(a["lat"]), math.radians(b["lat"])
    k = (
        math.sin((x - y) / 2) ** 2
        + math.cos(x) * math.cos(y) * math.sin(math.radians(a["lng"] - b["lng"]) / 2) ** 2
    )
    return 12742000 * math.asin(min(1, math.sqrt(k)))


def associate(detections, tracks):
    unused = {t["id"]: t for t in tracks}
    for d in detections:
        best = max(unused.values(), key=lambda t: overlap(d["box"], t["last_box"]), default=None)
        if best and overlap(d["box"], best["last_box"]) >= cfg.association:
            del unused[best["id"]]
            yield d, best["id"], best["hits"] + 1
        else:
            yield d, uuid4(), 1


def record(c, source, seq, im, results, ms, *, stamp=None, offset=None):
    sid = source["id"]
    seconds = stamp.timestamp() if stamp else offset
    gps = None
    if stamp and source["consent"]:
        gps = c.execute(
            """select id,lat,lng,accuracy,observed from samples where source=%s and observed between %s-%s*interval '1 second' and %s order by observed desc limit 1""",
            (sid, stamp, cfg.sample_age, stamp),
        ).fetchone()
    fid = c.execute(
        "insert into frames(source,seq,seen,seconds,width,height,ms,sample) values(%s,%s,%s,%s,%s,%s,%s,%s) returning id",
        (sid, seq, stamp, offset, *im.size, ms, gps["id"] if gps else None),
    ).fetchone()["id"]
    tracks = c.execute(
        "select * from tracks where source=%s and updated between %s and %s and last_seq>=%s",
        (sid, seconds - 2, seconds, seq - 3),
    ).fetchall()
    alert = None
    for d, tid, hits in associate(results, tracks):
        c.execute(
            """insert into tracks values(%s,%s,%s,%s,%s,%s) on conflict(id) do update set last_seq=excluded.last_seq,hits=excluded.hits,last_box=excluded.last_box,updated=excluded.updated""",
            (tid, sid, seq, hits, Jsonb(d["box"]), seconds),
        )
        oid = c.execute(
            "insert into observations(frame,track,confidence,box) values(%s,%s,%s,%s) returning id",
            (fid, tid, d["confidence"], Jsonb(d["box"])),
        ).fetchone()["id"]
        d.update(id=oid, tracking=dict(id=tid, ageFrames=hits), label="pothole")
        if (
            stamp
            and hits >= cfg.persistence
            and not alert
            and (now() - stamp).total_seconds() <= cfg.age
            and (
                not source["last_alert"]
                or (now() - source["last_alert"]).total_seconds() >= cfg.cooldown
            )
        ):
            row = c.execute(
                "insert into alerts(track,observation) values(%s,%s) on conflict do nothing returning id",
                (tid, oid),
            ).fetchone()
            if row:
                alert = row["id"]
                c.execute("update sources set last_alert=now() where id=%s", (sid,))
                if cfg.email:
                    c.execute(
                        "insert into deliveries(alert,status) select %s,'Queued' from accounts where id=%s and mail",
                        (alert, source["uid"]),
                    )
    return dict(
        frame=fid,
        seq=seq,
        source=sid,
        processingRef=source["model"],
        at=stamp,
        width=im.width,
        height=im.height,
        ms=ms,
        detections=results,
        observer=gps,
        alert=alert,
    )


base = """select o.id,o.box,o.confidence,o.created,t.hits,t.id tid,f.seen,f.seconds,s.id sid,s.trip,s.model,
 g.lat,g.lng,g.accuracy,g.observed
 from sources s join tracks t on s.id=t.source join observations o on o.track=t.id
 join frames f on f.id=o.frame left join samples g on g.id=f.sample
 left join jobs j on j.id=s.id """


def event(r):
    e = dict(
        id=r["id"],
        sourceId=r["sid"],
        source="inference",
        verified=True,
        createdAt=r["created"],
        at=r["seen"],
        processingRef=r["model"],
        tripId=r["trip"],
        box=r["box"],
        confidence=r["confidence"],
        tracking=dict(id=r["tid"], ageFrames=r["hits"]),
    )
    if r["lat"] is not None:
        e["observer"] = dict(
            source="receiver",
            verified=False,
            lat=r["lat"],
            lng=r["lng"],
            accuracyMeters=r["accuracy"],
            observedAt=r["observed"],
        )
    return e


def events(c, uid, sid=None, offset=0):
    where = " where s.uid=%s and (s.kind='live' or j.status='complete')"
    args = [uid]
    if sid:
        where += " and s.id=%s"
        args.append(sid)
    query = (
        "select * from (select distinct on (tid) * from ("
        + base
        + where
        + ") q order by tid,seconds asc,observed desc nulls last,created desc) d order by created desc limit 500 offset %s"
    )
    rows = c.execute(query, (*args, offset)).fetchall()
    return [dict(event(r), offset=r["seconds"]) if sid else event(r) for r in rows]


def alerts(c, uid):
    rows = c.execute(
        base.replace("select o.id", "select a.id aid,a.created sent,a.ack,o.id")
        + " join alerts a on a.observation=o.id where s.uid=%s order by a.created desc limit 500",
        (uid,),
    ).fetchall()
    return [
        dict(
            id=r["aid"],
            createdAt=r["sent"],
            sourceId=r["id"],
            source="notification",
            verified=True,
            event=event(r),
            acknowledged=bool(r["ack"]),
            channel="in-app",
        )
        for r in rows
    ]


def history(c, uid, items):
    rows = c.execute(
        """select *,extract(epoch from coalesce(ended,now())-started) duration from trips where uid=%s order by started desc limit 100""",
        (uid,),
    ).fetchall()
    return [
        dict(
            id=r["id"],
            createdAt=r["started"],
            sourceId=r["id"],
            source="session",
            verified=True,
            started=r["started"],
            seconds=r["duration"],
            km=r["distance"] / 1000 if r["distance"] is not None else None,
            events=[e for e in items if e["tripId"] == r["id"]],
        )
        for r in rows
    ]
