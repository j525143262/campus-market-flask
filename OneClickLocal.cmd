@echo off
setlocal EnableExtensions

cd /d "%~dp0"
title Campus Market - One Click Local

where powershell >nul 2>&1
if errorlevel 1 (
  echo PowerShell not found.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_local.ps1"
if errorlevel 1 (
  echo.
  echo Failed. Please review the output above.
  pause
  exit /b 1
)

exit /b 0

