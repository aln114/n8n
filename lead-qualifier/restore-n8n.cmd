@echo off
setlocal
title Restore n8n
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
if "%~1"=="" (
  echo Drag a backup file from the backups folder onto restore-n8n.cmd.
  goto fail
)
if /i not "%~x1"==".tar" (
  echo That is not an n8n backup. Its name should end in .tar
  goto fail
)
if not exist "%~1" (
  echo That file could not be found.
  goto fail
)
tar -tf "%~1" > "%TEMP%\n8n-backup-check.txt" 2>nul
findstr /c:".n8n/database.sqlite-wal" "%TEMP%\n8n-backup-check.txt" >nul
if errorlevel 1 (
  echo That file is not a complete n8n backup, so nothing was changed.
  goto fail
)
echo This replaces the workflows and keys in n8n now with the backup:
echo   %~nx1
echo Run backup-n8n.cmd first if you want to keep what is there now.
echo.
set answer=
set /p answer=Type YES to continue: 
if not "%answer%"=="YES" (
  echo Nothing was changed.
  goto fail
)
docker compose stop
docker compose create
if errorlevel 1 goto fail
docker cp - n8n:/home/node < "%~1"
if errorlevel 1 (
  echo The restore failed. Run it again with a good backup file.
  goto fail
)
docker compose start
if errorlevel 1 goto fail
echo.
echo Restored. Open http://localhost:5678 in a minute and sign in.
echo.
pause
exit /b 0

:fail
echo.
pause
exit /b 1
