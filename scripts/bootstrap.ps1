# Reproducible install of DSP-Lab M1 into .\.venv (Windows x64).
# Usage (PowerShell):  .\scripts\bootstrap.ps1            # uses "py -3.13"
#                      .\scripts\bootstrap.ps1 -Python C:\Path\to\python.exe
# LAB-M1-009: CPython 3.13 only (reference patch in .python-version).
# LAB-M1-010: dependencies only from the SHA-256 hashed locks, binary wheels only.
param([string]$Python = "")
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
# Echo each command and route native output through the host so transcripts (CI bootstrap.log) capture it.
function Invoke-Checked { param([scriptblock]$Cmd) Write-Host "+ $($Cmd.ToString().Trim())"; & $Cmd | Out-Host; if ($LASTEXITCODE -ne 0) { throw "Command failed with exit code $LASTEXITCODE" } }
if ($Python -eq "") { Invoke-Checked { py -3.13 -m venv .venv } } else { Invoke-Checked { & $Python -m venv .venv } }
$py = Join-Path (Get-Location) ".venv\Scripts\python.exe"
Invoke-Checked { & $py scripts\check_python.py }
Invoke-Checked { & $py -m pip install --require-hashes --only-binary=:all: --no-input -r requirements\dev.lock.txt }
Invoke-Checked { & $py -m pip install --no-deps --no-build-isolation --no-input -e . }
Invoke-Checked { & $py -m pip check }
Invoke-Checked { & $py -m dsp_lab env }
