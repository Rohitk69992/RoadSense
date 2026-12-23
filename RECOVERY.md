# RoadSense recovery

RoadSense combines pothole dataset preparation and detector training with FastAPI inference, media processing, tracking and a Vite client.

## Source record for 2026-12-23

[RoadSense](https://github.com/Rohitk69992/RoadSense) on `phase2-webapp` at `2abde08fb9766ffdc166b5c56bfe3f0010af2dd8` is the inspected source before this guide. A commit identifies source, not a last known passing build.

Branch tips at inspection

- `advanced_3d_frontend_roadsense` at `951c88d55c88d260f32f71cbdcbf579cbf055162`
- `main` at `e1d34efa80e2e098f7cebf1ac026c99561f82115`
- `phase2-webapp` at `2abde08fb9766ffdc166b5c56bfe3f0010af2dd8`

Observed checkout pins. To continue one of these snapshots, substitute its hash for the source below. Keep each working directory separate.

- `main` at `b52942a88aab802514903df99ca19742ad7a411b`
- `phase2-webapp` at `2abde08fb9766ffdc166b5c56bfe3f0010af2dd8`

A local checkout was inspected. Git cannot reconstruct private settings, ignored state or unsaved changes. Preserve the index, working files, local refs and any stashes in an encrypted snapshot before changing branch.

## Fresh Windows checkout

Install Git for Windows and PowerShell. Authenticate with an authorized account using Git Credential Manager. Install Python with the Windows launcher. Use 3.11 as a reconstruction baseline unless the project manifest specifies otherwise. Install Node.js and npm. Follow the package engine constraints and lockfile. Start in a new parent directory. Review storage and network requirements before fetching a full clone. Stop after any failed command.

```powershell
$source = "e1d34efa80e2e098f7cebf1ac026c99561f82115"
git clone --branch phase2-webapp https://github.com/Rohitk69992/RoadSense.git RoadSense
if ($LASTEXITCODE) { throw "Clone failed" }
Set-Location RoadSense
git switch -c recovery-$($source.Substring(0,8)) $source
if ($LASTEXITCODE -or (git rev-parse HEAD) -ne $source) { throw "Source check failed" }
git status --short
```

## Dependencies and private inputs

GitHub language inventory includes Python, TypeScript, Jupyter Notebook, CSS, PowerShell, JavaScript, HTML. Inspect `backend/requirements.txt`, `frontend/package-lock.json`, `frontend/package.json` for versions and build requirements. Do not commit recovered settings or data. Use a separate encrypted store for irreplaceable inputs. No external backup ID or validated restore was established.

`frontend/package.json` declares `@fontsource-variable/inter ^5.3.2`, `@fontsource-variable/space-grotesk ^5.3.1`, `@fontsource/ibm-plex-mono ^5.3.2`, `@react-three/drei ^10.7.9`, `@react-three/fiber ^9.8.2`, `@tanstack/react-query ^5.108.9`, `gsap ^3.15.1`, `leaflet ^1.9.4`, `leaflet.markercluster ^1.5.3`, `lucide-react ^1.94.0`, `maplibre-gl ^6.23.0`, `motion ^15.0.3`, `react ^19.3.1`, `react-dom ^19.3.1`, `react-router-dom ^7.18.8`, `three ^0.188.0`, `zod ^4.6.7`.

Selected version constraints include `fastapi>=0.115,<1.0`, `uvicorn[standard]>=0.30,<1.0`, `pydantic[email]>=2.8,<3.0`, `sqlalchemy>=2.0,<3.0`, `psycopg[binary]>=3.2,<4.0`, `numpy>=1.26`, `ultralytics>=8.3`, `pytest>=8.0`.

Configuration names found in settings or examples include `ROADSENSE_ALLOWED_ORIGINS`, `ROADSENSE_ALLOW_CPU_FALLBACK`, `ROADSENSE_AUTOLOAD_MODEL`, `ROADSENSE_DATABASE_URL`, `ROADSENSE_DEFAULT_CONF`, `ROADSENSE_EVENT_DEDUP_METERS`, `ROADSENSE_EVENT_MIN_CONF`, `ROADSENSE_EVENT_MIN_HITS`, `ROADSENSE_GPS_MAX_AGE_SEC`, `ROADSENSE_HOST`, `ROADSENSE_INFERENCE_DEVICE`, `ROADSENSE_INFERENCE_IMGSZ`, `ROADSENSE_MAX_IMAGE_DIM`, `ROADSENSE_MAX_VIDEO_BYTES`, `ROADSENSE_MAX_WS_FRAME_BYTES`, `ROADSENSE_MAX_WS_SESSIONS`, `ROADSENSE_MAX_WS_TEXT_BYTES`, `ROADSENSE_MIN_FREE_VRAM_MIB`, `ROADSENSE_ML_ARTIFACTS_ROOT`, `ROADSENSE_OWNER_API_ENABLED`, `ROADSENSE_OWNER_API_TOKEN`, `ROADSENSE_PERSIST_EVIDENCE_FRAMES`, `ROADSENSE_PERSIST_RAW_VIDEO`, `ROADSENSE_PORT`, `ROADSENSE_PROCESSING_SALT`, `ROADSENSE_RATE_LIMIT_RPM`, `ROADSENSE_REGISTRY_JSON`, `ROADSENSE_SMTP_HOST`, `ROADSENSE_WS_MIN_INTERVAL_MS`, `ROADSENSE_YOLO11N_EVAL`, `ROADSENSE_YOLO11N_META`, `ROADSENSE_YOLO11N_WEIGHTS`. Check defaults and required fields for your selected services.

Keep three baselines separate. This branch contains its own backend and frontend. The earlier training checkout and phase2-webapp both had local edits. Do not assume this guide restores those missing edits. Restore each private overlay on its own source commit before attempting integration. The advanced 3D branch is a separate candidate. Check its history before adopting it.

## Training state and dataset

Restore the immutable raw inputs, labels, split manifests, data/processed/roadsense_pothole_v1, artifacts/experiments, artifacts/checkpoints, checkpoint_imports under artifacts, runs and reports as a matched set. Retain the experiment registry, trial configurations, per-epoch CSVs, exported models and logs. Compare the dataset fingerprint with reports/local_training/09_EXPERIMENT_REGISTRY.csv. Review configs/dataset_training.yaml and scripts/data/prepare_training_dataset.py before rebuilding. A new download cannot establish the original split. Keep the held-out set frozen.

Use an approved wheel source matching the CUDA build, for example a validated local wheelhouse via PIP_FIND_LINKS. The Windows lock includes PyTorch 2.14.1+cu126, torchvision 0.29.1+cu126 and Ultralytics 8.4.250. Confirm wheel access and CUDA compatibility before provisioning. Use a separate shell at the training checkout with Python 3.11.9. The recorded hardware profile is configs/hardware_profiles/rtx3050_4gb.yaml. Run one GPU task at a time.

```powershell
py -3.11 -m venv .venv_yolo
$y = ".\.venv_yolo\Scripts\python.exe"
& $y -m pip install -r requirements/yolo_windows_lock.txt
& $y -m scripts.training.local doctor
& $y -m scripts.training.local status
& $y -m pytest -q tests/model_training/test_local_training_infra.py
```

The local YOLO11n continuation log reaches epoch 100. Do not restart that run by default. EXP-002 is the YOLO11x continuation candidate. Its log reaches epoch 24 and the latest checkpoint records zero-based epoch 23. Confirm the run did not terminate by early stopping. Compare latest.pt and latest.prev.pt with a trusted manifest. Require optimizer, epoch, EMA and compatible schedule state before resuming. A best weight or export alone supports no such guarantee. On an isolated copy only, after the resume checks pass and compute is approved, use

```powershell
& $y -m scripts.training.local resume --experiment EXP-002
```

Before resuming, preserve the original full checkpoint, previous generation, matching metadata, args.yaml, results.csv and split manifest. The inspected local EXP-002 latest checkpoint passed verify_resume_with_fallback and archive CRC checks. Its metadata identifies optimizer, EMA and scaler state. The installed trainer constructs the learning-rate schedule from the saved arguments and epoch. A distinct scheduler state and exact random-number continuation were not demonstrated. No training was launched. The saved run used image size 640, batch 2 and one worker. The experiment YAML alone has different defaults. Check the original paths and arguments before calling the command. For a changed workspace, inspect prepare_adapted_ultralytics_checkpoint in scripts/training/recovery/checkpoint_import.py and validate all overrides on a copy.

In the inspected local training tree, the dataset and queue/configuration checks both passed. The clean source lacked the external dataset and the private .vscode task, launch and settings files. Preserve these outside Git. Their absence explains why a fresh checkout alone is insufficient.

For a completed baseline, use the validation command separately.

```powershell
& $y -m scripts.training.local evaluate --experiment EXP-001-LOCAL-CONT --split val
```

## Phase 2 web service

This branch runs a separate PostgreSQL-backed service. Do not follow the main branch SQLite setup here. Use Python 3.11, uv, PostgreSQL 18 tools, Node.js and npm. Preserve backend/.local/dev.env privately, a consistent roadsense database dump, media storage, registry and all model inputs together. Protect the admin and service roles separately. The checkout included uncommitted backend work and additional reports. Those changes are outside this commit.

Check backend/pyproject.toml, backend/uv.lock, backend/core.py, backend/deployment.example and backend/alembic.ini. Verify spatial extension availability before relying on geospatial functionality. A restored database needs its original schema revision and role grants. For a fresh restore use a new isolated PostgreSQL instance, provision the matching roles and a new empty database, then use pg_restore --exit-on-error against the verified custom dump. Never initialize over saved pgdata. Review the restore comparison in backend/backup.py before running it, since it creates disposable database state.

## Build and verify

Follow .github/workflows/backend.yml. In a new client terminal at the repository root, use

```powershell
Set-Location frontend
npm ci
npm run typecheck
npm test
npm run dev
```

Prepare the backend in another terminal.

```powershell
Set-Location backend
uv sync --locked
```

Only for a new disposable cluster with no existing settings or data, initialize with uv run python local.py init. That path includes Alembic upgrade head. For a restored cluster in the expected layout use uv run python local.py start instead. Verify the private connection settings before executing any checks. Run the following only in the isolated rehearsal.

```powershell
uv run --offline python -m alembic current
uv run --offline python verify.py
uv run --offline python serve.py
```

Run uv run --offline python worker.py from backend in a third terminal. For an empty demo only, review uv run --offline python -m auth for interactive provisioning. Never replace an existing owner. Review backend/registry.py, backend/vision.py, backend/media.py and backend/tests/test_service.py before testing synthetic input.

## Next task and verification

Reconcile the backed-up edits to authentication, media processing and model selection against this branch before additional development. Verify ownership isolation with synthetic sessions. Source and workflow inspection are PARTIALLY VERIFIED. Installation, migrations, service checks and backup restore are DOCUMENTED BUT NOT EXECUTED. The main branch training tests failed on dataset discovery and queue configuration. This branch has no verified end-to-end recovery. If startup fails, check the PostgreSQL tools, selected database, private settings and model registry before any initialization.
