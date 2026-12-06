#!/bin/bash
# Pre-registered dev ablation (appendix 1). Run ONLY after Z-RB run 2 is ALL_DONE and the Phase 0 report is written.
# S1 code was frozen into /opt/zrb/S1 from commit d87c455 on 2026-12-06 (5.9 reasoning, before the autonomous-evolution work); see FROZEN_FROM_COMMIT.
cd /opt/zrb
grep -q ALL_DONE rb.log || { echo "Z-RB not finished — refusing to start"; exit 1; }
D=/home/user/-/ZintchiPocket/benchmark_zrb/zrb2_dev
R=/home/user/-/ZintchiPocket/benchmark_zrb/runner_zrb2/run_zrb2.py
save() { mkdir -p $D && cp work2/$1/$1_dev* $D/ && cp work2/$1/resume.log $D/$1_resume.log 2>/dev/null; cp rb_dev.log $D/
  (cd /home/user/- && git add -f ZintchiPocket/benchmark_zrb/zrb2_dev && git commit -q -m "Z-RB2 dev: $1 finished (raw results)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01TuVh8uLzwp7sKyA8mNzjnV" && for i in 1 2 3 4; do git push -q && break; sleep $((i*5)); done) >> rb_dev.log 2>&1; }
run() { L=$1; shift; [ -f $D/${L}_dev.json ] && return 0
  until curl -sf localhost:11434/api/version >/dev/null; do sleep 20; done
  echo "$(date -u +%FT%TZ) start/resume $L $*" >> rb_dev.log
  python3 $R $L dev "$@" >> rb_dev.log 2>&1; echo "$(date -u +%FT%TZ) end $L rc=$?" >> rb_dev.log
  python3 -c "
import json,sys; rs=[json.loads(l) for l in open('work2/$L/${L}_dev.jsonl')]
bad=[r['id'] for r in rs if (r.get('trace') or {}).get('prompt_tokens',0)==0]
print('$L records',len(rs),'zero-token',len(bad)); sys.exit(0 if len(rs)==73 and not bad else 1)" >> rb_dev.log 2>&1 && save $L || { echo "$L FAILED CHECK — stopped" >> rb_dev.log; exit 1; }; }
run S0dev /opt/zrb/S0/ZintchiPocket
run S1dev /opt/zrb/S1/ZintchiPocket '{}'
for x in verify2 repair2 ask2 learn2 adapt2; do run S1dev-$x /opt/zrb/S1/ZintchiPocket "{\"$x\": false}"; done
echo DEV_DONE >> rb_dev.log
