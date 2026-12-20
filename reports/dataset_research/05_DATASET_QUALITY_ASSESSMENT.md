# Evidence protocol and quality review

Research design fixed before ranking. Prefer author records and papers (T1), platform metadata (T2), independent studies (T3), then discovery leads (T4). VERIFIED means directly read field or measured response, HIGH CONFIDENCE is a clear primary claim, MODERATE CONFIDENCE covers secondary or conflicting values, LOW CONFIDENCE covers tentative leads. UNKNOWN earns no points. Report counts separately by unit and scope. A version is a record, a mirror adds no independent volume.

|Criterion|Evidence rule (highest applicable level)|
|---|---|
|Annotation 20|4 stated object labels, 8 documented class and geometry, 12 human workflow or sample supports both, 16 documented review as well, 20 full independent validation|
|Unique positive quantity 20|4 explicit positive image count, 8 at least 1,000 with original capture evidence, 12 at least 5,000 with documented duplicate controls, 16 at least 10,000 audited unique, 20 at least 25,000 audited unique. First two levels credit evidence for a pool only.|
|Environment 15|3 named setting, 6 multiple settings or views, 9 multiple regions or conditions plus settings, 12 multi-country with settings, 15 measured coverage across target strata|
|India 10|5 explicit India, 8 named Indian locations with context, 10 measured urban, rural and highway coverage|
|Night/weather 10|2 shadows or lighting variation, 4 real wet, rain or fog, 6 real night, 8 both, 10 both with verified strata and positives|
|Integrity 10|2 traceable uploader, 4 named upstream or acquisition, 6 capture and partition or dedup details, 8 group isolation documented, 10 independent audit|
|Rights 5|2 restrictive terms or unclear chain with explicit license, 4 clear research grant, 5 clear permissive original data terms|
|Access 5|1 citation, 2 record, 3 file listing or documented access path, 4 responding file endpoint, 5 sampled data and documentation|
|Format 3|1 convertible mask or polygon, 2 boxes with custom or unspecified encoding, 3 standard detection format|
|Negatives 2|1 useful confounder or negative pool, 2 validated clean negatives|

Coverage measures weighted evidence presence, not confidence in correctness. Uncertainty spans earned points to earned plus unresolved weight, capped at 100. For partial criteria allow unused headroom when validation could change the finding. Licensing, access, provenance and object supervision override score. No release is certified training-ready by desk research.

## How to read the scores

Each criterion is recorded in [07](07_DATASET_RANKING.csv). UNKNOWN earns zero and has evidence factor 0. Documented absence earns zero and factor 1. For positive partial annotation, quantity and integrity scores use factor 0.5 pending validation. Also use 0.5 for a 2-point rights finding and for access below 4. Other documented criteria use 1. Coverage is the sum of weight times factor in rubric order. The upper scenario adds the full unearned balance of factors below 1. This is an evidence-gap scenario, not a statistical interval or guarantee. Direct evidence of a limited property can yield high coverage but few points. Ties prefer coverage then ID. Rejections have no rank. Comparison ranks include holds and tests to guide research only. Scores cannot override the gates. Full validation scores remain UNKNOWN.

## Observations from five pairs

Used the first convenient files in selected archives or the image tree, with H4 drawn from train. This convenience sample tests decoding, representations and representative failure modes. It cannot estimate population error. [Transfer ledger](sample_transfers.csv) records all 44 requests including byte ranges and auxiliary metadata. Total response body read **20,360,989 bytes** including ZIP indices, repeated ZIP64 metadata and RDD20 manifest, well below 100,000,000. Indexed web pages, papers, public record APIs and HEAD metadata are research documentation. Samples stayed outside the project. See [hash log](sample_hashes.csv) for decoded sizes, row counts and fingerprints.

|Source|Observed|Interpretation|
|---|---|---|
|H4 train 1|3840×2160, sunny, windshield reflections, low-contrast surface. One normalized box roughly 156×54 near lower left. A second rough area is visible at the right.|Target boundary is difficult to confirm visually. Do not mark the right area a missing pothole without adjudication. At 640 width the labeled height would be about nine pixels.|
|WET 001|615×461, street puddle with a clear broken rim. XML spans (80,221) to (445,357).|Box surrounds the visible rim closely. Low viewpoint differs from moving dashcam imagery.|
|WET 002|615×820, muddy water, gravel and white line. XML (92,272) to (422,342).|Wider than the visible water, includes broken asphalt. Both examples have one normalized TXT row consistent with XML within about two pixels. Distinguish liquid extent from cavity boundary.|
|IT 20250216_164325|640×360, rectangular cover, cracking and broken edges. Nine rows of nine fields including class. First class 2 corners align approximately with cover.|Assuming five fields would corrupt these labels. Check small edge holes against cracks. Only inspected rectangles are established.|
|BN first image|3056×2883 dark pavement, highlights, three visible depressions and three normalized class-0 boxes.|Locations plausibly agree by eye. Dark regions and lower-edge truncation complicate interpretation. It is a close view even though the repository describes a front setup.|

All five JPEGs decoded. No obvious large label overlay or intrusive watermark in those examples. No corpus-wide conclusions about tightness, false labels, blur, noise, compression, occlusion, tiny targets, corruption or borders. For all other candidates pixel and label quality are UNKNOWN except author methods and directory observations in [04](04_DETAILED_DATASET_ANALYSIS.md). Do not treat source descriptions as independent validation.

## Checks before use

Use a future stratified review by acquisition group, class, object size, wetness, darkness and label emptiness. Include heavily compressed, high-glare, occluded and motion-blurred examples. Two reviewers should audit missed holes, covers and patches, multi-hole separation, image edges and uncertain water regions. Measure reviewer agreement and adjudicate disagreements. Check dimensions, EXIF orientation, finite in-range corners, positive area, class map, image-label pairing, file decoding, repeated exports and split isolation. Exclude unresolved images from loss and scoring. Validate every proposed negative independently.
