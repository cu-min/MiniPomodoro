@echo off
setlocal
cd /d "%~dp0"

where node >nul 2>nul
if not %errorlevel%==0 (
  echo [MiniPomodoro] Node.js 18+ is required: https://nodejs.org/
  pause
  exit /b 1
)

if not exist "node_modules\electron" (
  echo [MiniPomodoro] Installing dependencies on first run...
  call npm install
  if not %errorlevel%==0 (
    echo [MiniPomodoro] Dependency installation failed. Check network and retry.
    pause
    exit /b 1
  )
)

echo [MiniPomodoro] Launching desktop widget...
start "" node "%~dp0bin\minipomodoro.js"
