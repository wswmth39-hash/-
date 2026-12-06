#!/bin/bash
# every 20 min: push in-progress runs (raw records + consistent DB copy) so a new container can resume mid-run
while true; do
  sleep 1200
  D=/home/user/-/ZintchiPocket/benchmark_zrb/run2_wip; mkdir -p $D
  for w in /opt/zrb/work/*/; do
    L=$(basename $w); [ -f /home/user/-/ZintchiPocket/benchmark_zrb/run2/${L}_test.json ] && continue
    mkdir -p $D/$L && cp $w/*_test.jsonl $w/*_test.trace.jsonl $w/resume.log $D/$L/ 2>/dev/null
    python3 -c "import sqlite3;s=sqlite3.connect('$w/rb.db');d=sqlite3.connect('$D/$L/rb.db');s.backup(d);d.close()" 2>/dev/null
  done
  (cd /home/user/- && git add -f ZintchiPocket/benchmark_zrb/run2_wip && git commit -q -m "Z-RB run 2: checkpoint of in-progress run (partial, for resume only)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01TuVh8uLzwp7sKyA8mNzjnV" && for i in 1 2 3 4; do git push -q && break; sleep $((i*5)); done) >> /opt/zrb/rb.log 2>&1
done
