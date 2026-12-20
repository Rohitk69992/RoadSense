# Four source pools for RoadSense

**Select B for an academic project.** Use A first as the smaller comparison when later authorized. Keep a separate version with no noncommercial sources for production review. A pool includes images reserved for development and testing. None of the following sums measures independent scenes.

|Pool|Included partitions|Gross still images|Positive-file evidence and ceiling|Pothole instances before review|
|---|---|---:|---|---|
|A • rapid|RDD20 India annotated 7,706 + WET 713|8,419|713 nonempty WET plus 1–3,187 Indian D40 images, hence 714–3,900 annotated files|3,187 + 1,157 = 4,344|
|B • balanced|A + H4 v1.01 all splits 6,003|14,422|4,716 nonempty H4/WET plus Indian interval, hence 4,717–7,903 annotated files|4,344 + 7,217 = 11,561|
|C • practical expansion|B + 2,829 Czech + 10,506 Japanese RDD20 train + 2,440 PDD|30,197|4,716 plus 1–5,627 D40 and 0–2,440 PH images, ceiling 12,783|14,001 known nominal labels plus UNKNOWN PH. Mixed Japanese D40 requires filtering|
|D • research portfolio|Replace RDD20 with RDD22 train 38,385. Add H4, WET, PDD, UAV 11,024, PB 20,124, GAP 2,468, NPD 3,831|84,988 conditional|4,716 plus at most 6,544 D40 and 39,887 remaining stills, ceiling 51,147|14,918 known nominal labels plus UNKNOWN remainder|

PV is a separate video experiment in D with 619 clips and 29,712 potential mask frames, excluded from all still counts. The 39,887 other D images equal 2,440 + 11,024 + 20,124 + 2,468 + 3,831. D is a search envelope spanning incompatible or unresolved terms. Do not merge these records on current evidence.

## Interpreting these bounds

The [RDD chart](https://arxiv.org/pdf/2209.08538) reports **instances**, including 3,187 D40 for India. Attribution of that number to the shared RDD20 India partition is a high-confidence inference from the documented extension, matching per-country file counts and matching Japan + India + Czech instance sum of 2,243 + 3,187 + 197 = 5,627. It is not an XML recount. Lower endpoints assume all boxes in an unknown partition could share a frame. Nonempty files proxy positive labels. Each ceiling assumes one image per remaining instance up to the partition size. Mislabels could reduce accepted counts. Missing labels could change them after reannotation.

The largest well-documented single positive pool is **4,003 HRP4K files**, filtered for similar frames by the authors. Two sources together have 4,716 nonempty single-target label files. For B, before any audit, a conservative *reported distinct* planning interval is 4,003–7,903 only if HRP4K filtering is accepted as sufficient. The number of independently certified unique positives is UNKNOWN. No positive file is certified for final training by this study. The only unconditional lower bound on fully cleared, unique, correctly annotated samples is zero. Upper bounds on all unique stills equal each gross count. Physical hole counts can be much smaller.

**Training ceiling for B.** Reserve the 900 validation and 900 test H4 images. At most 12,622 files remain before Indian and UK holdouts. H4 train has 2,803 nonempty labels. Up to 6,703 candidate positive files remain across the three sources. The [derivative split table](https://huggingface.co/datasets/ashmeera/hrp4k-yolo) reports 5,259 H4 training boxes, implying about 9,603 total before additional holds, conditional on parity with the original. Never present the full 11,561 as training annotations.

|Target for unique positive stills|Decision|
|---|---|
|5,000|Plausible in B. Need at least 284 additional distinct Indian positives even with all 4,716 retained, or 1,484 if using H4 train only before UK and India holdouts. Unproved.|
|10,000|B cannot demonstrate it. C allows it arithmetically, with no evidence yet of the required retention.|
|25,000|Exceeds C's current annotated ceiling. Only speculative in D.|
|50,000|Would require nearly every unknown D image to be a distinct positive despite multiple classes and negatives. Unsupported.|
|100,000|Beyond D even counting all stills as positives. Video frames and synthetic copies cannot close the evidence gap.|

## Selection and exclusions

- **A** couples daylight Indian vehicle phones and cracks with Kent water and real night images. Select India by manifest from the training archive. Map VOC D40 and one UK class, reconcile XML against TXT and review normal roads. Fast, with limited geography and little verified distant night coverage. Omit H4 for speed.
- **B** adds forward-facing Chinese urban and rural asphalt and concrete, tiny boxes and 2,000 author negatives. Preserve original H4 partitions. Use only one annotation encoding per image. Source balance should be decided on development data, with route sampling to avoid repeated frames. Exclude Japanese legacy classes, aerial data and reuploads from this first comparison.
- **C** is the largest pool proposed from the four accessible standard detection releases. It adds Czech streets, Japanese legacy images and Chinese aerial highways. Check synthetic ancestry, adjudicate every ambiguous D40 and retain PDD only if it helps independent development on forward views. Exclude UAV pending leakage review. No new established genuine night source.
- **D** adds US and Norwegian roads, Chinese drone and motorcycle views, German gray pavement, extra aerial views, the NPD night lead, patch and stain stress cases, and optional Indonesian video masks. Require access, parent rights, task-subset selection, source grouping, and mask instance checks. Keep restricted experiments separate. Remove RDD20 when switching. H4 and PDD provenance relative to other China pools needs review.

All unlisted IDs in each row are excluded. Preserve BN, COC and IT outside training throughout. Keep IRD, BP and QR pending local or independent review. Exclude UNI, HRP, NR and RDV from volume accounting because of shared parents or transformations. A–C inherit RDD20 noncommercial constraints. See [rights](10_LICENSING_AND_USAGE.md), [overlap](06_DATASET_PROVENANCE_AND_OVERLAP.md), [storage by pool](11_STORAGE_AND_HARDWARE_FEASIBILITY.md) and [evaluation](12_INDEPENDENT_EVALUATION_STRATEGY.md).
