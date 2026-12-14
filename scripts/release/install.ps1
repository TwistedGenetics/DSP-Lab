# Isolated install of a DSP-Lab release-candidate bundle (V1.0 direction s7). Windows x64, PowerShell.
#
#   .\install.ps1 -Prefix C:\Tools\dsp-lab\1.0.0rc2 [-Python C:\Path\to\python.exe] [-WithTests]
#
# Run from the unpacked bundle directory (the one holding SHA256SUMS.txt). The same steps as install.sh: verify every
# file against SHA256SUMS.txt; CPython 3.13; a NEW virtual environment at -Prefix (refused if it exists); dependencies
# only from the hashed lock (runtime, or dev with -WithTests), binary wheels only; the wheel without dependencies or an
# index; pip check, version, config verify and a validate-lab smoke run. Nothing is written outside -Prefix.
# Uninstall: delete the -Prefix folder. Upgrade and rollback: a new prefix per version (docs/INSTALL_V1.md).
param([Parameter(Mandatory = $true)][string]$Prefix, [string]$Python = "", [switch]$WithTests)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Invoke-Checked { param([scriptblock]$Cmd) Write-Host "+ $($Cmd.ToString().Trim())"; & $Cmd | Out-Host; if ($LASTEXITCODE -ne 0) { throw "Command failed with exit code $LASTEXITCODE" } }
if (Test-Path -LiteralPath $Prefix) { throw "REFUSED: $Prefix already exists; choose a new prefix (an install never overwrites)" }
foreach ($line in Get-Content -LiteralPath "SHA256SUMS.txt") {
    if ($line.Trim() -eq "") { continue }
    $parts = $line -split "  ", 2
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $parts[1]).Hash.ToLowerInvariant()
    if ($actual -ne $parts[0]) { throw "REFUSED: $($parts[1]) does not match SHA256SUMS.txt" }
    Write-Host "$($parts[1]): OK"
}
$wheels = @(Get-ChildItem -Filter "dsp_lab-*-py3-none-any.whl")
if ($wheels.Count -ne 1) { throw "REFUSED: exactly one wheel expected" }
$lock = if ($WithTests) { "dev.lock.txt" } else { "runtime.lock.txt" }
if ($Python -eq "") { Invoke-Checked { py -3.13 check_python.py }; Invoke-Checked { py -3.13 -m venv $Prefix } }
else { Invoke-Checked { & $Python check_python.py }; Invoke-Checked { & $Python -m venv $Prefix } }
$py = Join-Path $Prefix "Scripts\python.exe"
$exe = Join-Path $Prefix "Scripts\dsp-lab.exe"
Invoke-Checked { & $py -m pip install --require-hashes --only-binary=:all: --no-input -r $lock }
Invoke-Checked { & $py -m pip install --no-deps --no-index --no-input $wheels[0].FullName }
Invoke-Checked { & $py -m pip check }
Invoke-Checked { & $exe --version }
Invoke-Checked { & $exe config verify }
Invoke-Checked { & $exe validate-lab --select "LAB-FFT-*" --out-dir (Join-Path $Prefix "install-smoke") }
Write-Host "DSP-Lab installed in $Prefix (run: $exe --help)"
