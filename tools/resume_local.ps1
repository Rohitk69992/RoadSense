# RoadSense Local Resume / Continuation Launcher (PowerShell)
param(
    [string]$Experiment = "EXP-001-LOCAL-CONT",
    [switch]$Detached,
    [switch]$AdaptResume,
    [int]$Batch = 0,
    [int]$Workers = 2
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    $Py = ".venv_yolo\Scripts\python.exe"
    if (-not (Test-Path $Py)) { throw "Missing $Py. Run tools\setup_local.ps1 first." }
    $ArgsList = @("-m", "scripts.training.local", "resume", "--experiment", $Experiment, "--workers", "$Workers")
    if ($Detached) { $ArgsList += "--detached" }
    if ($AdaptResume) { $ArgsList += "--adapt-resume" }
    if ($Batch -gt 0) { $ArgsList += @("--batch", "$Batch") }
    & $Py @ArgsList
} finally {
    Pop-Location
}
