#!/bin/sh
cd "$(dirname "$0")"
command -v python3 >/dev/null 2>&1 || { echo "Install Python 3 from python.org first"; exit 1; }
echo "Zintchi Pocket 4 - the page opens at http://localhost:8000 (Ctrl+C to stop)"
python3 pocket_bot.py
