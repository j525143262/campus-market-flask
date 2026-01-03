$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location (Split-Path -Parent $repoRoot)

function New-RandomHex([int]$bytes = 32) {
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $data = New-Object byte[] $bytes
  $rng.GetBytes($data)
  return ($data | ForEach-Object { $_.ToString("x2") }) -join ""
}

function New-FernetKey() {
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $data = New-Object byte[] 32
  $rng.GetBytes($data)
  $b64 = [Convert]::ToBase64String($data)
  # urlsafe base64
  return $b64.Replace("+", "-").Replace("/", "_")
}

if (-not (Test-Path ".env")) {
  if (-not (Test-Path ".env.docker.example")) {
    throw "Missing .env.docker.example"
  }
  Copy-Item ".env.docker.example" ".env"
  Write-Host "Created .env from .env.docker.example"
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

$encryptionEnabled = $false
if ($envText -match "(?m)^ENCRYPTION_ENABLED=(.*)$") {
  $encryptionEnabled = ($Matches[1].Trim().ToLower() -eq "true")
}

if ($encryptionEnabled) {
  if ($envText -match "(?m)^DATA_ENCRYPTION_KEY=(.*)$") {
    $value = $Matches[1].Trim()
    if ([string]::IsNullOrWhiteSpace($value)) {
      $envText = [regex]::Replace($envText, "(?m)^DATA_ENCRYPTION_KEY=.*$", "DATA_ENCRYPTION_KEY=$(New-FernetKey)")
      Write-Host "Generated DATA_ENCRYPTION_KEY"
    }
  } else {
    $envText += "`nDATA_ENCRYPTION_KEY=$(New-FernetKey)`n"
    Write-Host "Added DATA_ENCRYPTION_KEY"
  }
}

Set-Content ".env" $envText -Encoding UTF8

try {
  docker compose version | Out-Null
  docker compose up -d --build
} catch {
  if (Get-Command docker-compose -ErrorAction SilentlyContinue) {
    docker-compose up -d --build
  } else {
    throw "Docker Compose not found (docker compose / docker-compose). Please upgrade Docker Desktop."
  }
}
Write-Host "Done. Open: http://localhost:8084/ (via Nginx)"
Write-Host "Direct app (bypass Nginx): http://localhost:3004/"
