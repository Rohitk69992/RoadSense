# Candidate dossiers

As of 2026-12-20. Use IDs to join [source records](14_RESEARCH_SOURCES.csv), [quantities](metric_evidence.csv), [download details](13_VERIFIED_DOWNLOAD_LINKS.md) and [scores](07_DATASET_RANKING.csv). Direct means standard box supervision and an accessible file endpoint, subject to later checks. Test is reserved. Supplement requires review or different supervision. Hold requires a resolved access, rights, ontology or integrity question. Reject excludes the current release. Only Direct enters the baseline shortlist. A–H denote the requested task taxonomy. H includes unsupported or otherwise unsuitable sources. F includes scenes lacking target-specific supervision.

Numbers are source claims unless marked as manifest counts. UNKNOWN includes fields that do not apply. Confirmed negatives and audited unique originals are unknown throughout. Review notes are engineering judgments.

## H4 · HRP4K

**A · Direct · 55/100 · 75% coverage · 55–73 provisional**  
Hanshen Chen, Zhoulin Tu, Yu Zhao, Jianfeng Ye (paper), Hanshen Chen (Zenodo) (2026), version V1.01. HIGH CONFIDENCE for descriptive claims.

- Reported images 6,003, independently enumerated files 6,003, reported positives 4,003, target instances 7,217, reported negatives 2,000. Human-reviewed, deduplication reported, no independent census
- YOLO TXT + COCO JSON · 0 pothole. Human plus iterative model proposals, manual filtering and review, VisiPics and source-video grouping.
- China, Zhejiang · 3840x2160 · Vehicle-mounted mirrorless, forward, urban and rural, asphalt and concrete · Daylight, mostly dry.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. Observed sample, see 05.
- **Assessment** — Best documented scale and true negative design. Verify tiny defects after resizing and grouping metadata. Numeric release names may obscure original clip IDs. Corrected incomplete v1.0.

[Author record](https://zenodo.org/api/records/21941931) · [Paper](https://www.nature.com/articles/s41597-026-07317-w)

## WET · An Annotated Water-Filled, and Dry Potholes Dataset for Deep Learning Applications

**A · Direct · 50/100 · 73% coverage · 50–82 provisional**  
Dib, Jihad; Sirlantzis, Konstantinos; Howells, Gareth (2023), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 713, independently enumerated files 713, reported positives 713, target instances 1,157, reported negatives UNKNOWN. Reported positive set supported by 713 nonempty files
- VOC XML + YOLO TXT · 0 pothole. Manual LabelImg, resized, one target class.
- UK, Kent · variable, sample 615x461 and 615x820 · Galaxy Note 8, roads and footpaths, close low angles observed · Real day, night, rain, reflection, standing water.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. Observed sample, see 05.
- **Assessment** — Useful water cases. Water status is not a separate class. Audit roadside bias, annotation coordinates and any overlap between adjacent shots. Two dashcam clips have speed and location, no confirmed frame labels.

[Author record](https://data.mendeley.com/datasets/tp95cdvgm8/1) · [Paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC10197008/)

## RDD20 · RDD2020: An Image Dataset for Smartphone-based Road Damage Detection and Classification

**B · Direct · 52/100 · 65% coverage · 52–84 provisional**  
Arya, Deeksha; Maeda, Hiroya; Ghosh, Sanjay Kumar; Toshniwal, Durga ; Omata, Hiroshi ; Kashiyama, Takehiro ;  Seto, Toshikazu; Mraz, Alexander ; Sekimoto, Yoshihide (2021), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 26,336, independently enumerated files 26,336, reported positives UNKNOWN, target instances 5,627, reported negatives UNKNOWN. 5,627 train D40 across three countries. India only 3,187 per RDD22 chart
- VOC XML · D40 pothole, D00 longitudinal, D10 transverse, D20 alligator, extra Japanese labels. LabelImg, challenge train labels only.
- India, Japan, Czechia · 720x720 India, 600x600 others · Vehicle phones, Galaxy J6 in India, Nexus 5X elsewhere, 1 Hz, Delhi, Gurugram and Haryana including highways · Daylight, varying illumination.
- CC BY-NC 3.0 · HEAD 200 binary and size match. No pixel review.
- **Assessment** — Use Indian training portion only. D40 count covers all training countries. Japanese lineage includes ambiguous distress. Unlabeled challenge tests cannot supply negatives.

[Author record](https://data.mendeley.com/datasets/5ty2wb6gvg/1) · [Paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC8166755/) · [Paper](https://arxiv.org/pdf/2209.08538) · [Paper](https://arxiv.org/pdf/2008.13101) · [Author record](https://github.com/sekilab/RoadDamageDetector) · [File manifest](https://data.mendeley.com/public-files/datasets/5ty2wb6gvg/files/7c8780cf-ee51-4880-96bc-3fbde24d1483/file_downloaded)

## RDD22 · RDD2022 - The multi-national Road Damage Dataset released through CRDDC'2022

**B · Hold · 45/100 · 60% coverage · 45–86 provisional**  
Deeksha Arya, Hiroya Maeda, Yoshihide Sekimoto, Hiroshi Omata, Sanjay Kumar Ghosh, Durga Toshniwal, Madhavendra Sharma, Van Vung Pham, Jingtao Zhong, Muneer Al-Hammadi, Mamoona Birkhez Shami, Du Nguyen, Hanglin Cheng, Jing Zhang, Alex Klein-Paste, Helge Mork, Frank Lindseth, Toshikazu Seto, Alexander Mraz, Takehiro Kashiyama (2022), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 47,420, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances 6,544, reported negatives UNKNOWN. Only train boxes
- VOC XML · D40 pothole, D00 longitudinal, D10 transverse, D20 alligator. Challenge boxes with private test labels.
- India, Japan, Czechia, Norway, USA, China · variable · Road vehicle, motorcycle and drone, inherited Indian roads and highways · Daylight subset, variable light.
- Research described, Figshare license null · HEAD 403 landing or unavailable. No pixel review.
- **Assessment** — Strong international alternative once file access and grant scope resolve. 55,007 training objects across the four classes. Shared Indian pool with RDD20. ORDDC 2024 points here.

[Author record](https://api.figshare.com/v2/articles/21431547) · [Paper](https://arxiv.org/pdf/2209.08538) · [Author record](https://github.com/sekilab/RoadDamageDetector) · [Challenge](https://orddc2024.sekilab.global/data/)

## RDD18 · RDD2018

**H · Reject · 31/100 · 62.5% coverage · 31–71 provisional**  
Maeda et al. (2018), version v1. HIGH CONFIDENCE for descriptive claims.

- Reported images 9,053, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- VOC XML · D00 D01 D10 D11 D20 D40 D43 D44. Expert input, legacy eight-class annotations.
- Japan · 600x600 · Vehicle smartphone, seven municipalities · Varied illumination.
- CC BY-SA 4.0 images · HEAD 403 landing or unavailable. No pixel review.
- **Assessment** — 15,435 all-class boxes. 409 D40 entries in the later comparison, including ambiguous non-pothole distress. Superseded and file HEAD denied.

[Author record](https://github.com/sekilab/RoadDamageDetector) · [Paper](https://arxiv.org/pdf/1801.09454) · [Paper](https://arxiv.org/pdf/2209.08538)

## RDD19 · RDD2019

**G · Reject · 15/100 · 47.5% coverage · 15–76 provisional**  
Maeda et al. (2019), version 2019. MODERATE CONFIDENCE for descriptive claims.

- Reported images 13,133, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 13135 in 2008.13101 vs 13133 in 2209.08538
- Boxes · D40 mixed legacy, cracks and markings. Corrections plus GAN augmentation.
- Japan · UNKNOWN · Same base as RDD18 · Inherited imagery.
- UNKNOWN · Source only, file unverified. No pixel review.
- **Assessment** — Mixed real and generated extension. Later paper reports 2,798 D40 entries. Earlier paper gives 13,135 images versus 13,133 in evolution chart. No independent tranche.

[Paper](https://arxiv.org/pdf/2209.08538) · [Paper](https://arxiv.org/pdf/2008.13101)

## IT · Road Damage Dataset: Potholes, Cracks and Manholes

**C · Supplement · 45/100 · 65% coverage · 45–75 provisional**  
Giordani, Enrico, Arcioni, Lorenzo, Gil-Martín, Manuel, Marini, Marco Raoul (2025), version 0.1.0. HIGH CONFIDENCE for descriptive claims.

- Reported images 2,009, independently enumerated files 2,009, reported positives UNKNOWN, target instances 1,261, reported negatives UNKNOWN. Paper totals, archive polygons
- YOLO TXT rectangular polygons in sample · 0 pothole, 1 crack, 2 manhole. Manual verified boxes per paper, sample has eight coordinate values.
- Italy, Rome area and Sacrofano · 640x360 · Moving GoPro HERO7 and stationary Galaxy A14, urban and rural · Dry and wet, night and heavy rain excluded.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. Observed sample, see 05.
- **Assessment** — Excellent manhole challenge. Source calls these YOLO, sampled rectangles require polygon handling. Verify others and paper to archive mapping before counting as boxes for training.

[Author record](https://zenodo.org/api/records/17834373) · [Paper](https://www.nature.com/articles/s41598-026-46679-4)

## BN · Bengkulu Nighttime Pothole Dataset

**A · Test · 43/100 · 63% coverage · 43–77 provisional**  
Bumbii12 (UNKNOWN), version 800cc335276bfe4ba6dc939d96ab01dad32ace24. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files 70, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. Image folder only, exclude map
- YOLO TXT · 0 pothole. Reference dimensions and physical IDs, normalized boxes sampled.
- Indonesia, Bengkulu · sample 3056x2883 · Front tripod at 1.45 m over one 2 km route · Real night, variable streetlights.
- CC BY 4.0 · Tree and HTTP 200 sample pair, no bulk test. Observed sample, see 05.
- **Assessment** — 70 image files and 70 labels excluding route map. Only 18 physical targets. Strong night stress test with stationary bias. Lock by pothole_id.

[Author record](https://github.com/Bumbii12/Bengkulu-Nighttime-Pothole-Dataset) · [Tree](https://api.github.com/repos/Bumbii12/Bengkulu-Nighttime-Pothole-Dataset/git/trees/main?recursive=1) · [License](https://raw.githubusercontent.com/Bumbii12/Bengkulu-Nighttime-Pothole-Dataset/main/LICENSE)

## COC · CoCG Road Condition - Detection Dataset (CoCGRCDD) 

**B · Test · 34/100 · 65% coverage · 34–68 provisional**  
Tomiło, Paweł (2024), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 2,110, independently enumerated files 2,110, reported positives UNKNOWN, target instances UNKNOWN, reported negatives 325. 
- COCO JSON · C01 C02 C03 cracks, C04 holes and erosion. CVAT frame boxes, additional flags.
- Poland · UNKNOWN · Grille-mounted Logitech Brio, road video · Shadows tagged.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — 325 reportedly defect-free frames. Shadows, paint, sand and manholes useful. Adjudicate larger erosion in C04. Keep whole drives separate.

[Author record](https://data.mendeley.com/datasets/snyyfknw56/1)

## PDD · UAV-PDD2023: A benchmark dataset for pavement distress detection based on UAV images

**B · Direct · 40/100 · 55% coverage · 40–82 provisional**  
HaoHui Yan, JunFei Zhang (2023), version record 8429208. HIGH CONFIDENCE for descriptive claims.

- Reported images 2,440, independently enumerated files 2,440, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- VOC XML · PH pothole, LC TC AC OC cracks, RP repair. Visual alignment check with overlaid boxes in study.
- China · 2592x1944 · UAV 30 m, highways and county roads · Two weather conditions reported.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — 11,158 objects across classes. Includes roads without distress. Stratify by flight and original tile. Keep top-down contribution limited.

[Author record](https://zenodo.org/api/records/8429208) · [Paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC10630617/)

## UAV · UAV Dataset for Automated Road Surface Degradation Detection in Real-World Conditions

**B · Hold · 39/100 · 55% coverage · 39–83 provisional**  
assila, walid; EL DHIMNI, Roa (2025), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 11,024, independently enumerated files 11,024, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- YOLO TXT · 2 Pothole, alligator, longitudinal, transverse, rutting, bleeding, raveling, stripping. Manual per record, stretched export, YAML read.
- UNKNOWN · 640x640 · Drone and ground, rural and urban · Various weather and illumination.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — Three empty labels. Generic stem collisions across partitions need image review. Export says no added augmentation, prior transformation history unknown.

[Author record](https://data.mendeley.com/datasets/c6f2b7mx9t/1)

## RDV · RoadDamageVision: Annotated Dataset of Road Damage Images

**B · Hold · 38/100 · 52.5% coverage · 38–85 provisional**  
Silva Zendron, Luis Augusto; Reis Quietinho Leithardt, Valderi (2026), version 3. MODERATE CONFIDENCE for descriptive claims.

- Reported images 4,845, independently enumerated files 4,845, reported positives UNKNOWN, target instances 3,566, reported negatives UNKNOWN. Paper record vs augmented ZIP
- COCO JSON · D40 pothole, D00 D10 D20 cracks, Repair, Block Crack. Manual source boxes and rotation augmentation.
- China and Spain · 640x640 stretched · Drone, urban to rural · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — 7,647 all-class objects reported, relation to augmented files unresolved. Export identifies crddc22_china_spain_uav. Possible RDD contamination. Distinguish 4,049 selected by UNI.

[Author record](https://data.mendeley.com/datasets/ypm4h4z25c/3)

## CRA · Comprehensive Dataset for Detecting Road Anomalies in Diverse Real-World Situations

**E · Hold · 29/100 · 53% coverage · 29–79 provisional**  
Sarfaraz Natha (2024), version record 13832363. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files 5,059, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. Image and label subtree only
- YOLO TXT · potholes, accident, vehicle fire, fighting, snatching. Boxes on image subset, video alignment UNKNOWN.
- Pakistan · UNKNOWN · Surveillance and mobile, stills and video · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — 5,059 JPEG candidates with labels, 11 extra result JPEGs excluded. 65 MP4 files including six in pothole directory. Isolate road subset and review privacy and repeated frames.

[Author record](https://zenodo.org/api/records/13832363)

## PV · Pothole Videos

**E · Supplement · 31/100 · 53% coverage · 31–75 provisional**  
Ihsan, Muhammad; Harjoko, Agus; Alfian Amrizal, Muhammad (2023), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Video masks · pothole. Manual After Effects masks.
- Indonesia, Hulu Sungai Tengah · 1080x1080 · Perpendicular road video · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — 619 clips at 48 frames imply 29,712 mask frames. Video splits 372, 124, 123. No evidence of that many different holes. Preserve full sequences and separate merged components.

[Author record](https://data.mendeley.com/datasets/5bwfg4v4cd/1)

## IS · RoadDefects-ISeg: A Dataset for Instance Segmentation of Road Surface Defects

**C · Hold · 28/100 · 37.5% coverage · 28–96 provisional**  
Aravalli, Sainath Chaithanya (2025), version record 17194814. HIGH CONFIDENCE for descriptive claims.

- Reported images 1,000, independently enumerated files 1,000, reported positives 250, target instances UNKNOWN, reported negatives UNKNOWN. 
- YOLO TXT polygons · crack, lane, pothole, speed breaker. Manually reannotated instance polygons.
- UNKNOWN · UNKNOWN · Multiple upstream collections · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — Useful speed breakers. Four groups of 250, cross-split filename warning, source credits and academic-only wording must be reconciled with CC badge.

[Author record](https://zenodo.org/api/records/17194814)

## POZ · UAV-based imagery for road damage detection

**H · Supplement · 32/100 · 55% coverage · 32–76 provisional**  
Taisner, Witold (2024), version 1.0. HIGH CONFIDENCE for descriptive claims.

- Reported images 99, independently enumerated files 99, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- YOLO TXT + VOC XML · UAPD taxonomy, pothole presence unconfirmed. Manual boxes on tiles.
- Poland, Poznan · 512x512 · UAV 70 m, three road mosaics · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — 99 TXT but only 16 XML entries. Treat as conditional box supplement, never fill absent XML as negatives. Three source mosaics define groups.

[Author record](https://zenodo.org/api/records/11473582)

## sy · HighRPD

**B · Hold · 28/100 · 45% coverage · 28–86 provisional**  
He, Jin; Gong, Liting; Xu, Chuan; Wang, Pin; Zhang, Yiyong; Zheng, Ou; Su, Guanghe; Yang, Yufeng; Hu, Jialin; Sun, Yuchen (2024), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 11,696, independently enumerated files 11,696, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- YOLO TXT · 2 pit, 0 line, 1 block. Labelbox and DarkLabel.
- UNKNOWN · 640x640 · Drone · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match + HTTP 206 ZIP index. No pixel review.
- **Assessment** — 1,412 pit annotations. Ontology requires inspection before mapping pit to pothole. Aerial perspective limits transfer.

[Author record](https://data.mendeley.com/datasets/sywswj7djj/1)

## SPR · SPRDD

**F · Supplement · 19/100 · 75% coverage · 19–45 provisional**  
Li, Lecheng, Liu, Guoxi, Huang, Bi, Yang, Jing, Dai, Fei (2026), version v1. HIGH CONFIDENCE for descriptive claims.

- Reported images 3,500, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- VOC XML + YOLO TXT + COCO JSON · strip patch, marking, stain, shadow, crack. Labels for confounders only.
- China, Yunnan · UNKNOWN · Top-down asphalt highway inspection · Shadows, water stains.
- CC BY 4.0 · HEAD 200 binary and size match. No pixel review.
- **Assessment** — 2,777 patch and 1,866 distractor annotations. Screen all patches for cavities. Select one export only.

[Author record](https://zenodo.org/api/records/22094315)

## SSV · StreetSurfaceVis: a dataset of street-level imagery with annotations of road surface type and quality

**D · Supplement · 16/100 · 65% coverage · 16–52 provisional**  
Kapp, Alexandra, Hoffmann, Edith, Weigmann, Esther, Mihaljevic, Helena (2024), version V1.0. HIGH CONFIDENCE for descriptive claims.

- Reported images 9,122, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- CSV · surface type and quality. Image categories.
- Germany · multiple variants · Street level · UNKNOWN.
- CC BY-SA 4.0 · HEAD 200 binary and size match. No pixel review.
- **Assessment** — Gravel and texture screening pool. Four image sizes must remain together. No confirmed clean set.

[Author record](https://zenodo.org/api/records/11449977)

## SUD · SUD-ROAD: A high-resolution LiDAR road inspection dataset

**H · Reject · 17/100 · 55% coverage · 17–63 provisional**  
Qiu, Zhouyan, Ghasemlou, Arshia, Martínez-Sánchez, Joaquín, Arias, Pedro (2026), version 1.0. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- LAS · road, lines, markings, manholes, drains, cracks, patches. Manual CloudCompare.
- Santiago · UNKNOWN · Mobile Riegl LiDAR · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match. No pixel review.
- **Assessment** — Useful nuisance taxonomy only. Point cloud lacks verified RGB image pairs.

[Author record](https://zenodo.org/api/records/23528547)

## NP · Normal-Pothole-dataset

**D · Supplement · 13/100 · 47.5% coverage · 13–75 provisional**  
Neha Tanwar (2024), version 1.0. HIGH CONFIDENCE for descriptive claims.

- Reported images 5,000, independently enumerated files UNKNOWN, reported positives 2,500, target instances UNKNOWN, reported negatives 2,500. 
- Classification · normal, pothole. Folder classes.
- UNKNOWN · UNKNOWN · UNKNOWN · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match. No pixel review.
- **Assessment** — Normal group of 2,500 needs full review. Origin and possible web duplication unresolved. No boxes established.

[Author record](https://zenodo.org/api/records/13334878)

## G7 · PavementDamagesG-7

**H · Reject · 14/100 · 53% coverage · 14–64 provisional**  
Tello, Lizeth; Thomson, Peter; Marulanda, Johannio; Sandoval, Eimar ; Bassier, Maarten (2025), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Segmentation or classification · flexible pavement damage. Target ontology UNKNOWN.
- UNKNOWN · UNKNOWN · Flexible pavement · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match. No pixel review.
- **Assessment** — No explicit pothole count or verified class mapping in record. No quantity credit.

[Author record](https://data.mendeley.com/datasets/yb65trwbd8/1)

## IND · Dataset on Road and Traffic Obstacles

**D · Supplement · 19/100 · 65% coverage · 19–57 provisional**  
PATIL, Kailas; Thite, Sandip; Shinde, Tanishk; Dardige, Rohit ; Mane, Pranit (2024), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 38,295, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Classification · road, road obstacle, traffic, signs, vehicle and other classes. Image categories.
- India · UNKNOWN · Mixed traffic · UNKNOWN.
- CC BY 4.0 · HEAD 200 binary and size match. No pixel review.
- **Assessment** — Indian traffic context only. Size and link refer to Random.zip only. Search by road relevance and review visible surface before using.

[Author record](https://data.mendeley.com/datasets/jr3yv3wfhx/1)

## QR · Urban Civic Issues Image Dataset: Potholes and Garbage (QR4Change)

**D · Supplement · 27/100 · 70% coverage · 27–65 provisional**  
Maske, Yash; Jakate, Shubhankar ; Thakare, Chandrakant; Lokhande, Sakshi (2025), version 2. HIGH CONFIDENCE for descriptive claims.

- Reported images 2,966, independently enumerated files UNKNOWN, reported positives 1,004, target instances UNKNOWN, reported negatives 1,962. Only road subset
- Classification · pothole, plain road. Binary image labels.
- India, Pune plus external sources · UNKNOWN · On-site and internet images · UNKNOWN.
- CC BY 4.0 · Source only, file unverified. No pixel review.
- **Assessment** — 1,962 reported plain roads. Excludes separate 1,971 garbage images. Trace each contributor and screen duplicates before local annotation.

[Author record](https://data.mendeley.com/datasets/zndzygc3p3/2)

## BP · Bandung Pothole Image Dataset (BPID)

**H · Hold · 33/100 · 59.5% coverage · 33–81 provisional**  
Jamaludin, Sabdaul Ulum (2026), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 50, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. No count of empty labels
- Annotated, geometry UNKNOWN · pothole. Author describes annotation.
- Indonesia, Bandung · UNKNOWN · City asphalt, glare, tree shadows · Real night, artificial illumination, wet, puddles and sun.
- CC BY 4.0 · Source only, file unverified. No pixel review.
- **Assessment** — Rare paired conditions. Require label format and accessible files. Treat as external challenge only after inspection.

[Author record](https://data.mendeley.com/datasets/rgymy6dwdd/1)

## MOR · Moroccan Road Damages Dataset

**H · Hold · 27/100 · 57.5% coverage · 27–81 provisional**  
Lamchoudi, Soufiane (2024), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images 77, independently enumerated files UNKNOWN, reported positives 77, target instances UNKNOWN, reported negatives UNKNOWN. 
- Annotated, geometry UNKNOWN · pothole. Author reports annotations.
- Morocco · UNKNOWN · Multiple roads · UNKNOWN.
- CC BY 4.0 · Source only, file unverified. No pixel review.
- **Assessment** — Small independent lead, 54 train, 8 validation, 15 test. No box schema established.

[Author record](https://data.mendeley.com/datasets/cvpyh24mhk/1)

## NR · N-RDD2024:Road damage and defects

**B · Hold · 13/100 · 22% coverage · 13–99 provisional**  
KAYA, Ömer; Çodur, Muhammed Yasin (2024), version 5. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. v5 only
- Object labels · D40 pothole, D00 D10 D20 D30 D50 D60 D70 D80 D90. Reannotation.
- RDD2022 lineage · UNKNOWN · Edited RDD classes · UNKNOWN.
- CC BY 4.0 · Source only, file unverified. No pixel review.
- **Assessment** — Ten types including covers, patches and faded paint. Confirm file intersection and parent permissions before use. Never independent of RDD by default.

[Author record](https://data.mendeley.com/datasets/27c8pwsd6v/5)

## CAM · CAMBER Dataset – Road Survey Video #1

**E · Hold · 18/100 · 39.5% coverage · 18–86 provisional**  
root (2026), version 1.0. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- MP4 and predicted CSV · pothole, manhole, speed breaker. Automatic YOLO detections.
- UNKNOWN · UNKNOWN · Forward mobile road survey with GPS · UNKNOWN.
- CC BY 4.0 · Text metadata only in record. No pixel review.
- **Assessment** — 10.90 km survey. Only metadata text visible in inspected file list. Predictions need human adjudication, GPS protection and footage access.

[Author record](https://zenodo.org/api/records/18704114)

## SCO · Roadway Obstacle Detection for Electric Scooters

**B · Hold · 23/100 · 42.5% coverage · 23–86 provisional**  
Zheng, Zeyang (2024), version record 14583718. HIGH CONFIDENCE for descriptive claims.

- Reported images 3,427, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances 1,069, reported negatives UNKNOWN. 
- Boxes · potholes, covers, cracks, cones, branches, domes. Class box statistics.
- UNKNOWN · UNKNOWN · E-scooter context · UNKNOWN.
- CC BY 4.0 · No files in API response. No pixel review.
- **Assessment** — 8,864 boxes overall. Useful contrast with covers and debris. No files listed in inspected record.

[Author record](https://zenodo.org/api/records/14583718)

## GIS · An AI and GIS-Based Framework for Pothole Severity Assessment, Repair Priority Ranking, and Cost Prediction

**H · Reject · 3/100 · 27.5% coverage · 3–80 provisional**  
Vaishnavi Ghogare, Ashwini Bhavar, Rohan Shelke (2026), version record 22647917. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- UNKNOWN · pothole. Paper only.
- UNKNOWN · UNKNOWN · UNKNOWN · UNKNOWN.
- CC BY 4.0 paper only · Paper PDF only. No pixel review.
- **Assessment** — Record lists a paper PDF, no usable public image archive verified.

[Author record](https://zenodo.org/api/records/22647917)

## P600 · Pothole-600

**C · Hold · 15/100 · 35.5% coverage · 15–86 provisional**  
Fan et al. (UNKNOWN), version UNKNOWN. MODERATE CONFIDENCE for descriptive claims.

- Reported images 600, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. Count from independent package
- Stereo and disparity, segmentation · pothole. Disparity processing.
- UNKNOWN · UNKNOWN · ZED stereo · UNKNOWN.
- UNKNOWN · HEAD 200 landing or unavailable. No pixel review.
- **Assessment** — Specialist geometry resource. Confirm masks, count of distinct scenes and reuse terms. Name alone does not establish image count.

[Author record](https://sites.google.com/view/pothole-600/dataset) · [Derivative record](https://github.com/large-road-damage-datalake/pothole600-segmentation)

## UDT · UDTIRI pothole benchmark

**C · Hold · 22/100 · 45.5% coverage · 22–81 provisional**  
Guo et al. (2023), version UNKNOWN. HIGH CONFIDENCE for descriptive claims.

- Reported images 1,000, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances 1,462, reported negatives UNKNOWN. Mask instances, no box credit
- Instance and pixel masks · pothole. Published benchmark annotations.
- UNKNOWN · UNKNOWN · Real scenes · Lighting and weather vary.
- UNKNOWN · Source only, file unverified. No pixel review.
- **Assessment** — 600, 100, 300 images and 885, 151, 426 objects respectively from paper figure. Verify hidden labels and access terms before conversion.

[Paper](https://arxiv.org/abs/2304.08842) · [Paper copy](https://www.researchgate.net/publication/377204267_UDTIRI_An_Online_Open-Source_Intelligent_Road_Inspection_Benchmark_Suite)

## UAPD · UAV Asphalt Pavement Distress Dataset

**B · Hold · 19/100 · 40% coverage · 19–86 provisional**  
Zhu et al. (2022), version UNKNOWN. HIGH CONFIDENCE for descriptive claims.

- Reported images 3,151, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Detection and segmentation · four crack classes, pothole, repair. Detection study.
- UNKNOWN · UNKNOWN · UAV pavement · UNKNOWN.
- Public use statement · HEAD 200 landing or unavailable. No pixel review.
- **Assessment** — Public-use statement lacks detailed grant. Verify actual format and relationship with later aerial collections.

[Author record](https://github.com/tantantetetao/UAPD-Pavement-Distress-Dataset) · [Paper citation only](https://doi.org/10.1016/j.autcon.2021.103991)

## NPD · Nighttime Pothole Dataset

**A · Hold · 27/100 · 47.5% coverage · 27–86 provisional**  
Ling et al. (2024), version UNKNOWN. HIGH CONFIDENCE for descriptive claims.

- Reported images 3,831, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Detection · pothole. Benchmark paper.
- UNKNOWN · UNKNOWN · Independent night collection · Real night.
- Research and noncommercial only · HEAD 404 landing or unavailable. No pixel review.
- **Assessment** — Strong low-light lead. Author Drive link failed HEAD. Training counts and rights beyond noncommercial research remain unresolved.

[Author record](https://github.com/hhaozhang/NPD) · [Paper](https://www.mdpi.com/2079-9292/13/19/3790)

## GAP · German Asphalt Pavement Distress Dataset

**B · Hold · 35/100 · 52.5% coverage · 35–75 provisional**  
TU Ilmenau (2019), version v2. HIGH CONFIDENCE for descriptive claims.

- Reported images 2,468, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Boxes · crack, pothole, two patch types, open joint. Multiple trained operators, minimal box overlap.
- Germany · 1920x1080 grayscale · Pavement inspection · UNKNOWN.
- Academic login · Source only, file unverified. No pixel review.
- **Assessment** — Academic login. 1,417 train, 51 validation, 500 validation-test and 500 test. Avoid confusing crops with source photos.

[Author record](https://www.tu-ilmenau.de/neurob/data-sets-code/german-asphalt-pavement-distress-dataset-gaps)

## PB · PaveBench

**B · Hold · 27/100 · 62.5% coverage · 27–67 provisional**  
muqinglinq (UNKNOWN), version UNKNOWN. HIGH CONFIDENCE for descriptive claims.

- Reported images 20,124, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Detection JSON and masks · linear and alligator crack, patch, pothole, negatives. Hierarchical multi-task labels.
- China, Liaoning · 512x512 · Highway line-scan, overhead · Shadows.
- CC BY-NC-SA 4.0 · Source only, file unverified. No pixel review.
- **Assessment** — Use only visual subset, avoid counting task rows and questions. Stains, markings and shadows. Noncommercial share-alike restrictions and file-level access pending.

[Author record](https://huggingface.co/datasets/muqinglinq/PaveBench)

## GEN · genova-road-damage

**E · Reject · 25/100 · 50% coverage · 25–76 provisional**  
STAM (UNKNOWN), version v0.2. HIGH CONFIDENCE for descriptive claims.

- Reported images 2,682, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances 38, reported negatives UNKNOWN. 
- Frame boxes · D40, cracks, manholes, patches. Machine box proposals and model review.
- Italy, Genoa · 1920x1080 · Two third-party videos · UNKNOWN.
- CC BY 4.0 labels only · Source only, file unverified. No pixel review.
- **Assessment** — Uploader reports incomplete train review. Images lack a declared open license. Do not inherit annotation license for video frames.

[Author record](https://huggingface.co/datasets/STAM/genova-road-damage)

## HRP · hrp4k-yolo

**H · Reject · 44/100 · 72.5% coverage · 44–72 provisional**  
ashmeera (UNKNOWN), version H4 v1.01 export. MODERATE CONFIDENCE for descriptive claims.

- Reported images 6,003, independently enumerated files UNKNOWN, reported positives 4,003, target instances 7,217, reported negatives 2,000. 
- YOLO TXT · 0 pothole. Reformatted H4 with clipping.
- China, Zhejiang · 3840x2160 · Same captures as H4 · Daylight.
- CC BY 4.0 · Source only, file unverified. No pixel review.
- **Assessment** — Exact lineage. Edge clipping changes boxes. Acquire original v1.01 instead. Never count twice.

[Platform record](https://huggingface.co/datasets/ashmeera/hrp4k-yolo)

## UNI · Unified Road Defect Dataset

**H · Reject · 38/100 · 50% coverage · 38–91 provisional**  
TamAko783 (UNKNOWN), version UNKNOWN. MODERATE CONFIDENCE for descriptive claims.

- Reported images 30,186, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances 12,784, reported negatives UNKNOWN. 
- YOLO TXT · 3 pothole, 0 1 2 cracks. Merged RDD22, PDD and RDV.
- RDD countries and Spain · UNKNOWN · Ground and aerial · UNKNOWN.
- Mixed source · Source only, file unverified. No pixel review.
- **Assessment** — 23,767 plus 2,370 plus 4,049 selected images. Viewer row estimate is a different unit. Parent licensing and split leakage block pooling.

[Platform record](https://huggingface.co/datasets/TamAko783/Unified_Road_Defect_Dataset)

## KA · Pothole Detection Dataset

**D · Reject · 7/100 · 35% coverage · 7–76 provisional**  
Atulya Kumar (2019), version 4. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Classification · normal, pothole. Folder labels.
- UNKNOWN · UNKNOWN · Internet collection · UNKNOWN.
- CC0: Public Domain · Source only, file unverified. No pixel review.
- **Assessment** — Scraped origin prevents assuming CC0 clears rights. Review each normal example before use.

[Platform record](https://www.kaggle.com/api/v1/datasets/view/atulyakumar98/pothole-detection-dataset)

## KS · Pothole Image Data-Set

**F · Reject · 6/100 · 33% coverage · 6–77 provisional**  
Sachin Patel (2019), version 2. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Image pool · pothole. No boxes established.
- UNKNOWN · UNKNOWN · Search-engine images · UNKNOWN.
- CC0: Public Domain · Source only, file unverified. No pixel review.
- **Assessment** — 600+ JPEGs reported. Uploader warns about noise and duplicates. Retain lower-bound wording only.

[Platform record](https://www.kaggle.com/api/v1/datasets/view/sachinpatel21/pothole-image-dataset)

## KX · Annotated Potholes Image Dataset

**A · Hold · 17/100 · 23% coverage · 17–99 provisional**  
Atikur Rahman Chitholian (2020), version 1. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- XML · pothole. Object XML and splits JSON.
- UNKNOWN · UNKNOWN · UNKNOWN · UNKNOWN.
- Database: Open Database, Contents: Database Contents · Source only, file unverified. No pixel review.
- **Assessment** — 80/20 split reported. Size bins refer to resized images. Check image rights separately from database terms. No verified linkage to similarly named Roboflow release.

[Platform record](https://www.kaggle.com/api/v1/datasets/view/chitholian/annotated-potholes-dataset) · [License](https://opendatacommons.org/licenses/odbl/1-0/)

## RF1 · BMC

**H · Reject · 11/100 · 22% coverage · 11–99 provisional**  
Pothole Project (2024), version project snapshot. MODERATE CONFIDENCE for descriptive claims.

- Reported images 9,641, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Object detection · 32 categories including several pothole variants. Roboflow project.
- UNKNOWN · UNKNOWN · UNKNOWN · UNKNOWN.
- CC BY 4.0 · Indexed page only. No pixel review.
- **Assessment** — Project count spans versions. Missing and corrected class names create material semantic ambiguity. Do not infer city from BMC.

[Indexed project page](https://universe.roboflow.com/pothole-project-pfnji/bmc-z3tjq)

## RF2 · All Pothole

**H · Reject · 10/100 · 20% coverage · 10–100 provisional**  
PotholesData (UNKNOWN), version project snapshot. MODERATE CONFIDENCE for descriptive claims.

- Reported images 413, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Object detection · potholes and rain-like labels. Roboflow project.
- UNKNOWN · UNKNOWN · UNKNOWN · UNKNOWN.
- CC BY 4.0 · Indexed page only. No pixel review.
- **Assessment** — Mixed class strings and absent provenance. Real rain and positive counts unconfirmed.

[Indexed project page](https://universe.roboflow.com/potholesdata/all-pothole)

## RI · Indian potholes

**A · Hold · 10/100 · 20% coverage · 10–100 provisional**  
Project (UNKNOWN), version 1. MODERATE CONFIDENCE for descriptive claims.

- Reported images 174, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Object detection · Potholes. Roboflow project.
- India by title only · UNKNOWN · UNKNOWN · UNKNOWN.
- CC BY 4.0 · Indexed page only. No pixel review.
- **Assessment** — One class. Site and capture origin unverified. Audit rights and check RDD overlap before any use.

[Indexed project page](https://universe.roboflow.com/project-iqlva/indian-potholes)

## RN · Night Pothole

**H · Hold · 8/100 · 17.5% coverage · 8–100 provisional**  
PotholesData (UNKNOWN), version 1. MODERATE CONFIDENCE for descriptive claims.

- Reported images 264, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Object detection · rain-like labels. Roboflow project.
- UNKNOWN · UNKNOWN · UNKNOWN · UNKNOWN.
- UNKNOWN · Indexed page only. No pixel review.
- **Assessment** — Night name and tags alone cannot establish genuine low light. Same uploader as RF2.

[Indexed project page](https://universe.roboflow.com/potholesdata/night-pothole)

## IRD · Indian Road Damage & Infrastructure Dataset

**D · Supplement · 22/100 · 72.5% coverage · 22–58 provisional**  
ahs695 (UNKNOWN), version 98b12608720a2903878176598a3c94cf4d5561b6. MODERATE CONFIDENCE for descriptive claims.

- Reported images 1,200, independently enumerated files 1,049, reported positives 200, target instances UNKNOWN, reported negatives UNKNOWN. Readme counts vs 1049 available files
- CSV and folders · potholes, cracks, open manholes, waterlogging, broken edges, construction. Image-level classes.
- India · UNKNOWN · Road infrastructure · UNKNOWN.
- CC BY 4.0 · Tree only, count mismatch. No pixel review.
- **Assessment** — Tree shows 1,049 files vs 1,200 declared. Pothole folder has 200. Verify source rights and exclude waterlogged scenes with uncertain cavities from negatives.

[Author record](https://github.com/ahs695/Indian-Road-Damage-Infrastructure-Dataset) · [Tree](https://api.github.com/repos/ahs695/Indian-Road-Damage-Infrastructure-Dataset/git/trees/main?recursive=1) · [License](https://raw.githubusercontent.com/ahs695/Indian-Road-Damage-Infrastructure-Dataset/main/LICENSE)

## IDD · India Driving Dataset

**F · Supplement · 17/100 · 57.5% coverage · 17–62 provisional**  
Varma et al. (2018), version original paper. HIGH CONFIDENCE for descriptive claims.

- Reported images 10,004, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Scene segmentation · 34 semantic classes, pothole target unverified. Fine scene labels.
- India · UNKNOWN · 182 drives in unstructured traffic · UNKNOWN.
- UNKNOWN · Source only, file unverified. No pixel review.
- **Assessment** — Context and traffic evaluation pool only. Reannotate for target task under confirmed access terms.

[Paper](https://arxiv.org/abs/1811.10200)

## IW · iWatchRoadv2 frames

**H · Hold · 22/100 · 52.5% coverage · 22–78 provisional**  
Sahoo et al. (2025), version v2 paper. HIGH CONFIDENCE for descriptive claims.

- Reported images UNKNOWN, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Detection frames · pothole. Self-annotation.
- India · UNKNOWN · Dashcam · Mixed lighting and weather.
- UNKNOWN · Source only, file unverified. No pixel review.
- **Assessment** — Paper reports over 7,000 frames. Public training release, physical target count and coordinate privacy unresolved.

[Paper](https://arxiv.org/abs/2510.16375) · [Project](https://github.com/smlab-niser/iWatchRoad)

## TD · Top Down Road Damage Detection Dataset

**H · Hold · 11/100 · 34.5% coverage · 11–87 provisional**  
Xiao et al. (2025), version paper. HIGH CONFIDENCE for descriptive claims.

- Reported images 7,088, independently enumerated files UNKNOWN, reported positives UNKNOWN, target instances UNKNOWN, reported negatives UNKNOWN. 
- Detection · cracks, potholes, patches. Benchmark.
- UNKNOWN · UNKNOWN · Overhead · UNKNOWN.
- UNKNOWN · Source only, file unverified. No pixel review.
- **Assessment** — 12,882 instances overall. Abstract promises a sample, full release not established.

[Paper](https://arxiv.org/abs/2501.14302)
