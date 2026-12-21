# Repository security and Git hygiene

## Separate exposure on GitHub

**Open finding.** The GitHub connector returned public visibility for RoadSense. Read-only remote head checks matched the local origin refs for main at b52942a and phase2-webapp at 6551756. Both trees already contain training registries, training results and comparative evaluations under reports/local_training and reports/model_training. The frontend branch also contains the earlier analytics page, development fixtures and training progress records. Dataset acquisition and quality reports and experiment configuration are present in the repository. The unpublished working tree cannot restrict access to these materials.

Review and classify these files separately before publishing additional engineering code or reports. Place sensitive material and future private source in access-controlled storage. Review previously distributed copies independently. Visibility, history remediation and external publication require separate authorization. No remote changes, history edits, commits, merges, staging or pushes occurred here.

## Local evidence

| Check | Evidence |
| --- | --- |
| Isolation | git worktree list, status, branch tracking and remote heads confirmed the frontend worktree on phase2-webapp. No changes in the ML worktree were requested or made. |
| Names and history | Examined tracked and non-ignored paths and Git history filenames for environment and key files, private runtime data, databases, raw media, GPS tracks and weights. No selected sensitive filename matches in the tracked tree or history sweep. Report files are a separate content concern. |
| Redacted secret scanning | Gitleaks 8.30.1 with full redaction reported zero findings on existing tracked and non-ignored working files via stdin, all 8 reachable commits via git --log-opts="--all", and frontend/dist via dir. Deleted paths were skipped for the working scan. |
| Dependency review | npm audit --audit-level=moderate reported zero known vulnerabilities at execution time. |
| Ignore checks | git check-ignore matched 40 of 40 representative paths. git diff --check passed. |
| Docker context | Static review of root .dockerignore. Default exclusion and the frontend/dist exception remain. Added exclusions for owner directories, reports, snapshots, artifacts, data tables, notebooks, weights and dumps. Docker CLI was unavailable. No container image was built. |

The root .gitignore covers local environment and credential files, private and personal folders, local configuration, source media, recordings, GPS and trip exports, inference data, datasets, training artifacts, checkpoints, SQL and PostgreSQL state, logs, backups, caches and virtual environments. Added owner output, registry snapshot and frontend source map patterns. Existing ignored browser screenshots, including a historical analytics capture, stay outside the public build and are blocked by development serving rules.

Ignore rules do not protect previously tracked files. Pattern and secret scans can miss personal information, unrecognized credentials and sensitive research. Ignored private runtime contents, external copies, server logs, remote object storage and unreachable history were outside these checks. No secret values or personal records are included here.

