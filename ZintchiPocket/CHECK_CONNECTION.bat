@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set PY=python
where python >nul 2>nul || set PY=py
if exist "%~dp0ZintchiPocket\pocket_bot.py" cd /d "%~dp0ZintchiPocket"
echo.
echo   Checking the connection to Pocket Option... (up to 1-2 minutes)
echo.
%PY% pocket_bot.py --po-check
echo.
echo   The result is saved in po_check.txt - send a screenshot of this window if it still fails.
pause
