# Decision · B for academic development

Make the [RDD2020 India training portion](https://data.mendeley.com/datasets/5ty2wb6gvg/1) the local anchor. Add [HRP4K v1.01](https://zenodo.org/records/21941931) for forward 4K small targets and intentional negatives, plus [Dib et al.](https://data.mendeley.com/datasets/tp95cdvgm8/1) for wet and nighttime coverage. This choice balances available supervision, local roads, label review, hard negatives and disk cost. Start any later authorized comparison with A to isolate the contribution of H4. No specific accuracy follows from these counts.

**14,422 candidate files across splits, approximately 11,561 nominal target annotations.** Of these, 4,716 H4 and WET label files are nonempty. The Indian positive-image count is still unknown. A 5,000 unique-positive training claim would be premature. H4 contributes 170 positive source clips, so repeated views remain possible. Protect its validation and test sets and reserve India and Kent acquisition groups before selection. See [bounds and thresholds](08_DATASET_COMBINATION_STRATEGY.md).

Use H4 training negatives plus reviewed India crack and intact-road examples. Reserve [Bengkulu](https://github.com/Bumbii12/Bengkulu-Nighttime-Pothole-Dataset), [CoCG](https://data.mendeley.com/datasets/snyyfknw56/1) and [Italian manhole scenes](https://zenodo.org/records/17834373) for external stress tests after format and independence checks. The Indian night and monsoon gap is material to any driver alert claim.

Remain noncommercial under RDD20 terms. For a separate prospective product, H4 and WET are a cleaner starting point under CC BY 4.0, with 6,716 images, 4,716 labeled positives and 8,374 reported boxes across splits. This alternative lacks an Indian anchor. Clear an independent Indian source before product decisions and review trained-weight rights. Do not assume that removing files retroactively clears a trained model.

**Stop here.** Acquisition, audit, conversion, split construction, training and implementation require separate authorization.
