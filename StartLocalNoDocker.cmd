@echo off
setlocal EnableExtensions

cd /d "%~dp0"
title Campus Market - Local Start (No Docker)

echo.
echo This script starts:
echo - App   : http://127.0.0.1:3004/
echo - Proxy : http://127.0.0.1:8084/  (8084 -> 3004)
echo.

where python >nul 2>&1
if errorlevel 1 (
  echo Python not found in PATH.
  pause
  exit /b 1
)

echo Checking ports...
powershell -NoProfile -Command "$p=@(3004,8084); foreach($x in $p){ if(Get-NetTCPConnection -State Listen -LocalPort $x -ErrorAction SilentlyContinue){ Write-Host \"Port $x is already in use.\"; exit 2 } }; exit 0"
if errorlevel 1 (
  echo.
  echo Please stop the processes using ports 3004/8084 and try again.
  pause
  exit /b 1
)

echo.
echo Starting app on 3004...
start "CampusMarket App (3004)" cmd /k "set APP_PORT=3004&&python run.py"

echo Waiting a moment...
timeout /t 2 >nul

echo.
echo Starting proxy on 8084...
start "CampusMarket Proxy (8084->3004)" cmd /k "python scripts\\tcp_proxy.py --listen 0.0.0.0:8084 --target 127.0.0.1:3004"

echo.
echo Opening: http://127.0.0.1:8084/
start "" "http://127.0.0.1:8084/"

echo.
echo Done.
exit /b 0

