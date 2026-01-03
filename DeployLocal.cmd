@echo off
setlocal EnableExtensions

cd /d "%~dp0"
title Campus Market - Local Deploy

echo.
echo [1/3] Checking Docker ...
where docker >nul 2>&1
if errorlevel 1 (
  echo.
  echo Docker not found.
  echo Please install and start Docker Desktop, then run this again.
  echo https://www.docker.com/products/docker-desktop/
  echo.
  pause
  exit /b 1
)

docker version >nul 2>&1
if errorlevel 1 (
  echo.
  echo Docker is installed but the Docker Engine is not running.
  echo Please start Docker Desktop and wait until it is ready, then try again.
  echo.
  pause
  exit /b 1
)

docker compose version >nul 2>&1
if errorlevel 1 (
  docker-compose version >nul 2>&1
  if errorlevel 1 (
    echo.
    echo Docker Compose not found ^(docker compose / docker-compose^).
    echo Please upgrade Docker Desktop to a recent version.
    echo.
    pause
    exit /b 1
  )
)

echo.
echo [2/3] Deploying (this may pull images; please wait)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\deploy.ps1"
if errorlevel 1 (
  echo.
  echo Deploy failed. Please review the output above.
  echo.
  pause
  exit /b 1
)

echo.
echo [3/3] Opening: http://localhost:8084/
start "" "http://localhost:8084/"
echo.
echo Done. This window will close automatically.
timeout /t 5 >nul
exit /b 0

