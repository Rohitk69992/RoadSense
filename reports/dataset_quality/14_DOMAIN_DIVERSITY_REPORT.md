# Environmental and Domain Diversity Report

> **Methodology warning:** Heuristic brightness/specular/shadow metrics MUST NOT be interpreted as verified nighttime, rain, or geographic labels. Darkened daytime frames are distinct from authentic nighttime captures with headlights and noise.

## Source Metadata vs Heuristic Estimates

| ID | Role | Images | Pothole Imgs | Verified Geography | Distinct Res | Dark* % | Glare* % | Shadow* % | LowSharp* % |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| BN | external_evaluation | 70 | 69 | Indonesia (Bengkulu, Jl. Bencoolen 2 km) | 3 | 25.71% | 0.0% | 0.0% | 5.71% |
| COC | external_evaluation | 2110 | 0 | Poland | 1 | 0.09% | 0.0% | 0.38% | 0.0% |
| H4 | primary_development | 6003 | 4003 | China (Zhejiang) | 2 | 0.07% | 3.13% | 5.6% | 0.0% |
| IT | external_evaluation | 2009 | 795 | Italy (Rome and Sacrofano) | 1 | 0.0% | 12.64% | 15.88% | 0.0% |
| RDD20 | primary_development | 7706 | 1530 | India (Delhi, Gurugram, Haryana) | 1 | 0.03% | 11.74% | 4.81% | 2.41% |
| WET | primary_development | 713 | 712 | United Kingdom (Kent) | 67 | 0.0% | 9.96% | 7.99% | 0.14% |

*Columns marked `*` are image-statistics heuristics, NOT ground-truth night/wet/weather labels.

## Domain Gap Matrix

| Domain / Condition | Primary Corpus | External Eval | Gap Status |
| --- | --- | --- | --- |
| Indian daytime urban/highway | HIGH (RDD20 India, 7,706 imgs; single phone model Galaxy J6) | NONE | PARTIAL (limited camera/city diversity) |
| Indian nighttime | NONE verified (dark heuristic != authentic night) | NONE (BN is Indonesia stationary tripod) | CRITICAL GAP |
| Indian monsoon / wet roads / rain | NONE verified | NONE | CRITICAL GAP |
| Wet / puddle / specular reflection | LOW-MODERATE (WET 713 imgs, Kent UK, no per-image wet tag, low/close view) | PARTIAL (IT includes wet, untagged) | SIGNIFICANT GAP |
| Nighttime authentic captures | UNVERIFIED SUBSET of WET (count unknown) | TINY (BN 70 imgs, 18 physical holes, stationary tripod) | CRITICAL GAP |
| Dusk / dawn | UNKNOWN (not tagged in any primary source) | UNKNOWN | GAP |
| Forward 4K small/distant targets | HIGH (H4 6,003 imgs, 3840x2160, China Zhejiang daylight) | NONE at 4K | STRONG IN DAYLIGHT ONLY |
| Manhole / crack / patch hard negatives | PARTIAL (RDD20 D00/D10/D20 cracks; H4 2,000 unaudited negatives) | HIGH (IT manholes/cracks; COC cracks/manholes/paint/shadows) | MODERATE (primary lacks explicit manhole labels) |
| Diverse camera viewpoints & heights | MODERATE (4K mirrorless + Galaxy J6 + close Note 8) | HIGH (GoPro + Galaxy A14 + Logitech Brio + tripod) | MODERATE (few dashcam wide-angle Indian feeds) |
