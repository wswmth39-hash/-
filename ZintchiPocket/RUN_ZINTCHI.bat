@echo off
setlocal EnableExtensions
chcp 65001 >nul
title ZintchiBot 5.8 - RUN
cd /d "%~dp0"
rem ================================================================
rem  ZINTCHIBOT 5.8 - one-click local launcher (no questions asked)
rem  Steps 1-2 (Windows + Python) run here; steps 3-13 run in
rem  zintchi_launcher.py: Ollama, models, cloud block, bot, web, checks.
rem  No passwords or Telegram token in this file. Nothing is deleted.
rem ================================================================
if not exist "logs" mkdir "logs"
set "LOGF=%~dp0logs\launcher.log"
set "PYVER=3.12.10"
set "PYLOCAL=%LOCALAPPDATA%\ZintchiPython"
echo ==============================================================
echo   ZINTCHIBOT 5.8  -  starting everything automatically
echo ==============================================================
echo.
echo [1/13] Operating system
ver | find "Version 10." >nul
if errorlevel 1 (
  echo    FAIL Windows 10 or 11 is required.
  echo %date% %time% FAIL windows version >>"%LOGF%"
  goto :theend
)
if /i "%PROCESSOR_ARCHITECTURE%"=="x86" if not defined PROCESSOR_ARCHITEW6432 (
  echo    FAIL 64-bit Windows is required.
  goto :theend
)
echo    OK  Windows 10/11, %PROCESSOR_ARCHITECTURE%
echo.
echo [2/13] Python
call :findpy
if defined PY goto :havepy
echo    .. Python 3.8+ not found - installing Python %PYVER% for this user only (no admin)
echo %date% %time% python missing, installing >>"%LOGF%"
where winget >nul 2>nul
if not errorlevel 1 (
  echo    .. trying winget
  winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity >>"%LOGF%" 2>&1
  call :findpy
  if defined PY goto :havepy
)
echo    .. downloading the official installer from python.org
call :dl "https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-amd64.exe" "%~dp0downloads\python-%PYVER%-amd64.exe"
if exist "%~dp0downloads\python-%PYVER%-amd64.exe" (
  "%~dp0downloads\python-%PYVER%-amd64.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=0 >>"%LOGF%" 2>&1
  call :findpy
  if defined PY goto :havepy
)
echo    .. last resort: portable Python from the official NuGet package
call :dl "https://api.nuget.org/v3-flatcontainer/python/%PYVER%/python.%PYVER%.nupkg" "%~dp0downloads\python.%PYVER%.zip"
if exist "%~dp0downloads\python.%PYVER%.zip" (
  if not exist "%PYLOCAL%" mkdir "%PYLOCAL%"
  tar -xf "%~dp0downloads\python.%PYVER%.zip" -C "%PYLOCAL%" >>"%LOGF%" 2>&1
  call :findpy
  if defined PY goto :havepy
)
echo    FAIL Could not install Python automatically. Reason: see logs\launcher.log
echo         (no internet, or downloads blocked). Install Python 3.12 from python.org and run again.
goto :theend

:havepy
for /f "delims=" %%v in ('call "%PY%" -c "import sys;print(sys.version.split()[0])"') do echo    OK  Python %%v  (%PY%)
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
"%PY%" "%~dp0zintchi_launcher.py" %*
set "RC=%ERRORLEVEL%"
if "%RC%"=="0" goto :done
echo.
echo  Launcher finished with code %RC%. Details: logs\launcher.log
:theend
echo.
echo  Press any key to close this window.
pause >nul
:done
endlocal
exit /b

rem ---------- find a working Python 3.8+ (skips the Microsoft Store stub) ----------
:findpy
set "PY="
for %%P in ("%PYLOCAL%\tools\python.exe" "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" "%LOCALAPPDATA%\Programs\Python\Python310\python.exe") do (
  if not defined PY if exist %%P (
    %%P -c "import sys;sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul && set "PY=%%~P"
  )
)
if defined PY exit /b 0
for /f "delims=" %%I in ('where python 2^>nul') do (
  if not defined PY (
    echo %%I | find /i "WindowsApps" >nul
    if errorlevel 1 (
      "%%I" -c "import sys;sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul && set "PY=%%I"
    )
  )
)
if defined PY exit /b 0
where py >nul 2>nul
if not errorlevel 1 (
  for /f "delims=" %%I in ('py -3 -c "import sys;print(sys.executable) if sys.version_info>=(3,8) else None" 2^>nul') do set "PY=%%I"
)
exit /b 0

rem ---------- download with 4 tries (curl.exe ships with Windows 10+, PowerShell as fallback) ----------
:dl
if not exist "%~dp0downloads" mkdir "%~dp0downloads"
if exist "%~2" exit /b 0
for /l %%i in (1,1,4) do (
  if not exist "%~2" (
    curl.exe -L --fail --retry 2 -C - -o "%~2.part" "%~1" >>"%LOGF%" 2>&1 && move /y "%~2.part" "%~2" >nul
    if not exist "%~2" powershell -NoProfile -ExecutionPolicy Bypass -Command "try{Invoke-WebRequest -UseBasicParsing -Uri '%~1' -OutFile '%~2.part'; Move-Item -Force '%~2.part' '%~2'}catch{exit 1}" >>"%LOGF%" 2>&1
    if not exist "%~2" (
      echo    .. download try %%i/4 failed
      timeout /t 5 /nobreak >nul
    )
  )
)
exit /b 0
