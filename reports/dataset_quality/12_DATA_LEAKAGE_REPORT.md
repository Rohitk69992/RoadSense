# Data Leakage Graph and Conflict Report

| Graph Metric | Count |
| --- | ---: |
| Total image nodes | 18,611 |
| Hard leakage edges (exact + confirmed near + physical ID) | 126 |
| Conservative leakage edges (hard + suspected near) | 1,146 |
| Hard multi-member connected components | 62 |
| Images in hard multi-member components | 185 |
| Hard PRIMARY-vs-EXTERNAL conflicts (CRITICAL) | 0 |
| Hard CROSS-PARTITION official-split conflicts (HIGH) | 0 |
| Hard cross-source within-role overlaps (MEDIUM) | 0 |
| Conservative suspected primary-vs-external groups | 0 |
| Conservative suspected cross-partition groups | 0 |

## Edge Breakdown

| Edge Type | Edges |
| --- | ---: |
| CONFIRMED_NEAR_DUP | 10 |
| EXACT_BYTE_IDENTICAL | 55 |
| PHYSICAL_POTHOLE_ID | 80 |
| SUSPECTED_NEAR_DUP | 1020 |

## Top Leakage Conflicts (Up to 30)

Zero hard primary-vs-external or cross-partition official-split leakage conflicts detected.

Full graph details are stored in ignored `data/quality/manifests/leakage_conflicts.json` and `canonical_inventory.parquet`.
