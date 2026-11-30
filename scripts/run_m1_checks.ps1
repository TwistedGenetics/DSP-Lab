# Runs the complete M1 evidence set and writes it to results\m1\<platform-tag>\.
# Never masks failures: exits non-zero if pytest or validate-lab do.
param([string]$Python = "")
Set-Location (Join-Path $PSScriptRoot "..")
if ($Python -eq "") { $Python = Join-Path (Get-Location) ".venv\Scripts\python.exe" }
$tag = & $Python -c "import sys, platform; print(f'{sys.platform}-{platform.machine().lower()}')"
$out = Join-Path "results\m1" $tag
New-Item -ItemType Directory -Force -Path $out | Out-Null
& $Python -m dsp_lab env | Out-File -Encoding utf8 (Join-Path $out "environment.json")
& $Python -m pip freeze --all | Out-File -Encoding utf8 (Join-Path $out "pip-freeze.txt")
& $Python -m pytest "--junitxml=$out\pytest-junit.xml" 2>&1 | Tee-Object -FilePath (Join-Path $out "pytest.log")
$pytestRc = $LASTEXITCODE
& $Python -m dsp_lab validate-lab --out-dir $out 2>&1 | Tee-Object -FilePath (Join-Path $out "validate-lab.log")
$valRc = $LASTEXITCODE
"pytest exit=$pytestRc validate-lab exit=$valRc" | Tee-Object -FilePath (Join-Path $out "exit-codes.txt")
if ($pytestRc -ne 0 -or $valRc -ne 0) { exit 1 }
