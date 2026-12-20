"""Package frozen dataset (and separate external eval archive) for Google Drive / Colab.

Uses uncompressed streaming .tar (fast pack & Colab extraction on already-compressed JPEGs),
stores ONE copy of each image, includes YOLO + COCO + RF-DETR annotation files, attribution,
licenses, manifests, checksums, and an auto-linker helper `extract_in_colab.py` that builds
zero-byte OS symlinks for YOLO, COCO, and RF-DETR directory layouts inside Colab local SSD.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tarfile
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CFG = REPO_ROOT / "configs" / "dataset_training.yaml"

_COLAB_EXTRACTOR_TEMPLATE = '''"""Extract RoadSense tar archive on Colab local SSD and create zero-copy symlinks.

Usage in Colab:
    python extract_in_colab.py --archive /content/drive/MyDrive/RoadSense/datasets/roadsense_pothole_v1.tar --dest /content/roadsense_data
"""
import argparse, hashlib, json, os, shutil, tarfile
from pathlib import Path

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def make_symlinks(src_dir: Path, dst_dir: Path) -> None:
    dst_dir.mkdir(parents=True, exist_ok=True)
    for item in src_dir.iterdir():
        if not item.is_file():
            continue
        link = dst_dir / item.name
        if link.exists() or link.is_symlink():
            continue
        try:
            os.symlink(item.resolve(), link)
        except OSError:
            os.link(item.resolve(), link)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True)
    ap.add_argument("--dest", default="/content/roadsense_data")
    ap.add_argument("--expected-sha256", default="")
    args = ap.parse_args()
    arc = Path(args.archive)
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)

    # Copy archive to local runtime storage first if on mounted Google Drive
    local_arc = arc
    if "/drive/" in str(arc):
        local_arc = dest / arc.name
        if not local_arc.exists() or local_arc.stat().st_size != arc.stat().st_size:
            print(f"Copying {arc} -> {local_arc} ({arc.stat().st_size / 1e9:.2f} GB)...")
            shutil.copy2(arc, local_arc)

    if args.expected_sha256:
        actual = sha256_file(local_arc)
        assert actual == args.expected_sha256, f"SHA-256 mismatch: {actual} != {args.expected_sha256}"
        print("SHA-256 verified OK.")

    marker = dest / f".{arc.stem}.extracted_ok"
    ds_dir = dest / arc.stem
    if not marker.exists():
        print(f"Extracting {local_arc} -> {ds_dir}...")
        ds_dir.mkdir(parents=True, exist_ok=True)
        with tarfile.open(local_arc, "r:") as tf:
            tf.extractall(ds_dir, filter="data")
        # Build zero-copy symlinks for YOLO, COCO, and RF-DETR layouts
        for part, rf_part in [("train", "train"), ("val", "valid"), ("test", "test")]:
            img_src = ds_dir / "images" / part
            if img_src.is_dir():
                make_symlinks(img_src, ds_dir / "yolo" / "images" / part)
                make_symlinks(img_src, ds_dir / "coco" / "images" / part)
                make_symlinks(img_src, ds_dir / "rfdetr" / rf_part)
        # Write runtime-resolved YOLO data.yaml (without altering original archive data.yaml)
        yolo_dir = ds_dir / "yolo"
        if (yolo_dir / "data.yaml").is_file():
            resolved_txt = f"path: {yolo_dir.resolve().as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\nnc: 1\nnames:\n  0: pothole\n"
            (yolo_dir / "data_resolved.yaml").write_text(resolved_txt, encoding="utf-8")
        # Verify counts match manifest
        dv = json.loads((ds_dir / "manifests" / "dataset_version.json").read_text(encoding="utf-8"))
        for part, exp_n in dv["primary_by_partition"].items():
            got_n = len(list((ds_dir / "yolo" / "images" / part).iterdir()))
            assert got_n == exp_n, f"{part} count mismatch: {got_n} != {exp_n}"
        marker.write_text(dv["dataset_fingerprint"], encoding="utf-8")
        print(f"Extraction & symlinks complete! Dataset fingerprint: {dv['dataset_fingerprint']}")
    else:
        print(f"Already extracted cleanly at {ds_dir} (fingerprint {marker.read_text().strip()})")

if __name__ == "__main__":
    main()
'''


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_attribution_md(out_path: Path, is_external: bool = False) -> None:
    if not is_external:
        text = """# RoadSense `roadsense_pothole_v1` — Attribution and Licensing

**IMPORTANT: NONCOMMERCIAL ACADEMIC USE ONLY** (due to RDD2020 India CC BY-NC 3.0). Do NOT claim unrestricted commercial deployment rights for weights trained on this package.

- **HRP4K v1.01 (H4):** Chen, Tu, Zhao, Ye — Zenodo 21941931 — CC BY 4.0
- **RDD2020 India (RDD20):** Arya et al. (2021) — Mendeley 5ty2wb6gvg/1 — **CC BY-NC 3.0**
- **Kent Wet/Dry Potholes (WET):** Dib, Sirlantzis, Howells (2023) — Mendeley tp95cdvgm8/1 — CC BY 4.0 (XML annotations used; shifted TXT excluded)
"""
    else:
        text = """# RoadSense `roadsense_external_eval_v1` — Attribution and Licensing

**INDEPENDENT EVALUATION ONLY — NEVER MIX INTO TRAINING, TUNING, OR THRESHOLD SELECTION.**

- **CoGRCDD (COC):** Tomiło, Paweł (2024) — Mendeley snyyfknw56/1 — CC BY 4.0 (C04 mixes holes & erosion; Type=0 = 325 defect-free)
- **Italian Road Damage Dataset (IT):** Giordani et al. (2025) — Zenodo 17834373 — CC BY 4.0 (0=pothole, 1=crack, 2=manhole; 34 minor OOB boxes repaired in derived export)
- **Bengkulu Nighttime Pothole Dataset (BN):** Bumbii12 — GitHub pinned 800cc335 — CC BY 4.0 (18 physical potholes; 1 empty label omitted from box GT)
"""
    out_path.write_text(text, encoding="utf-8")


def package_cloud_datasets(cfg_path: Path = DEFAULT_CFG, repo_root: Path = REPO_ROOT, skip_if_exists: bool = True) -> dict[str, Any]:
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    ds_ver = cfg["dataset_version"]
    ext_ver = cfg["external_eval_version"]
    ds_root = repo_root / cfg["paths"]["processed_root"] / ds_ver
    ext_root = repo_root / cfg["paths"]["processed_root"] / ext_ver
    pkg_dir = repo_root / cfg["paths"]["cloud_packages_dir"]
    pkg_dir.mkdir(parents=True, exist_ok=True)

    # Write helper files
    extractor_path = pkg_dir / "extract_in_colab.py"
    extractor_path.write_text(_COLAB_EXTRACTOR_TEMPLATE, encoding="utf-8")
    attr_prim = ds_root / "ATTRIBUTION_AND_LICENSES.md"
    attr_ext = ext_root / "ATTRIBUTION_AND_LICENSES.md"
    _write_attribution_md(attr_prim, is_external=False)
    _write_attribution_md(attr_ext, is_external=True)

    # 1. Check free space before creating ~13.3 GB + ~1.8 GB uncompressed tar archives
    samples_df = pd.read_parquet(ds_root / "manifests" / "split_manifest.parquet")
    ext_df = pd.read_parquet(ext_root / "manifests" / "external_eval_manifest.parquet")
    est_bytes = int(samples_df["file_size_bytes"].sum()) + int(ext_df["file_size_bytes"].sum()) + 500_000_000
    free_b = shutil.disk_usage(pkg_dir).free
    if free_b < est_bytes + 5_000_000_000:
        raise RuntimeError(f"Insufficient disk space to package archives: need ~{est_bytes/1e9:.2f}GB + 5GB buffer, free {free_b/1e9:.2f}GB")

    # 2. Pack primary dataset archive (ONE copy of each image + all labels/JSONs/manifests)
    prim_tar = pkg_dir / f"{ds_ver}.tar"
    prim_sha_path = pkg_dir / f"{ds_ver}.tar.sha256"
    prim_meta_path = pkg_dir / f"{ds_ver}.package_manifest.json"
    if not (skip_if_exists and prim_tar.is_file() and prim_meta_path.is_file()):
        tmp_tar = prim_tar.with_suffix(".tar.tmp")
        with tarfile.open(tmp_tar, "w:") as tf:
            # Single image copy under images/{train,val,test}/
            for _, r in samples_df.iterrows():
                src = (repo_root / str(r["rel_image_path"])).resolve()
                tf.add(src, arcname=f"images/{r['partition']}/{r['export_filename']}")
            # YOLO labels + data.yaml
            for part in ("train", "val", "test"):
                for lp in sorted((ds_root / "yolo" / "labels" / part).iterdir()):
                    tf.add(lp, arcname=f"yolo/labels/{part}/{lp.name}")
            tf.add(ds_root / "yolo" / "data.yaml", arcname="yolo/data.yaml")
            # COCO annotations
            for jp in sorted((ds_root / "coco" / "annotations").iterdir()):
                tf.add(jp, arcname=f"coco/annotations/{jp.name}")
            # RF-DETR annotations
            for rf_p in ("train", "valid", "test"):
                tf.add(ds_root / "rfdetr" / rf_p / "_annotations.coco.json", arcname=f"rfdetr/{rf_p}/_annotations.coco.json")
            # Manifests + attribution
            for mp in sorted((ds_root / "manifests").iterdir()):
                tf.add(mp, arcname=f"manifests/{mp.name}")
            tf.add(attr_prim, arcname="ATTRIBUTION_AND_LICENSES.md")
            tf.add(extractor_path, arcname="extract_in_colab.py")
        os.replace(tmp_tar, prim_tar)
        prim_sha = _sha256_file(prim_tar)
        prim_sha_path.write_text(f"{prim_sha}  {prim_tar.name}\n", encoding="utf-8")
        prim_meta = {
            "package": prim_tar.name,
            "path_rel": prim_tar.relative_to(repo_root).as_posix(),
            "size_bytes": prim_tar.stat().st_size,
            "sha256": prim_sha,
            "image_count": len(samples_df),
            "drive_destination": f"{cfg['paths']['drive_destination']}/{prim_tar.name}",
            "dataset_fingerprint": json.loads((ds_root / "manifests" / "dataset_version.json").read_text(encoding="utf-8"))["dataset_fingerprint"],
        }
        prim_meta_path.write_text(json.dumps(prim_meta, indent=2) + "\n", encoding="utf-8")
    else:
        prim_meta = json.loads(prim_meta_path.read_text(encoding="utf-8"))

    # 3. Pack independent external evaluation archive SEPARATELY
    ext_tar = pkg_dir / f"{ext_ver}.tar"
    ext_sha_path = pkg_dir / f"{ext_ver}.tar.sha256"
    ext_meta_path = pkg_dir / f"{ext_ver}.package_manifest.json"
    if not (skip_if_exists and ext_tar.is_file() and ext_meta_path.is_file()):
        tmp_ext = ext_tar.with_suffix(".tar.tmp")
        with tarfile.open(tmp_ext, "w:") as tf:
            for _, r in ext_df.iterrows():
                src = (repo_root / str(r["rel_image_path"])).resolve()
                tf.add(src, arcname=f"images/{r['dataset_id']}/{r['export_filename']}")
            for mp in sorted((ext_root / "manifests").iterdir()):
                tf.add(mp, arcname=f"manifests/{mp.name}")
            tf.add(attr_ext, arcname="ATTRIBUTION_AND_LICENSES.md")
        os.replace(tmp_ext, ext_tar)
        ext_sha = _sha256_file(ext_tar)
        ext_sha_path.write_text(f"{ext_sha}  {ext_tar.name}\n", encoding="utf-8")
        ext_meta = {
            "package": ext_tar.name,
            "path_rel": ext_tar.relative_to(repo_root).as_posix(),
            "size_bytes": ext_tar.stat().st_size,
            "sha256": ext_sha,
            "image_count": len(ext_df),
            "drive_destination": f"{cfg['paths']['drive_destination']}/{ext_tar.name}",
            "isolation_note": "INDEPENDENT EVALUATION ONLY — keep separate from training archives.",
        }
        ext_meta_path.write_text(json.dumps(ext_meta, indent=2) + "\n", encoding="utf-8")
    else:
        ext_meta = json.loads(ext_meta_path.read_text(encoding="utf-8"))

    result = {"primary_package": prim_meta, "external_eval_package": ext_meta, "extractor_script": extractor_path.relative_to(repo_root).as_posix()}
    (pkg_dir / "packages_index.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(package_cloud_datasets(), indent=2))
