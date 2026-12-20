"""Single-pass image integrity, EXIF, perceptual hashing, and quality analysis."""
from __future__ import annotations

import hashlib
import math
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import ExifTags, Image, ImageFile, ImageOps
from scipy.fft import dctn

# Strictly fail on truncated images so corruption is never silently masked
ImageFile.LOAD_TRUNCATED_IMAGES = False

_EXIF_ORIENTATION_TAG = 274
_EXIF_GPS_TAG = 34853
_EXIF_DATETIME_ORIG_TAG = 36867
_EXIF_MAKE_TAG = 271
_EXIF_MODEL_TAG = 272


def _bits_to_hex64(bits: np.ndarray) -> str:
    packed = np.packbits(bits.astype(np.uint8).ravel(), bitorder="big")
    return packed.tobytes().hex()


def compute_ahash64(gray_pil: Image.Image) -> str:
    arr = np.asarray(gray_pil.resize((8, 8), Image.Resampling.LANCZOS), dtype=np.float32)
    return _bits_to_hex64(arr >= float(arr.mean()))


def compute_dhash64(gray_pil: Image.Image, flip: bool = False) -> str:
    resized = gray_pil.resize((9, 8), Image.Resampling.LANCZOS)
    if flip:
        resized = ImageOps.mirror(resized)
    arr = np.asarray(resized, dtype=np.int16)
    return _bits_to_hex64(arr[:, 1:] > arr[:, :-1])


def compute_vhash64(gray_pil: Image.Image) -> str:
    arr = np.asarray(gray_pil.resize((8, 9), Image.Resampling.LANCZOS), dtype=np.int16)
    return _bits_to_hex64(arr[1:, :] > arr[:-1, :])


def compute_phash64(gray_pil: Image.Image) -> str:
    arr = np.asarray(gray_pil.resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32)
    dct_low = dctn(arr, type=2, norm="ortho")[:8, :8].ravel()
    # Threshold against AC median so global brightness shifts do not flip bits
    med = float(np.median(dct_low[1:]))
    return _bits_to_hex64(dct_low > med)


def compute_whash64(gray_pil: Image.Image) -> str:
    """2-level Haar LL approximation (8x8) equivalent to low-frequency wavelet hash."""
    arr = np.asarray(gray_pil.resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32)
    lvl1 = 0.5 * (arr[0::2, 0::2] + arr[0::2, 1::2] + arr[1::2, 0::2] + arr[1::2, 1::2])
    lvl2 = 0.5 * (lvl1[0::2, 0::2] + lvl1[0::2, 1::2] + lvl1[1::2, 0::2] + lvl1[1::2, 1::2])
    med = float(np.median(lvl2))
    return _bits_to_hex64(lvl2 > med)


def _laplacian_var(gray_arr: np.ndarray) -> float:
    if gray_arr.shape[0] < 3 or gray_arr.shape[1] < 3:
        return 0.0
    g = gray_arr.astype(np.int32, copy=False)
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]
    return float(lap.var())


def _jpeg_blockiness_ratio(gray_arr: np.ndarray) -> float:
    """Ratio of cross-8px-boundary mean |diff| to interior mean |diff|."""
    h, w = gray_arr.shape
    if h < 32 or w < 32:
        return 1.0
    g = gray_arr.astype(np.float32, copy=False)
    dx = np.abs(g[:, 1:] - g[:, :-1])
    dy = np.abs(g[1:, :] - g[:-1, :])
    b_cols = np.arange(7, w - 1, 8)
    b_rows = np.arange(7, h - 1, 8)
    if len(b_cols) == 0 or len(b_rows) == 0:
        return 1.0
    boundary = 0.5 * (float(dx[:, b_cols].mean()) + float(dy[b_rows, :].mean()))
    interior_x_mask = np.ones(dx.shape[1], dtype=bool)
    interior_x_mask[b_cols] = False
    interior_y_mask = np.ones(dy.shape[0], dtype=bool)
    interior_y_mask[b_rows] = False
    interior = 0.5 * (float(dx[:, interior_x_mask].mean()) + float(dy[interior_y_mask, :].mean()))
    if interior < 1e-3:
        return 1.0
    return boundary / interior


def _check_letterbox_bars(gray_arr: np.ndarray, std_thresh: float, min_frac: float) -> bool:
    h, w = gray_arr.shape
    bh = max(4, int(round(h * min_frac)))
    bw = max(4, int(round(w * min_frac)))
    if h < bh * 3 or w < bw * 3:
        return False
    top = float(gray_arr[:bh, :].std())
    bot = float(gray_arr[h - bh :, :].std())
    left = float(gray_arr[:, :bw].std())
    right = float(gray_arr[:, w - bw :].std())
    return (top < std_thresh and bot < std_thresh) or (left < std_thresh and right < std_thresh)


def _corner_edge_watermark_ratio(gray_arr: np.ndarray) -> float:
    h, w = gray_arr.shape
    if h < 64 or w < 64:
        return 1.0
    g = gray_arr.astype(np.float32, copy=False)
    grad = np.abs(g[:-1, 1:] - g[:-1, :-1]) + np.abs(g[1:, :-1] - g[:-1, :-1])
    ch = max(12, int(round(grad.shape[0] * 0.12)))
    cw = max(12, int(round(grad.shape[1] * 0.12)))
    corners = [
        float(grad[:ch, :cw].mean()),
        float(grad[:ch, -cw:].mean()),
        float(grad[-ch:, :cw].mean()),
        float(grad[-ch:, -cw:].mean()),
    ]
    interior = float(grad[ch:-ch, cw:-cw].mean()) if grad.shape[0] > 2 * ch and grad.shape[1] > 2 * cw else float(grad.mean())
    if interior < 1.0:
        return 1.0
    return max(corners) / interior


def _histogram_stats(gray_arr: np.ndarray) -> dict[str, float]:
    hist = np.bincount(gray_arr.ravel(), minlength=256).astype(np.float64)
    total = float(hist.sum())
    if total == 0:
        return {k: 0.0 for k in ("mean", "std", "p01", "p05", "p25", "p50", "p75", "p95", "p99", "entropy", "dark_frac", "bright_frac", "min_val", "max_val")}
    probs = hist / total
    vals = np.arange(256, dtype=np.float64)
    mean = float((probs * vals).sum())
    var = float((probs * (vals - mean) ** 2).sum())
    std = math.sqrt(max(0.0, var))
    cdf = np.cumsum(probs)

    def pct(q: float) -> float:
        return float(np.searchsorted(cdf, q))

    nz = probs[probs > 0]
    entropy = float(-(nz * np.log2(nz)).sum())
    nz_idx = np.flatnonzero(hist)
    return {
        "mean": mean,
        "std": std,
        "p01": pct(0.01),
        "p05": pct(0.05),
        "p25": pct(0.25),
        "p50": pct(0.50),
        "p75": pct(0.75),
        "p95": pct(0.95),
        "p99": pct(0.99),
        "entropy": entropy,
        "dark_frac": float(hist[:16].sum() / total),
        "bright_frac": float(hist[245:].sum() / total),
        "min_val": float(nz_idx[0]),
        "max_val": float(nz_idx[-1]),
    }


def _check_eof_marker(raw_bytes: bytes, fmt: str | None) -> tuple[bool, bool]:
    """Return (checked, truncated_suspect)."""
    if not raw_bytes:
        return True, True
    if fmt == "JPEG":
        tail = raw_bytes[-64:].rstrip(b"\x00 \r\n")
        return True, not tail.endswith(b"\xff\xd9")
    if fmt == "PNG":
        tail = raw_bytes[-16:]
        return True, b"IEND" not in tail
    return False, False


def _process_single_image(args: tuple[dict[str, Any], str, dict[str, Any]]) -> tuple[dict[str, Any], bytes]:
    """Worker: single-pass read, integrity, EXIF, hashes, thumbnail, and quality metrics."""
    rec, abs_path_str, iq_cfg = args
    path = Path(abs_path_str)
    out: dict[str, Any] = {
        "sample_id": rec["sample_id"],
        "dataset_id": rec["dataset_id"],
        "decode_status": "OK",
        "decode_error": "",
        "file_sha256": "",
        "pixel_sha256_raw": "",
        "pixel_sha256_oriented": "",
        "image_format": "UNKNOWN",
        "image_mode": "UNKNOWN",
        "channel_count": 0,
        "width": 0,
        "height": 0,
        "oriented_width": 0,
        "oriented_height": 0,
        "aspect_ratio": 0.0,
        "exif_orientation": 1,
        "exif_present": False,
        "exif_has_gps": False,
        "exif_has_datetime": False,
        "exif_make_model_present": False,
        "eof_truncated_suspect": False,
        "ahash64": "",
        "dhash64": "",
        "vhash64": "",
        "phash64": "",
        "whash64": "",
        "dhash64_hflip": "",
        "bytes_per_pixel": 0.0,
        "luma_mean": 0.0,
        "luma_std": 0.0,
        "luma_p01": 0.0,
        "luma_p05": 0.0,
        "luma_p25": 0.0,
        "luma_p50": 0.0,
        "luma_p75": 0.0,
        "luma_p95": 0.0,
        "luma_p99": 0.0,
        "luma_min": 0.0,
        "luma_max": 0.0,
        "dynamic_range_p95_p05": 0.0,
        "entropy": 0.0,
        "dark_pixel_frac": 0.0,
        "bright_pixel_frac": 0.0,
        "r_mean": 0.0,
        "g_mean": 0.0,
        "b_mean": 0.0,
        "color_cast_rg": 0.0,
        "color_cast_br": 0.0,
        "is_near_grayscale": False,
        "sat_mean": 0.0,
        "sat_p90": 0.0,
        "laplacian_var_640": 0.0,
        "laplacian_var_road_640": 0.0,
        "laplacian_var_native": 0.0,
        "grad_anisotropy_ratio": 1.0,
        "jpeg_blockiness_ratio": 1.0,
        "has_letterbox_bars": False,
        "watermark_edge_ratio": 1.0,
        "wet_glare_specular_frac": 0.0,
        "wet_glare_heuristic": False,
        "shadow_dark_frac_road": 0.0,
        "shadow_bright_frac_road": 0.0,
        "shadow_heuristic": False,
        "is_blank_or_uniform": False,
        "has_alpha_or_unusual_channels": False,
        "image_quality_flags": "",
        "hard_structural_failure": False,
    }
    empty_thumb = np.zeros(256, dtype=np.uint8).tobytes()

    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        out["decode_status"] = "READ_ERROR"
        out["decode_error"] = str(exc)
        out["hard_structural_failure"] = True
        out["image_quality_flags"] = "FILE_READ_ERROR"
        return out, empty_thumb

    out["file_sha256"] = hashlib.sha256(raw_bytes).hexdigest()
    if len(raw_bytes) == 0:
        out["decode_status"] = "EMPTY_FILE"
        out["hard_structural_failure"] = True
        out["image_quality_flags"] = "EMPTY_IMAGE_FILE"
        return out, empty_thumb

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as im:
                out["image_format"] = str(im.format or "UNKNOWN")
                out["image_mode"] = str(im.mode or "UNKNOWN")
                out["width"], out["height"] = int(im.width), int(im.height)
                _, trunc_eof = _check_eof_marker(raw_bytes, im.format)
                out["eof_truncated_suspect"] = bool(trunc_eof)

                # Extract sanitized EXIF flags (never emit GPS coords or personal strings!)
                exif_orientation = 1
                try:
                    exif = im.getexif()
                    if exif and len(exif) > 0:
                        out["exif_present"] = True
                        ori = exif.get(_EXIF_ORIENTATION_TAG)
                        if isinstance(ori, int) and 1 <= ori <= 8:
                            exif_orientation = ori
                        out["exif_has_gps"] = _EXIF_GPS_TAG in exif
                        out["exif_has_datetime"] = _EXIF_DATETIME_ORIG_TAG in exif
                        out["exif_make_model_present"] = (_EXIF_MAKE_TAG in exif) or (_EXIF_MODEL_TAG in exif)
                except Exception:
                    pass
                out["exif_orientation"] = exif_orientation

                # Full pixel decode
                im.load()
                raw_pixels = im.tobytes()
                out["pixel_sha256_raw"] = hashlib.sha256(raw_pixels).hexdigest()
                ch_count = len(im.getbands())
                out["channel_count"] = int(ch_count)
                out["has_alpha_or_unusual_channels"] = im.mode not in ("RGB", "L")

                # Canonical oriented RGB for metrics and perceptual hashes
                if exif_orientation != 1:
                    im_ori = ImageOps.exif_transpose(im)
                    out["oriented_width"], out["oriented_height"] = int(im_ori.width), int(im_ori.height)
                    out["pixel_sha256_oriented"] = hashlib.sha256(im_ori.tobytes()).hexdigest()
                else:
                    im_ori = im
                    out["oriented_width"], out["oriented_height"] = int(im.width), int(im.height)
                    out["pixel_sha256_oriented"] = out["pixel_sha256_raw"]

                rgb_im = im_ori.convert("RGB") if im_ori.mode != "RGB" else im_ori
                gray_im = im_ori.convert("L") if im_ori.mode != "L" else im_ori
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        out["decode_status"] = "CORRUPT_OR_TRUNCATED"
        out["decode_error"] = f"{type(exc).__name__}: {exc}"
        out["hard_structural_failure"] = True
        out["image_quality_flags"] = "CORRUPT_OR_TRUNCATED_IMAGE"
        return out, empty_thumb

    w, h = out["oriented_width"], out["oriented_height"]
    out["aspect_ratio"] = round(w / h, 4) if h > 0 else 0.0
    out["bytes_per_pixel"] = round(len(raw_bytes) / max(1, w * h), 5)

    # Perceptual hashes & compact 16x16 thumbnail
    out["ahash64"] = compute_ahash64(gray_im)
    out["dhash64"] = compute_dhash64(gray_im, flip=False)
    out["dhash64_hflip"] = compute_dhash64(gray_im, flip=True)
    out["vhash64"] = compute_vhash64(gray_im)
    out["phash64"] = compute_phash64(gray_im)
    out["whash64"] = compute_whash64(gray_im)
    thumb_bytes = np.asarray(gray_im.resize((16, 16), Image.Resampling.BOX), dtype=np.uint8).tobytes()

    # Exact grayscale histogram stats at native resolution
    gray_full = np.asarray(gray_im, dtype=np.uint8)
    hstats = _histogram_stats(gray_full)
    out["luma_mean"] = round(hstats["mean"], 3)
    out["luma_std"] = round(hstats["std"], 3)
    out["luma_p01"] = hstats["p01"]
    out["luma_p05"] = hstats["p05"]
    out["luma_p25"] = hstats["p25"]
    out["luma_p50"] = hstats["p50"]
    out["luma_p75"] = hstats["p75"]
    out["luma_p95"] = hstats["p95"]
    out["luma_p99"] = hstats["p99"]
    out["luma_min"] = hstats["min_val"]
    out["luma_max"] = hstats["max_val"]
    out["dynamic_range_p95_p05"] = round(hstats["p95"] - hstats["p05"], 2)
    out["entropy"] = round(hstats["entropy"], 4)
    out["dark_pixel_frac"] = round(hstats["dark_frac"], 5)
    out["bright_pixel_frac"] = round(hstats["bright_frac"], 5)

    # Normalized 640px long-side view for comparable blur / color / heuristic analysis
    norm_long = int(iq_cfg["blur_norm_long_side"])
    scale = min(1.0, norm_long / max(1, max(w, h)))
    nw = max(16, int(round(w * scale)))
    nh = max(16, int(round(h * scale)))
    gray_640 = np.asarray(gray_im.resize((nw, nh), Image.Resampling.BILINEAR), dtype=np.uint8)
    rgb_640 = np.asarray(rgb_im.resize((nw, nh), Image.Resampling.BILINEAR), dtype=np.uint8)

    # Blur metrics (normalized 640px, road lower half ROI, native capped at 1280)
    out["laplacian_var_640"] = round(_laplacian_var(gray_640), 3)
    out["laplacian_var_road_640"] = round(_laplacian_var(gray_640[nh // 2 :, :]), 3)
    if max(w, h) <= 1280:
        out["laplacian_var_native"] = round(_laplacian_var(gray_full), 3)
    else:
        s1280 = 1280.0 / max(w, h)
        g1280 = np.asarray(
            gray_im.resize((max(16, int(round(w * s1280))), max(16, int(round(h * s1280)))), Image.Resampling.BILINEAR),
            dtype=np.uint8,
        )
        out["laplacian_var_native"] = round(_laplacian_var(g1280), 3)

    # Anisotropic gradient ratio (motion blur heuristic)
    gf = gray_640.astype(np.float32)
    gx_var = float((gf[:, 1:] - gf[:, :-1]).var())
    gy_var = float((gf[1:, :] - gf[:-1, :]).var())
    hi_g = max(gx_var, gy_var)
    lo_g = min(gx_var, gy_var)
    out["grad_anisotropy_ratio"] = round(hi_g / max(lo_g, 1e-3), 3)

    # JPEG blockiness (measured on native if <= 1280 else stride-free center crop up to 1024x1024 aligned to 8px)
    if out["image_format"] == "JPEG":
        cy0 = (max(0, (h - 1024) // 2) // 8) * 8
        cx0 = (max(0, (w - 1024) // 2) // 8) * 8
        crop = gray_full[cy0 : cy0 + min(h - cy0, 1024), cx0 : cx0 + min(w - cx0, 1024)]
        out["jpeg_blockiness_ratio"] = round(_jpeg_blockiness_ratio(crop), 3)

    # Letterbox bars & corner watermark proxy
    out["has_letterbox_bars"] = _check_letterbox_bars(
        gray_640, float(iq_cfg["letterbox_bar_std_threshold"]), float(iq_cfg["letterbox_bar_min_frac"])
    )
    out["watermark_edge_ratio"] = round(_corner_edge_watermark_ratio(gray_640), 3)

    # Color, saturation, cast, wet-glare & shadow heuristics (strictly heuristic!)
    r = rgb_640[:, :, 0].astype(np.float32)
    g = rgb_640[:, :, 1].astype(np.float32)
    b = rgb_640[:, :, 2].astype(np.float32)
    rm, gm, bm = float(r.mean()), float(g.mean()), float(b.mean())
    out["r_mean"] = round(rm, 2)
    out["g_mean"] = round(gm, 2)
    out["b_mean"] = round(bm, 2)
    out["color_cast_rg"] = round(rm - gm, 2)
    out["color_cast_br"] = round(bm - rm, 2)
    rgb_diff = float(np.mean(np.abs(r - g)) + np.mean(np.abs(g - b)))
    out["is_near_grayscale"] = rgb_diff < 2.0

    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    sat = np.where(cmax > 0, (cmax - cmin) / np.maximum(cmax, 1.0) * 255.0, 0.0)
    out["sat_mean"] = round(float(sat.mean()), 2)
    out["sat_p90"] = round(float(np.percentile(sat, 90)), 2)

    # Lower-half pavement heuristics
    road_g = gray_640[nh // 2 :, :]
    road_s = sat[nh // 2 :, :]
    road_luma_mean = float(road_g.mean())
    spec_mask = (road_g >= iq_cfg["wet_glare_specular_thresh"]) & (road_s <= iq_cfg["wet_glare_sat_max"])
    spec_frac = float(spec_mask.mean())
    out["wet_glare_specular_frac"] = round(spec_frac, 5)
    out["wet_glare_heuristic"] = bool(
        spec_frac >= iq_cfg["wet_glare_min_frac"] and road_luma_mean <= iq_cfg["wet_glare_dark_luma_max"] * 1.4
    )
    s_dark = float((road_g <= iq_cfg["shadow_bimodal_dark_thresh"]).mean())
    s_bright = float((road_g >= iq_cfg["shadow_bimodal_bright_thresh"]).mean())
    out["shadow_dark_frac_road"] = round(s_dark, 4)
    out["shadow_bright_frac_road"] = round(s_bright, 4)
    out["shadow_heuristic"] = bool(
        s_dark >= iq_cfg["shadow_min_dark_frac"] and s_bright >= iq_cfg["shadow_min_bright_frac"]
    )

    # Build explicit quality flags (separating hard failures vs heuristic warnings!)
    flags: list[str] = []
    if out["eof_truncated_suspect"]:
        flags.append("EOF_MARKER_SUSPECT")
    if out["image_format"] not in ("JPEG", "PNG", "WEBP", "BMP", "TIFF"):
        flags.append("UNEXPECTED_FORMAT")
        out["hard_structural_failure"] = True
    if out["has_alpha_or_unusual_channels"]:
        flags.append("UNUSUAL_CHANNELS")
    if min(w, h) < iq_cfg["min_dimension_px"]:
        flags.append("TINY_IMAGE_DIMENSIONS")
    if out["aspect_ratio"] > iq_cfg["max_aspect_ratio"] or (0 < out["aspect_ratio"] < 1.0 / iq_cfg["max_aspect_ratio"]):
        flags.append("ABNORMAL_ASPECT_RATIO")
    if out["exif_orientation"] != 1:
        flags.append("EXIF_ORIENTATION_NON_IDENTITY")
    if hstats["std"] <= iq_cfg["uniform_std_threshold"] or (hstats["max_val"] - hstats["min_val"]) <= iq_cfg["blank_range_threshold"]:
        out["is_blank_or_uniform"] = True
        flags.append("BLANK_OR_NEAR_UNIFORM")
        out["hard_structural_failure"] = True
    if hstats["mean"] <= iq_cfg["very_dark_luma_mean_threshold"]:
        flags.append("VERY_DARK_IMAGE")
    elif hstats["mean"] <= iq_cfg["dark_luma_mean_threshold"]:
        flags.append("DARK_IMAGE")
    if hstats["dark_frac"] >= iq_cfg["underexposed_dark_frac_threshold"]:
        flags.append("UNDEREXPOSED_HEURISTIC")
    if hstats["mean"] >= iq_cfg["bright_luma_mean_threshold"] or hstats["bright_frac"] >= iq_cfg["overexposed_bright_frac_threshold"]:
        flags.append("OVEREXPOSED_HEURISTIC")
    if hstats["entropy"] <= iq_cfg["low_entropy_threshold"]:
        flags.append("LOW_ENTROPY")
    if hstats["std"] <= iq_cfg["low_contrast_std_threshold"]:
        flags.append("LOW_CONTRAST")
    if out["sat_mean"] >= iq_cfg["high_saturation_mean_threshold"]:
        flags.append("HIGH_SATURATION")
    if out["is_near_grayscale"]:
        flags.append("NEAR_GRAYSCALE")
    if out["laplacian_var_640"] < iq_cfg["blur_laplacian_var_abs_low"]:
        flags.append("LOW_LAPLACIAN_SHARPNESS")
    if out["grad_anisotropy_ratio"] >= iq_cfg["motion_blur_anisotropy_ratio"]:
        flags.append("MOTION_BLUR_CANDIDATE")
    if out["image_format"] == "JPEG" and (
        out["jpeg_blockiness_ratio"] >= iq_cfg["jpeg_blockiness_ratio_warn"]
        or out["bytes_per_pixel"] < iq_cfg["jpeg_low_bpp_warn"]
    ):
        flags.append("COMPRESSION_ARTIFACT_CANDIDATE")
    if out["has_letterbox_bars"]:
        flags.append("LETTERBOX_BARS_CANDIDATE")
    if out["watermark_edge_ratio"] >= iq_cfg["corner_edge_watermark_ratio"]:
        flags.append("WATERMARK_OR_OVERLAY_CANDIDATE")
    if out["wet_glare_heuristic"]:
        flags.append("WET_GLARE_HEURISTIC")
    if out["shadow_heuristic"]:
        flags.append("STRONG_SHADOW_CONTRAST_HEURISTIC")

    out["image_quality_flags"] = "|".join(flags)
    return out, thumb_bytes


def run_image_analysis(
    records: list[dict[str, Any]],
    repo_root: Path,
    cfg: dict[str, Any],
    progress_cb: Callable[[int, int, float], None] | None = None,
) -> tuple[list[dict[str, Any]], np.ndarray]:
    """Process all images in bounded parallel batches grouped by resolution tier."""
    iq_cfg = cfg["image_quality"]
    res_cfg = cfg["resources"]
    t0 = time.monotonic()

    # Separate 4K H4 images to bound memory cleanly
    jobs_4k = [
        (r, str((repo_root / r["rel_image_path"]).resolve()), iq_cfg)
        for r in records
        if r["dataset_id"] == "H4"
    ]
    jobs_std = [
        (r, str((repo_root / r["rel_image_path"]).resolve()), iq_cfg)
        for r in records
        if r["dataset_id"] != "H4"
    ]

    results_by_id: dict[str, dict[str, Any]] = {}
    thumbs_by_id: dict[str, np.ndarray] = {}
    total = len(records)
    done = 0

    for label, jobs, workers, chunk in (
        ("standard", jobs_std, int(res_cfg["max_workers_standard"]), int(res_cfg["chunk_size_standard"])),
        ("4k", jobs_4k, int(res_cfg["max_workers_4k"]), int(res_cfg["chunk_size_4k"])),
    ):
        if not jobs:
            continue
        eff_workers = min(workers, max(1, len(jobs)))
        if eff_workers == 1 or len(jobs) <= 8:
            for job in jobs:
                row, tb = _process_single_image(job)
                results_by_id[row["sample_id"]] = row
                thumbs_by_id[row["sample_id"]] = np.frombuffer(tb, dtype=np.uint8)
                done += 1
                if progress_cb and (done % 500 == 0 or done == total):
                    progress_cb(done, total, time.monotonic() - t0)
        else:
            with ProcessPoolExecutor(max_workers=eff_workers) as pool:
                for row, tb in pool.map(_process_single_image, jobs, chunksize=chunk):
                    results_by_id[row["sample_id"]] = row
                    thumbs_by_id[row["sample_id"]] = np.frombuffer(tb, dtype=np.uint8)
                    done += 1
                    if progress_cb and (done % 500 == 0 or done == total):
                        progress_cb(done, total, time.monotonic() - t0)

    ordered_results = [results_by_id[r["sample_id"]] for r in records]
    thumbs = np.vstack([thumbs_by_id[r["sample_id"]] for r in records]) if records else np.zeros((0, 256), dtype=np.uint8)

    # Calibrate per-source low-sharpness percentile warning (source-adaptive!)
    pct_warn = float(iq_cfg["blur_laplacian_var_percentile_warn"])
    by_ds: dict[str, list[dict[str, Any]]] = {}
    for row in ordered_results:
        if not row["hard_structural_failure"]:
            by_ds.setdefault(row["dataset_id"], []).append(row)
    for sid, rows in by_ds.items():
        vals = np.array([r["laplacian_var_640"] for r in rows], dtype=np.float64)
        p_thresh = float(np.percentile(vals, pct_warn)) if len(vals) > 0 else 0.0
        for r in rows:
            if r["laplacian_var_640"] < p_thresh:
                fl = [f for f in r["image_quality_flags"].split("|") if f]
                fl.append("SOURCE_RELATIVE_LOW_SHARPNESS")
                r["image_quality_flags"] = "|".join(fl)

    return ordered_results, thumbs
