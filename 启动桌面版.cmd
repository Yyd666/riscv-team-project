@echo off
setlocal
cd /d "%~dp0"

set "PYW="
if exist ".venv-foundation\Scripts\pythonw.exe" set "PYW=.venv-foundation\Scripts\pythonw.exe"
if not defined PYW if exist ".venv-desktop\Scripts\pythonw.exe" set "PYW=.venv-desktop\Scripts\pythonw.exe"
if defined PYW goto launch

set "PYCMD="
where py >nul 2>nul
if not errorlevel 1 set "PYCMD=py -3"
if not defined PYCMD (
  where python >nul 2>nul
  if not errorlevel 1 set "PYCMD=python"
)
if not defined PYCMD (
  echo.
  echo [OptiPilot] 没有找到 Python。
  echo 请安装 Python 3.10 或更高版本，并勾选 Add Python to PATH：
  echo https://www.python.org/downloads/windows/
  echo.
  pause
  exit /b 2
)

%PYCMD% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
  echo [OptiPilot] Python 版本过低，需要 3.10 或更高版本。
  pause
  exit /b 3
)

echo [OptiPilot] 首次运行，正在创建本地 Python 环境...
%PYCMD% -m venv .venv-desktop
if errorlevel 1 (
  echo [OptiPilot] 创建虚拟环境失败，请检查 Python 安装。
  pause
  exit /b 4
)

echo [OptiPilot] 正在安装桌面运行依赖，需要联网...
".venv-desktop\Scripts\python.exe" -m pip install --upgrade pip
".venv-desktop\Scripts\python.exe" -m pip install -r requirements-foundation.txt -r desktop\requirements-desktop.txt
if errorlevel 1 (
  echo [OptiPilot] 依赖安装失败，请检查网络后重试。
  pause
  exit /b 5
)
set "PYW=.venv-desktop\Scripts\pythonw.exe"

:launch
if not exist "desktop\app.py" (
  echo [OptiPilot] 找不到 desktop\app.py，请确认压缩包解压完整。
  pause
  exit /b 6
)
start "" "%PYW%" "desktop\app.py"
exit /b 0
