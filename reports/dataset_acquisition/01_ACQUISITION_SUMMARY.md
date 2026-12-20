# RoadSense acquisition · Phase 1.2

**PHASE 1.2 COMPLETE**

2026-12-20T08:58:39+00:00

|Dataset|State|Archive bytes received|Images|Annotation files|Extracted bytes|Issue|
|---|---|---:|---:|---:|---:|---|
|H4|COMPLETE|12795844822|6003|6006|13030534440|—|
|RDD20|COMPLETE|1472626254|7706|7706|522941967|—|
|WET|COMPLETE|290505592|713|1426|290559593|—|
|COC|COMPLETE|1590596178|2110|1|1603599119|—|
|IT|COMPLETE|193459929|2009|2009|193198949|—|
|BN|COMPLETE|156413083|70|70|156722018|—|

Completed 6 of 6. Open sources none. Received archive payload 16,499,445,858 bytes. Successfully placed 15,797,556,086 bytes with 14,422 primary and 4,189 independent evaluation images.

Annotation files are counted by representation. TXT, XML and JSON can describe the same target. Images include official validation and test partitions. No positive-image, object or physical-hole counts are inferred. This is structural verification only. No training readiness claim.

Run python scripts/data/run.py from the repository to resume. Append IDs for a subset. Use --reports-only for summaries. Requires Python 3.11+, requests, Pillow, Git and Windows. Do not run concurrent orchestrators. Detailed paths and per-image lists stay ignored.
