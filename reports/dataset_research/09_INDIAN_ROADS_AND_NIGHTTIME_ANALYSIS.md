# Deployment gaps and difficult negatives

## India first

[The acquisition study](https://arxiv.org/pdf/2008.13101) covers Delhi, Gurugram and parts of Haryana, including national and other highways and non-metropolitan plains. [RDD20](https://pmc.ncbi.nlm.nih.gov/articles/PMC8166755/) used vehicle phones in daylight, with Indian 720×720 frames at one-second intervals. The public manifest enumerates 9,665 Indian JPEGs but only 7,706 training XMLs. The remainder cannot supply clean negatives. [RDD22 figures](https://arxiv.org/pdf/2209.08538) show 3,187 Indian D40 instances. These data anchor the academic proposal.

Generalization is a hypothesis. Zhejiang urban and rural approaches in [H4](https://www.nature.com/articles/s41597-026-07317-w) provide small targets, 5,269 asphalt and 734 concrete views. Kent water cavities add appearance variety. Neither establishes robustness in Indian mixed traffic, informal road edges, patched lanes, unpaved rural roads, mountains, southern or coastal regions or monsoon flooding. Aerial and fixed-camera viewpoints should be tested separately. Different mounting heights change scale and visibility.

[QR](https://data.mendeley.com/datasets/zndzygc3p3/2) mixes Pune surveys and third-party imagery. [IRD](https://github.com/ahs695/Indian-Road-Damage-Infrastructure-Dataset) includes folders for waterlogging and construction, with missing files relative to documentation. [IDD](https://arxiv.org/abs/1811.10200) contributes traffic context. None is verified as a ready independent Indian pothole-box test. [iWatchRoadv2](https://arxiv.org/abs/2510.16375) is a promising Indian dashcam lead, with no verified public imagery grant here.

## Actual night and wet evidence

|Source|Evidence|Remaining risk|
|---|---|---|
|[WET](https://pmc.ncbi.nlm.nih.gov/articles/PMC10197008/)|Authors report real days and nights including rain. Two wet examples inspected. Single pothole class.|Number of night positives UNKNOWN. Wet examples include close static shots. No moving headlight guarantee.|
|[BN](https://github.com/Bumbii12/Bengkulu-Nighttime-Pothole-Dataset)|Genuine night test, three target boxes observed in one image.|Only 18 physical holes, one route and tripod capture.|
|[BP](https://data.mendeley.com/datasets/rgymy6dwdd/1)|Author describes daylight glare, wet holes, shadows and streetlight or headlight visibility in 50 annotated photos.|Geometry and condition counts UNKNOWN.|
|[NPD](https://github.com/hhaozhang/NPD)|[Study](https://www.mdpi.com/2079-9292/13/19/3790) reports 3,831 real night images.|Noncommercial, file access unresolved, no verified positive-image breakdown.|
|[IT](https://www.nature.com/articles/s41598-026-46679-4)|Wet and dry, strong occlusion, night and heavy rainfall excluded.|Useful for wet roads, unsuitable as a night test.|
|RN, RF2 and generic claims|Names, tags or mixed lighting only.|Cannot distinguish genuine darkness from transforms.|

No verified volume supports Indian night, fog, glare through a wet windscreen, high-speed blur, heavy monsoon rain or occluded small holes. Darkened daytime images cannot reproduce moving shadows, headlight cutoff, specular reflection and sensor noise. Flag synthetic or adjusted views separately and keep all variants within a single development group.

## Hard negatives

**Independently confirmed clean count UNKNOWN.** H4 has 2,000 intentional negatives corroborated by empty TXT, COC reports 325 defect-free frames. These are the strongest pools. RDD20 and PDD describe intact scenes with unspecified counts. Blank labels alone never establish absence.

|Confounder|Where to screen by ID|Rule|
|---|---|---|
|Normal asphalt, concrete, repaired cavities, three crack directions|H4, RDD20, PDD, NR|Inspect transitions from cracking to open cavities. A repaired depression with an open edge can still be positive.|
|Manholes, drains, covers and road seams|IT, COC, IRD, GEN if rights resolved|Audit rim failures separately. Exclude open manholes from pothole positives and flag as distinct hazards.|
|Line paint, patches, shadows, water stains|SPR, PB, COC|Retain actual nuisance tags. SPR has no exhaustive pothole target annotation.|
|Speed breakers and repairs|IS, IRD, CAM if video released|Human review required. Do not treat predictions as truth.|
|Puddles or water-filled holes|WET, BP, IRD|A puddle with no depth evidence is uncertain. Presume neither positive nor negative without corroboration.|
|Gravel, rough texture, uneven roads, leaves|SSV, COC, Indian traffic pools|Verify resolution, surface and entire visible road. Oil-specific evidence is UNKNOWN. A stain is not necessarily oil.|

Verify licenses, inspect the entire image twice and separate confirmed intact, positive and indeterminate examples. Maintain tested sources outside training. For any later collection require lawful access, minimization, face and plate protection, limited retention and protected location metadata. Avoid identifiable footage or publication of sensitive routes. No collection was conducted.
