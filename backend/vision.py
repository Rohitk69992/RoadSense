import hashlib
import logging
import threading
import time
from typing import Protocol

import numpy as np
import onnxruntime as ort
from PIL import Image

from core import cfg


class Detector(Protocol):
    def predict(self, im: Image.Image) -> list[dict]: ...


def overlap(a, b):
    w = max(0, min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]))
    h = max(0, min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]))
    return w * h / (a["w"] * a["h"] + b["w"] * b["h"] - w * h)


def decode(output, w, h, left, top):
    candidates = output[output[:, 4] >= cfg.threshold]
    kept: list[dict] = []
    for x, y, bw, bh, score in candidates[np.argsort(-candidates[:, 4])[:500]].tolist():
        x1, y1 = max(0, (x - bw / 2 - left) / w), max(0, (y - bh / 2 - top) / h)
        x2, y2 = min(1, (x + bw / 2 - left) / w), min(1, (y + bh / 2 - top) / h)
        if x2 <= x1 or y2 <= y1:
            continue
        box = dict(x=x1, y=y1, w=x2 - x1, h=y2 - y1)
        if all(overlap(box, d["box"]) < cfg.nms for d in kept):
            kept.append(dict(box=box, confidence=score))
            if len(kept) == 50:
                break
    return kept


class Yolo:
    def __init__(self, row):
        self.n = row["size"]
        raw = (cfg.storage / (row["digest"] + ".onnx")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["digest"]:
            raise ValueError("Digest mismatch")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        providers: list = ["CPUExecutionProvider"]
        if cfg.gpu and "CUDAExecutionProvider" in ort.get_available_providers():
            providers.insert(0, ("CUDAExecutionProvider", {"gpu_mem_limit": 1024**3}))
        self.session = ort.InferenceSession(raw, sess_options=options, providers=providers)
        self.device = self.session.get_providers()[0]
        if (
            self.session.get_inputs()[0].shape != [1, 3, self.n, self.n]
            or self.session.get_outputs()[0].shape[1] != 5
        ):
            raise ValueError("Unsupported graph")
        self.predict(Image.new("RGB", (self.n, self.n)))

    def predict(self, im):
        scale = self.n / max(im.size)
        w, h = max(1, round(im.width * scale)), max(1, round(im.height * scale))
        left, top = (self.n - w) // 2, (self.n - h) // 2
        canvas = Image.new("RGB", (self.n, self.n), (114, 114, 114))
        canvas.paste(im.resize((w, h), Image.Resampling.BILINEAR), (left, top))
        arr = np.ascontiguousarray(np.asarray(canvas).transpose(2, 0, 1)[None], dtype=np.float32) / 255
        opts = ort.RunOptions()

        def terminate():
            opts.terminate = True

        timer = threading.Timer(4, terminate)
        timer.start()
        try:
            out = self.session.run(None, {"image": arr}, opts)[0][0].T
        finally:
            timer.cancel()
        if not np.isfinite(out).all():
            raise ValueError("Invalid output")
        return decode(out, w, h, left, top)


def deployed(c):
    return c.execute(
        "select m.* from deployments d join models m on d.model=m.id order by d.id desc limit 1"
    ).fetchone()


class Runtime:
    def __init__(self):
        self.lock = threading.Lock()
        self.model: Detector | None = None
        self.key = None

    def load(self, row):
        path = cfg.storage / (row["digest"] + ".onnx")
        key = (row["id"], path.stat().st_mtime_ns)
        if self.key != key:
            self.model = Yolo(row)
            self.key = key
        return self.model

    def ready(self, row):
        if not row:
            return False
        try:
            with self.lock:
                return self.load(row) is not None
        except Exception as ex:
            # ORT providers raise several native exception classes. Fail closed at this boundary.
            logging.error("Model unavailable %s", type(ex).__name__)
            return False

    def infer(self, row, im):
        if not self.lock.acquire(timeout=0.2):
            raise TimeoutError("Busy")
        try:
            model = self.load(row)
            start = time.perf_counter()
            result = model.predict(im)
            return result, (time.perf_counter() - start) * 1000
        finally:
            self.lock.release()


runtime = Runtime()
