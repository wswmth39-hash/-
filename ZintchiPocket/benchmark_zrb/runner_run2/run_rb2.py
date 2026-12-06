"""Z-RB runner, run 2 (resumable). Same solver construction as run_rb.py from run 1.
Differences from run_rb.py (runner only, frozen benchmark code is untouched):
  - the run's database and raw logs live in a persistent directory /opt/zrb/work/<label>,
    so a run killed by a worker restart resumes at the problem that was interrupted
    (finished problems are not re-solved; the interrupted one is solved again from the start);
  - every resume point is written to resume.log for the report.
The loop below mirrors rbench.run / rbench.learn_protocol exactly, only skipping finished records."""
import json, os, sys, time
sys.path.insert(0, "/opt/zrb/bench_snapshot/ZintchiPocket")   # frozen snapshot of 820060b
from zintchi_ai import rbench as R
from zintchi_ai.core import Core

label, split = sys.argv[1], sys.argv[2]
model = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
W = "/opt/zrb/work/" + label
os.makedirs(W, exist_ok=True); os.chdir(W)
log = os.path.join(W, "%s_%s.jsonl" % (label, split))
trace = log[:-6] + ".trace.jsonl"

def load(f):
    return [json.loads(l) for l in open(f, encoding="utf-8")] if os.path.exists(f) else []

done = {(r["id"], r["phase"]): r for r in load(log)}
fb_done = {e["id"] for e in load(trace) if e.get("phase") == "feedback"}
# Resume safety: the database is restored to the copy saved right after the last finished step (problem record or
# feedback step), so a step interrupted mid-way leaves no trace (no double learning updates, no partial state).
import sqlite3
SNAP = os.path.join(W, "state_after_last_step.db")
MARK = os.path.join(W, "state_after_last_step.n")


def counts():
    return "%d,%d" % (len(load(log)), sum(1 for e in load(trace) if e.get("phase") == "feedback"))


if done:
    if os.path.exists(SNAP) and os.path.exists(MARK):
        m = open(MARK).read().strip()
        if m == counts():
            for f in ("rb.db", "rb.db-wal", "rb.db-shm"):
                if os.path.exists(f):
                    os.remove(f)
            src = sqlite3.connect(SNAP); dst = sqlite3.connect("rb.db"); src.backup(dst); dst.close(); src.close()
            restored = "DB restored from snapshot taken after step (records,feedback)=%s" % m
        else:
            restored = "DB snapshot %s != current %s: NOT restored (state used as found)" % (m, counts())
    else:
        restored = "no DB snapshot existed (state used as found)"
    with open(os.path.join(W, "resume.log"), "a") as f:
        f.write("%s resume after %d finished records, %d feedback steps; %s\n" % (time.strftime("%FT%TZ", time.gmtime()), len(done), len(fb_done), restored))

c = Core(host=None, path="rb.db", online=False, llm=True, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
if label.startswith("baseline"):
    solver = R.current_solver(c, model)
elif label.startswith("vote"):
    solver = R.current_solver(c, model, samples=int(os.environ["K"]))
else:
    from zintchi_ai.reason import Orchestrator
    o = Orchestrator(c)
    solver = o.solver(model)
    if label.endswith("_nofb"):
        inner = solver
        solver = lambda t: inner(t)          # no .feedback attribute → learning protocol gives no feedback
tr = R.Tracer(c)


def snap():
    d = sqlite3.connect(SNAP + ".tmp"); c.st.c.backup(d); d.close()
    os.replace(SNAP + ".tmp", SNAP)
    with open(MARK + ".tmp", "w") as f:
        f.write(counts())
    os.replace(MARK + ".tmp", MARK)


_one0 = R._one


def _one_snap(*a, **k):
    rec = _one0(*a, **k)                 # the record is appended to the log inside _one
    snap()
    return rec


R._one = _one_snap

recs = []
for t in R.tasks(split):
    recs.append(done.get((t["id"], "")) or R._one(solver, t, log, tracer=tr))
for t in R.learn_tasks("learn_a"):
    rec = done.get((t["id"], "a")) or R._one(solver, t, log, "a", tr)
    recs.append(rec)
    fb = getattr(solver, "feedback", None)
    if fb and t["id"] not in fb_done:
        tr.begin(); t1 = time.time()
        fb({"id": t["id"], "kind": "learn", "question": t["question"], "ok": rec["ok"], "truth": t["truth"], "lesson": t["lesson"], "answer": rec["answer"]})
        ev = tr.end()
        with open(trace, "a", encoding="utf-8") as f:
            f.write(json.dumps({"id": t["id"], "phase": "feedback", "sec": round(time.time() - t1, 2), "events": ev,
                                "summary": R.trace_summary(ev, time.time() - t1)}, ensure_ascii=False) + "\n")
        snap()
for t in R.learn_tasks("learn_b"):
    recs.append(done.get((t["id"], "b")) or R._one(solver, t, log, "b", tr))

res = {"label": label, "split": split, "ts": time.time(), "records": recs, "summary": R.summarize(recs)}
st = {k: c.st.kv_get(k) for k in ("lesson_trials", "reason_lessons", "reason_feedback", "model_quality", "meta_methods")}
st["lessons"] = c.st.rows("SELECT id, title, body, tags FROM knowledge WHERE tags LIKE '%rtype:%'")
json.dump(st, open(os.path.join(W, "%s_%s.state.json" % (label, split)), "w"), ensure_ascii=False, indent=1, default=str)
json.dump(res, open(os.path.join(W, "%s_%s.json" % (label, split)), "w"), ensure_ascii=False, indent=1)
print(label, split, json.dumps(res["summary"]["acc"]), json.dumps({k: v["acc"] for k, v in res["summary"]["by_kind"].items()}))
