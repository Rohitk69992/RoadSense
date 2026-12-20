"""Stage 10 scalable near-duplicate detection with multi-hash indexing and SSIM verification."""
from __future__ import annotations

import collections
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageOps
from skimage.metrics import structural_similarity as ssim

from .exact_duplicates import _UnionFind

_POPCOUNT_LUT = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


def hex64_to_uint64(h: str) -> int:
    return int(h, 16) if h else 0


def hamming64(a: int, b: int) -> int:
    return (a ^ b).bit_count()


class BKTree:
    """Generic BK-tree over 64-bit integer hashes for sub-quadratic Hamming range queries."""

    def __init__(self) -> None:
        self.root: tuple[int, list[str], dict[int, Any]] | None = None

    def insert(self, h: int, item_id: str) -> None:
        if self.root is None:
            self.root = (h, [item_id], {})
            return
        node = self.root
        while True:
            nh, items, children = node
            dist = hamming64(h, nh)
            if dist == 0:
                items.append(item_id)
                return
            nxt = children.get(dist)
            if nxt is None:
                children[dist] = (h, [item_id], {})
                return
            node = nxt

    def search(self, h: int, max_dist: int) -> list[tuple[str, int]]:
        if self.root is None:
            return []
        hits: list[tuple[str, int]] = []
        stack = [self.root]
        while stack:
            nh, items, children = stack.pop()
            dist = hamming64(h, nh)
            if dist <= max_dist:
                for it in items:
                    hits.append((it, dist))
            lo = dist - max_dist
            hi = dist + max_dist
            for edge_d, child in children.items():
                if lo <= edge_d <= hi:
                    stack.append(child)
        return hits


def _pairwise_hamming_block(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Vectorized exact Hamming distance matrix (M x N) for uint64 arrays."""
    xor = np.bitwise_xor(a[:, None], b[None, :])
    xor_u8 = xor.view(np.uint8).reshape(a.shape[0], b.shape[0], 8)
    return _POPCOUNT_LUT[xor_u8].sum(axis=2, dtype=np.uint8)


def _load_norm_gray(abs_path: str, size: int, flip: bool = False) -> np.ndarray:
    with Image.open(abs_path) as im:
        exif = im.getexif()
        ori = exif.get(274, 1) if exif else 1
        if isinstance(ori, int) and ori != 1:
            im = ImageOps.exif_transpose(im)
        g = im.convert("L").resize((size, size), Image.Resampling.BILINEAR)
        if flip:
            g = ImageOps.mirror(g)
        return np.asarray(g, dtype=np.uint8)


def _verify_batch(args: tuple[list[tuple[str, str, bool]], int]) -> list[tuple[float, float, float]]:
    """Worker: compute true 256x256 SSIM, MAE, and brightness-invariant NCC for candidate pairs."""
    pairs, size = args
    cache: dict[tuple[str, bool], np.ndarray] = {}
    out: list[tuple[float, float, float]] = []
    for p1, p2, flipped in pairs:
        k1 = (p1, False)
        k2 = (p2, flipped)
        if k1 not in cache:
            try:
                cache[k1] = _load_norm_gray(p1, size, False)
            except Exception:
                cache[k1] = np.zeros((size, size), dtype=np.uint8)
        if k2 not in cache:
            try:
                cache[k2] = _load_norm_gray(p2, size, flipped)
            except Exception:
                cache[k2] = np.zeros((size, size), dtype=np.uint8)
        a = cache[k1]
        b = cache[k2]
        if a.shape != b.shape or a.std() < 1e-6 or b.std() < 1e-6:
            out.append((0.0, 255.0, 0.0))
            continue
        score_ssim = float(ssim(a, b, data_range=255))
        af = a.astype(np.float32)
        bf = b.astype(np.float32)
        mae = float(np.mean(np.abs(af - bf)))
        ac = af - af.mean()
        bc = bf - bf.mean()
        denom = float(np.linalg.norm(ac) * np.linalg.norm(bc))
        ncc = float(np.sum(ac * bc) / denom) if denom > 1e-6 else 0.0
        out.append((round(score_ssim, 5), round(mae, 3), round(ncc, 5)))
    return out


def detect_near_duplicates(
    records: list[dict[str, Any]],
    img_metrics_by_id: dict[str, dict[str, Any]],
    thumbs_16x16: np.ndarray,
    exact_dup_info: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    repo_root: Path,
    progress_cb: Callable[[int, int, float], None] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Find near-duplicates using exact-recall vectorized hash search + SSIM verification.

    Uses chunked uint64 XOR popcount (100% recall vs all pairs within Hamming thresholds)
    without performing quadratic full-resolution image comparisons.
    """
    t0 = time.monotonic()
    dcfg = cfg["duplicates"]
    rcfg = cfg["resources"]

    d_max = int(dcfg["prefilter_dhash_max"])
    p_max = int(dcfg["prefilter_phash_max"])
    w_max = int(dcfg["prefilter_whash_max"])
    hf_max = int(dcfg["prefilter_hflip_dhash_max"])
    cs_d_max = int(dcfg["cross_source_dhash_max"])
    cs_p_max = int(dcfg["cross_source_phash_max"])
    ar_diff_max = float(dcfg["prefilter_aspect_ratio_diff_max"])
    thumb_cos_min = float(dcfg["thumb_cosine_prefilter"])
    ssim_conf = float(dcfg["confirmed_ssim_min"])
    mae_conf = float(dcfg["confirmed_mae_max"])
    ncc_conf = float(dcfg["confirmed_ncc_min"])
    ssim_susp = float(dcfg["suspected_ssim_min"])
    ssim_rel = float(dcfg["related_ssim_min"])
    verify_size = int(rcfg["ssim_verify_size"])
    max_verify_pairs = int(rcfg["ssim_max_pairs_total"])

    valid_idx = [
        i
        for i, r in enumerate(records)
        if not img_metrics_by_id[r["sample_id"]].get("hard_structural_failure", False)
    ]
    n = len(valid_idx)
    if n < 2:
        return [], [], {"candidate_pairs": 0, "verified_pairs": 0, "confirmed_pairs": 0, "suspected_pairs": 0, "related_pairs": 0, "groups": 0}

    sample_ids = [records[i]["sample_id"] for i in valid_idx]
    ds_ids = [records[i]["dataset_id"] for i in valid_idx]
    roles = [records[i]["role"] for i in valid_idx]
    splits = [records[i]["original_split"] for i in valid_idx]
    abs_paths = [str((repo_root / records[i]["rel_image_path"]).resolve()) for i in valid_idx]
    ex_groups = [exact_dup_info[sid]["exact_dup_group_id"] for sid in sample_ids]

    ds_codes, _ = np.unique(ds_ids, return_inverse=True)
    ds_code_arr = np.array([np.searchsorted(ds_codes, d) for d in ds_ids], dtype=np.int16)
    ar_arr = np.array([float(img_metrics_by_id[s]["aspect_ratio"]) for s in sample_ids], dtype=np.float32)

    dhash = np.array([hex64_to_uint64(img_metrics_by_id[s]["dhash64"]) for s in sample_ids], dtype=np.uint64)
    dhash_hf = np.array([hex64_to_uint64(img_metrics_by_id[s]["dhash64_hflip"]) for s in sample_ids], dtype=np.uint64)
    phash = np.array([hex64_to_uint64(img_metrics_by_id[s]["phash64"]) for s in sample_ids], dtype=np.uint64)
    whash = np.array([hex64_to_uint64(img_metrics_by_id[s]["whash64"]) for s in sample_ids], dtype=np.uint64)

    # Zero-mean L2-normalized 16x16 thumbnails for ultra-fast cosine pre-score
    th = thumbs_16x16[valid_idx].astype(np.float32)
    th = th - th.mean(axis=1, keepdims=True)
    th_norms = np.linalg.norm(th, axis=1, keepdims=True)
    th_normed = np.divide(th, np.maximum(th_norms, 1e-6))

    # Stage 1: Exact-recall vectorized Hamming candidate generation (upper triangle)
    chunk = 512
    cand_map: dict[tuple[int, int], dict[str, Any]] = {}
    dense_hash_counts = collections.Counter(int(x) for x in phash)
    dense_phash_warnings = sum(1 for v in dense_hash_counts.values() if v > 50)

    for i0 in range(0, n, chunk):
        i1 = min(n, i0 + chunk)
        dd = _pairwise_hamming_block(dhash[i0:i1], dhash)
        dp = _pairwise_hamming_block(phash[i0:i1], phash)
        dw = _pairwise_hamming_block(whash[i0:i1], whash)
        dhf = _pairwise_hamming_block(dhash_hf[i0:i1], dhash)

        row_idx = np.arange(i0, i1)[:, None]
        col_idx = np.arange(n)[None, :]
        upper = col_idx > row_idx
        diff_ds = ds_code_arr[i0:i1, None] != ds_code_arr[None, :]
        ar_ok = np.abs(ar_arr[i0:i1, None] - ar_arr[None, :]) <= ar_diff_max

        same_hit = (~diff_ds) & ar_ok & ((dd <= d_max) | (dp <= p_max) | (dw <= w_max) | (dhf <= hf_max))
        cross_hit = diff_ds & ((dd <= cs_d_max) | (dp <= cs_p_max) | (dhf <= hf_max))
        hit_mask = upper & (same_hit | cross_hit)

        rs, cs = np.nonzero(hit_mask)
        for ri, ci in zip(rs.tolist(), cs.tolist()):
            gi = i0 + ri
            gj = ci
            # Skip already-linked exact duplicate pairs
            if ex_groups[gi] != "NONE" and ex_groups[gi] == ex_groups[gj]:
                continue
            d_val = int(dd[ri, ci])
            p_val = int(dp[ri, ci])
            w_val = int(dw[ri, ci])
            hf_val = int(dhf[ri, ci])
            is_cross_ds = bool(ds_ids[gi] != ds_ids[gj])
            is_cross_role = bool(roles[gi] != roles[gj])
            is_cross_split = bool((not is_cross_ds) and (splits[gi] != splits[gj]))
            is_flipped = hf_val < d_val and hf_val <= hf_max
            cos_sim = float(np.dot(th_normed[gi], th_normed[gj]))
            # Keep all strong hash hits (<=4) unconditionally; require thumbnail cosine support for looser hits (5-6)
            min_d = min(d_val, p_val, w_val)
            strong_cross = is_cross_ds and (d_val <= 4 or p_val <= 4 or hf_val <= 4)
            if (
                strong_cross
                or min_d <= 4
                or hf_val <= 4
                or (cos_sim >= thumb_cos_min and (min_d <= 6 or is_flipped))
            ):
                cand_map[(gi, gj)] = {
                    "gi": gi,
                    "gj": gj,
                    "sample_a": sample_ids[gi],
                    "sample_b": sample_ids[gj],
                    "dataset_a": ds_ids[gi],
                    "dataset_b": ds_ids[gj],
                    "role_a": roles[gi],
                    "role_b": roles[gj],
                    "split_a": splits[gi],
                    "split_b": splits[gj],
                    "cross_source": is_cross_ds,
                    "cross_role_primary_external": is_cross_role,
                    "cross_partition": is_cross_split,
                    "dhash_dist": d_val,
                    "phash_dist": p_val,
                    "whash_dist": w_val,
                    "hflip_dhash_dist": hf_val,
                    "flipped_candidate": is_flipped,
                    "thumb_cosine": round(cos_sim, 4),
                    "ssim": None,
                    "mae": None,
                    "ncc": None,
                    "tier": "CANDIDATE_UNVERIFIED",
                }
        if progress_cb:
            progress_cb(min(i1, n), n, time.monotonic() - t0)

    candidates = list(cand_map.values())
    # Prioritize STRONGEST similarity first so unrelated sky-above-road cross-source hits never starve real duplicates
    candidates.sort(
        key=lambda c: (
            min(c["dhash_dist"], c["phash_dist"], c["whash_dist"], c["hflip_dhash_dist"]),
            -c["thumb_cosine"],
            0 if c["cross_role_primary_external"] else 1,
            0 if c["cross_source"] else 1,
            0 if c["cross_partition"] else 1,
        )
    )

    to_verify = candidates[:max_verify_pairs]
    skipped_verify = max(0, len(candidates) - len(to_verify))

    # Stage 2: 256x256 SSIM + MAE + NCC verification in bounded parallel batches
    batch_size = 250
    worker_batches: list[tuple[list[tuple[str, str, bool]], int]] = []
    for k0 in range(0, len(to_verify), batch_size):
        slice_c = to_verify[k0 : k0 + batch_size]
        worker_batches.append(([(abs_paths[c["gi"]], abs_paths[c["gj"]], c["flipped_candidate"]) for c in slice_c], verify_size))

    verify_results: list[tuple[float, float, float]] = []
    if worker_batches:
        eff_workers = min(max(1, int(rcfg["max_workers_standard"])), len(worker_batches))
        if eff_workers == 1:
            for wb in worker_batches:
                verify_results.extend(_verify_batch(wb))
        else:
            with ProcessPoolExecutor(max_workers=eff_workers) as pool:
                for res_chunk in pool.map(_verify_batch, worker_batches):
                    verify_results.extend(res_chunk)

    tier_counts = collections.Counter()
    final_pairs: list[dict[str, Any]] = []
    uf_conf = _UnionFind(sample_ids)
    uf_susp = _UnionFind(sample_ids)

    for c, (s_ssim, s_mae, s_ncc) in zip(to_verify, verify_results):
        c["ssim"] = s_ssim
        c["mae"] = s_mae
        c["ncc"] = s_ncc
        strong_hash = c["phash_dist"] <= 4 and c["dhash_dist"] <= 4
        if (s_ssim >= ssim_conf and s_mae <= mae_conf) or (s_ncc >= ncc_conf and s_ssim >= 0.88) or (strong_hash and s_ssim >= 0.86):
            tier = "CONFIRMED_NEAR_DUPLICATE"
            uf_conf.union(c["sample_a"], c["sample_b"])
            uf_susp.union(c["sample_a"], c["sample_b"])
        elif s_ssim >= ssim_susp or (c["dhash_dist"] <= 6 and c["phash_dist"] <= 6 and s_ncc >= 0.85):
            tier = "SUSPECTED_NEAR_DUPLICATE"
            uf_susp.union(c["sample_a"], c["sample_b"])
        elif s_ssim >= ssim_rel:
            tier = "RELATED_SCENE_OR_ADJACENT_FRAME"
        else:
            tier = "REJECTED_CANDIDATE"
        c["tier"] = tier
        tier_counts[tier] += 1
        # Keep non-rejected pairs (plus borderline cross-role candidates for audit transparency!)
        if tier != "REJECTED_CANDIDATE" or (c["cross_role_primary_external"] and min(c["dhash_dist"], c["phash_dist"]) <= 10):
            row = {k: v for k, v in c.items() if k not in ("gi", "gj")}
            final_pairs.append(row)

    # Build connected near-duplicate groups (confirmed + suspected)
    groups_map: dict[str, list[str]] = collections.defaultdict(list)
    for sid in sample_ids:
        groups_map[uf_susp.find(sid)].append(sid)

    rec_by_id = {r["sample_id"]: r for r in records}
    groups: list[dict[str, Any]] = []
    gnum = 0
    for _, members in sorted(groups_map.items(), key=lambda kv: sorted(kv[1])[0]):
        if len(members) < 2:
            continue
        gnum += 1
        ms = sorted(members)
        datasets = sorted({rec_by_id[s]["dataset_id"] for s in ms})
        roles_g = sorted({rec_by_id[s]["role"] for s in ms})
        partitions = sorted({(rec_by_id[s]["dataset_id"], rec_by_id[s]["original_split"]) for s in ms})
        # Check whether group contains any CONFIRMED edge
        mset = set(ms)
        has_confirmed = any(
            p["tier"] == "CONFIRMED_NEAR_DUPLICATE" and p["sample_a"] in mset and p["sample_b"] in mset
            for p in final_pairs
        )
        groups.append(
            {
                "group_id": f"NRDUP_{gnum:05d}",
                "member_count": len(ms),
                "has_confirmed_edge": has_confirmed,
                "datasets": datasets,
                "roles": roles_g,
                "cross_source": len(datasets) > 1,
                "cross_role_primary_external": len(roles_g) > 1,
                "cross_partition": len(partitions) > 1,
                "member_sample_ids": ms,
            }
        )

    cs_conf = sum(1 for p in final_pairs if p["tier"] == "CONFIRMED_NEAR_DUPLICATE" and p["cross_source"])
    cs_susp = sum(1 for p in final_pairs if p["tier"] == "SUSPECTED_NEAR_DUPLICATE" and p["cross_source"])
    cr_conf = sum(1 for p in final_pairs if p["tier"] == "CONFIRMED_NEAR_DUPLICATE" and p["cross_role_primary_external"])
    cr_susp = sum(1 for p in final_pairs if p["tier"] == "SUSPECTED_NEAR_DUPLICATE" and p["cross_role_primary_external"])
    cp_conf = sum(1 for p in final_pairs if p["tier"] == "CONFIRMED_NEAR_DUPLICATE" and p["cross_partition"])
    cp_susp = sum(1 for p in final_pairs if p["tier"] == "SUSPECTED_NEAR_DUPLICATE" and p["cross_partition"])
    flip_conf = sum(1 for p in final_pairs if p["tier"] in ("CONFIRMED_NEAR_DUPLICATE", "SUSPECTED_NEAR_DUPLICATE") and p["flipped_candidate"])

    summary = {
        "indexed_images": n,
        "hash_method": "Exact-recall chunked uint64 XOR-popcount (dHash64, pHash64, wHash64, hflip-dHash64); BKTree API also provided",
        "dense_phash_buckets_gt50": dense_phash_warnings,
        "candidate_pairs_prefiltered": len(candidates),
        "verified_pairs_ssim": len(to_verify),
        "skipped_pairs_over_cap": skipped_verify,
        "tier_counts": dict(tier_counts),
        "near_duplicate_groups_total": len(groups),
        "near_duplicate_groups_with_confirmed_edge": sum(1 for g in groups if g["has_confirmed_edge"]),
        "confirmed_cross_source_pairs": cs_conf,
        "suspected_cross_source_pairs": cs_susp,
        "confirmed_primary_vs_external_pairs": cr_conf,
        "suspected_primary_vs_external_pairs": cr_susp,
        "confirmed_cross_partition_pairs": cp_conf,
        "suspected_cross_partition_pairs": cp_susp,
        "flipped_confirmed_or_suspected_pairs": flip_conf,
        "elapsed_sec": round(time.monotonic() - t0, 2),
        "calibration_note": (
            f"Thresholds: confirmed SSIM>={ssim_conf} & MAE<={mae_conf} (or NCC>={ncc_conf} & SSIM>=0.88), "
            f"suspected SSIM>={ssim_susp}, related SSIM>={ssim_rel}. "
            "Perceptual similarity alone does NOT prove two images depict the same physical pothole."
        ),
    }
    return final_pairs, groups, summary
