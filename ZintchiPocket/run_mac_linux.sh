#!/bin/sh
cd "$(dirname "$0")"
PY=python3
while true; do
  echo "1) Run  2) Link Pocket SSID  3) Learn 60 days  4) Learn 100 days  5) Telegram  6) Sim  7) Test"
  echo "8) Learn from Pocket archive  9) Honest backtest  10) Import old chart CSV  11) AI tests  12) Run without AI  0) Exit"
  printf "Choose: "; read c
  case "$c" in
    1) $PY pocket_bot.py ;;
    2) $PY po_setup.py ;;
    3) $PY pocket_bot.py --learn 60 ;;
    4) $PY pocket_bot.py --learn 100 ;;
    5) $PY tg_setup.py ;;
    6) $PY pocket_bot.py --sim ;;
    7) $PY pocket_bot.py --test ;;
    8) $PY pocket_bot.py --learn-po ;;
    9) $PY pocket_bot.py --backtest ;;
    10) printf "CSV path: "; read f; printf "Asset (e.g. EURUSD_otc): "; read a; $PY pocket_bot.py --import "$f" "$a" ;;
    11) $PY -m zintchi_ai.tests ;;
    12) $PY pocket_bot.py --no-ai ;;
    0) exit 0 ;;
  esac
done
