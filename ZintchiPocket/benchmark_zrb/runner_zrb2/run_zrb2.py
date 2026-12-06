"""Run the orchestrator on Z-RB2 (and optionally Z-RB dev) with a given config. Resumable like run_rb2.py.

usage: run_zrb2.py LABEL SPLIT CODE_DIR [CFG_JSON] [--nofb] [--parts A,B,L]
  SPLIT     dev | held   (held only for the final pre-registered evaluation)
  CODE_DIR  frozen copy of the ZintchiPocket folder to import (S0 = c17eb50, S1 = 5.9 at evaluation time)
  CFG_JSON  e.g. '{"verify2": false}' (only for code that has Orchestrator.CFG)
Outputs go to /opt/zrb/work2/LABEL/."""
import json, os, sys, time

label, split, code_dir = sys.argv[1], sys.argv[2], sys.argv[3]
rest = sys.argv[4:]
cfg = json.loads(rest[0]) if rest and rest[0].startswith("{") else None
nofb = "--nofb" in rest
parts = tuple(rest[rest.index("--parts") + 1].split(",")) if "--parts" in rest else ("A", "B", "L")
sys.path.insert(0, code_dir)
from zintchi_ai import rbench as R
from zintchi_ai.core import Core
from zintchi_ai.reason import Orchestrator
# the benchmark definition always comes from the frozen pre-registered file, not from the code under test
import importlib.util
spec = importlib.util.spec_from_file_location("zintchi_ai.zrb2", "/opt/zrb/zrb2_frozen/zintchi_ai/zrb2.py", submodule_search_locations=None)
Z = importlib.util.module_from_spec(spec); sys.modules["zintchi_ai.zrb2"] = Z
Z.__package__ = "zintchi_ai"; spec.loader.exec_module(Z)
assert Z.fingerprint()["held_tasks"] == "a3ad951e096752a5", "Z-RB2 held set differs from the pre-registered one"

W = "/opt/zrb/work2/" + label
os.makedirs(W, exist_ok=True); os.chdir(W)
log = os.path.join(W, "%s_%s.jsonl" % (label, split))


def load(f):
    return [json.loads(l) for l in open(f, encoding="utf-8")] if os.path.exists(f) else []


done = {(r["id"], r["phase"]): r for r in load(log)}
FBD = os.path.join(W, "feedback_done.jsonl")
# resume safety (same as run_rb2.py): restore the DB copy saved right after the last finished step
import sqlite3
SNAP, MARK = os.path.join(W, "state_after_last_step.db"), os.path.join(W, "state_after_last_step.n")


def counts():
    return "%d,%d" % (len(load(log)), len(load(FBD)))


if done:
    if os.path.exists(SNAP) and os.path.exists(MARK) and open(MARK).read().strip() == counts():
        for f in ("rb.db", "rb.db-wal", "rb.db-shm"):
            if os.path.exists(f):
                os.remove(f)
        src = sqlite3.connect(SNAP); dst = sqlite3.connect("rb.db"); src.backup(dst); dst.close(); src.close()
        how = "DB restored from snapshot after step %s" % counts()
    else:
        how = "DB used as found (no matching snapshot)"
    with open(os.path.join(W, "resume.log"), "a") as f:
        f.write("%s resume after %s (records,feedback); %s\n" % (time.strftime("%FT%TZ", time.gmtime()), counts(), how))
c = Core(host=None, path="rb.db", online=False, llm=True, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
o = Orchestrator(c, cfg=cfg) if cfg is not None else Orchestrator(c)
solver = o.solver(None)
if nofb:
    inner = solver
    solver = lambda t: inner(t)
tr = R.Tracer(c)


def snap():
    d = sqlite3.connect(SNAP + ".tmp"); c.st.c.backup(d); d.close()
    os.replace(SNAP + ".tmp", SNAP)
    with open(MARK + ".tmp", "w") as f:
        f.write(counts())
    os.replace(MARK + ".tmp", MARK)


_one0 = R._one


def _one_snap(*a, **k):
    rec = _one0(*a, **k)
    snap()
    return rec


R._one = _one_snap
recs = []
for p in ("A", "B"):
    if p in parts:
        for t in Z.tasks(p, split):
            recs.append(done.get((t["id"], "")) or R._one(solver, t, log, tracer=tr))
if "L" in parts:
    fbd = {e["id"] for e in load(FBD)}
    for t in Z.tasks("La", split):
        rec = done.get((t["id"], "a")) or R._one(solver, t, log, "a", tr)
        recs.append(rec)
        fb = getattr(solver, "feedback", None)
        if fb and t["id"] not in fbd:
            fb({"id": t["id"], "kind": "learn", "question": t["question"], "ok": rec["ok"], "truth": t["truth"], "lesson": t["lesson"],
                "answer": rec["answer"]})
            with open(FBD, "a") as f:
                f.write(json.dumps({"id": t["id"]}) + "\n")
            snap()
    for t in Z.tasks("Lb", split):
        recs.append(done.get((t["id"], "b")) or R._one(solver, t, log, "b", tr))
res = {"label": label, "split": split, "cfg": o.cfg if hasattr(o, "cfg") else None, "nofb": nofb, "records": recs, "summary": R.summarize(recs)}
st = {k: c.st.kv_get(k) for k in ("lesson_trials", "reason_lessons", "reason_feedback", "model_quality", "meta_methods")}
json.dump(st, open(os.path.join(W, "%s_%s.state.json" % (label, split)), "w"), ensure_ascii=False, indent=1, default=str)
json.dump(res, open(os.path.join(W, "%s_%s.json" % (label, split)), "w"), ensure_ascii=False, indent=1)
print(label, split, json.dumps(res["summary"]["acc"]))
