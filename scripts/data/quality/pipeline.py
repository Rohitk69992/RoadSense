"""Single CLI orchestrator for RoadSense Phase 1.3 (Stages 00–22) with atomic checkpoints."""
from __future__ import annotations

import argparse
import json
import os
import pickle
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import psutil

from . import SCHEMA_VERSION
from .annotation_adapters import CanonicalBox, parse_all_annotations
from .annotation_validation import validate_boxes
from .checkpoint import (
    CheckpointManager,
    SingleWriterLockError,
    atomic_write_json,
    atomic_write_text,
    compute_corpus_fingerprint,
    read_json,
    single_writer_lock,
    utc_now_iso,
)
from .class_mapping import analyze_class_mappings
from .config import REPO_ROOT, RuntimePaths, canonical_json_hash, check_free_disk, load_config
from .domain_analysis import analyze_domain_diversity
from .eligibility import assign_eligibility_and_quarantine, build_proposed_split_plan
from .exact_duplicates import detect_exact_duplicates
from .image_quality import run_image_analysis
from .inventory import enumerate_source_images, reconcile_storage_and_acquisition
from .leakage import analyze_leakage
from .near_duplicates import detect_near_duplicates
from .negative_samples import analyze_negative_samples
from .object_analysis import analyze_objects_and_resolutions
from .provenance import extract_provenance
from .reporting import generate_all_reports, run_security_scan
from .visualization import generate_visual_review_artifacts

TOTAL_STAGES = 23  # Stages 00 through 22


def _collect_handover_info(repo_root: Path) -> dict[str, Any]:
    def git(*args: str) -> str:
        r = subprocess.run(["git", *args], cwd=str(repo_root), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False)
        return r.stdout.strip()

    status_out = git("status", "--short")
    tracked = [x for x in git("ls-files").splitlines() if x.strip()]
    libs = {}
    for mod in ("PIL", "numpy", "pandas", "scipy", "skimage", "sklearn", "networkx", "defusedxml", "yaml", "pyarrow", "psutil", "orjson", "pytest"):
        try:
            m = __import__(mod)
            libs[mod] = getattr(m, "__version__", "ok")
        except ImportError:
            libs[mod] = "MISSING"
    vm = psutil.virtual_memory()
    _, free_b = check_free_disk(repo_root, 0)
    gl_rc = None
    import shutil
    gl = shutil.which("gitleaks")
    if gl:
        p = subprocess.run([gl, "detect", "--source", ".", "--redact", "--no-banner", "--log-level", "warn"], cwd=str(repo_root), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        gl_rc = p.returncode
    return {
        "remote_origin": git("remote", "get-url", "origin"),
        "branch": git("branch", "--show-current"),
        "latest_commit": git("log", "-n", "1", "--oneline"),
        "working_tree_status": "CLEAN" if not status_out else f"MODIFIED ({len(status_out.splitlines())} entries)",
        "tracked_files_count": len(tracked),
        "python_version": platform.python_version(),
        "libraries_summary": ", ".join(f"{k} {v}" for k, v in libs.items()),
        "free_disk_gb": round(free_b / (1024**3), 2),
        "ram_gb": round(vm.total / (1024**3), 2),
        "cpu_count": os.cpu_count() or 0,
        "baseline_gitleaks": "PASS (exit=0, 0 leaks)" if gl_rc == 0 else f"EXIT={gl_rc}",
    }


def _summarize_image_quality(records: list[dict[str, Any]], img_metrics: list[dict[str, Any]]) -> dict[str, Any]:
    import collections
    by_ds: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    flag_counts: collections.Counter[str] = collections.Counter()
    for m in img_metrics:
        by_ds[m["dataset_id"]].append(m)
        for fl in (m.get("image_quality_flags") or "").split("|"):
            if fl:
                flag_counts[fl] += 1
    per_source: dict[str, Any] = {}
    for sid, rows in sorted(by_ds.items()):
        ok = [r for r in rows if not r["hard_structural_failure"]]
        luma = np.array([r["luma_mean"] for r in ok], dtype=np.float64) if ok else np.array([0.0])
        lap = np.array([r["laplacian_var_640"] for r in ok], dtype=np.float64) if ok else np.array([0.0])
        fc = collections.Counter()
        fmts = collections.Counter()
        modes = collections.Counter()
        for r in rows:
            fmts[r["image_format"]] += 1
            modes[r["image_mode"]] += 1
            for fl in (r.get("image_quality_flags") or "").split("|"):
                if fl:
                    fc[fl] += 1
        per_source[sid] = {
            "total": len(rows),
            "valid_decoded": len(ok),
            "hard_failures": sum(1 for r in rows if r["hard_structural_failure"]),
            "eof_suspect": sum(1 for r in rows if r["eof_truncated_suspect"]),
            "exif_non_identity": sum(1 for r in rows if r["exif_orientation"] != 1),
            "exif_has_gps_count": sum(1 for r in rows if r["exif_has_gps"]),
            "blank_or_uniform": sum(1 for r in rows if r["is_blank_or_uniform"]),
            "luma_mean_median": round(float(np.median(luma)), 1),
            "laplacian_640_median": round(float(np.median(lap)), 1),
            "laplacian_640_p02": round(float(np.percentile(lap, 2)), 1),
            "dark_count": fc["DARK_IMAGE"] + fc["VERY_DARK_IMAGE"],
            "overexposed_count": fc["OVEREXPOSED_HEURISTIC"],
            "low_sharpness_abs": fc["LOW_LAPLACIAN_SHARPNESS"],
            "motion_blur_cand": fc["MOTION_BLUR_CANDIDATE"],
            "compression_cand": fc["COMPRESSION_ARTIFACT_CANDIDATE"],
            "letterbox_cand": fc["LETTERBOX_BARS_CANDIDATE"],
            "watermark_cand": fc["WATERMARK_OR_OVERLAY_CANDIDATE"],
            "wet_glare_heuristic": fc["WET_GLARE_HEURISTIC"],
            "shadow_heuristic": fc["STRONG_SHADOW_CONTRAST_HEURISTIC"],
            "formats": dict(fmts),
            "modes": dict(modes),
        }
    return {"per_source": per_source, "flag_counts": dict(flag_counts.most_common())}


def _summarize_cross_checks(cross_checks: list[dict[str, Any]]) -> dict[str, Any]:
    import collections
    out: dict[str, Any] = {}
    by_ds: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for cc in cross_checks:
        by_ds[cc["dataset_id"]].append(cc)
    for sid, rows in sorted(by_ds.items()):
        sc = collections.Counter(r["status"] for r in rows)
        max_diff = max((float(r["max_coord_diff_px"]) for r in rows), default=0.0)
        out[sid] = {
            "pair": f"{rows[0]['primary_source']} vs {rows[0]['secondary_source']}" if rows else "N/A",
            "total": len(rows),
            "MATCH": sc["MATCH"],
            "MINOR_ROUNDING_OR_SHIFT": sc["MINOR_ROUNDING_OR_SHIFT"],
            "SERIOUS_MISMATCH": sc["COUNT_MISMATCH"] + sc["CLASS_MISMATCH"] + sc["BOX_ALIGNMENT_MISMATCH"],
            "max_coord_diff_px": round(max_diff, 3),
        }
    return out


def _save_pickle(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("wb") as fh:
        pickle.dump(obj, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)


def _load_pickle(path: Path) -> Any:
    with path.open("rb") as fh:
        return pickle.load(fh)


def _dir_size_bytes(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    for root, _, files in os.walk(path):
        for fn in files:
            total += os.path.getsize(os.path.join(root, fn))
    return total


def run_pipeline(
    config_path: Path | None = None,
    repo_root: Path = REPO_ROOT,
    force_stages: set[str] | None = None,
    reuse_stages: set[str] | None = None,
    reports_only: bool = False,
    dry_run: bool = False,
    verify_resume: bool = False,
    test_results_json: Path | None = None,
) -> dict[str, Any]:
    """Execute Phase 1.3 end to end with persistent stage checkpoints."""
    t_pipeline_start = time.monotonic()
    cfg = load_config(config_path=config_path, repo_root=repo_root)
    paths = RuntimePaths.from_config(cfg, repo_root=repo_root)
    paths.ensure_dirs()
    force = force_stages or set()
    reuse = reuse_stages or set()

    has_space, free_start = check_free_disk(paths.quality_root, int(cfg["resources"]["min_free_disk_bytes"]))
    if not has_space:
        raise RuntimeError(f"Insufficient free disk space: {free_start:,} bytes")

    if dry_run:
        return {"status": "DRY_RUN_OK", "schema_version": SCHEMA_VERSION, "free_disk_bytes": free_start, "sources": list(cfg["sources"].keys())}

    lock_path = paths.checkpoints_dir / "pipeline.lock"
    with single_writer_lock(lock_path):
        ckpt = CheckpointManager(paths, SCHEMA_VERSION, TOTAL_STAGES)
        corpus_fp = compute_corpus_fingerprint(cfg, repo_root)
        cfg_fp_full = canonical_json_hash(cfg)

        def stage_fp(keys: tuple[str, ...]) -> str:
            return canonical_json_hash({k: cfg[k] for k in keys if k in cfg})

        cache_dir = paths.cache_dir
        bundle: dict[str, Any] = {"cfg": cfg}
        res_summary: dict[str, Any] = {"free_bytes_start": free_start}

        # Stage 00: Handover audit
        s00_out = cache_dir / "s00_handover.json"
        if "00" not in force and ckpt.is_stage_valid("00", corpus_fp, cfg_fp_full, [s00_out]):
            handover = read_json(s00_out)
            ckpt.mark_stage_complete("00", "Handover audit", corpus_fp, cfg_fp_full, 0.0, 1, reused=True)
        else:
            t0 = time.monotonic()
            ckpt.mark_stage_started("00", "Handover audit", 1)
            handover = _collect_handover_info(repo_root)
            atomic_write_json(s00_out, handover)
            ckpt.mark_stage_complete("00", "Handover audit", corpus_fp, cfg_fp_full, time.monotonic() - t0, 1, outputs=[s00_out.name])
        bundle["handover"] = handover

        # Stage 01: Security preflight
        s01_out = cache_dir / "s01_security_preflight.json"
        if "01" not in force and ckpt.is_stage_valid("01", corpus_fp, cfg_fp_full, [s01_out]):
            sec_pre = read_json(s01_out)
            ckpt.mark_stage_complete("01", "Security and environment preflight", corpus_fp, cfg_fp_full, 0.0, 1, reused=True)
        else:
            t0 = time.monotonic()
            ckpt.mark_stage_started("01", "Security and environment preflight", 1)
            sec_pre = run_security_scan(repo_root)
            atomic_write_json(s01_out, sec_pre)
            ckpt.mark_stage_complete("01", "Security and environment preflight", corpus_fp, cfg_fp_full, time.monotonic() - t0, 1, summary={"status": sec_pre["status"]})

        # Stage 02: Local dataset reconciliation
        s02_out = cache_dir / "s02_reconciliation.json"
        s02_fp = stage_fp(("sources", "paths"))
        if "02" not in force and ckpt.is_stage_valid("02", corpus_fp, s02_fp, [s02_out]):
            recon = read_json(s02_out)
            ckpt.mark_stage_complete("02", "Local dataset reconciliation", corpus_fp, s02_fp, 0.0, len(cfg["sources"]), reused=True)
        else:
            t0 = time.monotonic()
            ckpt.mark_stage_started("02", "Local dataset reconciliation", len(cfg["sources"]))
            recon = reconcile_storage_and_acquisition(cfg, repo_root)
            atomic_write_json(s02_out, recon)
            ckpt.mark_stage_complete("02", "Local dataset reconciliation", corpus_fp, s02_fp, time.monotonic() - t0, len(cfg["sources"]), summary=recon["totals"])
        bundle["reconciliation"] = recon
        print(f"[Stage 02] Reconciled {recon['totals']['images']:,} images (all_reconciled={recon['all_reconciled']})", flush=True)

        # Stage 03: Canonical image enumeration
        s03_out = cache_dir / "s03_records.pkl"
        s03_fp = stage_fp(("sources", "paths"))
        if "03" not in force and ckpt.is_stage_valid("03", corpus_fp, s03_fp, [s03_out]):
            records, inspected_hashes = _load_pickle(s03_out)
            ckpt.mark_stage_complete("03", "Canonical image inventory enumeration", corpus_fp, s03_fp, 0.0, len(records), reused=True)
        else:
            t0 = time.monotonic()
            ckpt.mark_stage_started("03", "Canonical image inventory enumeration", recon["totals"]["images"])
            records, inspected_hashes = enumerate_source_images(cfg, repo_root)
            _save_pickle(s03_out, (records, inspected_hashes))
            ckpt.mark_stage_complete("03", "Canonical image inventory enumeration", corpus_fp, s03_fp, time.monotonic() - t0, len(records))
        print(f"[Stage 03] Enumerated {len(records):,} deterministic sample records", flush=True)

        # Stage 04: Image integrity, hashing, and quality analysis (single-pass)
        feat_parquet = paths.fingerprints_dir / "image_features.parquet"
        thumbs_npy = paths.fingerprints_dir / "thumbs_16x16.npy"
        s04_fp = canonical_json_hash({
            "image_quality": cfg["image_quality"],
            "source_dirs": {sid: sc["directory"] for sid, sc in sorted(cfg["sources"].items())},
        })
        s04_cp = read_json(ckpt.stage_checkpoint_path("04"), default={}) or {}
        s04_can_reuse = (
            "04" not in force
            and (
                ckpt.is_stage_valid("04", corpus_fp, s04_fp, [feat_parquet, thumbs_npy])
                or (
                    "04" in reuse
                    and s04_cp.get("status") == "COMPLETE"
                    and s04_cp.get("input_fingerprint") == corpus_fp
                    and feat_parquet.is_file()
                    and thumbs_npy.is_file()
                )
            )
        )
        if s04_can_reuse:
            img_metrics = pd.read_parquet(feat_parquet).to_dict(orient="records")
            if len(img_metrics) != len(records):
                raise RuntimeError(f"Cached Stage 04 row count mismatch: {len(img_metrics)} != {len(records)}")
            thumbs = np.load(thumbs_npy)
            dt04 = float(s04_cp.get("elapsed_sec", 0.0))
            ckpt.mark_stage_complete("04", "Image integrity, hashing, and quality analysis", corpus_fp, s04_fp, dt04, len(img_metrics), reused=True)
        else:
            t0 = time.monotonic()
            ckpt.mark_stage_started("04", "Image integrity, hashing, and quality analysis", len(records))

            def _cb04(done: int, total: int, elapsed: float) -> None:
                ckpt.update_stage_progress("04", done, total, elapsed)
                rate = done / elapsed if elapsed > 0 else 0.0
                print(f"  [Stage 04] {done:,}/{total:,} ({rate:.1f} img/s, elapsed {elapsed:.1f}s)", flush=True)

            img_metrics, thumbs = run_image_analysis(records, repo_root, cfg, progress_cb=_cb04)
            dt04 = time.monotonic() - t0
            pd.DataFrame(img_metrics).to_parquet(feat_parquet, index=False, compression="zstd")
            np.save(thumbs_npy, thumbs)
            ckpt.mark_stage_complete(
                "04",
                "Image integrity, hashing, and quality analysis",
                corpus_fp,
                s04_fp,
                dt04,
                len(img_metrics),
                summary={"hard_failures": sum(1 for m in img_metrics if m["hard_structural_failure"])},
                outputs=[feat_parquet.name, thumbs_npy.name],
            )
        img_metrics_by_id = {m["sample_id"]: m for m in img_metrics}
        iq_summary = _summarize_image_quality(records, img_metrics)
        bundle["image_quality_summary"] = iq_summary
        res_summary["stage_03_04_elapsed_sec"] = round(float(read_json(ckpt.stage_checkpoint_path("04"), {}).get("elapsed_sec", 0.0)), 2)
        if res_summary["stage_03_04_elapsed_sec"] > 0:
            res_summary["image_rate_per_sec"] = round(len(records) / res_summary["stage_03_04_elapsed_sec"], 2)
        print(f"[Stage 04] Decoded & fingerprinted {len(img_metrics):,} images", flush=True)

        # Stage 05: Source-specific annotation parsing
        s05_out = cache_dir / "s05_annotations.pkl"
        s05_fp = stage_fp(("sources", "annotation_validation"))
        if "05" not in force and ckpt.is_stage_valid("05", corpus_fp, s05_fp, [s05_out]):
            boxes, sample_ann_summary, discrepancies, cross_checks, aux_metadata = _load_pickle(s05_out)
            dt05 = float(read_json(ckpt.stage_checkpoint_path("05"), {}).get("elapsed_sec", 0.0))
            ckpt.mark_stage_complete("05", "Source-specific annotation parsing", corpus_fp, s05_fp, dt05, len(boxes), reused=True)
        else:
            t0 = time.monotonic()
            ckpt.mark_stage_started("05", "Source-specific annotation parsing", len(records))
            boxes, sample_ann_summary, discrepancies, cross_checks, aux_metadata = parse_all_annotations(
                records, img_metrics_by_id, cfg, repo_root
            )
            dt05 = time.monotonic() - t0
            _save_pickle(s05_out, (boxes, sample_ann_summary, discrepancies, cross_checks, aux_metadata))
            # Save human-readable discrepancies JSONL
            disc_path = paths.manifests_dir / "annotation_discrepancies.jsonl"
            atomic_write_text(disc_path, "\n".join(json.dumps(d, ensure_ascii=False) for d in discrepancies) + ("\n" if discrepancies else ""))
            ckpt.mark_stage_complete("05", "Source-specific annotation parsing", corpus_fp, s05_fp, dt05, len(boxes), summary={"discrepancies": len(discrepancies), "cross_checks": len(cross_checks)})
        res_summary["stage_05_elapsed_sec"] = round(float(read_json(ckpt.stage_checkpoint_path("05"), {}).get("elapsed_sec", 0.0)), 2)
        bundle["cross_repr_summary"] = _summarize_cross_checks(cross_checks)
        import collections
        bundle["discrepancy_summary"] = {
            "total": len(discrepancies),
            "by_type": dict(collections.Counter(d["error_type"] for d in discrepancies).most_common()),
        }
        print(f"[Stage 05] Parsed {len(boxes):,} canonical boxes, {len(discrepancies)} discrepancies", flush=True)

        # Stage 06: Class semantics & taxonomy verification
        t0 = time.monotonic()
        class_map_report = analyze_class_mappings(boxes, cfg, aux_metadata)
        atomic_write_json(paths.cache_dir / "s06_class_map.json", class_map_report)
        ckpt.mark_stage_complete("06", "Class semantics and taxonomy verification", corpus_fp, s05_fp, time.monotonic() - t0, len(boxes))
        bundle["class_map_report"] = class_map_report

        # Stage 07: Bounding box validation (also persists canonical boxes Parquet & repair proposals!)
        t0 = time.monotonic()
        bbox_val_report, repair_log = validate_boxes(boxes, sample_ann_summary, img_metrics_by_id, cfg)
        pd.DataFrame([b.to_dict() for b in boxes]).to_parquet(
            paths.manifests_dir / "annotations_canonical.parquet", index=False, compression="zstd"
        )
        atomic_write_json(paths.manifests_dir / "proposed_box_repairs.json", repair_log)
        ckpt.mark_stage_complete("07", "Bounding box validation", corpus_fp, s05_fp, time.monotonic() - t0, len(boxes), summary=bbox_val_report["status_counts"])
        bundle["bbox_val_report"] = bbox_val_report
        print(f"[Stage 07] Box validation: {bbox_val_report['status_counts']}", flush=True)

        # Stage 08: Negative sample analysis
        t0 = time.monotonic()
        neg_class_by_id, neg_summary, neg_review_sample = analyze_negative_samples(
            records, img_metrics_by_id, sample_ann_summary, cfg, aux_metadata
        )
        atomic_write_json(paths.manifests_dir / "negative_review_sample.json", neg_review_sample)
        ckpt.mark_stage_complete("08", "Negative sample analysis", corpus_fp, s05_fp, time.monotonic() - t0, len(records), summary={"author_designated": neg_summary["author_designated_negatives_total"], "uncertain": neg_summary["uncertain_negatives_total"]})
        bundle["neg_summary"] = neg_summary

        # Stage 09: Exact duplicate detection
        t0 = time.monotonic()
        s09_fp = stage_fp(("duplicates",))
        exact_dup_info, exact_dup_groups, exact_dup_summary = detect_exact_duplicates(
            records, img_metrics_by_id, boxes, cfg
        )
        atomic_write_json(paths.manifests_dir / "exact_duplicate_groups.json", exact_dup_groups)
        ckpt.mark_stage_complete("09", "Exact duplicate detection", corpus_fp, s09_fp, time.monotonic() - t0, len(records), summary=exact_dup_summary)
        bundle["exact_dup_groups"] = exact_dup_groups
        bundle["exact_dup_summary"] = exact_dup_summary
        print(f"[Stage 09] Exact duplicate groups: {exact_dup_summary['exact_duplicate_groups']}", flush=True)

        # Stage 10: Near-duplicate candidate generation & SSIM verification
        s10_out = cache_dir / "s10_near_dups.pkl"
        s10_fp = stage_fp(("duplicates", "resources"))
        if "10" not in force and ckpt.is_stage_valid("10", corpus_fp, s10_fp, [s10_out]):
            near_dup_pairs, near_dup_groups, near_dup_summary = _load_pickle(s10_out)
            dt10 = float(read_json(ckpt.stage_checkpoint_path("10"), {}).get("elapsed_sec", 0.0))
            ckpt.mark_stage_complete("10", "Near-duplicate detection and verification", corpus_fp, s10_fp, dt10, near_dup_summary["verified_pairs_ssim"], reused=True)
        else:
            t0 = time.monotonic()
            ckpt.mark_stage_started("10", "Near-duplicate detection and verification", len(records))

            def _cb10(done: int, total: int, elapsed: float) -> None:
                ckpt.update_stage_progress("10", done, total, elapsed)

            near_dup_pairs, near_dup_groups, near_dup_summary = detect_near_duplicates(
                records, img_metrics_by_id, thumbs, exact_dup_info, cfg, repo_root, progress_cb=_cb10
            )
            dt10 = time.monotonic() - t0
            _save_pickle(s10_out, (near_dup_pairs, near_dup_groups, near_dup_summary))
            if near_dup_pairs:
                pd.DataFrame(near_dup_pairs).to_parquet(paths.manifests_dir / "near_duplicate_pairs.parquet", index=False, compression="zstd")
            else:
                pd.DataFrame(columns=["sample_a", "sample_b", "tier", "ssim", "mae", "ncc"]).to_parquet(paths.manifests_dir / "near_duplicate_pairs.parquet", index=False)
            atomic_write_json(paths.manifests_dir / "near_duplicate_groups.json", near_dup_groups)
            ckpt.mark_stage_complete("10", "Near-duplicate detection and verification", corpus_fp, s10_fp, dt10, near_dup_summary["verified_pairs_ssim"], summary=near_dup_summary["tier_counts"])
        res_summary["stage_10_elapsed_sec"] = round(float(near_dup_summary.get("elapsed_sec", 0.0)), 2)
        bundle["near_dup_summary"] = near_dup_summary
        print(f"[Stage 10] Near-dups: candidates={near_dup_summary['candidate_pairs_prefiltered']:,}, verified={near_dup_summary['verified_pairs_ssim']:,}, tiers={near_dup_summary['tier_counts']}", flush=True)

        # Stage 11: Provenance extraction
        t0 = time.monotonic()
        s11_fp = stage_fp(("sources", "split_proposal"))
        prov_by_id, prov_summary = extract_provenance(
            records, sample_ann_summary, aux_metadata, inspected_hashes, img_metrics_by_id, cfg
        )
        ckpt.mark_stage_complete("11", "Provenance and grouping analysis", corpus_fp, s11_fp, time.monotonic() - t0, len(records))
        bundle["prov_summary"] = prov_summary

        # Stage 12: Leakage graph & conflict detection
        t0 = time.monotonic()
        leakage_by_id, leakage_summary, leakage_conflicts = analyze_leakage(
            records, exact_dup_groups, near_dup_pairs, prov_by_id
        )
        atomic_write_json(paths.manifests_dir / "leakage_conflicts.json", leakage_conflicts)
        ckpt.mark_stage_complete("12", "Leakage graph and conflict analysis", corpus_fp, s10_fp, time.monotonic() - t0, len(records), summary={"conflicts": leakage_summary["conflicts_total"]})
        bundle["leakage_summary"] = leakage_summary
        bundle["leakage_conflicts"] = leakage_conflicts
        print(f"[Stage 12] Leakage conflicts: {leakage_summary['conflicts_total']} (prim-vs-ext={leakage_summary['hard_primary_vs_external_conflicts']}, cross-part={leakage_summary['hard_cross_partition_conflicts']})", flush=True)

        # Stage 13: Small-object and resolution analysis
        t0 = time.monotonic()
        obj_analysis = analyze_objects_and_resolutions(boxes, cfg)
        atomic_write_json(paths.cache_dir / "s13_object_analysis.json", obj_analysis)
        ckpt.mark_stage_complete("13", "Small-object and resolution analysis", corpus_fp, stage_fp(("object_analysis",)), time.monotonic() - t0, len(boxes))
        bundle["object_analysis"] = obj_analysis

        # Stage 14: Domain diversity analysis
        t0 = time.monotonic()
        dom_analysis = analyze_domain_diversity(records, img_metrics_by_id, prov_by_id, sample_ann_summary, aux_metadata, cfg)
        atomic_write_json(paths.cache_dir / "s14_domain_analysis.json", dom_analysis)
        ckpt.mark_stage_complete("14", "Domain diversity analysis", corpus_fp, stage_fp(("sources", "image_quality")), time.monotonic() - t0, len(records))
        bundle["domain_analysis"] = dom_analysis

        # Stage 15 & Stage 17: External evaluation audit + Eligibility + Logical Quarantine
        t0 = time.monotonic()
        canonical_rows, quarantine_rows, elig_summary, ext_eval_audit = assign_eligibility_and_quarantine(
            records, img_metrics_by_id, sample_ann_summary, neg_class_by_id,
            exact_dup_info, leakage_by_id, prov_by_id, boxes, aux_metadata, cfg,
        )
        pd.DataFrame(canonical_rows).to_parquet(
            paths.manifests_dir / "canonical_inventory.parquet", index=False, compression="zstd"
        )
        q_cols = ["sample_id", "dataset_id", "role", "original_split", "rel_image_path", "eligibility_status", "reason_code", "severity", "evidence", "proposed_resolution"]
        if quarantine_rows:
            pd.DataFrame(quarantine_rows)[q_cols].to_csv(paths.quarantine_dir / "quarantine_manifest.csv", index=False)
        else:
            pd.DataFrame(columns=q_cols).to_csv(paths.quarantine_dir / "quarantine_manifest.csv", index=False)
        atomic_write_json(paths.quarantine_dir / "quarantine_manifest.json", quarantine_rows)
        ckpt.mark_stage_complete("15", "External evaluation audit", corpus_fp, s05_fp, 0.0, elig_summary["external_evaluation_images"])
        ckpt.mark_stage_complete("17", "Dataset eligibility and quarantine manifests", corpus_fp, cfg_fp_full, time.monotonic() - t0, len(canonical_rows))
        bundle["elig_summary"] = elig_summary
        bundle["ext_eval_audit"] = ext_eval_audit
        bundle["quarantine_summary"] = {"total_reason_rows": len(quarantine_rows)}
        print(f"[Stage 17] Eligibility: {elig_summary['status_counts']}", flush=True)

        # Stage 16: Visual review contact sheets & offline HTML viewer (primary corpus only!)
        s16_out = cache_dir / "s16_visual_review.json"
        s16_fp = stage_fp(("visualization", "random_seed"))
        if "16" not in force and ckpt.is_stage_valid("16", corpus_fp, s16_fp, [s16_out, paths.review_dir / "index.html"]):
            vis_summary = read_json(s16_out)
            ckpt.mark_stage_complete("16", "Visual review artifact generation", corpus_fp, s16_fp, 0.0, vis_summary["sheets_generated"], reused=True)
        else:
            t0 = time.monotonic()
            ckpt.mark_stage_started("16", "Visual review artifact generation", 15)
            vis_summary = generate_visual_review_artifacts(
                canonical_rows, boxes, exact_dup_groups, near_dup_pairs, img_metrics_by_id, paths.review_dir, repo_root, cfg
            )
            atomic_write_json(s16_out, vis_summary)
            ckpt.mark_stage_complete("16", "Visual review artifact generation", corpus_fp, s16_fp, time.monotonic() - t0, vis_summary["sheets_generated"])
        bundle["visual_review_summary"] = vis_summary
        print(f"[Stage 16] Generated {vis_summary['sheets_generated']} primary-only contact sheets + offline HTML viewer", flush=True)

        # Stage 18: Proposed leakage-resistant split strategy (logical only!)
        t0 = time.monotonic()
        split_plan, split_summary = build_proposed_split_plan(canonical_rows, cfg)
        pd.DataFrame(split_plan).to_parquet(
            paths.manifests_dir / "proposed_split_plan.parquet", index=False, compression="zstd"
        )
        ckpt.mark_stage_complete("18", "Proposed leakage-resistant split strategy", corpus_fp, stage_fp(("split_proposal", "random_seed")), time.monotonic() - t0, len(split_plan), summary={"cross_split_leaks": split_summary["conservative_group_cross_split_leaks"]})
        bundle["split_summary"] = split_summary

        # Stage 19: Read recorded test execution results if supplied
        test_results = read_json(test_results_json) if (test_results_json and test_results_json.is_file()) else None
        if test_results:
            ckpt.mark_stage_complete("19", "Automated testing", corpus_fp, cfg_fp_full, float(test_results.get("duration_sec", 0.0)), int(test_results.get("passed", 0)), summary=test_results)
        else:
            ckpt.mark_stage_complete("19", "Automated testing (pending external pytest)", corpus_fp, cfg_fp_full, 0.0, 0, warnings_count=1)

        # Compute final resource metrics before reporting
        _, free_end = check_free_disk(paths.quality_root, 0)
        res_summary["free_bytes_end"] = free_end
        res_summary["quality_dir_bytes"] = _dir_size_bytes(paths.quality_root)
        res_summary["peak_rss_mb"] = round(psutil.Process().memory_info().rss / (1024**2), 1)
        res_summary["total_elapsed_sec"] = round(time.monotonic() - t_pipeline_start, 2)
        bundle["resource_summary"] = res_summary
        bundle["checkpoint_verified"] = bool(verify_resume)

        # Stage 21: Final security scan
        t0 = time.monotonic()
        sec_final = run_security_scan(repo_root)
        ckpt.mark_stage_complete("21", "Final security verification", corpus_fp, cfg_fp_full, time.monotonic() - t0, 1, summary={"status": sec_final["status"]})

        # Stage 20 & Stage 22: Generate all 24 reports + acceptance gate + progress.json
        t0 = time.monotonic()
        rep_out = generate_all_reports(bundle, paths.reports_dir, repo_root, sec_final, test_results=test_results)
        ckpt.mark_stage_complete("20", "Report generation and reconciliation", corpus_fp, cfg_fp_full, time.monotonic() - t0, 25, summary={"reconciled": rep_out["reconciliation"]["all_passed"]})
        ckpt.mark_stage_complete("22", "Phase 1.3 acceptance gate", corpus_fp, cfg_fp_full, 0.0, len(rep_out["gates"]), summary={"final_status": rep_out["final_status"]})
        ckpt.set_final_status(rep_out["final_status"])

        print(f"[DONE] {rep_out['final_status']} | Security={sec_final['status']} | Elapsed={res_summary['total_elapsed_sec']}s", flush=True)
        return {
            "final_status": rep_out["final_status"],
            "reconciliation": rep_out["reconciliation"],
            "security_status": sec_final["status"],
            "resources": res_summary,
            "elig_summary": elig_summary,
            "exact_dup_summary": exact_dup_summary,
            "near_dup_summary": near_dup_summary,
            "leakage_summary": leakage_summary,
            "bbox_val_report": bbox_val_report,
            "neg_summary": neg_summary,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RoadSense Phase 1.3 dataset quality pipeline")
    parser.add_argument("--config", type=Path, default=None, help="Path to dataset_quality.yaml")
    parser.add_argument("--force-stage", action="append", default=[], help="Force rerun of specific stage ID(s), e.g. 04, 10, 16")
    parser.add_argument("--reuse-stage", action="append", default=[], help="Explicitly reuse verified cached stage output when input fingerprint matches (e.g. 04)")
    parser.add_argument("--reports-only", action="store_true", help="Reuse cached stages and regenerate reports")
    parser.add_argument("--dry-run", action="store_true", help="Validate config and disk space without running stages")
    parser.add_argument("--verify-resume", action="store_true", help="Record checkpoint recovery as verified after resume test")
    parser.add_argument("--test-results", type=Path, default=None, help="Optional JSON file with pytest summary")
    args = parser.parse_args(argv)
    try:
        run_pipeline(
            config_path=args.config,
            force_stages=set(args.force_stage),
            reuse_stages=set(args.reuse_stage),
            reports_only=args.reports_only,
            dry_run=args.dry_run,
            verify_resume=args.verify_resume,
            test_results_json=args.test_results,
        )
        return 0
    except SingleWriterLockError as exc:
        print(f"LOCK ERROR: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"PIPELINE ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
