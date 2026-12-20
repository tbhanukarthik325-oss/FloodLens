$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$virtualEnvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (Test-Path -LiteralPath $virtualEnvPython) {
    $python = $virtualEnvPython
} else {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if (-not $launcher) {
        $launcher = Get-Command python -ErrorAction SilentlyContinue
    }
    if (-not $launcher) {
        Write-Host "Install Python 3.10 or newer, then run this script again." -ForegroundColor Yellow
        exit 1
    }
    $python = $launcher.Source
}
& $python -c "import fastapi, uvicorn" *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "FloodLens dependencies are missing. Run:" -ForegroundColor Yellow
    Write-Host "  py -m pip install -r backend\requirements.txt"
    exit 1
}

Write-Host "FloodLens is starting on http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "To open it on another device on this Wi-Fi, use this computer's IPv4 address and port 8000."
& $python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
