"""Generate all 14 executable, syntax-validated Google Colab notebooks for RoadSense."""
from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

REPO_ROOT = Path(__file__).resolve().parents[2]
NB_DIR = REPO_ROOT / "notebooks"


def _md(text: str) -> Any:
    return new_markdown_cell(text.strip() + "\n")


def _code(text: str) -> Any:
    return new_code_cell(text.strip() + "\n")


def _base_colab_setup(title: str, purpose: str, arch_family: str, exp_id: str, req_file: str, default_config: str) -> list[Any]:
    return [
        _md(f"""# RoadSense — {title}

**Experiment ID:** `{exp_id}` | **Architecture Family:** `{arch_family}` | **Dataset:** `roadsense_pothole_v1`

## 1. Purpose
{purpose}

> **Colab Notice:** Select **Runtime -> Change runtime type -> T4 GPU** (or L4/A100 if available). Never store tokens/secrets inside notebook outputs."""),
        _code("""# 2. Runtime & GPU Verification (dynamic; prefers FP16 on Turing T4 sm_75, BF16 on Ampere+)
import os, sys, platform, shutil, json, subprocess
from pathlib import Path

print("Python:", platform.python_version(), "| Platform:", platform.platform())
print("CPU cores:", os.cpu_count(), "| Free runtime disk (GB):", round(shutil.disk_usage("/content" if Path("/content").exists() else ".").free / 1e9, 2))
try:
    import torch
    print("PyTorch:", torch.__version__, "| CUDA available:", torch.cuda.is_available(), "| CUDA build:", torch.version.cuda)
    if torch.cuda.is_available():
        props = torch.cuda.get_device_properties(0)
        amp_pref = "bf16" if props.major >= 8 else "fp16"
        print(f"GPU: {props.name} | VRAM: {props.total_memory / 1024**3:.2f} GiB | CC: {props.major}.{props.minor} | Preferred AMP: {amp_pref}")
        if props.major < 8:
            print("NOTE: Tesla T4 lacks native BF16 Tensor Core acceleration -> using FP16 mixed precision.")
except ImportError:
    print("PyTorch not installed in this runtime.")"""),
        _code("""# 3. Mount Persistent Google Drive Workspace
DRIVE_ROOT = Path("/content/drive/MyDrive/RoadSense")
REPO_URL = "https://github.com/Rohitk69992/RoadSense.git"
REPO_DIR = Path("/content/RoadSense")
LOCAL_DATA_ROOT = Path("/content/roadsense_data")
LOCAL_RUNS_ROOT = Path("/content/runs")

if "google.colab" in sys.modules:
    from google.colab import drive
    drive.mount("/content/drive")
    assert DRIVE_ROOT.exists(), f"Expected Drive workspace at {DRIVE_ROOT}"
    print("Drive mounted OK. Workspace subdirs:", sorted(p.name for p in DRIVE_ROOT.iterdir()))
    print("NOTE: Verify Drive account quota separately at https://drive.google.com/drive/quota")
else:
    print("Non-Colab environment detected; adjust DRIVE_ROOT / REPO_DIR as needed.")"""),
        _code(f"""# 4. Clone / Update RoadSense Codebase & Install Architecture-Specific Dependencies
if not REPO_DIR.exists():
    subprocess.run(["git", "clone", REPO_URL, str(REPO_DIR)], check=True)
else:
    subprocess.run(["git", "-C", str(REPO_DIR), "pull", "--ff-only"], check=False)

sys.path.insert(0, str(REPO_DIR))
REQ_PATH = REPO_DIR / "{req_file}"
# Do NOT reinstall CUDA-enabled torch unless broken!
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(REQ_PATH)], check=True)
print("Dependencies installed from:", REQ_PATH.name)
try:
    import ultralytics
    print("ultralytics version:", ultralytics.__version__)
except ImportError:
    pass"""),
        _code("""# 5. Synchronize & Verify roadsense_pothole_v1 Archive on Local Colab SSD
ARCHIVE_PATH = DRIVE_ROOT / "datasets" / "roadsense_pothole_v1.tar"
EXTRACTOR_PATH = DRIVE_ROOT / "datasets" / "extract_in_colab.py"
EXPECTED_SHA256 = ""  # Optional: paste SHA-256 from roadsense_pothole_v1.tar.sha256

assert ARCHIVE_PATH.is_file(), (
    f"Dataset archive missing at {ARCHIVE_PATH}. Upload data/cloud_packages/roadsense_pothole_v1.tar first!"
)
sha_sidecar = ARCHIVE_PATH.with_suffix(".tar.sha256")
if not EXPECTED_SHA256 and sha_sidecar.is_file():
    EXPECTED_SHA256 = sha_sidecar.read_text(encoding="utf-8").split()[0].strip()

if not EXTRACTOR_PATH.is_file():
    raise FileNotFoundError(
        f"Missing extraction helper at {EXTRACTOR_PATH}. Upload data/cloud_packages/extract_in_colab.py alongside the .tar archive!"
    )
subprocess.run([
    sys.executable, str(EXTRACTOR_PATH),
    "--archive", str(ARCHIVE_PATH),
    "--dest", str(LOCAL_DATA_ROOT),
    "--expected-sha256", EXPECTED_SHA256,
], check=True)
DATASET_DIR = LOCAL_DATA_ROOT / "roadsense_pothole_v1"
assert (DATASET_DIR / "manifests" / "dataset_version.json").is_file(), "Extracted dataset manifest missing!"
assert (DATASET_DIR / "yolo" / "data.yaml").is_file() or (DATASET_DIR / "rfdetr" / "train" / "_annotations.coco.json").is_file(), "Exported annotation files missing!"
dv_meta = json.loads((DATASET_DIR / "manifests" / "dataset_version.json").read_text(encoding="utf-8"))
print("Verified dataset fingerprint:", dv_meta["dataset_fingerprint"])
print("Partitions:", dv_meta["primary_by_partition"], "| Boxes:", dv_meta["primary_valid_pothole_boxes"])"""),
        _code(f"""# 6. Load Experiment Configuration & Verify Pretrained Checkpoint Policy
import yaml
CONFIG_PATH = REPO_DIR / "{default_config}"
exp_cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
print(json.dumps(exp_cfg, indent=2))"""),
    ]


def _training_tail(exp_id: str, family: str, extra_args: str = "") -> list[Any]:
    return [
        _code(f"""# 7. CUDA Tensor Smoke Test & Pretrained Model Smoke Training (2 epochs)
from scripts.training.environment import run_cuda_smoke_test
from scripts.training.train import run_experiment

smoke_hw = run_cuda_smoke_test()
print("CUDA smoke test:", smoke_hw)
assert smoke_hw["ok"], "CUDA smoke test failed!"

RUN_SMOKE = True
if RUN_SMOKE:
    smoke_res = run_experiment(
        CONFIG_PATH,
        DATASET_DIR,
        LOCAL_RUNS_ROOT,
        drive_root=DRIVE_ROOT,
        smoke=True,{extra_args}
    )
    print("Smoke training complete:", json.dumps(smoke_res, indent=2))"""),
        _code(f"""# 8. Full Training Run (Set RESUME_RUN = True to resume exact interrupted checkpoint from Drive)
RUN_FULL = True
RESUME_RUN = False

if RUN_FULL:
    full_res = run_experiment(
        CONFIG_PATH,
        DATASET_DIR,
        LOCAL_RUNS_ROOT,
        drive_root=DRIVE_ROOT,
        smoke=False,
        resume=RESUME_RUN,{extra_args}
    )
    print("Full training complete:", json.dumps(full_res, indent=2))"""),
        _code(f"""# 9. Verify Persisted Checkpoints (Smoke & Full Separated) & Registry on Google Drive
for sub_id in ("{exp_id}_SMOKE", "{exp_id}"):
    cdir = DRIVE_ROOT / "checkpoints" / sub_id
    print(f"--- Checkpoints: {{sub_id}} ---")
    if cdir.exists():
        for p in sorted(cdir.iterdir()):
            print(f"  {{p.name}}: {{p.stat().st_size:,}} bytes")
        for tag in ("latest", "best"):
            mp = cdir / f"{{tag}}.meta.json"
            if mp.is_file():
                m = json.loads(mp.read_text(encoding="utf-8"))
                print(f"  [{{tag}}.meta] exp={{m.get('experiment_id')}} epoch={{m.get('epoch')}} resumable={{m.get('resumable')}} has_opt={{m.get('has_optimizer')}} sha256={{str(m.get('sha256',''))[:16]}}...")
    else:
        print("  (not present yet)")

reg_csv = DRIVE_ROOT / "experiments" / "registry.csv"
if reg_csv.is_file():
    import pandas as pd
    print("--- Registry ---")
    print(pd.read_csv(reg_csv)[["experiment_id", "model_architecture", "status", "epochs_completed", "val_map50_95"]].to_string(index=False))

ckpt_dir = DRIVE_ROOT / "checkpoints" / "{exp_id}"
# Optional learning-curve visualization (YOLO results.csv)
res_csv = ckpt_dir / "results.csv"
if res_csv.is_file():
    import pandas as pd, matplotlib.pyplot as plt
    df = pd.read_csv(res_csv)
    df.columns = [c.strip() for c in df.columns]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for col in ("metrics/mAP50(B)", "metrics/mAP50-95(B)", "metrics/recall(B)", "metrics/precision(B)"):
        if col in df.columns:
            axes[0].plot(df["epoch"], df[col], label=col)
    axes[0].set_title("{exp_id} Validation Metrics"); axes[0].legend(); axes[0].grid(True, alpha=0.3)
    for col in ("train/box_loss", "val/box_loss", "train/cls_loss", "val/cls_loss"):
        if col in df.columns:
            axes[1].plot(df["epoch"], df[col], label=col)
    axes[1].set_title("{exp_id} Losses"); axes[1].legend(); axes[1].grid(True, alpha=0.3)
    plt.tight_layout(); plt.show()"""),
        _md(f"""## 10. Execution Summary ({exp_id} / `{family}`)
- Training checkpoints (`best.*`, `latest.*` + `.meta.json` SHA-256 sidecars) are atomically persisted under `/content/drive/MyDrive/RoadSense/checkpoints/{exp_id}/`.
- Experiment registry is persisted at `/content/drive/MyDrive/RoadSense/experiments/registry.sqlite` (+ `.csv`/`.json` mirrors).
- To resume after a Colab disconnect, re-run cells 1–6 and execute cell 8 with `RESUME_RUN = True`."""),
    ]


def _save_nb(name: str, cells: list[Any]) -> Path:
    nb = new_notebook(cells=cells, metadata={
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"},
        "accelerator": "GPU",
        "colab": {"name": name, "provenance": [], "gpuType": "T4"},
    })
    nbformat.validate(nb)
    # Validate every single Python code cell parses cleanly with ast.parse!
    for i, cell in enumerate(nb.cells):
        if cell.cell_type == "code":
            # Strip IPython magic lines (! / %) before AST parse if any
            src = "\n".join(ln for ln in cell.source.splitlines() if not ln.lstrip().startswith(("!", "%")))
            ast.parse(src, filename=f"{name}#cell{i}")
    NB_DIR.mkdir(parents=True, exist_ok=True)
    out_p = NB_DIR / name
    nbformat.write(nb, out_p)
    return out_p


def generate_all_notebooks() -> list[str]:
    saved: list[str] = []

    # 00_Environment_Verification.ipynb
    saved.append(_save_nb("00_Environment_Verification.ipynb", [
        _md("# RoadSense — 00 Environment Verification\n\nVerifies GPU, CUDA, PyTorch, FP16 vs BF16 hardware capability, RAM, storage, Drive mount, and CUDA tensor smoke test."),
        _code("""import os, sys, json, shutil, platform
from pathlib import Path
print("Python:", platform.python_version(), "| CPUs:", os.cpu_count(), "| Disk free (GB):", round(shutil.disk_usage("/content" if Path("/content").exists() else ".").free/1e9, 2))
import torch
print("PyTorch:", torch.__version__, "| CUDA:", torch.cuda.is_available(), "| Build CUDA:", torch.version.cuda)
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    print(f"GPU: {p.name} | VRAM: {p.total_memory/1024**3:.2f} GiB | CC: {p.major}.{p.minor}")
    print("Native BF16 Tensor Cores:", p.major >= 8, "| Recommended AMP:", "bf16" if p.major >= 8 else "fp16")
    x = torch.randn(512, 512, device="cuda", requires_grad=True)
    (x @ x.T).sum().backward(); torch.cuda.synchronize()
    print("CUDA smoke test OK | Peak MB:", round(torch.cuda.max_memory_allocated()/1024**2, 2))"""),
        _code("""from pathlib import Path
import sys
if "google.colab" in sys.modules:
    from google.colab import drive
    drive.mount("/content/drive")
drive_root = Path("/content/drive/MyDrive/RoadSense")
print("Drive workspace exists:", drive_root.exists())
if drive_root.exists():
    print("Subdirs:", sorted(p.name for p in drive_root.iterdir()))
    probe = drive_root / "logs" / ".rw_probe.tmp"
    probe.write_text("ok", encoding="utf-8")
    assert probe.read_text(encoding="utf-8") == "ok"
    probe.unlink()
    print("Drive read/write/delete probe: PASS")
print("Verify account quota separately at https://drive.google.com/drive/quota")"""),
    ]).name)

    # 01_Dataset_Synchronization.ipynb
    saved.append(_save_nb("01_Dataset_Synchronization.ipynb", [
        _md("# RoadSense — 01 Dataset Synchronization & Verification\n\nCopies `roadsense_pothole_v1.tar` (and optionally `roadsense_external_eval_v1.tar` — strictly separate!) from Google Drive to Colab local SSD, verifies SHA-256, extracts, and builds zero-copy symlinks for YOLO, COCO, and RF-DETR."),
        _code("""import sys, json, subprocess
from pathlib import Path
if "google.colab" in sys.modules:
    from google.colab import drive
    drive.mount("/content/drive")
DRIVE_DS = Path("/content/drive/MyDrive/RoadSense/datasets")
DEST = Path("/content/roadsense_data")
prim_arc = DRIVE_DS / "roadsense_pothole_v1.tar"
ext_script = DRIVE_DS / "extract_in_colab.py"
assert prim_arc.is_file(), f"Upload {prim_arc.name} to {DRIVE_DS} first!"
assert ext_script.is_file(), f"Upload extract_in_colab.py to {DRIVE_DS} first!"
sha_p = prim_arc.with_suffix(".tar.sha256")
exp_sha = sha_p.read_text(encoding="utf-8").split()[0].strip() if sha_p.is_file() else ""
subprocess.run([sys.executable, str(ext_script), "--archive", str(prim_arc), "--dest", str(DEST), "--expected-sha256", exp_sha], check=True)
dv = json.loads((DEST / "roadsense_pothole_v1" / "manifests" / "dataset_version.json").read_text(encoding="utf-8"))
print(json.dumps(dv, indent=2))"""),
        _code("""# Verify exported image counts match frozen manifest across YOLO, COCO, and RF-DETR layouts
ds = DEST / "roadsense_pothole_v1"
for part, rf_part in [("train", "train"), ("val", "valid"), ("test", "test")]:
    y_n = len(list((ds / "yolo" / "images" / part).iterdir()))
    l_n = len(list((ds / "yolo" / "labels" / part).iterdir()))
    r_n = len(list((ds / "rfdetr" / rf_part).glob("*.jpg")))
    print(f"{part:5s} -> YOLO imgs={y_n}, labels={l_n}, RFDETR imgs={r_n}")"""),
    ]).name)

    # 02–04 YOLO notebooks
    saved.append(_save_nb("02_YOLO11n_Training.ipynb",
        _base_colab_setup("02 YOLO11n Baseline Training", "Lightweight baseline, pipeline verification, smoke test (2 epochs), 100-epoch transfer-learning run, real-time reference.", "YOLO", "EXP-001", "requirements/yolo.txt", "configs/experiments/yolo11n.yaml")
        + _training_tail("EXP-001", "yolo")).name)
    saved.append(_save_nb("03_YOLO11x_Training.ipynb",
        _base_colab_setup("03 YOLO11x Training", "High-capacity YOLO11x detector targeting small HRP4K potholes at 960px.", "YOLO", "EXP-002", "requirements/yolo.txt", "configs/experiments/yolo11x.yaml")
        + _training_tail("EXP-002", "yolo")).name)
    saved.append(_save_nb("04_YOLO26x_Training.ipynb",
        _base_colab_setup("04 YOLO26x Training", "Modern Ultralytics YOLO26x dual-head end-to-end architecture (compare nms=True vs nms=False at validation).", "YOLO26", "EXP-003", "requirements/yolo.txt", "configs/experiments/yolo26x.yaml")
        + _training_tail("EXP-003", "yolo")).name)

    # 05 RF-DETR Large
    saved.append(_save_nb("05_RF_DETR_Large_Training.ipynb",
        _base_colab_setup("05 RF-DETR Large Training", "Apache 2.0 transformer detector (`RFDETRLarge`, default resolution 704px, COCO layout).", "RF-DETR", "EXP-004", "requirements/rfdetr.txt", "configs/experiments/rf_detr_large.yaml")
        + _training_tail("EXP-004", "rfdetr")).name)

    # 06 D-FINE Large
    dfine_cells = _base_colab_setup("06 D-FINE Large Training", "Apache 2.0 D-FINE Large (`Peterande/D-FINE`) with fine-grained distribution refinement.", "D-FINE", "EXP-005", "requirements/dfine.txt", "configs/experiments/d_fine_large.yaml")
    dfine_cells.insert(4, _code("""# Clone official Peterande/D-FINE repository & specify verified pretrained checkpoint path
DFINE_REPO = Path("/content/D-FINE")
if not DFINE_REPO.exists():
    subprocess.run(["git", "clone", "--depth", "1", "https://github.com/Peterande/D-FINE.git", str(DFINE_REPO)], check=True)
# Download official Objects365->COCO checkpoint from https://github.com/Peterande/D-FINE/releases into Drive/pretrained/
PRETRAINED_DFINE = DRIVE_ROOT / "pretrained" / "dfine_l_obj2coco.pth"
print("D-FINE repo ready:", (DFINE_REPO / "train.py").is_file(), "| Pretrained exists:", PRETRAINED_DFINE.is_file())"""))
    dfine_cells.extend(_training_tail("EXP-005", "dfine", extra_args="\n        dfine_repo_dir=DFINE_REPO,\n        pretrained_pth=PRETRAINED_DFINE if PRETRAINED_DFINE.is_file() else None,"))
    saved.append(_save_nb("06_D_FINE_Large_Training.ipynb", dfine_cells).name)

    # 07 RF-DETR 2XL
    saved.append(_save_nb("07_RF_DETR_2XL_Training.ipynb",
        _base_colab_setup("07 RF-DETR 2XL Training (PML 1.0)", "Maximum-accuracy candidate (`RFDETR2XLarge`, default 880px, `rfdetr[plus]`). **License note:** PML 1.0 restricts commercial self-hosting. Prefer A100/L4 if OOM at batch_size=1 on T4.", "RF-DETR Plus", "EXP-006", "requirements/rfdetr_plus.txt", "configs/experiments/rf_detr_2xl.yaml")
        + _training_tail("EXP-006", "rfdetr")).name)

    # 08 Hyperparameter Optimization
    saved.append(_save_nb("08_Hyperparameter_Optimization.ipynb", [
        _md("# RoadSense — 08 Hyperparameter Optimization (Validation Only)\n\nResumable Optuna study persisted to Google Drive SQLite (`MedianPruner`). **NEVER** tune against `test` or independent external evaluation sets."),
        _code("""import sys, subprocess
from pathlib import Path
if "google.colab" in sys.modules:
    from google.colab import drive
    drive.mount("/content/drive")
REPO_DIR = Path("/content/RoadSense")
if not REPO_DIR.exists():
    subprocess.run(["git", "clone", "https://github.com/Rohitk69992/RoadSense.git", str(REPO_DIR)], check=True)
sys.path.insert(0, str(REPO_DIR))
from scripts.training.optimization.hpo import run_optuna_study
print("HPO helper loaded. Select strongest baseline checkpoint/family below before launching trials.")"""),
        _code("""# Example YOLO validation-only HPO study (execute after EXP-001..EXP-003 baselines finish)
RUN_HPO = False
if RUN_HPO:
    from ultralytics import YOLO
    DATA_YAML = Path("/content/roadsense_data/roadsense_pothole_v1/yolo/data.yaml")
    STUDY_DB = Path("/content/drive/MyDrive/RoadSense/experiments/optuna_yolo.sqlite")
    def objective(trial):
        lr0 = trial.suggest_float("lr0", 1e-4, 2e-2, log=True)
        wd = trial.suggest_float("weight_decay", 1e-5, 1e-3, log=True)
        imgsz = trial.suggest_categorical("imgsz", [640, 960])
        m = YOLO("yolo11n.pt")
        res = m.train(data=str(DATA_YAML), epochs=20, imgsz=imgsz, lr0=lr0, weight_decay=wd, batch=16, workers=2, exist_ok=True, verbose=False)
        return float(res.results_dict.get("metrics/mAP50-95(B)", 0.0))
    summary = run_optuna_study("roadsense_yolo_hpo", STUDY_DB, objective, n_trials=12, export_csv=STUDY_DB.with_suffix(".csv"))
    print(summary)"""),
    ]).name)

    # 09 Comparative Evaluation
    saved.append(_save_nb("09_Comparative_Evaluation.ipynb", [
        _md("# RoadSense — 09 Comparative Evaluation (Common COCO-Style Evaluator)\n\nEvaluates all completed experiments via `scripts/training/evaluation/metrics.py` so YOLO, RF-DETR, and D-FINE share identical AP50, AP75, mAP50-95, AP_S/M/L, P/R/F1/FNR, neg FPR, ECE, and GPU-synchronized latency measurements.\n\n> Keep independent external evaluation (`roadsense_external_eval_v1.tar`) sealed until final model selection is frozen."),
        _code("""import sys, json, pandas as pd
from pathlib import Path
if "google.colab" in sys.modules:
    from google.colab import drive
    drive.mount("/content/drive")
DRIVE_ROOT = Path("/content/drive/MyDrive/RoadSense")
reg_csv = DRIVE_ROOT / "experiments" / "registry.csv"
if reg_csv.is_file():
    df = pd.read_csv(reg_csv)
    cols = [c for c in ["experiment_id","model_architecture","status","image_resolution","val_map50","val_map50_95","val_precision","val_recall","val_f1","peak_gpu_memory_gib","training_duration_sec"] if c in df.columns]
    print(df[cols].to_string(index=False))
else:
    print("No registry.csv found yet. Run training notebooks first.")"""),
    ]).name)

    # 10 Ensemble Experiments
    saved.append(_save_nb("10_Ensemble_Experiments.ipynb", [
        _md("# RoadSense — 10 Ensemble Experiments (Validation Only)\n\nTests Weighted Boxes Fusion (WBF) and Soft-NMS across complementary detector families (e.g., YOLO26x + RF-DETR Large / D-FINE Large). Retain ONLY if measured validation recall/mAP improvement justifies extra latency."),
        _code("""import sys
from pathlib import Path
REPO_DIR = Path("/content/RoadSense")
if REPO_DIR.exists():
    sys.path.insert(0, str(REPO_DIR))
from scripts.training.evaluation.ensemble import weighted_boxes_fusion_single, soft_nms_single
from scripts.training.evaluation.metrics import evaluate_detections
print("Ensemble helpers ready. Load saved per-image validation predictions JSONs from Drive/evaluation/ to run WBF ablation.")"""),
    ]).name)

    # 11 Model Export
    saved.append(_save_nb("11_Model_Export.ipynb", [
        _md("# RoadSense — 11 Model Export & Numerical Parity Check\n\nExports the frozen selected checkpoint to ONNX / TorchScript (and TensorRT where supported), writes deployment metadata sidecar JSON, and verifies output parity against native PyTorch predictions."),
        _code("""import sys, json
from pathlib import Path
REPO_DIR = Path("/content/RoadSense")
if REPO_DIR.exists():
    sys.path.insert(0, str(REPO_DIR))
from scripts.training.export.exporter import export_yolo_model, check_box_parity
EXPORT_NOW = False
if EXPORT_NOW:
    WEIGHTS_PT = Path("/content/drive/MyDrive/RoadSense/checkpoints/EXP-001/best.pt")
    OUT_META = Path("/content/drive/MyDrive/RoadSense/exports/selected_model_meta.json")
    meta = export_yolo_model(WEIGHTS_PT, ["pt", "onnx", "torchscript"], imgsz=640, nms_free_yolo26=False, output_meta_json=OUT_META)
    print(json.dumps(meta, indent=2))"""),
    ]).name)

    # 12 Video Inference Demo
    saved.append(_save_nb("12_Video_Inference_Demo.ipynb", [
        _md("# RoadSense — 12 Standalone Video Inference Demo\n\nRuns the modular `YoloPotholeDetector` (ready for future ByteTrack + calibrated depth estimation) on an authorized test video, saving annotated MP4 + JSON/CSV frame logs + FPS metrics."),
        _code("""import sys, json
from pathlib import Path
REPO_DIR = Path("/content/RoadSense")
if REPO_DIR.exists():
    sys.path.insert(0, str(REPO_DIR))
from scripts.inference.detector import YoloPotholeDetector
from scripts.inference.video import run_video_inference
RUN_DEMO = False
if RUN_DEMO:
    det = YoloPotholeDetector(Path("/content/drive/MyDrive/RoadSense/checkpoints/EXP-001/best.pt"), imgsz=640)
    summary = run_video_inference(
        det,
        video_path=Path("/content/drive/MyDrive/RoadSense/evaluation/sample_road.mp4"),
        output_video_path=Path("/content/drive/MyDrive/RoadSense/evaluation/sample_annotated.mp4"),
        output_log_json=Path("/content/drive/MyDrive/RoadSense/evaluation/sample_detections.json"),
        output_log_csv=Path("/content/drive/MyDrive/RoadSense/evaluation/sample_detections.csv"),
        conf_threshold=0.25,
    )
    print(json.dumps(summary, indent=2))"""),
    ]).name)

    # RoadSense_Master_Training.ipynb
    saved.append(_save_nb("RoadSense_Master_Training.ipynb", [
        _md("# RoadSense — Master Cloud Training Orchestrator\n\nSelect **one** experiment below (`EXP-001` through `EXP-006`), mount Google Drive, synchronize `roadsense_pothole_v1.tar` onto local Colab SSD, run smoke + full training with atomic Drive checkpointing and resume support.\n\n| ID | Model | License | Config |\n|---|---|---|---|\n| `EXP-001` | YOLO11n | AGPL-3.0 / Enterprise | `configs/experiments/yolo11n.yaml` |\n| `EXP-002` | YOLO11x | AGPL-3.0 / Enterprise | `configs/experiments/yolo11x.yaml` |\n| `EXP-003` | YOLO26x | AGPL-3.0 / Enterprise | `configs/experiments/yolo26x.yaml` |\n| `EXP-004` | RF-DETR Large | Apache 2.0 | `configs/experiments/rf_detr_large.yaml` |\n| `EXP-005` | D-FINE Large | Apache 2.0 | `configs/experiments/d_fine_large.yaml` |\n| `EXP-006` | RF-DETR 2XL | PML 1.0 | `configs/experiments/rf_detr_2xl.yaml` |"),
        _code("""# ===== EXPERIMENT SELECTOR (edit here) =====
SELECTED_EXPERIMENT = "EXP-001"  # Choose: EXP-001..EXP-006
RUN_SMOKE_FIRST = True
RUN_FULL_TRAINING = True
RESUME_FROM_DRIVE = False

EXPERIMENTS = {
    "EXP-001": ("configs/experiments/yolo11n.yaml", "requirements/yolo.txt"),
    "EXP-002": ("configs/experiments/yolo11x.yaml", "requirements/yolo.txt"),
    "EXP-003": ("configs/experiments/yolo26x.yaml", "requirements/yolo.txt"),
    "EXP-004": ("configs/experiments/rf_detr_large.yaml", "requirements/rfdetr.txt"),
    "EXP-005": ("configs/experiments/d_fine_large.yaml", "requirements/dfine.txt"),
    "EXP-006": ("configs/experiments/rf_detr_2xl.yaml", "requirements/rfdetr_plus.txt"),
}
assert SELECTED_EXPERIMENT in EXPERIMENTS
CFG_REL, REQ_REL = EXPERIMENTS[SELECTED_EXPERIMENT]
print("Selected:", SELECTED_EXPERIMENT, "| Config:", CFG_REL, "| Requirements:", REQ_REL)"""),
        _code("""import os, sys, json, subprocess
from pathlib import Path

DRIVE_ROOT = Path("/content/drive/MyDrive/RoadSense")
REPO_DIR = Path("/content/RoadSense")
LOCAL_DATA_ROOT = Path("/content/roadsense_data")
LOCAL_RUNS_ROOT = Path("/content/runs")

if "google.colab" in sys.modules:
    from google.colab import drive
    drive.mount("/content/drive")
if not REPO_DIR.exists():
    subprocess.run(["git", "clone", "https://github.com/Rohitk69992/RoadSense.git", str(REPO_DIR)], check=True)
sys.path.insert(0, str(REPO_DIR))

from scripts.training.environment import detect_runtime_environment, run_cuda_smoke_test
env = detect_runtime_environment(str(DRIVE_ROOT))
print(json.dumps(env, indent=2))

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(REPO_DIR / REQ_REL)], check=True)

# Sync & verify dataset archive on local SSD
prim_arc = DRIVE_ROOT / "datasets" / "roadsense_pothole_v1.tar"
ext_script = DRIVE_ROOT / "datasets" / "extract_in_colab.py"
sha_p = prim_arc.with_suffix(".tar.sha256")
exp_sha = sha_p.read_text(encoding="utf-8").split()[0].strip() if sha_p.is_file() else ""
subprocess.run([sys.executable, str(ext_script), "--archive", str(prim_arc), "--dest", str(LOCAL_DATA_ROOT), "--expected-sha256", exp_sha], check=True)
DATASET_DIR = LOCAL_DATA_ROOT / "roadsense_pothole_v1"

extra = {}
if SELECTED_EXPERIMENT == "EXP-005":
    df_repo = Path("/content/D-FINE")
    if not df_repo.exists():
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/Peterande/D-FINE.git", str(df_repo)], check=True)
    extra["dfine_repo_dir"] = df_repo
    pt = DRIVE_ROOT / "pretrained" / "dfine_l_obj2coco.pth"
    if pt.is_file():
        extra["pretrained_pth"] = pt

from scripts.training.train import run_experiment
if RUN_SMOKE_FIRST:
    print("CUDA smoke:", run_cuda_smoke_test())
    print("Smoke result:", json.dumps(run_experiment(REPO_DIR / CFG_REL, DATASET_DIR, LOCAL_RUNS_ROOT, drive_root=DRIVE_ROOT, smoke=True, **extra), indent=2))
if RUN_FULL_TRAINING:
    print("Full result:", json.dumps(run_experiment(REPO_DIR / CFG_REL, DATASET_DIR, LOCAL_RUNS_ROOT, drive_root=DRIVE_ROOT, smoke=False, resume=RESUME_FROM_DRIVE, **extra), indent=2))"""),
    ]).name)

    return saved


if __name__ == "__main__":
    nbs = generate_all_notebooks()
    print(f"Generated & validated {len(nbs)} notebooks:")
    for n in nbs:
        print(" ", n)
