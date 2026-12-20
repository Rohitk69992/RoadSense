# Peak storage and hardware

Use decimal GB and the supplied 121 GB free. Keep at least 30 GB for Windows and normal operation. Reserve a further 25 GB as planning allowances, with 10 GB for the Python environment, PyTorch and CUDA libraries, 5 GB for checkpoints, 2 GB for logs and evaluation, 3 GB for the external evaluation datasets and 5 GB for temporary files. Thus **66 GB for training data at peak**. Recheck free space before any acquisition. These are budgets, not installed sizes.

|Pool|Archives retained|Extracted incl. labels|Shared images, new labels and indices|Dataset peak|Total with 25 GB|Free remaining|Full extra copy, total incl. 25 GB|
|---|---:|---:|---:|---:|---:|---:|---:|
|A|1.76|2.50|0.25|4.51|29.51|91.49|31.76|
|B|14.56|15.53|1.55|31.64|56.64|64.36|70.62|
|C|16.68|17.66|1.77|36.11|61.11|59.89|77.00|
|D, known components only|30.33|37.29|3.73|71.35|96.35|24.65|129.91|

Planning estimates rounded by component. Full-copy column substitutes another full extracted tree for the small derived allowance. A–C fit including the buffer. D already breaches the plan before NPD, PB and GAP at these assumptions. External storage or staged acquisition would be necessary for that scenario. Total for D is UNKNOWN.

- The [file register](13_VERIFIED_DOWNLOAD_LINKS.md) and [metric ledger](metric_evidence.csv) provide exact archive bytes where reported. A–C budget the entire 1.473 GB RDD20 training archive and a conservative 1.5 times expansion, even for India-only use. Skip the two test archives. ZIP central-directory sizes in GB are WET 0.291 including video, H4 13.031 and PDD 2.125. For the D scenario use RDD22 13.264 GB times 1.5 plus 17.393 GB indexed for WET, H4, PDD, UAV and PV. RDD22 is a metadata size with failed access. No video frame export is budgeted.
- Derived files assume 10% of extracted bytes for a planning margin. Share immutable images by manifest, preserve checksums, and avoid uncompressed caches. Limit concurrent checkpoints, retain logs selectively and run experiments sequentially. Stage one archive at a time, verify integrity before making any retention decision. Do not duplicate full images for format changes. Sample by route, lighting and target size instead of taking the first frames. Use documented country partitions if access permits.
- The Ryzen 5 5600H and roughly 13.9 GB usable RAM favor bounded worker queues and disk-backed reads. Only the RTX 3050 laptop's **4 GB** counts as CUDA VRAM. Model, resolution, precision, batch size and activations drive peak memory. More files primarily cost disk and time. A small model such as YOLO11n merits a later memory test with conservative batches. Downscaling full 4K frames risks erasing tiny holes, so compare resolution and selective crops on development data before deciding. No training, timing or memory benchmark was performed.
