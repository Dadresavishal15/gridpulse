param([string]$Python = "")
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path .venv/Scripts/python.exe)) {
    if ($Python) { & $Python -m venv .venv }
    else { py -3.11 -m venv .venv }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& .venv/Scripts/python.exe scripts/setup.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& .venv/Scripts/python.exe -m pip install -r requirements.txt -e .
exit $LASTEXITCODE
