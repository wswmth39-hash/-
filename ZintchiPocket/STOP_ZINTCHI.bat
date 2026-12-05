@echo off
setlocal
chcp 65001 >nul
title ZintchiBot 5.8 - STOP
cd /d "%~dp0"
set "PY="
for %%P in ("%LOCALAPPDATA%\ZintchiPython\tools\python.exe" "%LOCALAPPDATA%\Programs\Python\Python312\python.exe") do if not defined PY if exist %%P set "PY=%%~P"
if not defined PY for /f "delims=" %%I in ('where python 2^>nul ^| find /v /i "WindowsApps"') do if not defined PY set "PY=%%I"
if not defined PY where py >nul 2>nul && set "PY=py"
if not defined PY (
  echo Python not found - nothing to stop.
  pause
  exit /b 1
)
"%PY%" "%~dp0zintchi_launcher.py" --stop
echo.
pause
endlocal
