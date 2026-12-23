import os
import secrets
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

import worker
from auth import Credentials, provision
from core import cfg, now, pool
from main import app
from records import associate, distance
from vision import overlap

assert "/rs_verify_" in cfg.db.get_secret_value()
api = "/api/v1"
pytestmark = pytest.mark.usefixtures("running")


@pytest.fixture(scope="module")
def running():
    with TestClient(app, base_url=cfg.origin):
        yield


def client():
    return TestClient(app, base_url=cfg.origin, headers={"origin": cfg.origin, "x-roadsense": "1"})


def account(owner=False):
    x = client()
    creds = dict(email=uuid4().hex + "@example.org", password=secrets.token_urlsafe(24))
    if owner:
        with psycopg.connect(os.environ["RS_ADMIN"]) as c:
            provision(c, Credentials(**creds))
    else:
        assert x.post(api + "/auth/register", json=creds).status_code == 201
    r = x.post(api + "/auth/login", json=creds)
    assert r.status_code == 200 and "httponly" in r.headers["set-cookie"].lower()
    return x, creds


def test_math():
    assert 111000 < distance({"lat": 0, "lng": 0}, {"lat": 1, "lng": 0}) < 111300
    b = dict(x=0.2, y=0.1, w=0.2, h=0.3)
    assert overlap(b, b) == pytest.approx(1)
    links = list(associate([dict(box=b), dict(box=b)], [dict(id=uuid4(), last_box=b, hits=2)]))
    assert [link[2] for link in links] == [3, 1]


def test_identity():
    x = client()
    assert x.get("/private").status_code == 401
    assert x.post(api + "/auth/login", headers={"Origin": "https://example.org"}).status_code == 403
    assert x.post(api + "/auth/register", json={"owner": True}).status_code == 422
    assert x.post(api + "/auth/recover", json=dict(email="a@example.org")).status_code == 503
    x, creds = account()
    assert x.get("/private").status_code == 403
    assert x.get(api + "/owner").status_code == 403
    r = x.get(api + "/auth/me")
    assert "password" not in r.json() and "content-security-policy" in r.headers
    assert x.patch(api + "/settings/notifications", json={"buzzer": True}).json()["notifications"][
        "buzzer"
    ]
    assert (
        x.post(
            api + "/auth/password",
            json=dict(password=creds["password"], replacement=secrets.token_urlsafe(24)),
        ).status_code
        == 204
    )
    assert x.get(api + "/auth/me").status_code == 401
    admin, _ = account(True)
    assert admin.get("/private").status_code == 200
    assert admin.get(api + "/owner").status_code == 200
    assert admin.get(api + "/owner/openapi").status_code == 200
    assert admin.post(api + "/auth/logout").status_code == 204
    assert admin.get("/private/app.js").status_code == 401


def test_trips():
    x, creds = account()
    y, _ = account()
    trip = x.post(api + "/trips").json()["id"]
    assert x.post(api + "/trips").json()["id"] == trip
    assert y.delete(api + "/trips/" + trip).status_code == 404
    assert x.post(api + "/trips/" + trip + "/end").status_code == 204
    assert x.get(api + "/overview").json()["trips"][0]["seconds"] >= 0
    assert (
        x.request("DELETE", api + "/users/me", json={"password": creds["password"]}).status_code == 204
    )
    assert x.get(api + "/auth/me").status_code == 401


def test_processing():
    worker.heartbeat()
    worker.cleanup()
    x, _ = account()
    y, _ = account()
    assert x.post(api + "/jobs", files={"video": ("a.mp4", b"invalid", "video/mp4")}).status_code == 415
    if not (cfg.storage / "frame.jpg").exists():
        assert x.post(api + "/live").status_code == 503
        assert x.get("/health/ready").status_code == 503
        return
    trip = x.post(api + "/trips").json()["id"]
    sid = x.post(api + "/live").json()["id"]
    path = api + "/live/" + sid
    assert x.put(path + "/location?enabled=true").status_code == 204
    point = dict(lat=1, lng=2, accuracy=4, observed=now().isoformat())
    assert x.post(path + "/location", json=point).status_code == 204
    for i in range(4):
        r = x.post(
            path + "/frame",
            content=(cfg.storage / "frame.jpg").read_bytes(),
            headers={"Content-Type": "image/jpeg"},
            params={"seq": i, "stamp": now().isoformat()},
        )
        assert r.status_code == 200 and r.json()["detections"]
    overview = x.get(api + "/overview").json()
    assert len(overview["events"]) == 1 and len(overview["alerts"]) == 1
    assert overview["events"][0]["observer"]["verified"] is False
    a = api + "/alerts/" + overview["alerts"][0]["id"] + "/ack"
    assert y.post(a).status_code == 404
    assert x.post(a).status_code == 204
    assert (
        len(
            x.post(
                api + "/maps/nearby",
                json=dict(center=point, meters=100, west=1, east=3, north=2, south=0),
            ).json()["observations"]
        )
        == 1
    )
    assert x.delete(path).status_code == 204
    assert x.delete(api + "/trips/" + trip).status_code == 204

    def upload():
        return x.post(
            api + "/jobs",
            files={"video": ("a.mp4", (cfg.storage / "check.mp4").read_bytes(), "video/mp4")},
        ).json()["id"]

    first = upload()
    assert x.delete(api + "/jobs/" + first).status_code == 204
    sid = upload()
    job = api + "/jobs/" + sid
    assert y.get(job).status_code == 404
    assert worker.claim()["id"]
    with pool.connection() as c:
        c.execute("update jobs set due=now() where id=%s", (sid,))
    j = worker.claim()
    assert j["attempts"] == 2
    worker.process(j)
    result = x.get(job).json()
    assert result["status"] == "complete" and result["events"]
    assert y.get(job + "/download").status_code == 404
    assert x.get(job + "/download").content[4:8] == b"ftyp"


def test_expiry_and_throttle():
    x, data = account()
    with pool.connection() as c:
        c.execute("update sessions set expires=now()-interval '1 second'")
    assert x.get(api + "/auth/me").status_code == 401
    data["password"] = secrets.token_urlsafe()
    for _ in range(9):
        assert x.post(api + "/auth/login", json=data).status_code == 401
    assert x.post(api + "/auth/login", json=data).status_code == 429


def test_security_idor_and_contract_boundaries():
    # Previous tests consumed the 6/10m per-IP registration budget (proving throttle works).
    with pool.connection() as c:
        c.execute("delete from limits")
    x, _ = account()
    y, _ = account()
    # Cross-user session revocation must fail closed with 404
    xsid = x.get(api + "/sessions").json()[0]["id"]
    assert y.delete(api + "/sessions/" + xsid).status_code == 404
    # Cross-user trip export must fail closed with 404
    tid = x.post(api + "/trips").json()["id"]
    assert y.get(api + "/trips/" + tid + "/export").status_code == 404
    assert x.get(api + "/trips/" + tid + "/export").status_code == 200
    # Unconfigured SMTP refuses email notification enrollment honestly
    assert x.patch(api + "/settings/notifications", json={"address": "a@example.org"}).status_code == 503
    # Notifications list returns honest empty array
    assert x.get(api + "/notifications").json() == []
    # Reject forged MIME MP4 with non-ftyp bytes and WebM mismatch
    assert (
        x.post(
            api + "/jobs", files={"video": ("clip.webm", b"not-webm-header", "video/webm")}
        ).status_code
        == 415
    )
    # Verify private owner route stays forbidden to regular user
    assert x.get("/private/app.js").status_code == 403
    # Logout clears session cookie with matching security attributes
    out = x.post(api + "/auth/logout")
    assert out.status_code == 204
    cookie_hdr = out.headers.get("set-cookie", "").lower()
    assert "httponly" in cookie_hdr and "samesite=strict" in cookie_hdr
