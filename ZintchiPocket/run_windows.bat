@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py
:menu
cls
echo ==================================================
echo            ZINTCHI POCKET 5  (Pocket Option - DEMO/REAL)
echo ==================================================
echo   1) Run the bot
echo   2) Link Pocket Option account (demo or real) (paste auth or token)
echo   3) Learn from the last 60 days
echo   4) Learn from the last 100 days
echo   5) Link Telegram (token + chat ID)
echo   6) Simulation mode (no platform)
echo   7) Self-test
echo   8) Learn from Pocket chart archive
echo   9) Honest backtest (on data the bot never saw)
echo  10) Import an old chart (CSV)
echo  11) AI system tests only
echo  12) Run the bot WITHOUT the AI system
echo  13) Check the Pocket Option connection (diagnose)
echo   0) Exit
echo ==================================================
set "c="
set /p c=Choose a number: 
if "%c%"=="1" (%PY% guardian.py & pause & goto menu)
if "%c%"=="2" (%PY% po_setup.py & pause & goto menu)
if "%c%"=="3" (%PY% pocket_bot.py --learn 60 & pause & goto menu)
if "%c%"=="4" (%PY% pocket_bot.py --learn 100 & pause & goto menu)
if "%c%"=="5" (%PY% tg_setup.py & pause & goto menu)
if "%c%"=="6" (%PY% guardian.py --sim & pause & goto menu)
if "%c%"=="7" (%PY% pocket_bot.py --test & pause & goto menu)
if "%c%"=="8" (%PY% pocket_bot.py --learn-po & pause & goto menu)
if "%c%"=="9" (%PY% pocket_bot.py --backtest & pause & goto menu)
if "%c%"=="10" (set /p f=CSV path: & set /p a=Asset e.g. EURUSD_otc: & goto imp)
if "%c%"=="11" (%PY% -m zintchi_ai.tests & pause & goto menu)
if "%c%"=="12" (%PY% guardian.py --no-ai & pause & goto menu)
if "%c%"=="13" (%PY% pocket_bot.py --po-check & pause & goto menu)
if "%c%"=="0" exit /b
goto menu
:imp
%PY% pocket_bot.py --import "%f%" "%a%"
pause
goto menu
