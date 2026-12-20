# RoadSense Graceful Stop Request (PowerShell)
param(
    [string]$Experiment = "EXP-001-LOCAL-CONT",
    [string]$Reason = "User requested graceful stop"
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    $Py = if (Test-Path ".venv_yolo\Scripts\python.exe") { ".venv_yolo\Scripts\python.exe" } else { "py" }
    if ($Py -eq "py") {
        & py -3.11 -m scripts.training.local stop --experiment $Experiment --reason $Reason
    } else {
        & $Py -m scripts.training.local stop --experiment $Experiment --reason $Reason
    }
} finally {
    Pop-Location
}
