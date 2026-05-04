$ErrorActionPreference = "Stop"

$Root = Resolve-Path "$PSScriptRoot\.."
$LogDir = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$BackendLog = Join-Path $LogDir "backend.log"
$FrontendLog = Join-Path $LogDir "frontend.log"

Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-ExecutionPolicy",
  "Bypass",
  "-Command",
  "Set-Location '$Root\backend'; python -m pip install -r requirements.txt; python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 *>&1 | Tee-Object -FilePath '$BackendLog'"
) -WindowStyle Hidden

Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-ExecutionPolicy",
  "Bypass",
  "-Command",
  "Set-Location '$Root\frontend'; if (-not (Test-Path 'node_modules')) { npm install }; npm run dev *>&1 | Tee-Object -FilePath '$FrontendLog'"
) -WindowStyle Hidden

Write-Host "Backend log: $BackendLog"
Write-Host "Frontend log: $FrontendLog"
