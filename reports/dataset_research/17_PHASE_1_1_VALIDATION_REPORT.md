# Phase 1.1 validation · 2026-12-20

**PHASE 1.1 COMPLETE WITH LIMITATIONS.** This status covers discovery, evidence review and recommendations. No approval for a training run or full data acquisition is implied.

|Gate|Result|Evidence|
|---|---|---|
|Identifiable originals for selected sources|PASS|04, 08, 12 and 14 identify source releases for H4, WET, RDD20, PDD, COC, IT and BN. Holds remain ineligible.|
|Unique identifiers|PASS|50 unique IDs across 50 rows, equal ranking and checkpoint ID sets.|
|Release families|PASS|43 catalog families after collapsing 5 RDD lineage records to one, excluding the derivative export HRP, mixture UNI and paper-only GIS. 06 explains unresolved relationships.|
|Image and positive counts separate|PASS|117 inventory columns, checked reported positives against total images. 08 states conditional bounds.|
|Boxes and frames separate|PASS|Target instances, boxes, annotated frames, videos and splits separate. BN excludes route map. PV has 619 RGB and 619 mask entries.|
|Original, augmented and synthetic distinctions|PASS|Separate nullable fields. RDD19 mixed GAN and RDV rotations flagged. No original count inferred from an export.|
|Confidence and unverified numbers|PASS|201 metric records in metric_evidence.csv with URLs, units, confidence, date and scope. Inventory and assumptions in 04, 08 and 11.|
|Access documented|PASS|13 covers all IDs. 19 binary HEAD responses matched published sizes. 15 releases have directory, tree or manifest counts, including discrepancies.|
|Rights documented or UNKNOWN|PASS|02 and 10 document grants and exceptions. RDD20 academic scope selected.|
|Overlap addressed|PASS|06 includes parent relationships, stem collisions, sample hashes and unresolved pairs.|
|Quality evidence scoped|PASS|05 distinguishes observed pairs, reported methods and unknown rates. Five sample hashes logged.|
|India coverage|PASS|09 covers Delhi, Gurugram, Haryana and supplementary pools. RDD20 manifest counts 9,665 India images and 7,706 XMLs.|
|Nighttime|PASS|09 distinguishes reported real night, observed BN and tags alone.|
|Weather|PASS|05, 09 report two wet examples, uncovered fog and Indian monsoon limitations.|
|Hard negatives|PASS|09 distinguishes intentional negatives from unlabeled scenes with review required.|
|Evaluation design|PASS|12 separates tests, selection and groups, including inspected examples.|
|Storage feasibility|PASS|11 reserves 30 GB plus 25 GB and budgets archives, expanded trees and derived files. Recalculated four peaks.|
|Scoring arithmetic|PASS|Recomputed all 50 sums against caps, weighted coverage, lower and upper bounds. Weights total 100.|
|Report set|PASS|01–17, progress.json, metric_evidence.csv, sample_hashes.csv and sample_transfers.csv.|
|Inventory equivalence|PASS|All 5,850 field values match after normalizing null to UNKNOWN and scalar types to strings.|
|Checkpoints|PASS|progress.json records all 21 stages, source outcomes, selection and stop boundary.|
|Sample budget and no full downloads|PASS|44 logged reads total 20,360,989 bytes including manifests. HEAD only or bounded ranges for archives, five individual pairs. No dataset archives in workspace.|
|No training, weights, preprocessing or app work|PASS|Research actions only. No training or weight requests. File inventory contains only Markdown, JSON and CSV reports.|
|Existing user files preserved|PASS|Empty initial workspace. Final file enumeration limited to reports/dataset_research. Temporary research materials outside project.|
|Exposure review|PASS|Redacted read-only Gitleaks directory scan returned exit 0. No credentials requested, private uploads, external messaging, commits or pushes. This is a scoped scan.|
|Git status and ignore controls|BLOCKED|No Git repository, .gitignore or .dockerignore existed. No Git history created. Samples stayed outside workspace.|
|All candidate downloads accessible|BLOCKED|RDD18 and RDD22 HEAD 403, NPD Drive 404. Other source-only cases in 13.|
|Production rights for the academic mixture|BLOCKED|RDD20 noncommercial grant and no explicit trained-weight clearance.|
|Certified unique positives and independent labels|BLOCKED|Full-corpus checks outside approved scope. Held-out Indian moving night benchmark not established.|

## Reproduction notes

Read the two inventories using UTF-8, parse CSV with quoted fields and map JSON null to UNKNOWN. Join by dataset_id. Check the ten criterion columns using the weights and coverage rules in 05. Use ZIP file lists, never the uncompressed archive byte count as the image count. Separate HEAD checks from sample verification. Data integrity, future file availability and generalization remain outside this validation.
