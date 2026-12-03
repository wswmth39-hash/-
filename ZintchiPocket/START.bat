@echo off
chcp 65001 >nul
title Zintchi Pocket 5
cd /d "%~dp0"
echo ==================================================
echo    ZINTCHI POCKET 5  -  Pocket Option (DEMO / REAL)
echo    Double-click this file to run everything.
echo ==================================================
set PY=
where python >nul 2>nul && set PY=python
if not defined PY where py >nul 2>nul && set PY=py
if not defined PY goto nopy
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
if errorlevel 1 goto nopy
if not exist "pocket_bot.py" goto nofiles
if not exist "candle_ai.py" goto nofiles
if not exist "zintchi_ai\core.py" goto nofiles
if not exist "guardian.py" goto nofiles
echo.
echo  The page opens in your browser: http://localhost:8000
echo  From the page or Telegram: accounts, auto trading, learning, journal.
echo  AI agents run in the background (Telegram: AUTONOMOUS AI CENTER).
echo  Keep this window open while the bot runs. Close it to stop.
echo.
%PY% guardian.py
echo.
echo The bot stopped. If you see an error above, send a screenshot of it.
pause
exit /b

:nopy
echo.
echo  Python 3 is not installed (or too old).
echo  Install it from python.org and tick "Add python.exe to PATH", then run START.bat again.
start "" "https://www.python.org/downloads/"
pause
exit /b

:nofiles
echo.
echo  Files are missing. Extract the WHOLE zip first (right-click - Extract All),
echo  then run START.bat from inside the extracted folder.
pause
exit /b
