# RoadSense Local Training Monitor (PowerShell)
param(
    [string]$Experiment = "EXP-001-LOCAL-CONT"
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    $Py = if (Test-Path ".venv_yolo\Scripts\python.exe") { ".venv_yolo\Scripts\python.exe" } else { "py" }
    if ($Py -eq "py") {
        & py -3.11 -m scripts.training.local monitor --experiment $Experiment
    } else {
        & $Py -m scripts.training.local monitor --experiment $Experiment
    }
} finally {
    Pop-Location
}
