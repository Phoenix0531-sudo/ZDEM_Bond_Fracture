$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot
$Python = if ($env:PYTHON) { $env:PYTHON } else { "python" }

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [scriptblock] $Command
    )

    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code $LASTEXITCODE"
    }
}

Write-Host "Checking Python syntax..."
Invoke-Checked { & $Python -m compileall -q main.py core visualizer }

Write-Host "Checking core imports..."
Invoke-Checked { & $Python -B -c "from core.parser import scan_directory; from core.calculator import compute_damage_series; print('core import ok')" }

Write-Host "Checking GUI dependencies..."
Invoke-Checked { & $Python -B -c "import numpy, pyqtgraph; from PyQt5 import QtCore; print('gui dependencies ok')" }

Write-Host "All checks passed."
