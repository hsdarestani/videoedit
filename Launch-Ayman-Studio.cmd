@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup-Development.ps1 once before launching the source project.
  pause
  exit /b 1
)
if not exist "dist\index.html" call npm run build
call npm start
