$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent $scriptDir
Set-Location $repoRoot

function New-RandomHex([int]$bytes = 32) {
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $data = New-Object byte[] $bytes
  $rng.GetBytes($data)
  return ($data | ForEach-Object { $_.ToString("x2") }) -join ""
}

function Ensure-Command([string]$name, [string]$hint) {
  if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
    Write-Host ""
    Write-Host "Missing dependency: $name"
    Write-Host $hint
    throw "Missing dependency: $name"
  }
}

function Assert-Port-Free([int]$port) {
  $inUse = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
  if ($inUse) {
    $pid = ($inUse | Select-Object -First 1 -ExpandProperty OwningProcess)
    $proc = Get-Process -Id $pid -ErrorAction SilentlyContinue
    $pname = if ($proc) { $proc.ProcessName } else { "unknown" }
    throw "Port $port is already in use (PID=$pid, Process=$pname)."
  }
}

Ensure-Command "python" "Please install Python 3.11+ and make sure 'python' is in PATH."

Write-Host ""
Write-Host "[1/5] Checking ports..."
Assert-Port-Free 3004
Assert-Port-Free 8084

$venvDir = Join-Path $repoRoot "venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"

Write-Host ""
Write-Host "[2/5] Preparing venv..."
if (-not (Test-Path $venvPython)) {
  python -m venv venv
}

Write-Host ""
Write-Host "[3/5] Installing dependencies..."
& $venvPython -m pip install -U pip
& $venvPython -m pip install -r requirements.txt

Write-Host ""
Write-Host "[4/5] Preparing .env and initializing DB..."
if (-not (Test-Path ".env")) {
  if (Test-Path ".env.example") {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
  } else {
    Set-Content ".env" "" -Encoding UTF8
    Write-Host "Created empty .env"
  }
}

$envText = Get-Content ".env" -Raw -Encoding UTF8

if ($envText -match "(?m)^SECRET_KEY=(.*)$") {
  $value = $Matches[1].Trim()
  if ([string]::IsNullOrWhiteSpace($value) -or $value -match "(?i)(change-me|dev-secret|your-secret|change-this-in-production)") {
    $envText = [regex]::Replace($envText, "(?m)^SECRET_KEY=.*$", "SECRET_KEY=$(New-RandomHex 32)")
    Write-Host "Generated SECRET_KEY"
  }
} else {
  $envText += "`nSECRET_KEY=$(New-RandomHex 32)`n"
  Write-Host "Added SECRET_KEY"
}

if ($envText -notmatch "(?m)^FLASK_APP=") { $envText += "`nFLASK_APP=run.py`n" }
if ($envText -notmatch "(?m)^FLASK_ENV=") { $envText += "`nFLASK_ENV=development`n" }
if ($envText -notmatch "(?m)^APP_PORT=") { $envText += "`nAPP_PORT=3004`n" }
if ($envText -notmatch "(?m)^DATABASE_URL=") { $envText += "`nDATABASE_URL=sqlite:///campus_market.db`n" }

Set-Content ".env" $envText -Encoding UTF8

$env:FLASK_APP = "run.py"
$env:FLASK_ENV = "development"
$env:APP_PORT = "3004"
$env:DATABASE_URL = "sqlite:///campus_market.db"

& $venvPython -m flask db upgrade
& $venvPython -m flask init-categories
& $venvPython -m flask seed-demo-users

Write-Host ""
Write-Host "[5/5] Starting app and proxy..."
Start-Process -FilePath "cmd.exe" -WorkingDirectory $repoRoot -ArgumentList "/k", "set APP_PORT=3004&&`"$venvPython`" run.py" -WindowStyle Normal
Start-Sleep -Seconds 2
Start-Process -FilePath "cmd.exe" -WorkingDirectory $repoRoot -ArgumentList "/k", "`"$venvPython`" scripts\\tcp_proxy.py --listen 0.0.0.0:8084 --target 127.0.0.1:3004" -WindowStyle Normal

Start-Sleep -Seconds 1
Start-Process "http://127.0.0.1:8084/"

Write-Host ""
Write-Host "Done."
Write-Host "Frontend: http://127.0.0.1:8084/auth/login"
Write-Host "Admin   : http://127.0.0.1:8084/admin/login"

