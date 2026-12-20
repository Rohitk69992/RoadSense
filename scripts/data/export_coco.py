"""Export canonical frozen dataset to COCO JSON format and cross-verify YOLO<->COCO parity."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CFG = REPO_ROOT / "configs" / "dataset_training.yaml"


def _build_coco_json(
    samples_part: pd.DataFrame,
    boxes_part: pd.DataFrame,
    version_name: str,
    part_label: str,
) -> dict[str, Any]:
    boxes_by_sample = {sid: g for sid, g in boxes_part.groupby("sample_id")}
    images_list: list[dict[str, Any]] = []
    annotations_list: list[dict[str, Any]] = []
    ann_id = 1
    for img_id, (_, r) in enumerate(samples_part.sort_values("sample_id").iterrows(), start=1):
        sid = str(r["sample_id"])
        images_list.append({
            "id": img_id,
            "file_name": str(r["export_filename"]),
            "width": int(r["width"]),
            "height": int(r["height"]),
            "roadsense_sample_id": sid,
            "roadsense_source": str(r["dataset_id"]),
            "roadsense_is_negative": bool(r["is_negative"]),
        })
        sb = boxes_by_sample.get(sid)
        if sb is not None and len(sb) > 0:
            for _, b in sb.sort_values("box_id").iterrows():
                x1, y1, x2, y2 = float(b["x_min"]), float(b["y_min"]), float(b["x_max"]), float(b["y_max"])
                bw = round(x2 - x1, 4)
                bh = round(y2 - y1, 4)
                area = round(bw * bh, 4)
                annotations_list.append({
                    "id": ann_id,
                    "image_id": img_id,
                    "category_id": 0,  # Canonical RoadSense class 0: pothole
                    "bbox": [round(x1, 4), round(y1, 4), bw, bh],
                    "area": area,
                    "iscrowd": 0,
                    "segmentation": [],
                    "roadsense_box_id": str(b["box_id"]),
                })
                ann_id += 1
    return {
        "info": {
            "description": f"RoadSense canonical pothole dataset ({version_name} - {part_label})",
            "version": version_name,
            "license": "Academic noncommercial only (includes RDD2020 CC BY-NC 3.0)",
        },
        "licenses": [
            {"id": 1, "name": "CC BY 4.0 (H4, WET)", "url": "https://creativecommons.org/licenses/by/4.0/"},
            {"id": 2, "name": "CC BY-NC 3.0 (RDD2020 India)", "url": "https://creativecommons.org/licenses/by-nc/3.0/"},
        ],
        "categories": [{"id": 0, "name": "pothole", "supercategory": "road_damage"}],
        "images": images_list,
        "annotations": annotations_list,
    }


def _validate_coco_dict(coco: dict[str, Any], yolo_lbl_dir: Path, part: str) -> dict[str, Any]:
    imgs = coco["images"]
    anns = coco["annotations"]
    img_ids = [im["id"] for im in imgs]
    ann_ids = [a["id"] for a in anns]
    if len(img_ids) != len(set(img_ids)):
        raise RuntimeError(f"Duplicate image_id in COCO {part}")
    if len(ann_ids) != len(set(ann_ids)):
        raise RuntimeError(f"Duplicate annotation_id in COCO {part}")
    if len(coco["categories"]) != 1 or coco["categories"][0]["id"] != 0:
        raise RuntimeError(f"Invalid category mapping in COCO {part}")
    im_by_id = {im["id"]: im for im in imgs}
    anns_by_img: dict[int, list[dict[str, Any]]] = {}
    for a in anns:
        im = im_by_id.get(a["image_id"])
        if im is None:
            raise RuntimeError(f"Dangling image_id {a['image_id']} in COCO {part}")
        x, y, w, h = a["bbox"]
        if w <= 0 or h <= 0 or a["area"] <= 0:
            raise RuntimeError(f"Invalid bbox/area in COCO {part}: {a}")
        if x < -1e-3 or y < -1e-3 or x + w > im["width"] + 1e-2 or y + h > im["height"] + 1e-2:
            raise RuntimeError(f"Out-of-bounds COCO bbox in {part}: {a['bbox']} vs ({im['width']},{im['height']})")
        anns_by_img.setdefault(a["image_id"], []).append(a)

    # Cross-check exact YOLO <-> COCO equivalence on every single image & box!
    max_px_err = 0.0
    total_compared = 0
    for im in imgs:
        lbl_p = yolo_lbl_dir / Path(im["file_name"]).with_suffix(".txt").name
        if not lbl_p.is_file():
            raise RuntimeError(f"Missing YOLO label for COCO image {im['file_name']}")
        raw = lbl_p.read_text(encoding="utf-8").strip()
        y_rows = [list(map(float, ln.split())) for ln in raw.splitlines()] if raw else []
        c_rows = anns_by_img.get(im["id"], [])
        if len(y_rows) != len(c_rows):
            raise RuntimeError(f"YOLO vs COCO box count mismatch on {im['file_name']}: {len(y_rows)} vs {len(c_rows)}")
        if not y_rows:
            continue
        iw, ih = im["width"], im["height"]
        y_xyxy = sorted((round((r[1] - r[3] / 2) * iw, 2), round((r[2] - r[4] / 2) * ih, 2), round((r[1] + r[3] / 2) * iw, 2), round((r[2] + r[4] / 2) * ih, 2)) for r in y_rows)
        c_xyxy = sorted((round(a["bbox"][0], 2), round(a["bbox"][1], 2), round(a["bbox"][0] + a["bbox"][2], 2), round(a["bbox"][1] + a["bbox"][3], 2)) for a in c_rows)
        for yb, cb in zip(y_xyxy, c_xyxy):
            err = max(abs(a - b) for a, b in zip(yb, cb))
            max_px_err = max(max_px_err, err)
            if err > 0.1:
                raise RuntimeError(f"YOLO vs COCO coord mismatch on {im['file_name']}: {err:.3f}px")
            total_compared += 1
    return {
        "images": len(imgs),
        "annotations": len(anns),
        "yolo_coco_boxes_compared": total_compared,
        "max_yolo_coco_coord_diff_px": round(max_px_err, 4),
    }


def _render_verification_overlays(
    samples_df: pd.DataFrame,
    coco_by_part: dict[str, dict[str, Any]],
    yolo_root: Path,
    out_dir: Path,
    repo_root: Path,
    per_split: int = 8,
) -> list[str]:
    """Render side-by-side YOLO (red) & COCO (green) bounding box overlay check sheets locally."""
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []
    for part, coco in coco_by_part.items():
        pos_imgs = [im for im in coco["images"] if not im["roadsense_is_negative"]][:per_split]
        if not pos_imgs:
            continue
        anns_by_img: dict[int, list[dict[str, Any]]] = {}
        for a in coco["annotations"]:
            anns_by_img.setdefault(a["image_id"], []).append(a)
        tw, th = 480, 270
        cols = 4
        rows = (len(pos_imgs) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * tw, rows * th + 32), (16, 18, 22))
        dr = ImageDraw.Draw(canvas)
        dr.text((10, 8), f"roadsense_pothole_v1 [{part}] — Red=YOLO export, Green=COCO export (parity check)", fill=(240, 240, 240))
        for i, im_meta in enumerate(pos_imgs):
            img_p = yolo_root / "images" / part / im_meta["file_name"]
            tile = Image.new("RGB", (tw, th), (24, 24, 28))
            td = ImageDraw.Draw(tile)
            with Image.open(img_p) as im:
                im = im.convert("RGB")
                iw, ih = im.size
                sc = min(tw / iw, (th - 22) / ih)
                nw, nh = int(round(iw * sc)), int(round(ih * sc))
                ox, oy = (tw - nw) // 2, 22 + (th - 22 - nh) // 2
                tile.paste(im.resize((nw, nh), Image.Resampling.BILINEAR), (ox, oy))
                # COCO boxes (green, +1px thick outer)
                for a in anns_by_img.get(im_meta["id"], []):
                    bx, by, bw, bh = a["bbox"]
                    td.rectangle([ox + bx * sc - 1, oy + by * sc - 1, ox + (bx + bw) * sc + 1, oy + (by + bh) * sc + 1], outline=(50, 230, 90), width=2)
                # YOLO boxes (red, inner)
                lbl_p = yolo_root / "labels" / part / Path(im_meta["file_name"]).with_suffix(".txt").name
                for ln in lbl_p.read_text(encoding="utf-8").splitlines():
                    ps = ln.split()
                    if len(ps) == 5:
                        _, xc, yc, bw, bh = map(float, ps)
                        x1, y1 = (xc - bw / 2) * iw, (yc - bh / 2) * ih
                        x2, y2 = (xc + bw / 2) * iw, (yc + bh / 2) * ih
                        td.rectangle([ox + x1 * sc, oy + y1 * sc, ox + x2 * sc, oy + y2 * sc], outline=(255, 60, 60), width=1)
            td.text((6, 4), f"{im_meta['roadsense_source']} {im_meta['file_name'][-18:]}", fill=(235, 240, 245))
            r_i, c_i = divmod(i, cols)
            canvas.paste(tile, (c_i * tw, 32 + r_i * th))
        out_p = out_dir / f"export_parity_{part}.jpg"
        canvas.save(out_p, format="JPEG", quality=85)
        saved.append(out_p.relative_to(repo_root).as_posix())
    return saved


def export_coco_dataset(cfg_path: Path = DEFAULT_CFG, repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    ds_root = repo_root / cfg["paths"]["processed_root"] / cfg["dataset_version"]
    samples_df = pd.read_parquet(ds_root / "manifests" / "split_manifest.parquet")
    boxes_df = pd.read_parquet(ds_root / "manifests" / "frozen_boxes.parquet")
    coco_ann_dir = ds_root / "coco" / "annotations"
    coco_ann_dir.mkdir(parents=True, exist_ok=True)
    yolo_root = ds_root / "yolo"

    coco_by_part: dict[str, dict[str, Any]] = {}
    val_stats: dict[str, Any] = {}
    for part in ("train", "val", "test"):
        sp_df = samples_df[samples_df["partition"] == part]
        bx_df = boxes_df[boxes_df["partition"] == part]
        coco = _build_coco_json(sp_df, bx_df, cfg["dataset_version"], part)
        out_j = coco_ann_dir / f"instances_{part}.json"
        tmp = out_j.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(coco, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, out_j)
        val_stats[part] = _validate_coco_dict(coco, yolo_root / "labels" / part, part)
        coco_by_part[part] = coco

    # Also emit RF-DETR-compatible annotation JSON copies (RF-DETR expects train/valid/test/_annotations.coco.json)
    rfdetr_map = {"train": "train", "val": "valid", "test": "test"}
    for src_p, dst_p in rfdetr_map.items():
        rdir = ds_root / "rfdetr" / dst_p
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "_annotations.coco.json").write_text(
            (coco_ann_dir / f"instances_{src_p}.json").read_text(encoding="utf-8"),
            encoding="utf-8",
        )

    # Render ignored local verification overlay sheets
    overlays = _render_verification_overlays(
        samples_df, coco_by_part, yolo_root, ds_root / "verification_overlays", repo_root,
        per_split=int(cfg["export"].get("preview_tiles_per_split", 8)),
    )

    summary = {
        "coco_annotations_dir": coco_ann_dir.relative_to(repo_root).as_posix(),
        "rfdetr_annotations_dir": (ds_root / "rfdetr").relative_to(repo_root).as_posix(),
        "validation_by_partition": val_stats,
        "verification_overlays": overlays,
        "validation_status": "PASS",
    }
    (ds_root / "manifests" / "coco_export_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(export_coco_dataset(), indent=2))
