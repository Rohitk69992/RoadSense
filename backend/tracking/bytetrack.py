"""Per-session ByteTrack multi-object tracker (Zhang et al., ECCV 2022).

Uses an 8-state constant-velocity Kalman filter [cx, cy, a, h, vx, vy, va, vh],
IoU cost matrices, and two-stage high/low-confidence linear assignment via SciPy.
Every session creates its own independent instance — tracker state is never shared.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment

from ..models.base import NormalizedDetection


@dataclass(frozen=True)
class TrackedDetection:
    detection: NormalizedDetection
    track_id: str
    age_frames: int
    hits: int
    time_since_update: int


def _xyxy_to_cxah(box: tuple[float, float, float, float]) -> np.ndarray:
    x1, y1, x2, y2 = box
    w = max(1e-5, x2 - x1)
    h = max(1e-5, y2 - y1)
    cx = x1 + w * 0.5
    cy = y1 + h * 0.5
    a = w / h
    return np.array([cx, cy, a, h], dtype=np.float64)


def _cxah_to_xyxy(mean: np.ndarray) -> tuple[float, float, float, float]:
    cx, cy, a, h = float(mean[0]), float(mean[1]), max(0.05, float(mean[2])), max(1e-5, float(mean[3]))
    w = a * h
    x1 = max(0.0, min(1.0, cx - w * 0.5))
    y1 = max(0.0, min(1.0, cy - h * 0.5))
    x2 = max(x1 + 1e-6, min(1.0, cx + w * 0.5))
    y2 = max(y1 + 1e-6, min(1.0, cy + h * 0.5))
    return (x1, y1, x2, y2)


def iou_matrix(boxes_a: list[tuple[float, float, float, float]], boxes_b: list[tuple[float, float, float, float]]) -> np.ndarray:
    if not boxes_a or not boxes_b:
        return np.zeros((len(boxes_a), len(boxes_b)), dtype=np.float64)
    a = np.asarray(boxes_a, dtype=np.float64)
    b = np.asarray(boxes_b, dtype=np.float64)
    xx1 = np.maximum(a[:, None, 0], b[None, :, 0])
    yy1 = np.maximum(a[:, None, 1], b[None, :, 1])
    xx2 = np.minimum(a[:, None, 2], b[None, :, 2])
    yy2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
    area_a = np.maximum(0.0, a[:, 2] - a[:, 0]) * np.maximum(0.0, a[:, 3] - a[:, 1])
    area_b = np.maximum(0.0, b[:, 2] - b[:, 0]) * np.maximum(0.0, b[:, 3] - b[:, 1])
    union = area_a[:, None] + area_b[None, :] - inter
    return np.where(union > 0.0, inter / union, 0.0)


class _KalmanTrack:
    """Internal constant-velocity track state."""

    _F = np.eye(8, dtype=np.float64)
    for _i in range(4):
        _F[_i, _i + 4] = 1.0
    _H = np.eye(4, 8, dtype=np.float64)

    def __init__(self, track_num: int, det: NormalizedDetection, session_prefix: str) -> None:
        self.track_num = track_num
        self.track_id = f"{session_prefix}-t{track_num}"
        self.mean = np.zeros(8, dtype=np.float64)
        self.mean[:4] = _xyxy_to_cxah((det.x_min, det.y_min, det.x_max, det.y_max))
        self.cov = np.diag([1e-3, 1e-3, 1e-2, 1e-3, 1e-2, 1e-2, 1e-2, 1e-2]).astype(np.float64)
        self.last_det = det
        self.hits = 1
        self.age = 1
        self.time_since_update = 0

    def predict(self) -> None:
        q = np.diag([1e-4, 1e-4, 1e-3, 1e-4, 5e-4, 5e-4, 5e-4, 5e-4]).astype(np.float64)
        self.mean = self._F @ self.mean
        self.cov = self._F @ self.cov @ self._F.T + q
        self.age += 1
        self.time_since_update += 1

    def update(self, det: NormalizedDetection) -> None:
        z = _xyxy_to_cxah((det.x_min, det.y_min, det.x_max, det.y_max))
        r = np.diag([5e-4, 5e-4, 5e-3, 5e-4]).astype(np.float64)
        s = self._H @ self.cov @ self._H.T + r
        k = self.cov @ self._H.T @ np.linalg.inv(s)
        self.mean = self.mean + k @ (z - self._H @ self.mean)
        self.cov = (np.eye(8) - k @ self._H) @ self.cov
        self.last_det = det
        self.hits += 1
        self.time_since_update = 0

    def predicted_box(self) -> tuple[float, float, float, float]:
        return _cxah_to_xyxy(self.mean)


class SessionByteTracker:
    """Isolated ByteTrack implementation scoped to a single camera or video session."""

    def __init__(
        self,
        session_id: str,
        track_high_thresh: float = 0.25,
        track_low_thresh: float = 0.10,
        new_track_thresh: float = 0.30,
        match_iou_thresh: float = 0.25,
        second_match_iou_thresh: float = 0.15,
        max_time_lost: int = 18,
    ) -> None:
        safe = "".join(ch for ch in session_id if ch.isalnum() or ch in "_-")[:12] or "s"
        self.session_prefix = safe
        self.track_high_thresh = track_high_thresh
        self.track_low_thresh = track_low_thresh
        self.new_track_thresh = new_track_thresh
        self.match_iou_thresh = match_iou_thresh
        self.second_match_iou_thresh = second_match_iou_thresh
        self.max_time_lost = max_time_lost
        self._next_id = 1
        self._tracks: list[_KalmanTrack] = []

    @property
    def active_track_count(self) -> int:
        return len(self._tracks)

    def reset(self) -> None:
        self._tracks.clear()
        self._next_id = 1

    def _match(
        self,
        tracks: list[_KalmanTrack],
        dets: list[NormalizedDetection],
        iou_thresh: float,
    ) -> tuple[list[tuple[int, int]], list[int], list[int]]:
        if not tracks or not dets:
            return [], list(range(len(tracks))), list(range(len(dets)))
        t_boxes = [t.predicted_box() for t in tracks]
        d_boxes = [(d.x_min, d.y_min, d.x_max, d.y_max) for d in dets]
        ious = iou_matrix(t_boxes, d_boxes)
        cost = 1.0 - ious
        rows, cols = linear_sum_assignment(cost)
        matched: list[tuple[int, int]] = []
        unmatched_t = set(range(len(tracks)))
        unmatched_d = set(range(len(dets)))
        for r, c in zip(rows, cols):
            if ious[r, c] >= iou_thresh:
                matched.append((int(r), int(c)))
                unmatched_t.discard(int(r))
                unmatched_d.discard(int(c))
        return matched, sorted(unmatched_t), sorted(unmatched_d)

    def update(self, detections: list[NormalizedDetection]) -> list[TrackedDetection]:
        for t in self._tracks:
            t.predict()

        high_dets = [d for d in detections if d.confidence >= self.track_high_thresh]
        low_dets = [
            d for d in detections if self.track_low_thresh <= d.confidence < self.track_high_thresh
        ]

        results: list[TrackedDetection] = []
        matched_1, unmatched_t1, unmatched_d_high = self._match(
            self._tracks, high_dets, self.match_iou_thresh
        )
        for ti, di in matched_1:
            track = self._tracks[ti]
            det = high_dets[di]
            track.update(det)
            results.append(
                TrackedDetection(
                    detection=det,
                    track_id=track.track_id,
                    age_frames=track.age,
                    hits=track.hits,
                    time_since_update=0,
                )
            )

        # Second stage: associate remaining active tracks with low-confidence detections
        remaining_tracks = [self._tracks[i] for i in unmatched_t1]
        matched_2, _, _ = self._match(
            remaining_tracks, low_dets, self.second_match_iou_thresh
        )
        for rti, di in matched_2:
            track = remaining_tracks[rti]
            det = low_dets[di]
            track.update(det)
            results.append(
                TrackedDetection(
                    detection=det,
                    track_id=track.track_id,
                    age_frames=track.age,
                    hits=track.hits,
                    time_since_update=0,
                )
            )

        # Initialize new tracks for unmatched high-confidence detections
        for di in unmatched_d_high:
            det = high_dets[di]
            if det.confidence >= self.new_track_thresh or det.confidence >= self.track_high_thresh:
                track = _KalmanTrack(self._next_id, det, self.session_prefix)
                self._next_id += 1
                self._tracks.append(track)
                results.append(
                    TrackedDetection(
                        detection=det,
                        track_id=track.track_id,
                        age_frames=track.age,
                        hits=track.hits,
                        time_since_update=0,
                    )
                )

        # Expire stale tracks
        self._tracks = [t for t in self._tracks if t.time_since_update <= self.max_time_lost]
        return results
