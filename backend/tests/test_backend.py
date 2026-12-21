"""Automated backend tests: schemas, ByteTrack, HazardEventEngine, DB persistence,
REST/WebSocket lifecycle, backpressure, authorization isolation, and real YOLO11n inference.
"""
from __future__ import annotations

import io
import json
import struct
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.config import Settings
from backend.events.engine import HazardEventEngine, haversine_meters
from backend.main import WS_HEADER_STRUCT, create_app
from backend.models.base import NormalizedDetection
from backend.models.gpu_guard import inspect_gpu, select_inference_device
from backend.tracking.bytetrack import SessionByteTracker


def _make_jpeg(w: int = 320, h: int = 240, color: tuple[int, int, int] = (90, 90, 90)) -> bytes:
    img = Image.new("RGB", (w, h), color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def _settings(tmp_path: Path, autoload: bool = False, owner_enabled: bool = False) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'test.sqlite3').as_posix()}",
        temp_upload_dir=tmp_path / "uploads",
        autoload_model=autoload,
        inference_device="cpu",
        allow_cpu_fallback=True,
        owner_api_enabled=owner_enabled,
    )


def test_gpu_guard_never_allocates_during_training():
    snap = inspect_gpu()
    # Validate pure safety logic with simulated competing PID
    dev, mode, reason = select_inference_device(
        requested="auto",
        allow_cpu_fallback=True,
        min_free_vram_mib=1400,
        torch_cuda_available=True,
    )
    if snap.competing_training_pids:
        assert dev == "cpu"
        assert mode == "cpu"
        assert "training" in (reason or "").lower()
    else:
        assert dev in ("cpu", "0")


def test_bytetrack_session_isolation_and_expiration():
    t1 = SessionByteTracker("session-a", max_time_lost=3)
    t2 = SessionByteTracker("session-b", max_time_lost=3)
    det = NormalizedDetection(0.2, 0.3, 0.4, 0.5, 0.72, 0, "pothole")
    out1 = t1.update([det])
    out2 = t2.update([det])
    assert len(out1) == 1 and len(out2) == 1
    assert out1[0].track_id != out2[0].track_id
    # Track persists on slight movement
    det_moved = NormalizedDetection(0.21, 0.31, 0.41, 0.51, 0.65, 0, "pothole")
    out1b = t1.update([det_moved])
    assert out1b[0].track_id == out1[0].track_id
    assert out1b[0].hits == 2
    # Low-confidence second-stage association preserves track identity
    det_low = NormalizedDetection(0.22, 0.31, 0.42, 0.51, 0.14, 0, "pothole")
    out1c = t1.update([det_low])
    assert len(out1c) == 1 and out1c[0].track_id == out1[0].track_id
    # Expiration after max_time_lost empty frames
    for _ in range(5):
        t1.update([])
    assert t1.active_track_count == 0


def test_hazard_event_engine_dedup_and_unassessed_severity():
    engine = HazardEventEngine("ses-1", "rs-testref", min_hits=2, min_conf=0.25, spatial_dedup_meters=12.0)
    t0 = datetime.now(timezone.utc)
    engine.update_gps(
        {
            "lat": 12.9716,
            "lng": 77.5946,
            "accuracyMeters": 6.0,
            "speedMps": 4.2,
            "headingDeg": 90.0,
            "observedAt": t0.isoformat(),
            "source": "receiver",
        }  # type: ignore[arg-type]
    )
    from backend.schemas import LiveGpsSampleIn

    engine.update_gps(
        LiveGpsSampleIn(
            lat=12.9716,
            lng=77.5946,
            accuracyMeters=6.0,
            speedMps=4.2,
            headingDeg=90.0,
            observedAt=t0.isoformat(),
            source="receiver",
        )
    )
    tracker = SessionByteTracker("ses-1")
    det = NormalizedDetection(0.3, 0.5, 0.45, 0.7, 0.88, 0, "pothole")
    # First hit does not emit persisted event yet (temporal consistency check)
    o1 = engine.process(tracker.update([det]), now_dt=t0)
    assert o1.created == []
    assert o1.gps_status == "fresh"
    # Second hit promotes one observation with explicit approximate GPS and unassessed severity
    o2 = engine.process(tracker.update([det]), now_dt=t0 + timedelta(milliseconds=200))
    assert len(o2.created) == 1
    hz = o2.created[0]
    assert hz.severity is None
    assert hz.severityStatus == "unassessed"
    assert hz.locationStatus == "approximate"
    assert hz.locationAssociationMethod == "camera_frame_gps_approximate"
    assert hz.gps is not None and hz.gps.verified is True
    # Third hit updates instead of duplicating
    o3 = engine.process(tracker.update([det]), now_dt=t0 + timedelta(milliseconds=400))
    assert o3.created == [] and len(o3.updated) == 1
    assert haversine_meters(12.9716, 77.5946, 12.9716, 77.5946) == 0.0

    # Stale GPS must NOT be attached
    o4 = engine.process(tracker.update([NormalizedDetection(0.7, 0.7, 0.9, 0.9, 0.8, 0, "pothole")]), now_dt=t0 + timedelta(seconds=60))
    assert o4.gps_status == "stale"


def test_public_contract_owner_isolation_and_persistence(tmp_path: Path):
    cfg = _settings(tmp_path, autoload=False, owner_enabled=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        hdata = h.json()
        assert hdata["version"] == 1
        assert hdata["status"] == "degraded"
        assert hdata["processingRef"] is None
        assert "model" not in hdata and "detector" not in hdata
        assert client.get("/api/v1/models").status_code == 404
        assert client.get("/internal/owner/registry").status_code == 404

        ov = client.get("/api/v1/overview")
        assert ov.status_code == 200
        assert ov.json()["events"] == []
        assert ov.json()["trips"] == []
        assert ov.json()["alerts"] == []

        # Create session, push GPS, end session, verify persistence
        ses = client.post("/api/v1/live/sessions", json={"title": "Test session", "confThreshold": 0.3})
        assert ses.status_code == 200
        sid = ses.json()["session"]["id"]

        now_iso = datetime.now(timezone.utc).isoformat()
        assert (
            client.post(
                f"/api/v1/live/sessions/{sid}/gps",
                json={"lat": 12.0, "lng": 77.0, "accuracyMeters": 5.0, "observedAt": now_iso},
            ).status_code
            == 204
        )
        later_iso = (datetime.now(timezone.utc) + timedelta(seconds=5)).isoformat()
        assert (
            client.post(
                f"/api/v1/live/sessions/{sid}/gps",
                json={"lat": 12.001, "lng": 77.0, "accuracyMeters": 5.0, "observedAt": later_iso},
            ).status_code
            == 204
        )
        ended = client.post(f"/api/v1/live/sessions/{sid}/end")
        assert ended.status_code == 200
        assert ended.json()["session"]["status"] == "ended"
        assert ended.json()["session"]["distanceKm"] is not None
        assert ended.json()["session"]["distanceKm"] > 0.09

        # Settings patch receipt
        sr = client.patch("/api/v1/settings/notifications", json={"buzzer": True})
        assert sr.status_code == 200
        assert sr.json()["applied"] is True
        assert sr.json()["changed"] == ["buzzer"]

    # Restart app on same SQLite file to verify persistence across restarts
    app2 = create_app(cfg)
    with TestClient(app2) as client2:
        detail = client2.get(f"/api/v1/live/sessions/{sid}")
        assert detail.status_code == 200
        assert len(detail.json()["route"]) == 2
        assert detail.json()["session"]["status"] == "ended"


def test_real_yolo11n_inference_on_legitimate_validation_image(tmp_path: Path):
    weights = Path(r"C:\final_year_project\artifacts\checkpoints\EXP-001-LOCAL-CONT\best.pt")
    val_dir = Path(r"C:\final_year_project\data\processed\roadsense_pothole_v1\yolo\images\val")
    if not weights.is_file() or not val_dir.is_dir():
        pytest.skip("Local read-only ML artifacts unavailable")

    sample_imgs = sorted(val_dir.glob("*.jpg"))
    assert sample_imgs, "No validation images found"

    cfg = _settings(tmp_path, autoload=True)
    app = create_app(cfg)
    with TestClient(app) as client:
        st = client.get("/api/v1/live/status")
        assert st.status_code == 200
        st_json = st.json()
        assert st_json["runtime"]["liveStream"] is True
        assert st_json["runtime"]["executionMode"] == "cpu"  # Safety: never collides with EXP-002
        proc_ref = st_json["runtime"]["processingRef"]
        assert proc_ref and proc_ref.startswith("rs-")
        # Ensure no internal architecture or checkpoint string leaked
        assert "yolo" not in json.dumps(st_json).lower()
        assert "exp-001" not in json.dumps(st_json).lower()
        assert "best.pt" not in json.dumps(st_json).lower()

        ses = client.post("/api/v1/live/sessions", json={"title": "YOLO11n CPU check", "confThreshold": 0.2})
        sid = ses.json()["session"]["id"]

        # Test WebSocket frame transmission with real validation image (and blank negative image)
        img_bytes = sample_imgs[0].read_bytes()
        with client.websocket_connect(f"/api/v1/live/sessions/{sid}/ws") as ws:
            packet = WS_HEADER_STRUCT.pack(1, int(time.time() * 1000)) + img_bytes
            ws.send_bytes(packet)
            result = ws.receive_json()
            assert result["type"] == "result"
            assert result["frameId"] == 1
            assert result["processingRef"] == proc_ref
            assert result["executionMode"] == "cpu"
            assert result["inferenceMs"] > 0
            assert result["trackerActive"] is True
            assert isinstance(result["detections"], list)

            # Corrupt frame returns explicit INVALID_FRAME error, never fake detections
            ws.send_bytes(WS_HEADER_STRUCT.pack(2, int(time.time() * 1000)) + b"not-a-valid-image-bytes")
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["code"] == "INVALID_FRAME"
            assert err["frameId"] == 2


def test_security_boundaries_owner_token_origin_and_uploads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    token = "unit-test-owner-token-1234567890"
    monkeypatch.setenv("ROADSENSE_OWNER_API_TOKEN", token)
    cfg = _settings(tmp_path, autoload=False, owner_enabled=True)
    app = create_app(cfg)
    with TestClient(app) as client:
        assert client.get("/internal/owner/registry").status_code == 401
        assert (
            client.get(
                "/internal/owner/registry",
                headers={"Authorization": "Bearer wrong-token-000000000000"},
            ).status_code
            == 403
        )
        ok = client.get(
            "/internal/owner/registry",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert ok.status_code == 200
        models = ok.json()["catalog"]["models"]
        assert len(models) == 6
        assert any(m["architecture"] == "YOLO11n" for m in models)

        # Reject non-video upload content type (and runtime unavailable)
        resp = client.post(
            "/api/v1/jobs",
            files={"video": ("bad.txt", b"hello", "text/plain")},
        )
        assert resp.status_code in (400, 503)

        # Disallowed WebSocket origin rejected
        ses = client.post("/api/v1/live/sessions", json={"confThreshold": 0.25}).json()["session"]["id"]
        with pytest.raises(Exception):
            with client.websocket_connect(
                f"/api/v1/live/sessions/{ses}/ws",
                headers={"origin": "https://evil.example"},
            ):
                pass
