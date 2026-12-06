#!/bin/bash
# Z-RB run 2: resumable queue in the pre-registered order. Safe to start again after any restart.
cd /opt/zrb
D=/home/user/-/ZintchiPocket/benchmark_zrb/run2
save() {
  mkdir -p $D && cp work/$1/$1_test* $D/ && cp work/$1/resume.log $D/$1_resume.log 2>/dev/null; cp rb.log $D/
  (cd /home/user/- && git add -f ZintchiPocket/benchmark_zrb/run2 && git commit -q -m "Z-RB run 2: $1 finished (raw results, unmodified)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01TuVh8uLzwp7sKyA8mNzjnV" && for i in 1 2 3 4; do git push -q -u origin ccr-1e5149ca-r7wfo2 && break; sleep $((i*5)); done) >> rb.log 2>&1
}
run() {
  L=$1
  [ -f $D/${L}_test.json ] && return 0
  until curl -sf localhost:11434/api/version >/dev/null; do echo "$(date -u +%FT%TZ) waiting for Ollama" >> rb.log; sleep 20; done
  echo "$(date -u +%FT%TZ) start/resume $L" >> rb.log
  python3 run_rb2.py "$@" >> rb.log 2>&1; echo "$(date -u +%FT%TZ) end $L rc=$?" >> rb.log
  if python3 check_run.py work/$L/${L}_test.jsonl >> rb.log 2>&1; then save $L; else echo "$(date -u +%FT%TZ) $L FAILED CHECK — queue stopped" >> rb.log; exit 1; fi
}
run dro test -
run baseline_current_r2 test qwen3.5:0.8b
run dro_nofb test -
run baseline_2b test qwen3.5:2b
run baseline_4b test qwen3.5:4b
run dro_2b test qwen3.5:2b
K=$(python3 -c "
import json; r=json.load(open('$D/dro_2b_test.json'))['records']
r=[x for x in r if not (x['kind']=='learn' and x['phase']=='a')]; print(max(2, round(sum(x['llm_calls'] for x in r)/len(r))))")
echo "vote K=$K" >> rb.log
K=$K run vote_2b test qwen3.5:2b
echo ALL_DONE >> rb.log
