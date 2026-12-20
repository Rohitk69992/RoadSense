# Phase 1.2 checks

Generated from the local checkpoint, file observations and execution controls. BLOCKED includes pending tasks.

|Gate|Result|Evidence|
|---|---|---|
|Local Windows execution|PASS|Local Windows 11 and Lenovo hardware checked at preflight|
|RoadSense root and origin|PASS|Origin checked by orchestrator|
|raw acquisition|PASS|H4 COMPLETE, RDD20 COMPLETE, WET COMPLETE|
|external_evaluation acquisition|PASS|COC COMPLETE, IT COMPLETE, BN COMPLETE|
|Size and format|PASS|Pinned record sizes and signatures. BN uses Git tree and uncompressed file sizes where Content-Length is absent.|
|Publisher digests|PASS|04 checksums, BN checked separately|
|Git LFS and Git blob verification|PASS|Git tree and per-file object checks, excluding directory nodes|
|Local SHA-256|PASS|04 archive registry|
|Archive integrity|PASS|ZIP CRC or gzip CRC and tar iteration|
|Safe extraction|PASS|Pre-indexed paths, bounded expansion and staged promotion|
|Original annotations preserved|PASS|Member streams written without changes|
|Official HRP4K splits|PASS|[4203, 900, 900]|
|India extraction|PASS|Partition file totals in archive {'Czech': 5658, 'other': 1, 'India': 15412, 'Japan': 21012}|
|Evaluation separation|PASS|Distinct roots and original folders|
|Processed directory empty|PASS|No derived images or label outputs|
|Physical file inventory|PASS|05 and ignored file manifests|
|Licenses recorded|PASS|09 and Phase 1.1 source records|
|Free space|PASS|112755351552 bytes available|
|Duplicate archive downloads|PASS|One retained source archive per completed dataset|
|Resumable scripts|PASS|Single writer, pinned versions, local part offsets, file manifests and atomic progress|
|Git ignore|PASS|Data root ignored and untracked|
|Unrelated files unchanged|PASS|Git status restricted to acquisition paths from clean baseline|
|No model training|PASS|Only HTTP, archive and inventory scripts invoked|
|No pretrained weights|PASS|Six dataset endpoints only|
|No annotation conversion|PASS|Binary member copy|
|No split construction|PASS|Existing source directories retained|
|No data augmentation|PASS|Read-only image decoding|
|Reports and checkpoint|PASS|01 to 09, this validation record and progress.json|
|Secret exposure scan|PASS|Read-only redacted Gitleaks scan of acquisition scripts and reports. No credentials requested.|
