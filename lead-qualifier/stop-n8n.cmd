@echo off
setlocal
title Stop n8n
cd /d "%~dp0"
if not exist docker-compose.yml (
  echo docker-compose.yml is missing. Keep this file in the same folder as it.
  goto fail
)
docker info >nul 2>nul
if errorlevel 1 (
  echo Docker is not running. Double-click start-n8n.cmd first.
  goto fail
)
docker compose stop
if errorlevel 1 goto fail
echo.
echo n8n is stopped. Your workflows and keys are kept.
ping -n 6 127.0.0.1 >nul
exit /b 0

:fail
echo.
pause
exit /b 1
