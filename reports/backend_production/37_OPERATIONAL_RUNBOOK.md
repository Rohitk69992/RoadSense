# 37 — Operational Runbook

All commands assume Windows PowerShell 5.1 inside `C:\RoadSense-WebApp\backend`.

## Local PostgreSQL Cluster
```powershell
$env:PATH = "C:\Program Files\PostgreSQL\18\bin;" + $env:PATH
uv run --offline python local.py start    # or init on fresh checkout
uv run --offline python local.py stop
```

## Owner Account Provisioning (Interactive, zero default credentials)
```powershell
uv run --offline python -m auth
```

## Run API Server & Background Worker (two terminals)
```powershell
uv run --offline python serve.py
uv run --offline python worker.py
```

## Health Verification
```powershell
Invoke-RestMethod http://127.0.0.1:8123/health/live
Invoke-RestMethod http://127.0.0.1:8123/health/ready
```

## Full Isolated Verification Suite
```powershell
uv run --offline python verify.py --model
uv run --offline python verify.py --model --benchmark
uv run --offline python verify.py --model --browser
uv run --offline python backup.py
```

## Stop & Backup Recovery
- Stop `serve.py` and `worker.py` with `Ctrl+C` (graceful shutdown closes DB pool cleanly).
- Restore encrypted archive into a new isolated database using `uv run --offline python backup.py .local\backups\<archive>.fernet`.
