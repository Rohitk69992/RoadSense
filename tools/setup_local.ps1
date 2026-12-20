# RoadSense Local Windows Environment Setup (PowerShell)
# Creates isolated Python 3.11 venv(s) using uv and installs official PyTorch CUDA wheels.
param(
    [ValidateSet("yolo", "rfdetr", "rfdetr_plus", "dfine", "all")]
    [string]$EnvName = "yolo",
    [string]$TorchIndexUrl = "https://download.pytorch.org/whl/cu126"
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        throw "uv is not installed. Install uv from https://docs.astral.sh/uv/ or run pip inside a Python 3.11 venv."
    }
    $Targets = if ($EnvName -eq "all") { @("yolo", "rfdetr", "rfdetr_plus", "dfine") } else { @($EnvName) }
    foreach ($t in $Targets) {
        $VenvDir = ".venv_$t"
        if (-not (Test-Path "$VenvDir\Scripts\python.exe")) {
            Write-Host "Creating $VenvDir (Python 3.11)..."
            uv venv $VenvDir --python 3.11
        }
        $Py = "$VenvDir\Scripts\python.exe"
        Write-Host "Installing official PyTorch CUDA into $VenvDir..."
        uv pip install --python $Py torch torchvision --index-url $TorchIndexUrl
        $Req = "requirements\$t.txt"
        if (Test-Path $Req) {
            Write-Host "Installing $Req..."
            uv pip install --python $Py -r $Req
        }
        if (Test-Path "requirements\local.txt") {
            uv pip install --python $Py -r requirements\local.txt
        }
        Write-Host "Verifying CUDA inside $VenvDir..."
        & $Py -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
    }
} finally {
    Pop-Location
}
