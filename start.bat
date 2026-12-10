@echo off
setlocal
cd /d "%~dp0"
if not exist .env copy .env.example .env
docker compose up --build
if errorlevel 1 (
  echo ClipForge could not start. Confirm Docker Desktop is running and review the error above.
  pause
)
