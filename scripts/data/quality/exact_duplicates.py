"""Stage 09 exact duplicate detection (file SHA-256 + raw & EXIF-oriented pixel SHA-256)."""
from __future__ import annotations

import collections
from typing import Any

from .annotation_adapters import CanonicalBox, _iou_xyxy

_ROLE_RANK = {"external_evaluation": 0, "primary_development": 1}
_SPLIT_RANK = {"test": 0, "validation": 1, "train": 2, "UNSPECIFIED": 3, "UNKNOWN": 4}


def _annotation_signature_conflict(
    member_ids: list[str],
    boxes_by_sample: dict[str, list[CanonicalBox]],
    iou_thresh: float,
) -> tuple[bool, str]:
    """Check whether duplicate images carry conflicting canonical pothole annotations."""
    if len(member_ids) < 2:
        return False, ""
    ref_id = member_ids[0]
    ref_p = [b for b in boxes_by_sample.get(ref_id, []) if b.canonical_class in ("pothole", "ambiguous_pothole")]
    for other_id in member_ids[1:]:
        oth_p = [b for b in boxes_by_sample.get(other_id, []) if b.canonical_class in ("pothole", "ambiguous_pothole")]
        if len(ref_p) != len(oth_p):
            return True, f"pothole_count_diff ({len(ref_p)} vs {len(oth_p)})"
        if not ref_p:
            continue
        # Compare normalized coordinates so resized copies aren't falsely flagged
        used: set[int] = set()
        for rb in ref_p:
            rbox = (
                rb.x_min / max(1.0, rb.image_width),
                rb.y_min / max(1.0, rb.image_height),
                rb.x_max / max(1.0, rb.image_width),
                rb.y_max / max(1.0, rb.image_height),
            )
            best_iou = 0.0
            best_j = -1
            for j, ob in enumerate(oth_p):
                if j in used:
                    continue
                obox = (
                    ob.x_min / max(1.0, ob.image_width),
                    ob.y_min / max(1.0, ob.image_height),
                    ob.x_max / max(1.0, ob.image_width),
                    ob.y_max / max(1.0, ob.image_height),
                )
                iou = _iou_xyxy(rbox, obox)
                if iou > best_iou:
                    best_iou = iou
                    best_j = j
            if best_j < 0 or best_iou < iou_thresh:
                return True, f"box_geometry_mismatch (best_iou={best_iou:.3f} < {iou_thresh})"
            used.add(best_j)
    return False, ""


class _UnionFind:
    def __init__(self, items: list[str]) -> None:
        self.parent = {x: x for x in items}

    def find(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def detect_exact_duplicates(
    records: list[dict[str, Any]],
    img_metrics_by_id: dict[str, dict[str, Any]],
    boxes: list[CanonicalBox],
    cfg: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Detect byte-identical, pixel-identical, and EXIF-oriented pixel-identical groups."""
    iou_match = float(cfg["duplicates"]["conflict_box_iou_match"])
    rec_by_id = {r["sample_id"]: r for r in records}
    boxes_by_sample: dict[str, list[CanonicalBox]] = collections.defaultdict(list)
    for b in boxes:
        boxes_by_sample[b.sample_id].append(b)

    by_file_sha: dict[str, list[str]] = collections.defaultdict(list)
    by_pix_raw: dict[str, list[str]] = collections.defaultdict(list)
    by_pix_ori: dict[str, list[str]] = collections.defaultdict(list)

    for r in records:
        sid = r["sample_id"]
        m = img_metrics_by_id[sid]
        if m.get("file_sha256"):
            by_file_sha[m["file_sha256"]].append(sid)
        if m.get("pixel_sha256_raw"):
            by_pix_raw[m["pixel_sha256_raw"]].append(sid)
        if m.get("pixel_sha256_oriented"):
            by_pix_ori[m["pixel_sha256_oriented"]].append(sid)

    uf = _UnionFind([r["sample_id"] for r in records])
    for buckets in (by_file_sha, by_pix_raw, by_pix_ori):
        for members in buckets.values():
            if len(members) > 1:
                head = members[0]
                for other in members[1:]:
                    uf.union(head, other)

    components: dict[str, list[str]] = collections.defaultdict(list)
    for r in records:
        components[uf.find(r["sample_id"])].append(r["sample_id"])

    groups: list[dict[str, Any]] = []
    sample_dup_info: dict[str, dict[str, Any]] = {}

    for r in records:
        sid = r["sample_id"]
        sample_dup_info[sid] = {
            "exact_dup_group_id": "NONE",
            "is_exact_dup_member": False,
            "is_exact_dup_canonical": True,
            "exact_dup_match_type": "NONE",
            "exact_dup_cross_source": False,
            "exact_dup_cross_partition": False,
            "exact_dup_annotation_conflict": False,
        }

    group_idx = 0
    stats = collections.Counter()
    for _, members in sorted(components.items(), key=lambda kv: sorted(kv[1])[0]):
        if len(members) < 2:
            continue
        group_idx += 1
        gid = f"EXDUP_{group_idx:05d}"
        members_sorted = sorted(
            members,
            key=lambda s: (
                _ROLE_RANK.get(rec_by_id[s]["role"], 9),
                _SPLIT_RANK.get(rec_by_id[s]["original_split"], 9),
                rec_by_id[s]["dataset_id"],
                rec_by_id[s]["rel_image_path"],
            ),
        )
        canonical = members_sorted[0]
        f_shas = {img_metrics_by_id[s]["file_sha256"] for s in members_sorted}
        r_shas = {img_metrics_by_id[s]["pixel_sha256_raw"] for s in members_sorted}
        o_shas = {img_metrics_by_id[s]["pixel_sha256_oriented"] for s in members_sorted}
        if len(f_shas) == 1:
            mtype = "BYTE_IDENTICAL"
        elif len(r_shas) == 1:
            mtype = "PIXEL_IDENTICAL_DIFF_CONTAINER"
        elif len(o_shas) == 1:
            mtype = "EXIF_ORIENTED_PIXEL_IDENTICAL"
        else:
            mtype = "TRANSITIVE_EXACT_GROUP"

        datasets = sorted({rec_by_id[s]["dataset_id"] for s in members_sorted})
        roles = sorted({rec_by_id[s]["role"] for s in members_sorted})
        partitions = sorted({(rec_by_id[s]["dataset_id"], rec_by_id[s]["original_split"]) for s in members_sorted})
        cross_source = len(datasets) > 1
        cross_role = len(roles) > 1
        cross_partition = len(partitions) > 1
        has_conflict, conflict_reason = _annotation_signature_conflict(members_sorted, boxes_by_sample, iou_match)

        stats["groups"] += 1
        stats["duplicate_images_total"] += len(members_sorted)
        stats["redundant_noncanonical_images"] += len(members_sorted) - 1
        stats[f"type_{mtype}"] += 1
        if cross_source:
            stats["cross_source_groups"] += 1
        if cross_role:
            stats["primary_vs_external_groups"] += 1
        if cross_partition and not cross_source:
            stats["within_source_cross_partition_groups"] += 1
        if has_conflict:
            stats["annotation_conflict_groups"] += 1

        groups.append(
            {
                "group_id": gid,
                "match_type": mtype,
                "member_count": len(members_sorted),
                "canonical_sample_id": canonical,
                "datasets": datasets,
                "roles": roles,
                "cross_source": cross_source,
                "cross_role_primary_external": cross_role,
                "cross_partition": cross_partition,
                "annotation_conflict": has_conflict,
                "conflict_reason": conflict_reason,
                "members": [
                    {
                        "sample_id": s,
                        "dataset_id": rec_by_id[s]["dataset_id"],
                        "role": rec_by_id[s]["role"],
                        "original_split": rec_by_id[s]["original_split"],
                        "rel_image_path": rec_by_id[s]["rel_image_path"],
                        "is_canonical_recommendation": s == canonical,
                    }
                    for s in members_sorted
                ],
            }
        )
        for s in members_sorted:
            sample_dup_info[s] = {
                "exact_dup_group_id": gid,
                "is_exact_dup_member": True,
                "is_exact_dup_canonical": s == canonical,
                "exact_dup_match_type": mtype,
                "exact_dup_cross_source": cross_source,
                "exact_dup_cross_partition": cross_partition,
                "exact_dup_annotation_conflict": has_conflict,
            }

    summary = {
        "exact_duplicate_groups": int(stats["groups"]),
        "duplicate_images_total": int(stats["duplicate_images_total"]),
        "redundant_noncanonical_images": int(stats["redundant_noncanonical_images"]),
        "byte_identical_groups": int(stats["type_BYTE_IDENTICAL"]),
        "pixel_identical_diff_container_groups": int(stats["type_PIXEL_IDENTICAL_DIFF_CONTAINER"]),
        "exif_oriented_pixel_identical_groups": int(stats["type_EXIF_ORIENTED_PIXEL_IDENTICAL"]),
        "cross_source_groups": int(stats["cross_source_groups"]),
        "primary_vs_external_groups": int(stats["primary_vs_external_groups"]),
        "within_source_cross_partition_groups": int(stats["within_source_cross_partition_groups"]),
        "annotation_conflict_groups": int(stats["annotation_conflict_groups"]),
    }
    return sample_dup_info, groups, summary
