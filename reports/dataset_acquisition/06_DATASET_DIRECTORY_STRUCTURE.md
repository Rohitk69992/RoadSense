# Local source layout

All paths relative to the RoadSense repository. Archives remain under data/archives. Source manifests, original publisher metadata and per-file inventories remain under data/manifests. Staging and download logs are under data/temporary. The supplementary, processed and quarantine areas have no training role.

- **H4** at data/raw/hrp4k/ with top-level entries HRP4K. Archive data/archives/hrp4k/HRP4K.zip.
- **RDD20** at data/raw/rdd2020/ with top-level entries train. Archive data/archives/rdd2020/train.tar.gz.
- **WET** at data/raw/kent_potholes/ with top-level entries Dashcam-Front.mp4, Dashcam-Rear.mp4, IMG, ReadMe.txt, TXT, XML. Archive data/archives/kent_potholes/Potholes.zip.
- **COC** at data/external_evaluation/cogrdd/ with top-level entries annotations, images. Archive data/archives/cogrdd/CoGRCDD.zip.
- **IT** at data/external_evaluation/italian_road/ with top-level entries data. Archive data/archives/italian_road/archive.zip.
- **BN** at data/external_evaluation/bengkulu_nighttime/ with top-level entries Bengkulu-Nighttime-Pothole-Dataset-800cc335276bfe4ba6dc939d96ab01dad32ace24. Archive data/archives/bengkulu_nighttime/Bengkulu-800cc335276bfe4ba6dc939d96ab01dad32ace24.zip.

RDD20 keeps the full train archive and places India and shared ancillary files only in raw. No challenge test archives. H4 retains official train, valid and test folders. WET retains both annotation representations, videos and documentation. BN keeps the original GitHub root including the map, physical IDs and acquisition files.

Split counts in 05 are image counts. For BN the whole source is designated test by the author. Blank split assignments mean no applicable named partition. IT nine-field annotations are unchanged. COC additional_info.json is recorded as acquisition metadata.

## RDD2020 train archive partitions

|Country|JPEG|XML|Placement|
|---|---:|---:|---|
|Czech|2829|2829|Archived only|
|India|7706|7706|Extracted and archived|
|Japan|10506|10506|Archived only|

The train/label_map.pbtxt file was preserved alongside the India partition.

HRP4K decoded dimensions and image counts: {'(3840, 2160)': 6003}.
