@echo off
setlocal
cd /d "%~dp0.."
".venv-foundation\Scripts\python.exe" "desktop\app.py" %*
pause
