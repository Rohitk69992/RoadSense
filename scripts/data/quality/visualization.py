"""Stage 16 local primary-only visual QA contact sheets and static HTML review interface."""
from __future__ import annotations

import collections
import html
import json
import math
import random
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps

from .annotation_adapters import CanonicalBox
from .checkpoint import atomic_write_text

_CLASS_COLORS = {
    "pothole": (255, 64, 64),
    "non_pothole": (64, 180, 255),
    "ambiguous_pothole": (255, 196, 0),
    "unknown": (220, 64, 255),
}


def _render_tile(
    row: dict[str, Any],
    sboxes: list[CanonicalBox],
    repo_root: Path,
    tile_w: int,
    tile_h: int,
    label_suffix: str = "",
) -> Image.Image:
    canvas = Image.new("RGB", (tile_w, tile_h), (24, 26, 30))
    draw = ImageDraw.Draw(canvas)
    banner_h = 28
    avail_h = tile_h - banner_h
    img_path = (repo_root / row["rel_image_path"]).resolve()
    try:
        with Image.open(img_path) as im:
            if int(row.get("exif_orientation", 1)) != 1:
                im = ImageOps.exif_transpose(im)
            im = im.convert("RGB")
            iw, ih = im.size
            scale = min(tile_w / max(1, iw), avail_h / max(1, ih))
            nw = max(1, int(round(iw * scale)))
            nh = max(1, int(round(ih * scale)))
            off_x = (tile_w - nw) // 2
            off_y = banner_h + (avail_h - nh) // 2
            resized = im.resize((nw, nh), Image.Resampling.BILINEAR)
            canvas.paste(resized, (off_x, off_y))
            for b in sboxes:
                color = _CLASS_COLORS.get(b.canonical_class, (255, 255, 255))
                x1 = off_x + b.x_min * scale
                y1 = off_y + b.y_min * scale
                x2 = off_x + b.x_max * scale
                y2 = off_y + b.y_max * scale
                draw.rectangle([x1, y1, x2, y2], outline=color, width=2)
    except Exception as exc:
        draw.text((8, banner_h + 20), f"LOAD ERROR: {str(exc)[:48]}", fill=(255, 100, 100))

    draw.rectangle([0, 0, tile_w, banner_h], fill=(16, 18, 22))
    text = f"{row['dataset_id']}/{row['original_split']} {row['sample_id'][-6:]} p={row['pothole_annotation_count']} {label_suffix}"
    draw.text((6, 7), text[:66], fill=(235, 240, 248))
    return canvas


def _save_contact_sheet(
    tiles: list[Image.Image],
    out_path: Path,
    tile_w: int,
    tile_h: int,
    cols: int,
    title: str,
    jpeg_quality: int,
) -> None:
    if not tiles:
        return
    rows = math.ceil(len(tiles) / cols)
    header_h = 36
    sheet = Image.new("RGB", (cols * tile_w, header_h + rows * tile_h), (12, 14, 18))
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), f"RoadSense Phase 1.3 (PRIMARY ONLY - PENDING HUMAN REVIEW) | {title} ({len(tiles)} samples)", fill=(245, 245, 245))
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        sheet.paste(t, (c * tile_w, header_h + r * tile_h))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=jpeg_quality, optimize=True)


def _render_pair_sheet(
    pairs: list[dict[str, Any]],
    rows_by_id: dict[str, dict[str, Any]],
    boxes_by_sample: dict[str, list[CanonicalBox]],
    repo_root: Path,
    out_path: Path,
    tile_w: int,
    tile_h: int,
    jpeg_quality: int,
    title: str,
) -> int:
    if not pairs:
        return 0
    selected = pairs[:8]
    header_h = 36
    sheet = Image.new("RGB", (2 * tile_w + 16, header_h + len(selected) * (tile_h + 6)), (12, 14, 18))
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), f"RoadSense Phase 1.3 Duplicate Review (PRIMARY ONLY) | {title} ({len(selected)} pairs)", fill=(245, 245, 245))
    for idx, p in enumerate(selected):
        ra = rows_by_id[p["sample_a"]]
        rb = rows_by_id[p["sample_b"]]
        tag = f"SSIM={p.get('ssim')} dH={p.get('dhash_dist')} pH={p.get('phash_dist')}"
        ta = _render_tile(ra, boxes_by_sample.get(p["sample_a"], []), repo_root, tile_w, tile_h, tag)
        tb = _render_tile(rb, boxes_by_sample.get(p["sample_b"], []), repo_root, tile_w, tile_h, p.get("tier", "")[:16])
        y = header_h + idx * (tile_h + 6)
        sheet.paste(ta, (0, y))
        sheet.paste(tb, (tile_w + 16, y))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=jpeg_quality, optimize=True)
    return len(selected)


def generate_visual_review_artifacts(
    canonical_rows: list[dict[str, Any]],
    boxes: list[CanonicalBox],
    exact_dup_groups: list[dict[str, Any]],
    near_dup_pairs: list[dict[str, Any]],
    img_metrics_by_id: dict[str, dict[str, Any]],
    review_dir: Path,
    repo_root: Path,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Generate deterministic primary-corpus-only contact sheets & offline HTML viewer.

    Strictly excludes blind external evaluation images (COC, IT, BN) from rendered sheets.
    """
    vcfg = cfg["visualization"]
    n_per = int(vcfg["samples_per_sheet"])
    tw = int(vcfg["tile_width"])
    th = int(vcfg["tile_height"])
    jq = int(vcfg["jpeg_quality"])
    rng = random.Random(int(cfg["random_seed"]))
    sheets_dir = review_dir / "sheets"
    sheets_dir.mkdir(parents=True, exist_ok=True)

    rows_by_id = {r["sample_id"]: r for r in canonical_rows}
    primary_rows = [r for r in canonical_rows if r["role"] == "primary_development" and r["decode_status"] == "OK"]
    boxes_by_sample: dict[str, list[CanonicalBox]] = collections.defaultdict(list)
    for b in boxes:
        boxes_by_sample[b.sample_id].append(b)

    def pick_stratified(pool: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
        if len(pool) <= k:
            return sorted(pool, key=lambda r: r["sample_id"])
        by_ds: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for r in pool:
            by_ds[r["dataset_id"]].append(r)
        for v in by_ds.values():
            v.sort(key=lambda r: r["sample_id"])
            rng.shuffle(v)
        chosen: list[dict[str, Any]] = []
        ds_keys = sorted(by_ds.keys())
        idx = 0
        while len(chosen) < k and any(by_ds.values()):
            d = ds_keys[idx % len(ds_keys)]
            if by_ds[d]:
                chosen.append(by_ds[d].pop())
            idx += 1
        return chosen

    def max_rel_area(r: dict[str, Any]) -> float:
        sb = [b for b in boxes_by_sample.get(r["sample_id"], []) if b.canonical_class == "pothole"]
        if not sb:
            return 0.0
        return max((b.x_max - b.x_min) * (b.y_max - b.y_min) / max(1.0, b.image_width * b.image_height) for b in sb)

    def min_short_640(r: dict[str, Any]) -> float:
        sb = [b for b in boxes_by_sample.get(r["sample_id"], []) if b.canonical_class == "pothole"]
        if not sb:
            return 9999.0
        vals = []
        for b in sb:
            sc = 640.0 / max(1.0, float(max(b.image_width, b.image_height)))
            vals.append(min((b.x_max - b.x_min) * sc, (b.y_max - b.y_min) * sc))
        return min(vals)

    pos_primary = [r for r in primary_rows if r["pothole_annotation_count"] > 0]
    categories: list[tuple[str, str, list[dict[str, Any]], str]] = [
        ("valid_positives", "Valid pothole positives (stratified)", pick_stratified([r for r in pos_primary if r["bbox_validity"] in ("VALID", "VALID_WITH_WARNING")], n_per), "Primary positive samples across H4, RDD20, WET."),
        ("small_potholes", "Smallest projected potholes (<640px scale)", sorted(pos_primary, key=min_short_640)[:n_per], "Smallest pothole boxes after 640px letterbox scaling."),
        ("large_potholes", "Largest pothole boxes (by image area fraction)", sorted(pos_primary, key=max_rel_area, reverse=True)[:n_per], "Largest relative-area pothole annotations."),
        ("multiple_potholes", "Multiple potholes per frame (>=3 boxes)", pick_stratified([r for r in pos_primary if r["pothole_annotation_count"] >= 3], n_per), "Crowded multi-pothole frames."),
        ("empty_labels_hrp4k", "HRP4K author-designated empty labels", pick_stratified([r for r in primary_rows if r["dataset_id"] == "H4" and r["negative_category"] == "AUTHOR_DESIGNATED_NEGATIVE_UNAUDITED"], n_per), "Stratified sample of H4 intentional negatives (pending human audit for missed potholes)."),
        ("rdd20_uncertain_neg_cracks", "RDD20 no-D40 cracks-only frames", pick_stratified([r for r in primary_rows if r["dataset_id"] == "RDD20" and r["negative_category"] == "UNCERTAIN_NEGATIVE_CRACKS_ONLY"], n_per), "RDD20 frames with D00/D10/D20 cracks but no D40 (uncertain negatives / hard negatives)."),
        ("rdd20_uncertain_neg_empty", "RDD20 empty XML frames (0 objects)", pick_stratified([r for r in primary_rows if r["dataset_id"] == "RDD20" and r["negative_category"] == "UNCERTAIN_NEGATIVE_EMPTY_XML"], n_per), "RDD20 XMLs with zero objects (pending audit for missed potholes)."),
        ("flagged_or_review_boxes", "Invalid / review / repairable box candidates", pick_stratified([r for r in primary_rows if r["bbox_validity"] in ("HAS_INVALID", "REQUIRES_HUMAN_REVIEW", "HAS_REPAIRABLE")], n_per), "Boxes flagged for geometry, duplicate box, boundary, or cross-repr review."),
        ("format_disagreements", "Dual-format XML/JSON vs TXT disagreements", pick_stratified([r for r in primary_rows if r["cross_repr_status"] not in ("MATCH", "SINGLE_REPRESENTATION")], n_per), "Images where dual representations differed beyond tolerance."),
        ("wet_and_glare_candidates", "Specular glare / wet-road heuristic candidates", pick_stratified([r for r in primary_rows if img_metrics_by_id[r["sample_id"]].get("wet_glare_heuristic")], n_per), "Heuristic specular reflection proxy (NOT verified rain labels)."),
        ("dark_images", "Darkest primary images (luma_mean < 50)", sorted(primary_rows, key=lambda r: r["luma_mean"])[:n_per], "Lowest mean luminance primary frames."),
        ("low_sharpness_images", "Lowest Laplacian sharpness (blur candidates)", sorted(primary_rows, key=lambda r: r["laplacian_var_640"])[:n_per], "Lowest normalized 640px Laplacian variance frames."),
        ("hard_negative_candidates", "Hard-negative shadow/glare/crack candidates", pick_stratified([r for r in primary_rows if r["pothole_annotation_count"] == 0 and (img_metrics_by_id[r["sample_id"]].get("shadow_heuristic") or img_metrics_by_id[r["sample_id"]].get("wet_glare_heuristic") or r["non_pothole_count"] > 0)], n_per), "Primary zero-pothole scenes with shadows, glare, or labeled cracks."),
    ]

    generated_sheets: list[dict[str, Any]] = []
    for key, title, sample_rows, desc in categories:
        if not sample_rows:
            continue
        tiles = [_render_tile(r, boxes_by_sample.get(r["sample_id"], []), repo_root, tw, th) for r in sample_rows]
        out_p = sheets_dir / f"{key}.jpg"
        _save_contact_sheet(tiles, out_p, tw, th, 4, title, jq)
        generated_sheets.append(
            {
                "id": key,
                "title": title,
                "description": desc,
                "sample_count": len(sample_rows),
                "file": f"sheets/{key}.jpg",
                "review_status": "PENDING_HUMAN_REVIEW",
                "sample_ids": [r["sample_id"] for r in sample_rows],
            }
        )

    # Pair sheets for primary-only exact and near duplicates
    prim_exact_pairs: list[dict[str, Any]] = []
    for g in exact_dup_groups:
        if not g["cross_role_primary_external"] and all(m["role"] == "primary_development" for m in g["members"]):
            ms = g["members"]
            prim_exact_pairs.append(
                {
                    "sample_a": ms[0]["sample_id"],
                    "sample_b": ms[1]["sample_id"],
                    "ssim": 1.0,
                    "dhash_dist": 0,
                    "phash_dist": 0,
                    "tier": "CONFLICT" if g["annotation_conflict"] else g["match_type"],
                }
            )
    prim_near_pairs = [
        p
        for p in near_dup_pairs
        if not p["cross_role_primary_external"]
        and p["role_a"] == "primary_development"
        and p["role_b"] == "primary_development"
        and p["tier"] in ("CONFIRMED_NEAR_DUPLICATE", "SUSPECTED_NEAR_DUPLICATE")
    ]
    prim_near_pairs.sort(key=lambda p: (0 if p["tier"] == "CONFIRMED_NEAR_DUPLICATE" else 1, -(p["ssim"] or 0.0)))

    ex_cnt = _render_pair_sheet(
        prim_exact_pairs, rows_by_id, boxes_by_sample, repo_root,
        sheets_dir / "exact_duplicate_pairs.jpg", tw, th, jq, "Exact duplicate pairs (primary only)",
    )
    if ex_cnt:
        generated_sheets.append({
            "id": "exact_duplicate_pairs",
            "title": "Exact duplicate pairs (primary only)",
            "description": "Byte/pixel-identical primary image pairs for label conflict verification.",
            "sample_count": ex_cnt,
            "file": "sheets/exact_duplicate_pairs.jpg",
            "review_status": "PENDING_HUMAN_REVIEW",
            "sample_ids": [],
        })

    nr_cnt = _render_pair_sheet(
        prim_near_pairs, rows_by_id, boxes_by_sample, repo_root,
        sheets_dir / "near_duplicate_pairs.jpg", tw, th, jq, "Near-duplicate pairs (primary only)",
    )
    if nr_cnt:
        generated_sheets.append({
            "id": "near_duplicate_pairs",
            "title": "Near-duplicate pairs (primary only)",
            "description": "Confirmed and suspected near-duplicate primary image pairs sorted by SSIM.",
            "sample_count": nr_cnt,
            "file": "sheets/near_duplicate_pairs.jpg",
            "review_status": "PENDING_HUMAN_REVIEW",
            "sample_ids": [],
        })

    # Write zero-CDN offline local HTML viewer
    _write_html_viewer(review_dir / "index.html", generated_sheets)
    return {
        "review_dir_rel": "data/quality/review",
        "html_viewer_rel": "data/quality/review/index.html",
        "sheets_generated": len(generated_sheets),
        "sheets": generated_sheets,
        "external_eval_excluded_from_sheets": True,
        "human_review_completed": False,
        "human_review_note": (
            "Contact sheets and offline HTML viewer generated locally under ignored data/quality/review/. "
            "No dataset images were uploaded to third-party services. Human visual review remains PENDING."
        ),
    }


def _write_html_viewer(out_path: Path, sheets: list[dict[str, Any]]) -> None:
    cards = []
    for s in sheets:
        cards.append(
            f"""
            <article class="card" data-status="{html.escape(s['review_status'])}">
              <header>
                <h2>{html.escape(s['title'])}</h2>
                <span class="badge">{html.escape(s['review_status'])}</span>
              </header>
              <p class="desc">{html.escape(s['description'])} ({s['sample_count']} items)</p>
              <a href="{html.escape(s['file'])}" target="_blank">
                <img loading="lazy" src="{html.escape(s['file'])}" alt="{html.escape(s['title'])}"/>
              </a>
            </article>
            """
        )
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>RoadSense Phase 1.3 — Local Visual QA Viewer (Primary Only)</title>
<style>
  :root {{ color-scheme: dark; --bg: #0f1218; --card: #171c26; --border: #2a3242; --fg: #e8edf5; --muted: #9aa7bd; --accent: #f59e0b; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, sans-serif; background: var(--bg); color: var(--fg); }}
  header.top {{ padding: 18px 24px; border-bottom: 1px solid var(--border); background: #131722; }}
  header.top h1 {{ margin: 0 0 6px; font-size: 20px; }}
  header.top p {{ margin: 0; color: var(--muted); font-size: 13px; }}
  .legend {{ margin-top: 8px; font-size: 12px; color: var(--muted); }}
  .dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; vertical-align: middle; }}
  main {{ padding: 20px 24px; display: grid; grid-template-columns: repeat(auto-fit, minmax(560px, 1fr)); gap: 18px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
  .card header {{ display: flex; justify-content: space-between; align-items: center; padding: 12px 14px 4px; gap: 10px; }}
  .card h2 {{ margin: 0; font-size: 15px; }}
  .badge {{ font-size: 11px; padding: 2px 8px; border-radius: 999px; background: rgba(245, 158, 11, 0.16); color: var(--accent); border: 1px solid rgba(245, 158, 11, 0.4); white-space: nowrap; }}
  .desc {{ margin: 0 14px 10px; font-size: 12px; color: var(--muted); }}
  .card img {{ width: 100%; height: auto; display: block; border-top: 1px solid var(--border); }}
</style>
</head>
<body>
<header class="top">
  <h1>RoadSense Phase 1.3 — Local Visual QA Viewer (Primary Corpus Only)</h1>
  <p>Offline zero-CDN viewer stored under ignored <code>data/quality/review/</code>. Independent evaluation sources (CoGRCDD, Italian, Bengkulu) are intentionally excluded to preserve blind evaluation integrity.</p>
  <div class="legend">
    <span class="dot" style="background:#ff4040"></span>Pothole &nbsp;
    <span class="dot" style="background:#40b4ff"></span>Non-pothole (crack/manhole) &nbsp;
    <span class="dot" style="background:#ffc400"></span>Ambiguous &nbsp;
    <span class="dot" style="background:#dc40ff"></span>Unknown
  </div>
</header>
<main>
  {"".join(cards)}
</main>
</body>
</html>
"""
    atomic_write_text(out_path, doc)
