#!/bin/sh
# ZintchiBot 5.8 — one-click launcher for Linux / macOS (same steps as RUN_ZINTCHI.bat).
cd "$(dirname "$0")" || exit 1
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys;sys.exit(0 if sys.version_info>=(3,8) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "[2/13] Python 3.8+ not found. Install it (Linux: sudo apt install python3 · macOS: python.org) and run again."
  exit 1
fi
export PYTHONIOENCODING=utf-8
case "$1" in
  stop|--stop) exec "$PY" zintchi_launcher.py --stop ;;
  *) exec "$PY" zintchi_launcher.py "$@" ;;
esac
