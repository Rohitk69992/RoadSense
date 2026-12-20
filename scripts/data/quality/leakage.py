"""Stage 12 provenance & leakage graph construction and conflict detection."""
from __future__ import annotations

import collections
from typing import Any

import networkx as nx


def analyze_leakage(
    records: list[dict[str, Any]],
    exact_dup_groups: list[dict[str, Any]],
    near_dup_pairs: list[dict[str, Any]],
    prov_by_id: dict[str, dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """Construct hard and conservative leakage graphs using NetworkX.

    Hard graph edges:
        - EXACT_FILE_DUP / EXACT_PIXEL_DUP / EXACT_ORIENTED_PIXEL_DUP
        - CONFIRMED_NEAR_DUP
        - PHYSICAL_POTHOLE_ID (verified BN HOLE_xxx shared across images)
    Conservative graph edges (superset):
        - All hard edges
        - SUSPECTED_NEAR_DUP
    """
    rec_by_id = {r["sample_id"]: r for r in records}
    g_hard = nx.Graph()
    g_cons = nx.Graph()
    for r in records:
        sid = r["sample_id"]
        attrs = {
            "dataset_id": r["dataset_id"],
            "role": r["role"],
            "original_split": r["original_split"],
        }
        g_hard.add_node(sid, **attrs)
        g_cons.add_node(sid, **attrs)

    edge_type_counts = collections.Counter()

    # Exact duplicate edges
    for grp in exact_dup_groups:
        members = [m["sample_id"] for m in grp["members"]]
        etype = f"EXACT_{grp['match_type']}"
        for i in range(len(members) - 1):
            g_hard.add_edge(members[i], members[i + 1], edge_type=etype, group_id=grp["group_id"])
            g_cons.add_edge(members[i], members[i + 1], edge_type=etype, group_id=grp["group_id"])
            edge_type_counts[etype] += 1

    # Near duplicate edges
    for pair in near_dup_pairs:
        tier = pair["tier"]
        if tier == "CONFIRMED_NEAR_DUPLICATE":
            g_hard.add_edge(pair["sample_a"], pair["sample_b"], edge_type="CONFIRMED_NEAR_DUP", ssim=pair["ssim"])
            g_cons.add_edge(pair["sample_a"], pair["sample_b"], edge_type="CONFIRMED_NEAR_DUP", ssim=pair["ssim"])
            edge_type_counts["CONFIRMED_NEAR_DUP"] += 1
        elif tier == "SUSPECTED_NEAR_DUPLICATE":
            g_cons.add_edge(pair["sample_a"], pair["sample_b"], edge_type="SUSPECTED_NEAR_DUP", ssim=pair["ssim"])
            edge_type_counts["SUSPECTED_NEAR_DUP"] += 1

    # Verified physical pothole ID grouping (BN)
    by_hole: dict[str, list[str]] = collections.defaultdict(list)
    for r in records:
        pids = prov_by_id[r["sample_id"]].get("physical_pothole_id", "UNKNOWN")
        if pids and pids != "UNKNOWN":
            for pid in pids.split("|"):
                by_hole[f"{r['dataset_id']}::{pid}"].append(r["sample_id"])
    for hole_key, members in by_hole.items():
        if len(members) > 1:
            for i in range(len(members) - 1):
                g_hard.add_edge(members[i], members[i + 1], edge_type="PHYSICAL_POTHOLE_ID", ref=hole_key)
                g_cons.add_edge(members[i], members[i + 1], edge_type="PHYSICAL_POTHOLE_ID", ref=hole_key)
                edge_type_counts["PHYSICAL_POTHOLE_ID"] += 1

    # Compute hard & conservative connected components
    hard_comps = sorted((sorted(c) for c in nx.connected_components(g_hard)), key=lambda c: c[0])
    cons_comps = sorted((sorted(c) for c in nx.connected_components(g_cons)), key=lambda c: c[0])

    leakage_by_id: dict[str, dict[str, Any]] = {}
    conflicts: list[dict[str, Any]] = []
    stats = collections.Counter()

    for idx, comp in enumerate(hard_comps, start=1):
        lgid = f"LG_{idx:06d}"
        is_multi = len(comp) > 1
        datasets = sorted({rec_by_id[s]["dataset_id"] for s in comp})
        roles = sorted({rec_by_id[s]["role"] for s in comp})
        ds_splits = sorted({(rec_by_id[s]["dataset_id"], rec_by_id[s]["original_split"]) for s in comp})
        cross_role = len(roles) > 1
        cross_ds = len(datasets) > 1
        # Cross partition inside a source that has named official splits (e.g., H4 train vs valid vs test)
        within_ds_split_conflict = False
        for d in datasets:
            sps = {rec_by_id[s]["original_split"] for s in comp if rec_by_id[s]["dataset_id"] == d}
            sps.discard("UNSPECIFIED")
            sps.discard("UNKNOWN")
            if len(sps) > 1:
                within_ds_split_conflict = True

        conflict_type = "NONE"
        if cross_role:
            conflict_type = "PRIMARY_VS_EXTERNAL_LEAKAGE"
            stats["hard_primary_vs_external_groups"] += 1
        elif within_ds_split_conflict:
            conflict_type = "CROSS_PARTITION_OFFICIAL_SPLIT_LEAKAGE"
            stats["hard_cross_partition_groups"] += 1
        elif cross_ds:
            conflict_type = "CROSS_SOURCE_WITHIN_ROLE_OVERLAP"
            stats["hard_cross_source_within_role_groups"] += 1

        if conflict_type != "NONE":
            sub_edges = [
                {"a": u, "b": v, "edge_type": d.get("edge_type", "UNKNOWN")}
                for u, v, d in g_hard.subgraph(comp).edges(data=True)
            ]
            conflicts.append(
                {
                    "leakage_group_id": lgid,
                    "severity": "CRITICAL" if cross_role else "HIGH" if within_ds_split_conflict else "MEDIUM",
                    "conflict_type": conflict_type,
                    "member_count": len(comp),
                    "datasets": datasets,
                    "roles": roles,
                    "dataset_splits": [f"{d}:{sp}" for d, sp in ds_splits],
                    "members": comp,
                    "edges": sub_edges[:50],
                    "recommended_action": (
                        "Quarantine overlapping primary copy from training OR disqualify affected external eval samples."
                        if cross_role
                        else "Move connected group into a single split (default: keep in highest-priority holdout split)."
                        if within_ds_split_conflict
                        else "Keep entire connected group in the same split during split construction."
                    ),
                }
            )

        if is_multi:
            stats["hard_multi_member_groups"] += 1
            stats["hard_images_in_multi_groups"] += len(comp)
        for s in comp:
            leakage_by_id[s] = {
                "leakage_group_id": lgid,
                "leakage_group_size": len(comp),
                "leakage_conflict_type": conflict_type,
                "leakage_group_has_external": "external_evaluation" in roles,
                "conservative_group_id": "",
                "conservative_group_size": 1,
                "conservative_conflict_type": "NONE",
            }

    # Conservative component tagging (includes suspected near-duplicates)
    for idx, comp in enumerate(cons_comps, start=1):
        cgid = f"CLG_{idx:06d}"
        roles = sorted({rec_by_id[s]["role"] for s in comp})
        datasets = sorted({rec_by_id[s]["dataset_id"] for s in comp})
        cross_role = len(roles) > 1
        within_ds_split_conflict = False
        for d in datasets:
            sps = {rec_by_id[s]["original_split"] for s in comp if rec_by_id[s]["dataset_id"] == d}
            sps.discard("UNSPECIFIED")
            sps.discard("UNKNOWN")
            if len(sps) > 1:
                within_ds_split_conflict = True
        ctype = (
            "PRIMARY_VS_EXTERNAL_SUSPECTED"
            if cross_role
            else "CROSS_PARTITION_SUSPECTED"
            if within_ds_split_conflict
            else "CROSS_SOURCE_SUSPECTED"
            if len(datasets) > 1
            else "NONE"
        )
        if len(comp) > 1:
            stats["cons_multi_member_groups"] += 1
        if cross_role:
            stats["cons_primary_vs_external_groups"] += 1
        if within_ds_split_conflict:
            stats["cons_cross_partition_groups"] += 1
        for s in comp:
            leakage_by_id[s]["conservative_group_id"] = cgid
            leakage_by_id[s]["conservative_group_size"] = len(comp)
            if leakage_by_id[s]["leakage_conflict_type"] == "NONE":
                leakage_by_id[s]["conservative_conflict_type"] = ctype
            else:
                leakage_by_id[s]["conservative_conflict_type"] = leakage_by_id[s]["leakage_conflict_type"]

    summary = {
        "nodes": g_hard.number_of_nodes(),
        "hard_edges": g_hard.number_of_edges(),
        "conservative_edges": g_cons.number_of_edges(),
        "edge_type_counts": dict(edge_type_counts),
        "hard_total_groups": len(hard_comps),
        "hard_multi_member_groups": int(stats["hard_multi_member_groups"]),
        "hard_images_in_multi_groups": int(stats["hard_images_in_multi_groups"]),
        "hard_primary_vs_external_conflicts": int(stats["hard_primary_vs_external_groups"]),
        "hard_cross_partition_conflicts": int(stats["hard_cross_partition_groups"]),
        "hard_cross_source_within_role_overlaps": int(stats["hard_cross_source_within_role_groups"]),
        "conservative_multi_member_groups": int(stats["cons_multi_member_groups"]),
        "conservative_primary_vs_external_suspected": int(stats["cons_primary_vs_external_groups"]),
        "conservative_cross_partition_suspected": int(stats["cons_cross_partition_groups"]),
        "conflicts_total": len(conflicts),
    }
    return leakage_by_id, summary, conflicts
