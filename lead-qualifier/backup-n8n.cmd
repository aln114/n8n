@echo off
setlocal
title Back up n8n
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
set stamp=
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HHmmss"') do set stamp=%%i
if not defined stamp (
  echo Could not read the date, so no backup was made.
  goto fail
)
if not exist backups mkdir backups
set "file=backups\n8n-%stamp%.tar"

echo Stopping n8n for a moment so the copy is complete...
docker compose stop
if errorlevel 1 goto fail
docker cp n8n:/home/node/.n8n - > "%file%"
set result=%errorlevel%
echo Starting n8n again...
docker compose start
tar -tf "%file%" > "%TEMP%\n8n-backup-check.txt" 2>nul
findstr /c:".n8n/database.sqlite-wal" "%TEMP%\n8n-backup-check.txt" >nul
if errorlevel 1 set result=1
if not "%result%"=="0" (
  ren "%file%" "FAILED-n8n-%stamp%.tar"
  echo The backup failed. The lines above say why.
  goto fail
)
echo.
echo Saved %file%
echo It holds your workflows AND the keys to your accounts. Keep it private.
echo Copy it to a USB stick too, in case this PC breaks.
echo.
pause
exit /b 0

:fail
echo.
pause
exit /b 1
