"""Export canonical frozen dataset (roadsense_pothole_v1) to YOLO format using NTFS hardlinks."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CFG = REPO_ROOT / "configs" / "dataset_training.yaml"


def _link_or_copy(src: Path, dst: Path, use_hardlink: bool = True) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    if use_hardlink:
        try:
            os.link(src, dst)
            return
        except OSError:
            pass
    shutil.copy2(src, dst)


def export_yolo_dataset(cfg_path: Path = DEFAULT_CFG, repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    ds_root = repo_root / cfg["paths"]["processed_root"] / cfg["dataset_version"]
    samples_df = pd.read_parquet(ds_root / "manifests" / "split_manifest.parquet")
    boxes_df = pd.read_parquet(ds_root / "manifests" / "frozen_boxes.parquet")
    yolo_root = ds_root / "yolo"

    use_hl = bool(cfg["export"]["use_hardlinks_locally"])
    boxes_by_sample = {sid: g for sid, g in boxes_df.groupby("sample_id")}

    for part in ("train", "val", "test"):
        (yolo_root / "images" / part).mkdir(parents=True, exist_ok=True)
        (yolo_root / "labels" / part).mkdir(parents=True, exist_ok=True)

    counts = {"images": {"train": 0, "val": 0, "test": 0}, "boxes": {"train": 0, "val": 0, "test": 0}, "empty_labels": {"train": 0, "val": 0, "test": 0}}
    invalid_lines = 0

    for _, r in samples_df.iterrows():
        part = str(r["partition"])
        sid = str(r["sample_id"])
        src_img = (repo_root / str(r["rel_image_path"])).resolve()
        dst_img = yolo_root / "images" / part / str(r["export_filename"])
        _link_or_copy(src_img, dst_img, use_hardlink=use_hl)

        lbl_name = Path(str(r["export_filename"])).with_suffix(".txt").name
        dst_lbl = yolo_root / "labels" / part / lbl_name
        sb = boxes_by_sample.get(sid)
        iw = float(r["width"])
        ih = float(r["height"])
        lines: list[str] = []
        if sb is not None and len(sb) > 0:
            for _, b in sb.iterrows():
                x1, y1, x2, y2 = float(b["x_min"]), float(b["y_min"]), float(b["x_max"]), float(b["y_max"])
                # Safety clamp strictly to [0, iw] / [0, ih] for normalized representation validation
                cx = ((x1 + x2) * 0.5) / iw
                cy = ((y1 + y2) * 0.5) / ih
                bw = (x2 - x1) / iw
                bh = (y2 - y1) / ih
                if not (0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0 and 0.0 < bw <= 1.0 and 0.0 < bh <= 1.0):
                    invalid_lines += 1
                    continue
                lines.append(f"0 {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
            counts["boxes"][part] += len(lines)
        else:
            counts["empty_labels"][part] += 1

        tmp = dst_lbl.with_suffix(".txt.tmp")
        tmp.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        os.replace(tmp, dst_lbl)
        counts["images"][part] += 1

    # Write portable POSIX data.yaml (relative path so Colab/Linux/Windows all work cleanly)
    data_yaml = {
        "path": ".",
        "train": "images/train",
        "val": "images/val",
        "test": "images/test",
        "nc": 1,
        "names": {0: "pothole"},
    }
    (yolo_root / "data.yaml").write_text(yaml.safe_dump(data_yaml, sort_keys=False), encoding="utf-8")

    # Validate every exported image/label pair and line syntax
    verified_pairs = 0
    for part in ("train", "val", "test"):
        imgs = sorted((yolo_root / "images" / part).iterdir())
        lbls = sorted((yolo_root / "labels" / part).iterdir())
        if len(imgs) != len(lbls):
            raise RuntimeError(f"YOLO image/label count mismatch in {part}: {len(imgs)} vs {len(lbls)}")
        for lp in lbls:
            txt = lp.read_text(encoding="utf-8").strip()
            if txt:
                for ln in txt.splitlines():
                    ps = ln.split()
                    if len(ps) != 5 or ps[0] != "0":
                        raise RuntimeError(f"Invalid YOLO line in {lp.name}: {ln}")
                    vals = [float(v) for v in ps[1:]]
                    if not (0.0 <= vals[0] <= 1.0 and 0.0 <= vals[1] <= 1.0 and 0.0 < vals[2] <= 1.0 and 0.0 < vals[3] <= 1.0):
                        raise RuntimeError(f"Out-of-range YOLO box in {lp.name}: {ln}")
        verified_pairs += len(imgs)

    if invalid_lines > 0:
        raise RuntimeError(f"Detected {invalid_lines} out-of-range boxes during YOLO export")

    summary = {
        "yolo_root": yolo_root.relative_to(repo_root).as_posix(),
        "verified_pairs": verified_pairs,
        "invalid_lines": invalid_lines,
        **counts,
        "validation_status": "PASS",
    }
    (ds_root / "manifests" / "yolo_export_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(export_yolo_dataset(), indent=2))
