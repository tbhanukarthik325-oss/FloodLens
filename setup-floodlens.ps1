$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

# Some managed Windows machines inherit an SSL debug-key path that blocks pip.
# Clearing it here affects this setup process only.
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue

$virtualEnvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $virtualEnvPython)) {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if (-not $launcher) {
        $launcher = Get-Command python -ErrorAction SilentlyContinue
    }
    if (-not $launcher) {
        Write-Host "Install Python 3.10 or newer, then run this script again." -ForegroundColor Yellow
        exit 1
    }
    & $launcher.Source -m venv .venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $virtualEnvPython -m ensurepip --upgrade
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $virtualEnvPython -m pip install -r backend\requirements.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "FloodLens setup is complete. Run .\start-floodlens.ps1 to start the app." -ForegroundColor Green
