# Integrity and exceptions

On 2026-12-20 the initial RDD20 metadata request returned a gateway error, and the first COC response was rejected for a length mismatch. The retry used official file URLs, live size checks and the publisher SHA-256 values preserved during Phase 1.1. See 04 for the final digest outcomes.

- H4 · 0 unreadable images, 2000 empty files, 0 pairing candidates, 0 repeated filenames and 0 unclassified files.
- RDD20 · Phase 1.1 publisher response, API error 502, live file HEAD
- RDD20 · previous transfer error ConnectionError. Current state COMPLETE.
- RDD20 · 0 unreadable images, 0 empty files, 0 pairing candidates, 0 repeated filenames and 0 unclassified files.
- WET · 0 unreadable images, 0 empty files, 0 pairing candidates, 0 repeated filenames and 0 unclassified files.
- COC · Phase 1.1 publisher response, API error 502, live file HEAD
- COC · previous transfer error ConnectionError. Current state COMPLETE.
- COC · 0 unreadable images, 0 empty files, 0 pairing candidates, 0 repeated filenames and 0 unclassified files.
- IT · 0 unreadable images, 0 empty files, 0 pairing candidates, 0 repeated filenames and 0 unclassified files.
- BN · 0 unreadable images, 1 empty files, 0 pairing candidates, 0 repeated filenames and 0 unclassified files.

Bengkulu passed all 145 Git blob checks including the license, route map, original image and label files, src_pts.csv and validation_gt.csv. The route map is documentation. Its empty label file was kept for future review.

Bengkulu has no publisher ZIP checksum. Its SHA-256 is a local fingerprint only. The acquisition compares the pinned source tree against every extracted Git blob. Zenodo publishes MD5 for H4 and IT. The other archive records publish SHA-256. A digest does not establish annotation accuracy.

Do not treat blank label files as verified negatives. Repeated filenames are structural candidates only. No full image deduplication, semantic filtering or annotation repair was performed.
