# RoadSense Local Training Launcher (PowerShell)
param(
    [string]$Experiment = "EXP-001",
    [switch]$Smoke,
    [switch]$Detached,
    [int]$Batch = 0,
    [int]$Workers = 2,
    [int]$Imgsz = 0,
    [int]$Epochs = 0
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    $Py = ".venv_yolo\Scripts\python.exe"
    if (-not (Test-Path $Py)) { throw "Missing $Py. Run tools\setup_local.ps1 first." }
    $ArgsList = @("-m", "scripts.training.local", "train", "--experiment", $Experiment, "--workers", "$Workers")
    if ($Smoke) { $ArgsList += "--smoke" }
    if ($Detached) { $ArgsList += "--detached" }
    if ($Batch -gt 0) { $ArgsList += @("--batch", "$Batch") }
    if ($Imgsz -gt 0) { $ArgsList += @("--imgsz", "$Imgsz") }
    if ($Epochs -gt 0) { $ArgsList += @("--epochs", "$Epochs") }
    & $Py @ArgsList
} finally {
    Pop-Location
}
