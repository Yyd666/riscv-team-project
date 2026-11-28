@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYCMD="
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 set "PYCMD=python"
if not defined PYCMD (
  py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
  if not errorlevel 1 set "PYCMD=py -3"
)
if not defined PYCMD (
  echo [OptiPilot] 请安装 Python 3.10 或更新版本，并勾选 Add Python to PATH。
  if not defined CI pause
  exit /b 2
)
%PYCMD% -X utf8 -B desktop\bootstrap.py %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
  echo [OptiPilot] 启动未完成，请查看上述错误或 artifacts\desktop-launch.log 后重试。
  if not defined CI pause
)
exit /b %RESULT%
