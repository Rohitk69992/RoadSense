# Repository inspection

The dedicated RoadSense worktree was clean on phase2-webapp at b52942a. Verified the remote, top level, branch and worktree inventory. Main occupies a separate active worktree. The initial assistant directory is a third detached worktree. No checkout or branch operation was necessary.

The tracked tree holds Python acquisition, training and evaluation code, hardware profiles, YAML experiments, notebooks, reports and PowerShell tooling. No existing browser application or JS build system was present. Only public candidate names and the documented validation baseline from reports/local_training/11_COMPARATIVE_EVALUATION.md are reused. Model selection is pending per reports/model_training/10_MODEL_SELECTION.md. No Python imports, training commands, datasets or weights are needed.

All application code, tooling and dependency locks live under frontend/. Reports live here. Root ignore files protect local state and avoid packaging the repository as a deployment context.
