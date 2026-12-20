# Official Architecture Verification & Compatibility Matrix

All six candidates verified against primary official repositories/documentation on 2026-12-20.

| ID | Model | Official Repo / API | Pretrained Checkpoint | Format | Native Res | Code License | Weights License | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EXP-001 | YOLO11n | `ultralytics` (`YOLO`) | `yolo11n.pt` | YOLO | 640+ | AGPL-3.0 / Ent. | AGPL-3.0 / Ent. | VERIFIED |
| EXP-002 | YOLO11x | `ultralytics` (`YOLO`) | `yolo11x.pt` | YOLO | 640/960/1280 | AGPL-3.0 / Ent. | AGPL-3.0 / Ent. | VERIFIED |
| EXP-003 | YOLO26x | `ultralytics` (`YOLO`, dual-head E2E) | `yolo26x.pt` | YOLO | 640/960/1280 | AGPL-3.0 / Ent. | AGPL-3.0 / Ent. | VERIFIED |
| EXP-004 | RF-DETR Large | `roboflow/rf-detr` (`RFDETRLarge`) | auto official | RF-DETR COCO | 704 (p=16) | Apache 2.0 | Apache 2.0 | VERIFIED |
| EXP-005 | D-FINE Large | `Peterande/D-FINE` (`train.py`) | Obj365->COCO release | COCO | 640+ | Apache 2.0 | Apache 2.0 | VERIFIED |
| EXP-006 | RF-DETR 2XL | `roboflow/rf-detr[plus]` (`RFDETR2XLarge`) | auto official plus | RF-DETR COCO | 880 (p=16) | Apache 2.0 / PML 1.0 | **PML 1.0** | VERIFIED (compute/license note) |

- **Tesla T4 (`sm_75`) note:** Lacks native BF16 Tensor Core acceleration — use **FP16** mixed precision dynamically.
- **RF-DETR 2XL licensing note:** PML 1.0 covers Roboflow deployment natively; commercial self-hosting requires a Roboflow Enterprise add-on. VRAM demands are high on 14.56 GiB T4 (prefer A100/L4 if OOM at batch_size=1).
- **D-FINE checkpoint note:** Download exact official release asset (e.g. `dfine_l_obj2coco.pth`) from `https://github.com/Peterande/D-FINE/releases` into Drive `/pretrained/` inside Colab before running EXP-005.
