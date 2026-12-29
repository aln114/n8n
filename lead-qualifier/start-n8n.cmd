@echo off
setlocal
title Start n8n
cd /d "%~dp0"
if not exist docker-compose.yml (
  echo docker-compose.yml is missing. Keep this file in the same folder as it.
  goto fail
)
where docker >nul 2>nul
if errorlevel 1 (
  echo Docker Desktop is not installed yet. Follow Step A of the guide.
  goto fail
)
docker info >nul 2>nul
if not errorlevel 1 goto up
echo Starting Docker Desktop. This can take a few minutes...
start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
set tries=0
:waitdocker
ping -n 6 127.0.0.1 >nul
docker info >nul 2>nul
if not errorlevel 1 goto up
set /a tries+=1
if %tries% lss 60 goto waitdocker
echo Docker Desktop did not start. Open it yourself, then try again.
goto fail

:up
echo Starting n8n. The first time downloads about 300 MB...
docker compose up -d
if errorlevel 1 (
  echo n8n did not start. The lines above say why.
  goto fail
)
set tries=0
:waitn8n
curl -s -f -o nul http://localhost:5678/healthz/readiness
if not errorlevel 1 goto ready
ping -n 3 127.0.0.1 >nul
set /a tries+=1
if %tries% lss 60 goto waitn8n
echo n8n is taking long. Wait a minute, then open http://localhost:5678
goto fail

:ready
findstr /c:"YOUR-PC.YOUR-TAILNET" docker-compose.yml >nul
if not errorlevel 1 (
  echo.
  echo Note: docker-compose.yml still has the example address.
  echo That is fine for practice. Do Step B before the lead qualifier.
)
echo.
echo n8n is running at http://localhost:5678
start "" http://localhost:5678
ping -n 9 127.0.0.1 >nul
exit /b 0

:fail
echo.
pause
exit /b 1
