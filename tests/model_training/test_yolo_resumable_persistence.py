"""Focused tests for YOLO11n callback-based mid-training persistence, interruption/resume, and Colab startup helpers."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tarfile
import types
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.training.architectures.yolo_adapter import (
    YoloDrivePersistenceCallback,
    resolve_yolo_data_yaml,
    train_yolo,
)
from scripts.training.checkpointing import verify_resume_compatibility
from scripts.training.train import run_experiment


class _FakeTorch:
    """Minimal torch stub exposing load/cuda for local non-GPU interruption tests."""

    __version__ = "2.14.1+stub"
    version = types.SimpleNamespace(cuda=None)

    class _Cuda:
        @staticmethod
        def is_available() -> bool:
            return False

        @staticmethod
        def reset_peak_memory_stats() -> None:
            pass

        @staticmethod
        def max_memory_allocated() -> int:
            return 0

        @staticmethod
        def empty_cache() -> None:
            pass

    cuda = _Cuda()

    @staticmethod
    def load(path: str, map_location: str = "cpu", weights_only: bool = False) -> dict[str, Any]:
        return json.loads(Path(path).read_text(encoding="utf-8"))


class _FakeResults:
    def __init__(self) -> None:
        self.results_dict = {
            "metrics/precision(B)": 0.80,
            "metrics/recall(B)": 0.70,
            "metrics/mAP50(B)": 0.75,
            "metrics/mAP50-95(B)": 0.45,
        }


def _install_fake_ultralytics(monkeypatch: pytest.MonkeyPatch, interrupt_at_epoch: int | None = None, state_log: list[dict[str, Any]] | None = None) -> None:
    """Simulate official Ultralytics BaseTrainer callback ordering:
    - writes last.pt (with optimizer, scaler, epoch, best_fitness) and best.pt
    - fires on_model_save BEFORE strip_optimizer
    - optionally raises KeyboardInterrupt mid-training
    - strips optimizer from final last.pt before firing on_train_end
    """
    fake_torch = _FakeTorch()
    monkeypatch.setitem(sys.modules, "torch", fake_torch)

    class _FakeTrainer:
        def __init__(self, save_dir: Path, epochs: int, start_epoch: int, batch_size: int) -> None:
            self.save_dir = save_dir
            self.weights_dir = save_dir / "weights"
            self.weights_dir.mkdir(parents=True, exist_ok=True)
            self.last = self.weights_dir / "last.pt"
            self.best = self.weights_dir / "best.pt"
            self.epochs = epochs
            self.epoch = start_epoch
            self.batch_size = batch_size
            self.best_fitness = 0.0
            self.stop = False

    class _FakeYOLO:
        def __init__(self, weights_path: str) -> None:
            self.weights_path = weights_path
            self.callbacks: dict[str, list[Any]] = {}
            self.trainer: _FakeTrainer | None = None

        def add_callback(self, event: str, fn: Any) -> None:
            self.callbacks.setdefault(event, []).append(fn)

        def _fire(self, event: str) -> None:
            for fn in self.callbacks.get(event, []):
                fn(self.trainer)

        def train(self, **kwargs: Any) -> _FakeResults:
            is_resume = bool(kwargs.get("resume", False))
            if is_resume:
                ckpt = json.loads(Path(self.weights_path).read_text(encoding="utf-8"))
                assert ckpt["optimizer"] is not None, "Cannot resume from stripped checkpoint!"
                start_ep = int(ckpt["epoch"]) + 1
                total_ep = int(ckpt["train_args"]["epochs"])
                save_dir = Path(ckpt["train_args"]["save_dir"])
                batch = int(ckpt["train_args"]["batch"])
                prev_best = float(ckpt["best_fitness"])
            else:
                start_ep = 0
                total_ep = int(kwargs["epochs"])
                save_dir = Path(kwargs["project"]) / str(kwargs["name"])
                batch = int(kwargs["batch"])
                prev_best = 0.0
                # Verify data_resolved.yaml has an absolute path (never '.')
                dy = yaml.safe_load(Path(kwargs["data"]).read_text(encoding="utf-8"))
                assert Path(dy["path"]).is_absolute(), f"data.yaml path was not resolved: {dy['path']}"

            self.trainer = _FakeTrainer(save_dir, total_ep, start_ep, batch)
            self.trainer.best_fitness = prev_best
            if state_log is not None:
                state_log.append({"is_resume": is_resume, "start_ep": start_ep, "total_ep": total_ep, "weights": self.weights_path})

            for ep in range(start_ep, total_ep):
                self.trainer.epoch = ep
                fitness = 0.2 + 0.1 * ep
                ckpt_payload = {
                    "epoch": ep,
                    "best_fitness": max(self.trainer.best_fitness, fitness),
                    "optimizer": {"step": ep + 1},
                    "scaler": {"scale": 1024.0},
                    "ema": {"updates": ep + 1},
                    "train_args": {"epochs": total_ep, "batch": batch, "save_dir": str(save_dir)},
                }
                self.trainer.last.write_text(json.dumps(ckpt_payload), encoding="utf-8")
                if fitness > self.trainer.best_fitness:
                    self.trainer.best_fitness = fitness
                    self.trainer.best.write_text(json.dumps(ckpt_payload), encoding="utf-8")
                (save_dir / "results.csv").write_text(f"epoch,metrics/mAP50-95(B)\n{ep},{fitness:.3f}\n", encoding="utf-8")
                (save_dir / "args.yaml").write_text(f"epochs: {total_ep}\n", encoding="utf-8")
                # Official Ultralytics fires on_model_save BEFORE strip_optimizer()
                self._fire("on_model_save")
                if interrupt_at_epoch is not None and ep == interrupt_at_epoch and not is_resume:
                    raise KeyboardInterrupt(f"Simulated Colab disconnect at epoch {ep}")

            # Simulate Ultralytics strip_optimizer() on final epoch before on_train_end()
            stripped = {"epoch": -1, "optimizer": None, "scaler": None, "ema": None, "best_fitness": self.trainer.best_fitness}
            self.trainer.last.write_text(json.dumps(stripped), encoding="utf-8")
            self.trainer.best.write_text(json.dumps(stripped), encoding="utf-8")
            (save_dir / "results.png").write_bytes(b"PNG")
            self._fire("on_train_end")
            return _FakeResults()

    fake_ultra = types.SimpleNamespace(YOLO=_FakeYOLO)
    monkeypatch.setitem(sys.modules, "ultralytics", fake_ultra)


def _setup_mini_env(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    ds_root = tmp_path / "dataset"
    yolo_dir = ds_root / "yolo"
    yolo_dir.mkdir(parents=True)
    (ds_root / "manifests").mkdir(parents=True)
    (yolo_dir / "data.yaml").write_text("path: .\ntrain: images/train\nval: images/val\ntest: images/test\nnc: 1\nnames:\n  0: pothole\n", encoding="utf-8")
    (ds_root / "manifests" / "dataset_version.json").write_text(json.dumps({
        "dataset_version": "roadsense_pothole_v1",
        "dataset_fingerprint": "fp_test_123",
    }), encoding="utf-8")
    drive_root = tmp_path / "drive" / "RoadSense"
    (drive_root / "checkpoints").mkdir(parents=True)
    (drive_root / "experiments").mkdir(parents=True)
    exp_yaml = tmp_path / "yolo11n_test.yaml"
    exp_yaml.write_text(yaml.safe_dump({
        "experiment_id": "EXP-001",
        "model_family": "yolo",
        "architecture": "YOLO11n",
        "pretrained_checkpoint": "yolo11n.pt",
        "seed": 42,
        "training": {"epochs": 4, "smoke_epochs": 2, "imgsz": 640, "batch_size": 4, "drive_persist_every_epochs": 1, "smoke_drive_persist_every_epochs": 1},
        "augmentation": {},
        "oom_fallback_batches": [4, 2],
    }), encoding="utf-8")
    return ds_root, drive_root, tmp_path / "runs", exp_yaml


def test_resolve_yolo_data_yaml_preserves_source(tmp_path: Path) -> None:
    ydir = tmp_path / "yolo"
    ydir.mkdir()
    src = ydir / "data.yaml"
    orig_text = "path: .\ntrain: images/train\nval: images/val\ntest: images/test\nnc: 1\nnames:\n  0: pothole\n"
    src.write_text(orig_text, encoding="utf-8")
    resolved = resolve_yolo_data_yaml(src, tmp_path / "run")
    parsed = yaml.safe_load(resolved.read_text(encoding="utf-8"))
    assert parsed["path"] == ydir.resolve().as_posix()
    assert src.read_text(encoding="utf-8") == orig_text  # original unchanged!


def test_yolo_mid_training_persistence_interrupt_and_resume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ds_root, drive_root, runs_root, exp_yaml = _setup_mini_env(tmp_path)
    log: list[dict[str, Any]] = []

    # 1. Run intentionally interrupted at epoch 1 (2nd epoch of 4)
    _install_fake_ultralytics(monkeypatch, interrupt_at_epoch=1, state_log=log)
    with pytest.raises(KeyboardInterrupt):
        run_experiment(exp_yaml, ds_root, runs_root, drive_root=drive_root, smoke=False, resume=False)

    ckpt_dir = drive_root / "checkpoints" / "EXP-001"
    assert (ckpt_dir / "latest.pt").is_file()
    assert (ckpt_dir / "best.pt").is_file()
    meta_l = json.loads((ckpt_dir / "latest.meta.json").read_text(encoding="utf-8"))
    assert meta_l["experiment_id"] == "EXP-001"
    assert meta_l["epoch"] == 1
    assert meta_l["resumable"] is True
    assert meta_l["has_optimizer"] is True
    assert meta_l["has_scaler"] is True
    assert (ckpt_dir / "results.csv").is_file()

    # Registry recorded INTERRUPTED state!
    reg = json.loads((drive_root / "experiments" / "registry.json").read_text(encoding="utf-8"))
    assert reg[0]["status"] == "INTERRUPTED"

    # 2. Verify smoke checkpoint cannot masquerade as full run (and vice versa)
    ok_bad_id, _, reason = verify_resume_compatibility(ckpt_dir, "YOLO11n", "fp_test_123", "latest", expected_experiment_id="EXP-001_SMOKE")
    assert ok_bad_id is False and "Experiment ID mismatch" in reason

    # 3. Resume EXP-001 from epoch 1 -> finishes epochs 2 and 3!
    _install_fake_ultralytics(monkeypatch, interrupt_at_epoch=None, state_log=log)
    res = run_experiment(exp_yaml, ds_root, runs_root, drive_root=drive_root, smoke=False, resume=True)
    assert res["status"] == "COMPLETE"
    assert log[-1]["is_resume"] is True and log[-1]["start_ep"] == 2 and log[-1]["total_ep"] == 4
    # Crucially: on_train_end stripped last.pt, so callback MUST NOT have clobbered resumable latest.pt!
    meta_after = json.loads((ckpt_dir / "latest.meta.json").read_text(encoding="utf-8"))
    assert meta_after["resumable"] is True and meta_after["epoch"] == 3 and meta_after["has_optimizer"] is True
    assert (ckpt_dir / "results.png").is_file()
    # Final best.pt updated cleanly
    assert res["extra_metrics"]["drive_best_saves"] >= 1
    assert res["extra_metrics"]["drive_latest_saves"] >= 1


def test_smoke_and_full_experiments_are_completely_separated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ds_root, drive_root, runs_root, exp_yaml = _setup_mini_env(tmp_path)
    _install_fake_ultralytics(monkeypatch, interrupt_at_epoch=None)
    run_experiment(exp_yaml, ds_root, runs_root, drive_root=drive_root, smoke=True, resume=False)
    assert (drive_root / "checkpoints" / "EXP-001_SMOKE" / "latest.meta.json").is_file()
    assert not (drive_root / "checkpoints" / "EXP-001").exists()
    smoke_meta = json.loads((drive_root / "checkpoints" / "EXP-001_SMOKE" / "latest.meta.json").read_text(encoding="utf-8"))
    assert smoke_meta["experiment_id"] == "EXP-001_SMOKE"
    assert smoke_meta["smoke"] is True

    # Attempting to resume FULL using SMOKE directory must fail!
    ok, _, _ = verify_resume_compatibility(drive_root / "checkpoints" / "EXP-001_SMOKE", "YOLO11n", "fp_test_123", "latest", expected_experiment_id="EXP-001")
    assert ok is False


def test_bounded_persistence_frequency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "torch", _FakeTorch())
    dest = tmp_path / "ckpt"
    cb = YoloDrivePersistenceCallback(dest, {"experiment_id": "EXP-001", "architecture": "YOLO11n", "dataset_fingerprint": "fp"}, persist_every_epochs=5)
    tdir = tmp_path / "run"
    (tdir / "weights").mkdir(parents=True)
    last_p = tdir / "weights" / "last.pt"
    best_p = tdir / "weights" / "best.pt"
    best_p.write_text(json.dumps({"epoch": 0, "optimizer": {"s": 1}, "best_fitness": 0.5}), encoding="utf-8")

    for ep in range(10):
        last_p.write_text(json.dumps({"epoch": ep, "optimizer": {"s": ep}, "best_fitness": 0.5}), encoding="utf-8")
        tr = types.SimpleNamespace(epoch=ep, epochs=10, best_fitness=0.5, best=best_p, last=last_p, save_dir=tdir, stop=False)
        cb.on_model_save(tr)
    # Persists on ep 0 (best+ep0), ep 4 ((4+1)%5==0), ep 9 (final+multiple of 5) -> 3 saves instead of 10!
    assert cb.latest_saves_count == 3
    assert cb.best_saves_count == 1


def test_extract_in_colab_helper_end_to_end(tmp_path: Path) -> None:
    src_tree = tmp_path / "src"
    for part in ("train", "val", "test"):
        (src_tree / "images" / part).mkdir(parents=True)
        (src_tree / "images" / part / f"{part}_0.jpg").write_bytes(b"JPG")
        (src_tree / "yolo" / "labels" / part).mkdir(parents=True)
        (src_tree / "yolo" / "labels" / part / f"{part}_0.txt").write_text("", encoding="utf-8")
    (src_tree / "yolo" / "data.yaml").write_text("path: .\ntrain: images/train\nval: images/val\ntest: images/test\nnc: 1\nnames:\n  0: pothole\n", encoding="utf-8")
    (src_tree / "manifests").mkdir(parents=True)
    (src_tree / "manifests" / "dataset_version.json").write_text(json.dumps({
        "dataset_fingerprint": "fp_mini",
        "primary_by_partition": {"train": 1, "val": 1, "test": 1},
    }), encoding="utf-8")

    arc = tmp_path / "roadsense_pothole_v1.tar"
    with tarfile.open(arc, "w:") as tf:
        for item in src_tree.rglob("*"):
            if item.is_file():
                tf.add(item, arcname=item.relative_to(src_tree).as_posix())
    sha = hashlib.sha256(arc.read_bytes()).hexdigest()
    helper = REPO_ROOT / "data" / "cloud_packages" / "extract_in_colab.py"
    dest = tmp_path / "extracted"

    # Bad SHA must fail!
    bad = subprocess.run([sys.executable, str(helper), "--archive", str(arc), "--dest", str(dest), "--expected-sha256", "0" * 64], capture_output=True, text=True)
    assert bad.returncode != 0

    # Good SHA must extract, write data_resolved.yaml, and create per-archive marker!
    good = subprocess.run([sys.executable, str(helper), "--archive", str(arc), "--dest", str(dest), "--expected-sha256", sha], capture_output=True, text=True)
    assert good.returncode == 0, good.stderr
    assert (dest / ".roadsense_pothole_v1.extracted_ok").is_file()
    res_yaml = yaml.safe_load((dest / "roadsense_pothole_v1" / "yolo" / "data_resolved.yaml").read_text(encoding="utf-8"))
    assert Path(res_yaml["path"]).is_absolute()
