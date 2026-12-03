@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py
:menu
cls
echo ==================================================
echo            ZINTCHI POCKET 2  (Pocket Option - DEMO)
echo ==================================================
echo   1) Run the bot
echo   2) Link Pocket Option demo account (paste auth or token)
echo   3) Learn from the last 60 days
echo   4) Learn from the last 100 days
echo   5) Link Telegram (token + chat ID)
echo   6) Simulation mode (no platform)
echo   7) Self-test
echo   0) Exit
echo ==================================================
set "c="
set /p c=Choose a number: 
if "%c%"=="1" (%PY% pocket_bot.py & pause & goto menu)
if "%c%"=="2" (%PY% po_setup.py & pause & goto menu)
if "%c%"=="3" (%PY% pocket_bot.py --learn 60 & pause & goto menu)
if "%c%"=="4" (%PY% pocket_bot.py --learn 100 & pause & goto menu)
if "%c%"=="5" (%PY% tg_setup.py & pause & goto menu)
if "%c%"=="6" (%PY% pocket_bot.py --sim & pause & goto menu)
if "%c%"=="7" (%PY% pocket_bot.py --test & pause & goto menu)
if "%c%"=="0" exit /b
goto menu
