# Visual Quality Assurance Report

> **Review status honesty:** Contact sheets and offline HTML viewer generated locally under ignored data/quality/review/. No dataset images were uploaded to third-party services. Human visual review remains PENDING.

- Local offline HTML viewer: `data/quality/review/index.html` (ignored in Git, zero external CDN dependencies)
- Contact sheets generated: **15** (primary corpus ONLY; external evaluation images excluded to protect blindness)
- Human review completed: **False**

| Sheet ID | Title | Items | Status | Description |
| --- | --- | ---: | --- | --- |
| valid_positives | Valid pothole positives (stratified) | 16 | PENDING_HUMAN_REVIEW | Primary positive samples across H4, RDD20, WET. |
| small_potholes | Smallest projected potholes (<640px scale) | 16 | PENDING_HUMAN_REVIEW | Smallest pothole boxes after 640px letterbox scaling. |
| large_potholes | Largest pothole boxes (by image area fraction) | 16 | PENDING_HUMAN_REVIEW | Largest relative-area pothole annotations. |
| multiple_potholes | Multiple potholes per frame (>=3 boxes) | 16 | PENDING_HUMAN_REVIEW | Crowded multi-pothole frames. |
| empty_labels_hrp4k | HRP4K author-designated empty labels | 16 | PENDING_HUMAN_REVIEW | Stratified sample of H4 intentional negatives (pending human audit for missed potholes). |
| rdd20_uncertain_neg_cracks | RDD20 no-D40 cracks-only frames | 16 | PENDING_HUMAN_REVIEW | RDD20 frames with D00/D10/D20 cracks but no D40 (uncertain negatives / hard negatives). |
| rdd20_uncertain_neg_empty | RDD20 empty XML frames (0 objects) | 16 | PENDING_HUMAN_REVIEW | RDD20 XMLs with zero objects (pending audit for missed potholes). |
| flagged_or_review_boxes | Invalid / review / repairable box candidates | 16 | PENDING_HUMAN_REVIEW | Boxes flagged for geometry, duplicate box, boundary, or cross-repr review. |
| format_disagreements | Dual-format XML/JSON vs TXT disagreements | 16 | PENDING_HUMAN_REVIEW | Images where dual representations differed beyond tolerance. |
| wet_and_glare_candidates | Specular glare / wet-road heuristic candidates | 16 | PENDING_HUMAN_REVIEW | Heuristic specular reflection proxy (NOT verified rain labels). |
| dark_images | Darkest primary images (luma_mean < 50) | 16 | PENDING_HUMAN_REVIEW | Lowest mean luminance primary frames. |
| low_sharpness_images | Lowest Laplacian sharpness (blur candidates) | 16 | PENDING_HUMAN_REVIEW | Lowest normalized 640px Laplacian variance frames. |
| hard_negative_candidates | Hard-negative shadow/glare/crack candidates | 16 | PENDING_HUMAN_REVIEW | Primary zero-pothole scenes with shadows, glare, or labeled cracks. |
| exact_duplicate_pairs | Exact duplicate pairs (primary only) | 8 | PENDING_HUMAN_REVIEW | Byte/pixel-identical primary image pairs for label conflict verification. |
| near_duplicate_pairs | Near-duplicate pairs (primary only) | 8 | PENDING_HUMAN_REVIEW | Confirmed and suspected near-duplicate primary image pairs sorted by SSIM. |
