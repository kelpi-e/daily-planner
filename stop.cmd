@echo off
setlocal
cd /d "%~dp0" || goto failed
docker info >nul 2>&1
if not errorlevel 1 goto stop
tasklist /FI "IMAGENAME eq com.docker.backend.exe" /NH | findstr /I /L "com.docker.backend.exe" >nul
if not errorlevel 1 goto failed
echo Docker Desktop is not running.
exit /b 0

:stop
docker compose -f compose.yaml stop diary || goto failed
echo Diary stopped.
exit /b 0

:failed
echo Could not stop Diary. Check Docker Desktop.
pause
exit /b 1
