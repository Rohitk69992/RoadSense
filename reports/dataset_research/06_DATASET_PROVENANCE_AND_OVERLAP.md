# Lineage and leakage

Arrows indicate reused material or transformations. The relationships describe evidence at release level. No complete image comparison was performed.

|Status|Relationship|Evidence and consequence|
|---|---|---|
|Confirmed overlap|RDD18 → RDD19 → RDD20 → RDD22 → ORDDC 2024|[Evolution chart](https://arxiv.org/pdf/2209.08538) documents corrections, GAN extension and geographic additions. [2024 rules](https://orddc2024.sekilab.global/data/) cite the same release. Keep one generation per experiment.|
|Confirmed overlap|H4 → HRP|[Uploader](https://huggingface.co/datasets/ashmeera/hrp4k-yolo) identifies v1.01, relabels validation and clips boxes. Avoid v1.0, reported incomplete in [corrected record](https://zenodo.org/records/21941931).|
|Confirmed overlap|RDD22 + PDD + RDV → UNI|[Compilation](https://huggingface.co/datasets/TamAko783/Unified_Road_Defect_Dataset) reports selected counts in 04. Its 12,784 D40 labels cannot be added to parents.|
|Confirmed transformation|RDV internal, IS from upstream collections|RDV archive README names crddc22_china_spain_uav, 640 stretch and two rotation variants. [IS credits](https://zenodo.org/records/17194814) identify Roboflow crack, lane, speed breaker and Kaggle segmentation inputs. New annotations do not establish new images.|
|Probable overlap|RDD22 → NR and parts of RDV|[NR v5](https://data.mendeley.com/datasets/27c8pwsd6v/5) describes editing the taxonomy. RDV export name suggests a challenge link. File intersections remain unmeasured.|
|Possible overlap|KA, KS, KX, QR, RF1, RF2, RN, RI, IRD and RDD|Web sourcing, generic names and related uploaders are weak signals. RF2 and RN share an uploader. Indian naming alone proves neither origin nor reuse. Keep these pools apart until parents are known.|
|No observed overlap in inspected evidence|Five samples across H4, IT, BN and WET|Five different SHA-256 values. Grayscale 9×8 horizontal dHash nearest distance 16 of 64, no pair within the illustrative screening convention of 5 bits. Different hashes cannot certify independence.|
|Unknown|All remaining pairs|Group by clips, roads, source exports and acquisition runs. Treat POZ as sharing a taxonomy with UAPD, without asserting image reuse.|

## File structure warnings

Counted repeated basename prefixes before the Roboflow suffix .rf. on directory entries only. RDV has 1,952 excess occurrences and zero prefixes in more than one split. UAV has 2,812 excess and **523** across splits. IS has 179 and **43** across splits. CRA has 2,950 and zero. Generic numeric names and unrelated frames can collide. These are candidate flags, never duplicate counts. The UAV export reports no added augmentation in this export step. POZ has 99 TXT entries but 16 XML entries. The [IRD tree](https://api.github.com/repos/ahs695/Indian-Road-Damage-Infrastructure-Dataset/git/trees/main?recursive=1) lists 200 each for cracks, covers, potholes and waterlogging, 147 broken edges and 102 construction scenes, conflicting with 200 each in the README.

When authorized later, trace originals first, then use exact hashes, perceptual candidates, crop comparisons and manual decisions. Keep connected families in one split. Place all derivatives on the side of the original. Quarantine ambiguous groups and never use a derivative of evaluation imagery for model selection. Published hashes in 02 identify archives only.
