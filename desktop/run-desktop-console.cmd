@echo off
call "%~dp0..\Start-Desktop.cmd" --console %*
exit /b %ERRORLEVEL%
