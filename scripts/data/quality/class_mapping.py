"""Stage 06 class semantics and taxonomy verification across all sources."""
from __future__ import annotations

import collections
from typing import Any

from .annotation_adapters import CanonicalBox


TAXONOMY_EVIDENCE: dict[str, dict[str, Any]] = {
    "H4": {
        "official_source": "Zenodo 21941931 train/valid/test.json categories + Nature Scientific Data paper",
        "classes": {
            "0": {
                "original_name": "pothole",
                "canonical_mapping": "pothole (class 0)",
                "ambiguity": "LOW",
                "notes": "Single-class pothole detection; author-reviewed perspective-view frames; 2,000 intentional empty-label negatives.",
            }
        },
        "non_pothole_confounders_labeled": False,
        "exhaustive_pothole_protocol": "YES (author-reported human filtering; independent audit pending)",
    },
    "RDD20": {
        "official_source": "train/label_map.pbtxt + RDD2020/RDD2022 papers (Arya et al., 2021/2022)",
        "classes": {
            "D00": {
                "original_name": "Longitudinal crack",
                "canonical_mapping": "EXCLUDE (non_pothole)",
                "ambiguity": "LOW",
                "notes": "Must NOT be mapped to pothole. Useful as hard-negative context if pothole absence verified.",
            },
            "D10": {
                "original_name": "Transverse crack",
                "canonical_mapping": "EXCLUDE (non_pothole)",
                "ambiguity": "LOW",
                "notes": "Must NOT be mapped to pothole.",
            },
            "D20": {
                "original_name": "Alligator crack",
                "canonical_mapping": "EXCLUDE (non_pothole)",
                "ambiguity": "MODERATE",
                "notes": "Severe fatigue cracking can visually resemble shallow raveling/potholes; NOT mapped to pothole.",
            },
            "D40": {
                "original_name": "Pothole",
                "canonical_mapping": "pothole (class 0)",
                "ambiguity": "MODERATE",
                "notes": "Official RDD2020 D40 class (3,187 boxes in 1,530 India images — exact match to RDD22 paper chart!). Crowd/smartphone perspective labeling warrants human QA.",
            },
            "D01 / D11 / D43 / D44 (legacy undocumented in pbtxt)": {
                "original_name": "RDD2018 legacy codes (D01 long. joint, D11 trans. joint, D43 crosswalk blur, D44 white line blur)",
                "canonical_mapping": "EXCLUDE (non_pothole, legacy RDD2018)",
                "ambiguity": "MODERATE",
                "notes": "PRESENT in actual India XMLs despite omission from train/label_map.pbtxt! Mapped to non_pothole per Maeda et al. (2018) definitions so co-occurring valid D40 pothole images are preserved.",
            },
            "D50 / D0w0 (unlisted in pbtxt & RDD2018)": {
                "original_name": "D50 (28 boxes; unverified in official label_map.pbtxt) and D0w0 (1 typo)",
                "canonical_mapping": "UNKNOWN (held INVALID pending visual check)",
                "ambiguity": "HIGH",
                "notes": "Kept strictly UNKNOWN pending visual verification rather than guessing semantics.",
            },
        },
        "non_pothole_confounders_labeled": True,
        "exhaustive_pothole_protocol": "UNKNOWN / NOT GUARANTEED (frames without D40 are NOT verified negatives)",
    },
    "WET": {
        "official_source": "Mendeley tp95cdvgm8/1 ReadMe.txt + XML object names + Dib et al. (2023)",
        "classes": {
            "0 / pothole": {
                "original_name": "pothole",
                "canonical_mapping": "pothole (class 0)",
                "ambiguity": "LOW-MODERATE",
                "notes": "Water-filled and dry potholes share one class. Water extent vs cavity rim ambiguity noted in Phase 1.1 sample inspection (WET 002).",
            }
        },
        "non_pothole_confounders_labeled": False,
        "exhaustive_pothole_protocol": "NOT APPLICABLE (all 713 images are annotated positive pothole frames)",
    },
    "COC": {
        "official_source": "Mendeley snyyfknw56/1 instances.json + additional_info.json + dataset documentation",
        "classes": {
            "C01": {
                "original_name": "Crack (type 1)",
                "canonical_mapping": "EXCLUDE (non_pothole)",
                "ambiguity": "LOW",
                "notes": "Non-pothole crack class; usable for false-positive stress analysis.",
            },
            "C02": {
                "original_name": "Crack (type 2)",
                "canonical_mapping": "EXCLUDE (non_pothole)",
                "ambiguity": "LOW",
                "notes": "Non-pothole crack class.",
            },
            "C03": {
                "original_name": "Crack (type 3)",
                "canonical_mapping": "EXCLUDE (non_pothole)",
                "ambiguity": "LOW",
                "notes": "Non-pothole crack class.",
            },
            "C04": {
                "original_name": "Holes and erosion",
                "canonical_mapping": "AMBIGUOUS (mixed pothole/erosion)",
                "ambiguity": "HIGH",
                "notes": "NOT pure pothole-only. Standard pothole mAP requires adjudicating surface erosion vs true cavity potholes.",
            },
        },
        "non_pothole_confounders_labeled": True,
        "exhaustive_pothole_protocol": "PARTIAL (325 Type=0 frames explicitly flagged defect-free in additional_info.json)",
    },
    "IT": {
        "official_source": "Zenodo 17834373 metadata description + Nature Scientific Reports paper (Giordani et al.)",
        "classes": {
            "0": {
                "original_name": "Pothole",
                "canonical_mapping": "pothole (class 0)",
                "ambiguity": "LOW",
                "notes": "9-field quad/polygon representation; convert to AABB only after verifying rectangularity.",
            },
            "1": {
                "original_name": "Crack",
                "canonical_mapping": "EXCLUDE (non_pothole)",
                "ambiguity": "LOW",
                "notes": "Useful for crack false-positive stress testing.",
            },
            "2": {
                "original_name": "Manhole",
                "canonical_mapping": "EXCLUDE (non_pothole confounder)",
                "ambiguity": "LOW",
                "notes": "High-value manhole confounder class for false-positive evaluation.",
            },
        },
        "non_pothole_confounders_labeled": True,
        "exhaustive_pothole_protocol": "UNKNOWN (do not assume frames without class 0 are verified pothole-free)",
    },
    "BN": {
        "official_source": "GitHub Bumbii12/Bengkulu-Nighttime-Pothole-Dataset README.md + validation_gt.csv",
        "classes": {
            "0": {
                "original_name": "pothole",
                "canonical_mapping": "pothole (class 0)",
                "ambiguity": "LOW",
                "notes": "Single-class nighttime pothole test set (18 physical potholes across 2 km Jl. Bencoolen route).",
            }
        },
        "non_pothole_confounders_labeled": False,
        "exhaustive_pothole_protocol": "UNKNOWN (1 empty label file requires manual review)",
    },
}


def analyze_class_mappings(
    boxes: list[CanonicalBox],
    cfg: dict[str, Any],
    aux_metadata: dict[str, Any],
) -> dict[str, Any]:
    """Compute observed class counts and cross-verify against official class definitions."""
    by_source: dict[str, dict[str, Any]] = {}
    for sid in sorted(cfg["sources"].keys()):
        sb = [b for b in boxes if b.dataset_id == sid]
        orig_counts = collections.Counter(b.original_class_id for b in sb)
        canon_counts = collections.Counter(b.canonical_class for b in sb)
        unknown_classes = sorted({b.original_class_id for b in sb if b.canonical_class == "unknown"})
        samples_with_class: dict[str, set[str]] = collections.defaultdict(set)
        for b in sb:
            samples_with_class[b.original_class_id].add(b.sample_id)
        by_source[sid] = {
            "total_boxes": len(sb),
            "original_class_instance_counts": dict(sorted(orig_counts.items())),
            "original_class_image_counts": {k: len(v) for k, v in sorted(samples_with_class.items())},
            "canonical_class_counts": dict(sorted(canon_counts.items())),
            "unknown_classes": unknown_classes,
            "evidence": TAXONOMY_EVIDENCE.get(sid, {}),
        }

    return {
        "canonical_target": "pothole",
        "canonical_target_id": 0,
        "sources": by_source,
        "rdd20_label_map_raw": aux_metadata.get("rdd20_label_map", "").strip(),
        "coc_categories_raw": aux_metadata.get("coc_categories", []),
    }
