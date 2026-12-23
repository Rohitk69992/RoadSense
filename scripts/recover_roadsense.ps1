<#
.SYNOPSIS
    Non-destructive, idempotent recovery helper for RoadSense (Windows PowerShell 5.1 & 7+).
.DESCRIPTION
    Workflow: Clone -> Checkout documented branch -> Run Check -> Restore external artifacts
    -> Run Bootstrap (with -ApproveInstall) -> Run Verify -> Start app or resume training.
    Defaults to read-only -Mode Check. Never deletes files, never overwrites .env, never starts training.
#>
[CmdletBinding()]
param(
    [ValidateSet("Check", "Bootstrap", "Verify")]
    [string]$Mode = "Check",

    [ValidateSet("auto", "training", "phase2-webapp", "advanced3d", "main")]
    [string]$Profile = "auto",

    [string]$ExternalArtifactsRoot = "",

    [switch]$ApproveInstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ExpectedDatasetFp = "85e713a682206fd40f269ce6e5b7e5b75268115d69d84ad7af52abbea2885948"

function Test-Tool([string]$Name) {
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Get-CurrentBranch {
    $b = git -C $RepoRoot rev-parse --abbrev-ref HEAD 2>$null
    if ($LASTEXITCODE -ne 0) { return "UNKNOWN" }
    return ($b | Out-String).Trim()
}

function Get-CurrentCommit {
    $c = git -C $RepoRoot rev-parse HEAD 2>$null
    if ($LASTEXITCODE -ne 0) { return "UNKNOWN" }
    return ($c | Out-String).Trim()
}

$Branch = Get-CurrentBranch
$Commit = Get-CurrentCommit
if ($Profile -eq "auto") {
    if ($Branch -like "*training*" -or ((Test-Path (Join-Path $RepoRoot "requirements\yolo_windows_lock.txt")) -and -not (Test-Path (Join-Path $RepoRoot "backend\main.py")))) {
        $Profile = "training"
    } elseif ($Branch -like "*phase2-webapp*") {
        $Profile = "phase2-webapp"
    } elseif ($Branch -like "*advanced_3d*") {
        $Profile = "advanced3d"
    } else {
        $Profile = "main"
    }
}

Write-Host "=== RoadSense Recovery Helper ==="
Write-Host "RepoRoot : $RepoRoot"
Write-Host "Branch   : $Branch"
Write-Host "Commit   : $Commit"
Write-Host "Profile  : $Profile"
Write-Host "Mode     : $Mode"

$Checks = @()
function Add-Check([string]$Item, [bool]$Ok, [string]$Detail) {
    $script:Checks += [PSCustomObject]@{ Item = $Item; Ok = $Ok; Detail = $Detail }
    $status = if ($Ok) { "OK" } else { "MISSING/WARN" }
    Write-Host ("[{0}] {1} -- {2}" -f $status, $Item, $Detail)
}

Add-Check "git" ($null -ne (Test-Tool "git")) ($(if (Test-Tool "git") { Test-Tool "git" } else { "Install Git for Windows" }))
Add-Check "python" ($null -ne (Test-Tool "python")) ($(if (Test-Tool "python") { (& python --version 2>&1 | Out-String).Trim() } else { "Install Python 3.11" }))
$hasPy311 = $false
if (Test-Tool "py") {
    $py311Out = (& py -3.11 --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -eq 0) { $hasPy311 = $true }
    Add-Check "py -3.11" $hasPy311 $py311Out
} else {
    Add-Check "py launcher" $false "Python launcher (py) not found"
}
if ($Profile -in @("phase2-webapp", "advanced3d", "main")) {
    Add-Check "node" ($null -ne (Test-Tool "node")) ($(if (Test-Tool "node") { (& node --version 2>&1 | Out-String).Trim() } else { "Install Node.js LTS" }))
    Add-Check "npm" ($null -ne (Test-Tool "npm")) ($(if (Test-Tool "npm") { Test-Tool "npm" } else { "Install Node.js/npm" }))
}
if ($Profile -eq "training") {
    Add-Check "nvidia-smi" ($null -ne (Test-Tool "nvidia-smi")) ($(if (Test-Tool "nvidia-smi") { "GPU driver present" } else { "GPU driver not found (CPU-only checks possible)" }))
}
if ($Profile -eq "phase2-webapp") {
    Add-Check "psql" ($null -ne (Test-Tool "psql")) ($(if (Test-Tool "psql") { (& psql --version 2>&1 | Out-String).Trim() } else { "Install PostgreSQL 18 client/server" }))
}

$ExtRoot = if ($ExternalArtifactsRoot) { $ExternalArtifactsRoot } else { $RepoRoot }
if ($Profile -eq "training" -or $Profile -eq "main") {
    $tars = @(
        "data\cloud_packages\roadsense_pothole_v1.tar",
        "data\cloud_packages\roadsense_external_eval_v1.tar"
    )
    foreach ($rel in $tars) {
        $p = Join-Path $ExtRoot $rel
        Add-Check $rel (Test-Path -LiteralPath $p -PathType Leaf) ($(if (Test-Path -LiteralPath $p) { "$((Get-Item -LiteralPath $p).Length) bytes" } else { "Restore from approved Drive archive" }))
    }
    $ckpts = @(
        @{ Rel = "artifacts\checkpoints\EXP-001-LOCAL-CONT\best.pt"; Sha = "ce704526b6ef044caaecf3feb612ff8c50a70e096a191379b97c565fe048f7ec" },
        @{ Rel = "artifacts\checkpoints\EXP-001-LOCAL-CONT\latest.pt"; Sha = "c39707d4af82720b7596196025ed02dde9389bd15988ca03f8370e5f8c5ba33a" },
        @{ Rel = "artifacts\checkpoints\EXP-002\best.pt"; Sha = "4028724400668ed361589d1f52aeff4d1392a02ab19dc7419536867ec2a29da1" },
        @{ Rel = "artifacts\checkpoints\EXP-002\latest.pt"; Sha = "c0e90adb17734f98817676ddbfe958c999eddfdc6615366de46d35b0e7134a6a" }
    )
    foreach ($ck in $ckpts) {
        $p = Join-Path $ExtRoot $ck.Rel
        if (Test-Path -LiteralPath $p -PathType Leaf) {
            if ($Mode -eq "Verify") {
                $actual = (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower()
                Add-Check $ck.Rel ($actual -eq $ck.Sha) ($(if ($actual -eq $ck.Sha) { "SHA-256 verified" } else { "SHA-256 MISMATCH" }))
            } else {
                Add-Check $ck.Rel $true ("Present (" + (Get-Item -LiteralPath $p).Length + " bytes); run -Mode Verify to hash")
            }
        } else {
            Add-Check $ck.Rel $false "Missing (restore from approved external backup)"
        }
    }
}
if ($Profile -eq "phase2-webapp") {
    $envPath = Join-Path $ExtRoot "backend\.local\dev.env"
    Add-Check "backend\.local\dev.env" (Test-Path -LiteralPath $envPath -PathType Leaf) "Presence only (contents never read)"
    $keyPath = Join-Path $ExtRoot "backend\.local\backup.key"
    Add-Check "backend\.local\backup.key" (Test-Path -LiteralPath $keyPath -PathType Leaf) "Presence only (contents never read)"
}

if ($Mode -eq "Bootstrap") {
    if (-not $ApproveInstall) {
        Write-Host ""
        Write-Host "DRY-RUN: Pass -ApproveInstall to create virtual environments / install packages."
        Write-Host "No changes were made."
        exit 0
    }
    if (-not $hasPy311) { throw "Python 3.11 (py -3.11) is required for bootstrap." }
    if ($Profile -eq "training") {
        $venv = Join-Path $RepoRoot ".venv_yolo"
        if (-not (Test-Path -LiteralPath $venv)) {
            & py -3.11 -m venv $venv
            if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
        }
        $pyExe = Join-Path $venv "Scripts\python.exe"
        $lock = Join-Path $RepoRoot "requirements\yolo_windows_lock.txt"
        if (Test-Path -LiteralPath $lock) {
            & $pyExe -m pip install -r $lock
            if ($LASTEXITCODE -ne 0) { throw "pip install failed for yolo_windows_lock.txt" }
        }
    } else {
        $req = Join-Path $RepoRoot "backend\requirements.txt"
        if (Test-Path -LiteralPath $req) {
            $venv = Join-Path $RepoRoot ".venv_backend"
            if (-not (Test-Path -LiteralPath $venv)) {
                & py -3.11 -m venv $venv
                if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
            }
            $pyExe = Join-Path $venv "Scripts\python.exe"
            & $pyExe -m pip install -r $req
            if ($LASTEXITCODE -ne 0) { throw "pip install failed for backend/requirements.txt" }
        }
        $feLock = Join-Path $RepoRoot "frontend\package-lock.json"
        if (Test-Path -LiteralPath $feLock) {
            Push-Location (Join-Path $RepoRoot "frontend")
            try {
                if (-not (Test-Path -LiteralPath "node_modules")) {
                    & npm ci
                    if ($LASTEXITCODE -ne 0) { throw "npm ci failed" }
                } else {
                    Write-Host "[OK] frontend\node_modules already exists (idempotent skip)"
                }
            } finally {
                Pop-Location
            }
        }
    }
    Write-Host "Bootstrap completed. Re-run with -Mode Verify."
}

if ($Mode -eq "Verify") {
    $expectedInfo = "Expected dataset fingerprint: $ExpectedDatasetFp"
    Write-Host $expectedInfo
    if ($Profile -eq "training") {
        $pyExe = Join-Path $RepoRoot ".venv_yolo\Scripts\python.exe"
        if (Test-Path -LiteralPath $pyExe) {
            & $pyExe -m pytest -q tests/model_training/test_local_training_infra.py
        } else {
            Write-Host "[INFO] .venv_yolo not present yet; run -Mode Bootstrap -ApproveInstall first."
        }
    }
}

exit 0
