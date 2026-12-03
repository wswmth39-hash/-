#!/bin/sh
cd "$(dirname "$0")"
PY=python3
while true; do
  echo "1) Run  2) Link Pocket SSID  3) Learn 60 days  4) Learn 100 days  5) Telegram  6) Sim  7) Test  0) Exit"
  printf "Choose: "; read c
  case "$c" in
    1) $PY pocket_bot.py ;;
    2) $PY po_setup.py ;;
    3) $PY pocket_bot.py --learn 60 ;;
    4) $PY pocket_bot.py --learn 100 ;;
    5) $PY tg_setup.py ;;
    6) $PY pocket_bot.py --sim ;;
    7) $PY pocket_bot.py --test ;;
    0) exit 0 ;;
  esac
done
