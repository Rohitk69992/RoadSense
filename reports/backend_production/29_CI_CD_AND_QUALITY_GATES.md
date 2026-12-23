# 29 — CI/CD and Quality Gates

Workflow file: `.github/workflows/backend.yml` (`Validate RoadSense`).

- Permissions: `contents: read` (no secret publishing or artifact leaks).
- Steps configured:
  1. Gitleaks secret scan over full Git history (`--redact=100 --log-opts=--all`).
  2. Backend (`uv sync --locked`, `ruff format --check .`, `ruff check .`, `mypy .`, `pip-audit --local`, `local.py init`, `verify.py`, `backup.py`, `local.py stop` trap).
  3. Frontend (`npm ci`, `npm audit --audit-level=high`, `typecheck`, `lint`, `test`, `build` + public audit, Playwright `PREVIEW=1 npm run e2e`).
  4. Container build check (`docker build -f backend/Dockerfile -t roadsense-check .`).

**Status:** Authored and locally validated (all non-Docker steps passed locally); remote GitHub Actions execution not yet observed on this branch.
