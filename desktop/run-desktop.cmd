@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv-foundation\Scripts\pythonw.exe" (
  echo Missing .venv-foundation. Create it and install requirements-foundation.txt first.
  pause
  exit /b 2
)
start "" ".venv-foundation\Scripts\pythonw.exe" "desktop\app.py"
