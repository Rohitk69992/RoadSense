import hashlib
from datetime import timedelta
from uuid import uuid4

import numpy as np
import pytest
from fastapi import HTTPException
from PIL import Image
from pydantic import ValidationError

from core import Settings, cfg, now
from travel import Fix, fresh
from vision import Runtime, decode
from worker import backoff


def test_unsafe_origin_and_limits():
    for url in ("http://example.org", "https://example.org/path"):
        with pytest.raises(ValidationError):
            Settings(origin=url, db=cfg.db)
    with pytest.raises(ValidationError):
        Settings(db=cfg.db, origin=cfg.origin, threshold=0)
    assert Settings(db=cfg.db, origin="https://example.org").origin.startswith("https")


def test_position_and_latency():
    with pytest.raises(ValidationError):
        Fix(lat=91, lng=1, accuracy=10, observed=now())
    with pytest.raises(HTTPException):
        fresh(now() - timedelta(seconds=60), cfg.age)
    with pytest.raises(HTTPException):
        fresh(now() + timedelta(seconds=60), cfg.age)
    for n in range(3):
        assert 2**n <= backoff(n) < 2**n + 1


def test_postprocess_nms_and_letterbox():
    boxes = np.array([[320, 320, 320, 160, 0.9], [320, 320, 320, 160, 0.8], [300, 20, 50, 20, 0.7]])
    hits = decode(boxes, 640, 320, 0, 160)
    assert len(hits) == 1
    assert hits[0]["box"] == dict(x=0.25, y=0.25, w=0.5, h=0.5)
    assert hits[0]["confidence"] == 0.9


def test_invalid_artifact_and_busy():
    assert "/rs_verify_" in cfg.db.get_secret_value()
    runtime = Runtime()
    digest = hashlib.sha256(b"not a graph").hexdigest()
    row = dict(id=uuid4(), digest=digest, size=640)
    assert not runtime.ready(row)
    path = cfg.storage / (digest + ".onnx")
    with path.open("xb") as f:
        f.write(b"corrupt")
    assert not runtime.ready(row)
    path.write_bytes(b"not a graph")
    assert not runtime.ready(row)
    with runtime.lock, pytest.raises(TimeoutError):
        runtime.infer(row, Image.new("RGB", (64, 64)))
