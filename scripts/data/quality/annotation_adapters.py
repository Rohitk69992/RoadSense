"""Stage 05 source-specific annotation parsing adapters and canonical box model."""
from __future__ import annotations

import csv
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as SafeET

from .config import safe_resolve_under


@dataclass
class CanonicalBox:
    """In-memory canonical bounding box representation (originals never modified)."""

    box_id: str
    sample_id: str
    dataset_id: str
    original_class_id: str
    original_class_name: str
    canonical_class: str  # "pothole" | "non_pothole" | "ambiguous_pothole" | "unknown"
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    image_width: int
    image_height: int
    annotation_source: str
    raw_repr: str
    coord_system: str = "pixel_xyxy"
    is_polygon_derived: bool = False
    polygon_is_axis_aligned: bool | None = None
    polygon_vertices_json: str = ""
    difficult: int = 0
    truncated: int = 0
    iscrowd: int = 0
    occluded: bool | None = None
    rotation: float | None = None
    declared_area: float | None = None
    physical_pothole_id: str = "UNKNOWN"
    provenance_note: str = ""
    validation_status: str = "PENDING"
    validation_flags: list[str] = field(default_factory=list)
    proposed_repair: dict[str, float] | None = None
    repair_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["validation_flags"] = "|".join(self.validation_flags)
        d["proposed_repair_json"] = json.dumps(self.proposed_repair) if self.proposed_repair else ""
        del d["proposed_repair"]
        return d


def _classify(raw_cls: str, scfg: dict[str, Any]) -> tuple[str, str]:
    """Map raw class identifier to (original_class_name, canonical_class)."""
    cmap = {str(k): str(v) for k, v in scfg.get("class_map", {}).items()}
    orig_name = cmap.get(str(raw_cls), f"UNKNOWN:{raw_cls}")
    p_set = {str(x) for x in scfg.get("pothole_classes", [])}
    np_set = {str(x) for x in scfg.get("non_pothole_classes", [])}
    amb_set = {str(x) for x in scfg.get("ambiguous_classes", [])}
    s_raw = str(raw_cls)
    if s_raw in p_set:
        return orig_name, "pothole"
    if s_raw in amb_set:
        return orig_name, "ambiguous_pothole"
    if s_raw in np_set:
        return orig_name, "non_pothole"
    return orig_name, "unknown"


def _iou_xyxy(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0.0 else 0.0


def parse_yolo_5field_file(
    txt_path: Path,
    sample_id: str,
    dataset_id: str,
    scfg: dict[str, Any],
    img_w: int,
    img_h: int,
    source_tag: str,
) -> tuple[list[CanonicalBox], list[dict[str, Any]]]:
    """Parse standard 5-field YOLO TXT (class xc yc w h normalized)."""
    boxes: list[CanonicalBox] = []
    errors: list[dict[str, Any]] = []
    if not txt_path.is_file():
        errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "MISSING_ANNOTATION_FILE", "source": source_tag, "detail": txt_path.name})
        return boxes, errors
    text = txt_path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return boxes, errors
    for idx, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 5:
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "MALFORMED_YOLO_FIELD_COUNT", "source": source_tag, "line": idx, "detail": f"expected 5 got {len(parts)}"})
            continue
        cls_raw = parts[0]
        try:
            xc, yc, bw, bh = (float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4]))
        except ValueError:
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "NON_NUMERIC_COORDS", "source": source_tag, "line": idx, "detail": line})
            continue
        orig_name, canon_cls = _classify(cls_raw, scfg)
        norm_flags: list[str] = []
        if not all(math.isfinite(v) for v in (xc, yc, bw, bh)):
            norm_flags.append("NON_FINITE_COORD")
        else:
            if not (0.0 <= xc <= 1.0 and 0.0 <= yc <= 1.0 and 0.0 <= bw <= 1.0 and 0.0 <= bh <= 1.0):
                norm_flags.append("INVALID_NORMALIZED_RANGE")
        x_min = (xc - bw * 0.5) * img_w
        y_min = (yc - bh * 0.5) * img_h
        x_max = (xc + bw * 0.5) * img_w
        y_max = (yc + bh * 0.5) * img_h
        boxes.append(
            CanonicalBox(
                box_id=f"{sample_id}_{source_tag}_{idx:04d}",
                sample_id=sample_id,
                dataset_id=dataset_id,
                original_class_id=cls_raw,
                original_class_name=orig_name,
                canonical_class=canon_cls,
                x_min=x_min,
                y_min=y_min,
                x_max=x_max,
                y_max=y_max,
                image_width=img_w,
                image_height=img_h,
                annotation_source=source_tag,
                raw_repr=line,
                coord_system="yolo_cxcywh_norm",
                validation_flags=norm_flags,
            )
        )
    return boxes, errors


def parse_yolo_9field_polygon_file(
    txt_path: Path,
    sample_id: str,
    dataset_id: str,
    scfg: dict[str, Any],
    img_w: int,
    img_h: int,
    rect_tol_norm: float,
    source_tag: str = "yolo_polygon_9field",
) -> tuple[list[CanonicalBox], list[dict[str, Any]]]:
    """Parse 9-field YOLO quad/polygon TXT (class x1 y1 x2 y2 x3 y3 x4 y4 normalized)."""
    boxes: list[CanonicalBox] = []
    errors: list[dict[str, Any]] = []
    if not txt_path.is_file():
        errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "MISSING_ANNOTATION_FILE", "source": source_tag, "detail": txt_path.name})
        return boxes, errors
    text = txt_path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return boxes, errors
    for idx, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 9:
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "MALFORMED_POLYGON_FIELD_COUNT", "source": source_tag, "line": idx, "detail": f"expected 9 got {len(parts)}"})
            continue
        cls_raw = parts[0]
        try:
            coords = [float(v) for v in parts[1:]]
        except ValueError:
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "NON_NUMERIC_COORDS", "source": source_tag, "line": idx, "detail": line})
            continue
        orig_name, canon_cls = _classify(cls_raw, scfg)
        xs = coords[0::2]
        ys = coords[1::2]
        flags: list[str] = []
        is_axis_aligned: bool | None = None
        if not all(math.isfinite(v) for v in coords):
            flags.append("NON_FINITE_COORD")
        else:
            if not all(0.0 <= v <= 1.0 for v in coords):
                flags.append("INVALID_NORMALIZED_RANGE")
            # Check whether 4 vertices form an axis-aligned rectangle
            ux = sorted(set(round(x, 6) for x in xs))
            uy = sorted(set(round(y, 6) for y in ys))
            x_min_n, x_max_n = min(xs), max(xs)
            y_min_n, y_max_n = min(ys), max(ys)
            corner_on_edge = all(
                (abs(x - x_min_n) <= rect_tol_norm or abs(x - x_max_n) <= rect_tol_norm)
                and (abs(y - y_min_n) <= rect_tol_norm or abs(y - y_max_n) <= rect_tol_norm)
                for x, y in zip(xs, ys)
            )
            distinct_x = max(xs) - min(xs) > rect_tol_norm
            distinct_y = max(ys) - min(ys) > rect_tol_norm
            # Shoelace area vs bbox area
            shoelace = 0.5 * abs(
                sum(xs[i] * ys[(i + 1) % 4] - xs[(i + 1) % 4] * ys[i] for i in range(4))
            )
            bbox_area_n = max(0.0, x_max_n - x_min_n) * max(0.0, y_max_n - y_min_n)
            area_ratio = shoelace / bbox_area_n if bbox_area_n > 0 else 0.0
            is_axis_aligned = bool(corner_on_edge and distinct_x and distinct_y and abs(area_ratio - 1.0) <= 0.01)
            if not is_axis_aligned:
                flags.append("NON_RECTANGULAR_OR_ROTATED_POLYGON")
            if shoelace <= 0.0:
                flags.append("DEGENERATE_POLYGON")
        boxes.append(
            CanonicalBox(
                box_id=f"{sample_id}_{source_tag}_{idx:04d}",
                sample_id=sample_id,
                dataset_id=dataset_id,
                original_class_id=cls_raw,
                original_class_name=orig_name,
                canonical_class=canon_cls,
                x_min=min(xs) * img_w,
                y_min=min(ys) * img_h,
                x_max=max(xs) * img_w,
                y_max=max(ys) * img_h,
                image_width=img_w,
                image_height=img_h,
                annotation_source=source_tag,
                raw_repr=line,
                coord_system="yolo_quad_polygon_norm",
                is_polygon_derived=True,
                polygon_is_axis_aligned=is_axis_aligned,
                polygon_vertices_json=json.dumps([[round(x, 6), round(y, 6)] for x, y in zip(xs, ys)]),
                validation_flags=flags,
            )
        )
    return boxes, errors


def parse_voc_xml_file(
    xml_path: Path,
    sample_id: str,
    dataset_id: str,
    scfg: dict[str, Any],
    img_filename: str,
    img_w: int,
    img_h: int,
) -> tuple[list[CanonicalBox], list[dict[str, Any]], dict[str, Any]]:
    """Safely parse Pascal VOC XML using defusedxml."""
    boxes: list[CanonicalBox] = []
    errors: list[dict[str, Any]] = []
    meta: dict[str, Any] = {"xml_width": None, "xml_height": None, "xml_filename": None, "dim_mismatch": False, "filename_mismatch": False}
    if not xml_path.is_file():
        errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "MISSING_ANNOTATION_FILE", "source": "pascal_voc_xml", "detail": xml_path.name})
        return boxes, errors, meta
    try:
        tree = SafeET.parse(str(xml_path))
        root = tree.getroot()
    except Exception as exc:
        errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "MALFORMED_XML", "source": "pascal_voc_xml", "detail": f"{type(exc).__name__}: {exc}"})
        return boxes, errors, meta

    fname_el = root.find("filename")
    if fname_el is not None and fname_el.text:
        meta["xml_filename"] = fname_el.text.strip()
        if meta["xml_filename"].lower() != img_filename.lower():
            meta["filename_mismatch"] = True
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "XML_FILENAME_MISMATCH", "source": "pascal_voc_xml", "detail": f"xml={meta['xml_filename']} img={img_filename}"})

    size_el = root.find("size")
    if size_el is not None:
        w_el = size_el.find("width")
        h_el = size_el.find("height")
        try:
            meta["xml_width"] = int(float(w_el.text.strip())) if w_el is not None and w_el.text else None
            meta["xml_height"] = int(float(h_el.text.strip())) if h_el is not None and h_el.text else None
        except ValueError:
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "INVALID_XML_SIZE", "source": "pascal_voc_xml", "detail": xml_path.name})
        if meta["xml_width"] and meta["xml_height"] and (meta["xml_width"] != img_w or meta["xml_height"] != img_h):
            meta["dim_mismatch"] = True
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "XML_DIMENSION_MISMATCH", "source": "pascal_voc_xml", "detail": f"xml=({meta['xml_width']},{meta['xml_height']}) img=({img_w},{img_h})"})

    for idx, obj in enumerate(root.findall("object"), start=1):
        name_el = obj.find("name")
        cls_raw = name_el.text.strip() if name_el is not None and name_el.text else ""
        if not cls_raw:
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "MISSING_CLASS_ID", "source": "pascal_voc_xml", "line": idx, "detail": xml_path.name})
            continue
        bb = obj.find("bndbox")
        if bb is None:
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "MISSING_BNDBOX", "source": "pascal_voc_xml", "line": idx, "detail": cls_raw})
            continue
        try:
            xmin = float(bb.findtext("xmin", default=""))
            ymin = float(bb.findtext("ymin", default=""))
            xmax = float(bb.findtext("xmax", default=""))
            ymax = float(bb.findtext("ymax", default=""))
        except ValueError:
            errors.append({"sample_id": sample_id, "dataset_id": dataset_id, "error_type": "NON_NUMERIC_COORDS", "source": "pascal_voc_xml", "line": idx, "detail": cls_raw})
            continue
        difficult = int(float(obj.findtext("difficult", default="0") or 0))
        truncated = int(float(obj.findtext("truncated", default="0") or 0))
        orig_name, canon_cls = _classify(cls_raw, scfg)
        boxes.append(
            CanonicalBox(
                box_id=f"{sample_id}_voc_{idx:04d}",
                sample_id=sample_id,
                dataset_id=dataset_id,
                original_class_id=cls_raw,
                original_class_name=orig_name,
                canonical_class=canon_cls,
                x_min=xmin,
                y_min=ymin,
                x_max=xmax,
                y_max=ymax,
                image_width=img_w,
                image_height=img_h,
                annotation_source="pascal_voc_xml",
                raw_repr=f"{cls_raw}:{xmin},{ymin},{xmax},{ymax}",
                coord_system="pixel_xyxy",
                difficult=difficult,
                truncated=truncated,
            )
        )
    return boxes, errors, meta


def _cross_check_box_sets(
    sample_id: str,
    dataset_id: str,
    primary_boxes: list[CanonicalBox],
    secondary_boxes: list[CanonicalBox],
    primary_label: str,
    secondary_label: str,
    iou_thresh: float,
    coord_tol_px: float,
) -> dict[str, Any]:
    """Compare two annotation representations describing the same image."""
    result: dict[str, Any] = {
        "sample_id": sample_id,
        "dataset_id": dataset_id,
        "primary_source": primary_label,
        "secondary_source": secondary_label,
        "primary_count": len(primary_boxes),
        "secondary_count": len(secondary_boxes),
        "matched_count": 0,
        "max_coord_diff_px": 0.0,
        "min_matched_iou": 1.0 if (primary_boxes and secondary_boxes) else None,
        "status": "MATCH",
        "details": "",
    }
    if not primary_boxes and not secondary_boxes:
        return result
    if len(primary_boxes) != len(secondary_boxes):
        result["status"] = "COUNT_MISMATCH"
        result["details"] = f"{primary_label}={len(primary_boxes)} vs {secondary_label}={len(secondary_boxes)}"

    used_sec: set[int] = set()
    max_diff = 0.0
    min_iou = 1.0
    matched = 0
    class_mismatch = 0
    for pb in primary_boxes:
        best_iou = -1.0
        best_j = -1
        for j, sb in enumerate(secondary_boxes):
            if j in used_sec:
                continue
            iou = _iou_xyxy((pb.x_min, pb.y_min, pb.x_max, pb.y_max), (sb.x_min, sb.y_min, sb.x_max, sb.y_max))
            if iou > best_iou:
                best_iou = iou
                best_j = j
        if best_j >= 0 and best_iou >= iou_thresh:
            used_sec.add(best_j)
            sb = secondary_boxes[best_j]
            matched += 1
            min_iou = min(min_iou, best_iou)
            diff = max(
                abs(pb.x_min - sb.x_min),
                abs(pb.y_min - sb.y_min),
                abs(pb.x_max - sb.x_max),
                abs(pb.y_max - sb.y_max),
            )
            max_diff = max(max_diff, diff)
            if pb.canonical_class != sb.canonical_class:
                class_mismatch += 1

    result["matched_count"] = matched
    result["max_coord_diff_px"] = round(max_diff, 4)
    result["min_matched_iou"] = round(min_iou, 5) if matched > 0 else 0.0
    if result["status"] == "MATCH":
        if class_mismatch > 0:
            result["status"] = "CLASS_MISMATCH"
            result["details"] = f"{class_mismatch} matched boxes disagree on class"
        elif matched != len(primary_boxes):
            result["status"] = "BOX_ALIGNMENT_MISMATCH"
            result["details"] = f"matched={matched}/{len(primary_boxes)} at IoU>={iou_thresh}"
        elif max_diff > coord_tol_px:
            result["status"] = "MINOR_ROUNDING_OR_SHIFT"
            result["details"] = f"max_coord_diff_px={max_diff:.3f}"
    return result


def parse_all_annotations(
    records: list[dict[str, Any]],
    img_metrics_by_id: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    repo_root: Path,
) -> tuple[list[CanonicalBox], dict[str, dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Parse every source using its native adapter and cross-check dual representations.

    Returns:
        canonical_boxes: Deduplicated canonical boxes (one representation per image)
        sample_ann_summary: Per-sample annotation summary dict
        discrepancies: Parse errors + cross-representation disagreements
        cross_checks: Per-image cross-representation comparison records (H4, WET)
        aux_metadata: Source-specific parsed metadata (COC additional_info, BN GT/BEV, RDD20 label map)
    """
    val_cfg = cfg["annotation_validation"]
    iou_thresh = float(val_cfg["cross_repr_iou_match_threshold"])
    coord_tol = float(val_cfg["cross_repr_coord_tol_px"])
    rect_tol = float(val_cfg["polygon_rect_tol_norm"])

    canonical_boxes: list[CanonicalBox] = []
    sample_ann_summary: dict[str, dict[str, Any]] = {}
    discrepancies: list[dict[str, Any]] = []
    cross_checks: list[dict[str, Any]] = []
    aux_metadata: dict[str, Any] = {
        "rdd20_label_map": "",
        "coc_additional_info": {},
        "coc_categories": [],
        "bn_validation_gt": {},
        "bn_src_pts_images": set(),
    }

    # Pre-load COCO JSONs for H4 and COC
    h4_coco_by_split: dict[str, dict[str, Any]] = {}
    h4_cfg = cfg["sources"]["H4"]
    for sp_key, json_name in (("train", "train.json"), ("validation", "valid.json"), ("test", "test.json")):
        jp = safe_resolve_under(repo_root, f"{h4_cfg['directory']}/{h4_cfg['images_subdir']}/{json_name}")
        if jp.is_file():
            raw = json.loads(jp.read_text(encoding="utf-8"))
            id_to_im = {im["id"]: im for im in raw.get("images", [])}
            anns_by_fname: dict[str, list[dict[str, Any]]] = {}
            for ann in raw.get("annotations", []):
                im = id_to_im.get(ann["image_id"])
                if im:
                    anns_by_fname.setdefault(im["file_name"], []).append(ann)
            h4_coco_by_split[sp_key] = {
                "images_by_name": {im["file_name"]: im for im in raw.get("images", [])},
                "anns_by_name": anns_by_fname,
                "categories": raw.get("categories", []),
            }

    coc_cfg = cfg["sources"]["COC"]
    coc_jp = safe_resolve_under(repo_root, f"{coc_cfg['directory']}/{coc_cfg['coco_json_path']}")
    coc_anns_by_name: dict[str, list[dict[str, Any]]] = {}
    coc_imgs_by_name: dict[str, dict[str, Any]] = {}
    coc_cat_map: dict[int, str] = {}
    if coc_jp.is_file():
        raw = json.loads(coc_jp.read_text(encoding="utf-8"))
        aux_metadata["coc_categories"] = raw.get("categories", [])
        coc_cat_map = {int(c["id"]): str(c["name"]) for c in raw.get("categories", [])}
        id_to_im = {im["id"]: im for im in raw.get("images", [])}
        coc_imgs_by_name = {im["file_name"]: im for im in raw.get("images", [])}
        for ann in raw.get("annotations", []):
            im = id_to_im.get(ann["image_id"])
            if im:
                coc_anns_by_name.setdefault(im["file_name"], []).append(ann)

    coc_add_jp = safe_resolve_under(repo_root, f"{coc_cfg['directory']}/{coc_cfg['additional_info_path']}")
    if coc_add_jp.is_file():
        add_raw = json.loads(coc_add_jp.read_text(encoding="utf-8"))
        names_dict = add_raw.get("Name", {})
        for idx_k, fname in names_dict.items():
            aux_metadata["coc_additional_info"][fname] = {
                col: add_raw[col].get(idx_k) for col in add_raw if col != "Name"
            }

    # Pre-load RDD20 label_map.pbtxt
    rdd_cfg = cfg["sources"]["RDD20"]
    lmap_p = safe_resolve_under(repo_root, f"{rdd_cfg['directory']}/{rdd_cfg['label_map_path']}")
    if lmap_p.is_file():
        aux_metadata["rdd20_label_map"] = lmap_p.read_text(encoding="utf-8")

    # Pre-load BN validation_gt.csv & src_pts.csv
    bn_cfg = cfg["sources"]["BN"]
    bn_gt_p = safe_resolve_under(repo_root, f"{bn_cfg['directory']}/{bn_cfg['inner_dir']}/{bn_cfg['validation_gt_csv']}")
    if bn_gt_p.is_file():
        with bn_gt_p.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                im_name = (row.get("real_image") or "").strip()
                aux_metadata["bn_validation_gt"].setdefault(im_name, []).append(row)
    bn_src_p = safe_resolve_under(repo_root, f"{bn_cfg['directory']}/{bn_cfg['inner_dir']}/{bn_cfg['src_pts_csv']}")
    if bn_src_p.is_file():
        with bn_src_p.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                im_name = (row.get("image") or "").strip()
                if im_name:
                    aux_metadata["bn_src_pts_images"].add(im_name)

    for rec in records:
        sid = rec["dataset_id"]
        sample_id = rec["sample_id"]
        scfg = cfg["sources"][sid]
        im_m = img_metrics_by_id[sample_id]
        img_w = int(im_m["oriented_width"] or im_m["width"])
        img_h = int(im_m["oriented_height"] or im_m["height"])
        file_name = rec["file_name"]
        boxes: list[CanonicalBox] = []
        sample_errors: list[dict[str, Any]] = []
        cross_status = "SINGLE_REPRESENTATION"
        dim_mismatch = False
        ann_file_empty = False
        declared_defect_free = False
        physical_ids: list[str] = []

        if sid == "H4":
            sp_data = h4_coco_by_split.get(rec["original_split"], {})
            j_im = sp_data.get("images_by_name", {}).get(file_name)
            j_anns = sp_data.get("anns_by_name", {}).get(file_name, [])
            if j_im and (int(j_im["width"]) != img_w or int(j_im["height"]) != img_h):
                dim_mismatch = True
                sample_errors.append({"sample_id": sample_id, "dataset_id": sid, "error_type": "JSON_DIMENSION_MISMATCH", "source": "coco_json", "detail": f"json=({j_im['width']},{j_im['height']}) img=({img_w},{img_h})"})
            for idx, ann in enumerate(j_anns, start=1):
                bx, by, bw, bh = ann["bbox"]
                cls_raw = str(ann["category_id"])
                orig_name, canon_cls = _classify(cls_raw, scfg)
                boxes.append(
                    CanonicalBox(
                        box_id=f"{sample_id}_coco_{idx:04d}",
                        sample_id=sample_id,
                        dataset_id=sid,
                        original_class_id=cls_raw,
                        original_class_name=orig_name,
                        canonical_class=canon_cls,
                        x_min=float(bx),
                        y_min=float(by),
                        x_max=float(bx + bw),
                        y_max=float(by + bh),
                        image_width=img_w,
                        image_height=img_h,
                        annotation_source="coco_json",
                        raw_repr=json.dumps(ann["bbox"]),
                        coord_system="coco_xywh_px",
                        iscrowd=int(ann.get("iscrowd", 0)),
                        declared_area=float(ann["area"]) if ann.get("area") is not None else None,
                    )
                )
            txt_p = safe_resolve_under(repo_root, rec["rel_annotation_secondary_path"])
            ann_file_empty = txt_p.is_file() and txt_p.stat().st_size == 0
            txt_boxes, txt_errs = parse_yolo_5field_file(txt_p, sample_id, sid, scfg, img_w, img_h, "yolo_txt")
            sample_errors.extend(txt_errs)
            cc = _cross_check_box_sets(sample_id, sid, boxes, txt_boxes, "coco_json", "yolo_txt", iou_thresh, coord_tol)
            cross_checks.append(cc)
            cross_status = cc["status"]
            if cc["status"] != "MATCH":
                sample_errors.append({"sample_id": sample_id, "dataset_id": sid, "error_type": f"CROSS_REPR_{cc['status']}", "source": "coco_vs_yolo", "detail": cc["details"]})

        elif sid == "RDD20":
            xml_p = safe_resolve_under(repo_root, rec["rel_annotation_path"])
            boxes, xml_errs, meta = parse_voc_xml_file(xml_p, sample_id, sid, scfg, file_name, img_w, img_h)
            sample_errors.extend(xml_errs)
            dim_mismatch = bool(meta["dim_mismatch"])
            ann_file_empty = len(boxes) == 0

        elif sid == "WET":
            xml_p = safe_resolve_under(repo_root, rec["rel_annotation_path"])
            boxes, xml_errs, meta = parse_voc_xml_file(xml_p, sample_id, sid, scfg, file_name, img_w, img_h)
            sample_errors.extend(xml_errs)
            dim_mismatch = bool(meta["dim_mismatch"])
            txt_p = safe_resolve_under(repo_root, rec["rel_annotation_secondary_path"])
            ann_file_empty = len(boxes) == 0 and (not txt_p.is_file() or txt_p.stat().st_size == 0)
            txt_boxes, txt_errs = parse_yolo_5field_file(txt_p, sample_id, sid, scfg, img_w, img_h, "yolo_txt")
            sample_errors.extend(txt_errs)
            cc = _cross_check_box_sets(sample_id, sid, boxes, txt_boxes, "pascal_voc_xml", "yolo_txt", iou_thresh, coord_tol)
            cross_checks.append(cc)
            cross_status = cc["status"]
            if cc["status"] != "MATCH":
                sample_errors.append({"sample_id": sample_id, "dataset_id": sid, "error_type": f"CROSS_REPR_{cc['status']}", "source": "voc_vs_yolo", "detail": cc["details"]})

        elif sid == "COC":
            j_im = coc_imgs_by_name.get(file_name)
            j_anns = coc_anns_by_name.get(file_name, [])
            add_info = aux_metadata["coc_additional_info"].get(file_name, {})
            declared_defect_free = str(add_info.get("Type")) == "0"
            if j_im and (int(j_im["width"]) != img_w or int(j_im["height"]) != img_h):
                dim_mismatch = True
                sample_errors.append({"sample_id": sample_id, "dataset_id": sid, "error_type": "JSON_DIMENSION_MISMATCH", "source": "coco_json", "detail": f"json=({j_im['width']},{j_im['height']}) img=({img_w},{img_h})"})
            for idx, ann in enumerate(j_anns, start=1):
                bx, by, bw, bh = ann["bbox"]
                cat_name = coc_cat_map.get(int(ann["category_id"]), str(ann["category_id"]))
                orig_name, canon_cls = _classify(cat_name, scfg)
                attrs = ann.get("attributes") or {}
                boxes.append(
                    CanonicalBox(
                        box_id=f"{sample_id}_coco_{idx:04d}",
                        sample_id=sample_id,
                        dataset_id=sid,
                        original_class_id=cat_name,
                        original_class_name=orig_name,
                        canonical_class=canon_cls,
                        x_min=float(bx),
                        y_min=float(by),
                        x_max=float(bx + bw),
                        y_max=float(by + bh),
                        image_width=img_w,
                        image_height=img_h,
                        annotation_source="coco_json",
                        raw_repr=json.dumps(ann["bbox"]),
                        coord_system="coco_xywh_px",
                        iscrowd=int(ann.get("iscrowd", 0)),
                        occluded=attrs.get("occluded"),
                        rotation=float(attrs["rotation"]) if attrs.get("rotation") is not None else None,
                        declared_area=float(ann["area"]) if ann.get("area") is not None else None,
                    )
                )
            ann_file_empty = len(boxes) == 0

        elif sid == "IT":
            txt_p = safe_resolve_under(repo_root, rec["rel_annotation_path"])
            ann_file_empty = txt_p.is_file() and txt_p.stat().st_size == 0
            boxes, poly_errs = parse_yolo_9field_polygon_file(txt_p, sample_id, sid, scfg, img_w, img_h, rect_tol)
            sample_errors.extend(poly_errs)

        elif sid == "BN":
            txt_p = safe_resolve_under(repo_root, rec["rel_annotation_path"])
            ann_file_empty = txt_p.is_file() and txt_p.stat().st_size == 0
            boxes, txt_errs = parse_yolo_5field_file(txt_p, sample_id, sid, scfg, img_w, img_h, "yolo_txt")
            sample_errors.extend(txt_errs)
            gt_rows = aux_metadata["bn_validation_gt"].get(file_name, [])
            physical_ids = sorted({str(r["pothole_id"]).strip() for r in gt_rows if r.get("pothole_id")})
            if len(gt_rows) != len(boxes):
                sample_errors.append({
                    "sample_id": sample_id,
                    "dataset_id": sid,
                    "error_type": "BN_GT_CSV_COUNT_MISMATCH",
                    "source": "validation_gt.csv",
                    "detail": f"txt_boxes={len(boxes)} vs validation_gt_rows={len(gt_rows)}",
                })
            # Attach physical pothole id when unambiguous index exists
            idx_map = {int(r["pothole_idx_in_image"]): str(r["pothole_id"]).strip() for r in gt_rows if str(r.get("pothole_idx_in_image", "")).isdigit()}
            for bi, b in enumerate(boxes, start=1):
                if bi in idx_map and len(gt_rows) == len(boxes):
                    b.physical_pothole_id = idx_map[bi]
                    b.provenance_note = "Mapped by pothole_idx_in_image (order assumption; unverified visually)"

        canonical_boxes.extend(boxes)
        discrepancies.extend(sample_errors)

        orig_classes = sorted({b.original_class_id for b in boxes})
        n_pothole = sum(1 for b in boxes if b.canonical_class == "pothole")
        n_ambig = sum(1 for b in boxes if b.canonical_class == "ambiguous_pothole")
        n_non_pothole = sum(1 for b in boxes if b.canonical_class == "non_pothole")
        n_unknown = sum(1 for b in boxes if b.canonical_class == "unknown")

        sample_ann_summary[sample_id] = {
            "annotation_count": len(boxes),
            "pothole_count": n_pothole,
            "ambiguous_pothole_count": n_ambig,
            "non_pothole_count": n_non_pothole,
            "unknown_class_count": n_unknown,
            "original_classes": "|".join(orig_classes) if orig_classes else "NONE",
            "ann_file_empty": ann_file_empty,
            "declared_defect_free": declared_defect_free,
            "cross_repr_status": cross_status,
            "dim_mismatch": dim_mismatch,
            "parse_error_count": len(sample_errors),
            "physical_pothole_ids": "|".join(physical_ids) if physical_ids else "UNKNOWN",
            "bn_has_src_pts": (file_name in aux_metadata["bn_src_pts_images"]) if sid == "BN" else False,
        }

    return canonical_boxes, sample_ann_summary, discrepancies, cross_checks, aux_metadata
