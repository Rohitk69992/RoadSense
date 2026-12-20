# RoadSense Phase 1.3 — Executive Summary

Generated: `2026-12-20T09:53:50+00:00` | Schema version: `1.3.0`

## Key Measured Findings

| Metric | Measured Value | Notes |
| --- | ---: | --- |
| Total acquired images | 18,611 | All 6 datasets reconciled 100% against Phase 1.2 |
| Primary development corpus images | 14,422 | H4 (6,003) + RDD20 India (7,706) + WET (713); includes H4 official val/test |
| Independent evaluation images | 4,189 | COC (2,110) + IT (2,009) + BN (70); kept strictly isolated |
| Structurally valid decoded images | 18,611 | Invalid/blank/corrupt: 0 |
| Pure pothole-labeled images (primary) | 6,245 | H4 + RDD20 D40 + WET |
| Pure pothole-labeled images (external) | 864 | IT class 0 + BN class 0 (COC C04 ambiguous=740 separated) |
| Total parsed canonical pothole instances | 12,921 | Primary=11,560; COC C04 ambiguous counted separately |
| Author-designated negatives | 2,325 | H4 empty labels=2,000; COC Type=0=325 |
| Independently verified negatives | 0 | Human visual verification NOT yet performed in Phase 1.3 |
| Uncertain negatives (no pothole label) | 7,392 | Primary=6,177; External=1,215 |
| Exact duplicate groups | 41 | Cross-source=0, primary-vs-external=0, cross-partition=0 |
| Near-duplicate groups (confirmed/suspected) | 446 | With confirmed edge=10, primary-vs-external confirmed=0 |
| Hard leakage conflicts | 0 | Primary-vs-ext=0, cross-partition=0 |
| Invalid annotations (boxes) | 31 | Repair candidates=34; review=284 |
| Eligible primary train pool (logical) | 6,179 | Positive/warn=4,779 + H4 author-neg=1,400 |
| Logically quarantined / review images | 6,444 | No original files deleted, moved, or overwritten |

## Critical Risks and Next Actions

- **Human visual verification remains pending** for H4 author negatives (2,000), RDD20 no-D40 frames, duplicate label conflicts (if any), and COC C04 erosion-vs-pothole semantics.
- **Real-world Indian nighttime & monsoon gap** remains critical — heuristic dark/glare metrics do NOT substitute for authentic night/rain captures.
- **No model training, pretrained weight downloads, dataset export, or split materialization occurred** in Phase 1.3.
- See `24_PHASE_1_3_VALIDATION_REPORT.md` for full gate-by-gate acceptance status.
