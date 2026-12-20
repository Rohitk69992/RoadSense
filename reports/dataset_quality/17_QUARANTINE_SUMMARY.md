# Logical Quarantine Summary

All quarantine actions are **strictly logical** via manifests (`data/quality/quarantine/quarantine_manifest.csv` and `.json`). Zero original images or annotations were deleted, moved, or overwritten.

| Metric | Count |
| --- | ---: |
| Total quarantine reason rows | 6444 |
| Unique images with >=1 quarantine/review flag | 6444 |
| Primary unique images | 6443 |
| External eval unique images (overlap/review) | 1 |

## Counts by Reason Code

| Reason Code | Count |
| --- | ---: |
| UNCERTAIN_NEGATIVE_EMPTY_XML | 3921 |
| UNCERTAIN_NEGATIVE_CRACKS_ONLY | 2228 |
| ANNOTATION_REPRESENTATION_DISCREPANCY | 177 |
| EXACT_DUPLICATE_NONCANONICAL | 36 |
| INVALID_BBOX_GEOMETRY_OR_CLASS | 31 |
| BBOX_NEEDS_HUMAN_REVIEW | 29 |
| EXACT_DUP_ANNOTATION_CONFLICT | 22 |
