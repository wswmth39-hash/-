"""يشغّل Z-RB على حل معيّن ويحفظ النتائج بمجلد المشروع rbench_results/."""
import json, os, sys, tempfile, time
sys.path.insert(0, "/tmp/claude-0/-home-user--/2b7ce44a-1028-5293-963e-72e3f25656d1/scratchpad/bench_snapshot/ZintchiPocket")   # frozen snapshot of 820060b: bot development cannot affect the benchmark
from zintchi_ai import rbench as R
from zintchi_ai.core import Core
label, split = sys.argv[1], sys.argv[2]
model = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
kinds = sys.argv[4].split(",") if len(sys.argv) > 4 else None
OUT = "/home/user/-/ZintchiPocket/rbench_results"
d = tempfile.mkdtemp(); os.chdir(d)
c = Core(host=None, path="rb.db", online=False, llm=True, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
if label.startswith("baseline"):
    solver = R.current_solver(c, model)
elif label.startswith("vote"):                       # ضابط نفس عدد الاستدعاءات بدون منسّق
    solver = R.current_solver(c, model, samples=int(os.environ["K"]))
else:
    from zintchi_ai.reason import Orchestrator
    o = Orchestrator(c)
    solver = o.solver(model)
    if label.endswith("_nofb"):                      # مقارنة التعلّم: نفس المنسّق بدون تغذية راجعة (بدون دروس)
        inner = solver
        solver = lambda t: inner(t)
log = os.path.join(OUT, "%s_%s.jsonl" % (label, split))
for f in (log, log[:-6] + '.trace.jsonl'):
    if os.path.exists(f): os.remove(f)
tr = R.Tracer(c)                                  # سجل خام لكل محاولة (مراقبة فقط)
res = R.run(solver, split, label, kinds, log, tracer=tr)
# حالة النظام بعد التشغيل (الدروس واختباراتها، جودة النماذج المقاسة، ترتيب الطرق) — للتحليل
st = {k: c.st.kv_get(k) for k in ("lesson_trials", "reason_lessons", "reason_feedback", "model_quality", "meta_methods")}
st["lessons"] = c.st.rows("SELECT id, title, body, tags FROM knowledge WHERE tags LIKE '%rtype:%'")
json.dump(st, open(os.path.join(OUT, "%s_%s.state.json" % (label, split)), "w"), ensure_ascii=False, indent=1, default=str)
json.dump({k: v for k, v in res.items()}, open(os.path.join(OUT, "%s_%s.json" % (label, split)), "w"), ensure_ascii=False, indent=1)
print(label, split, json.dumps(res["summary"]["acc"]), json.dumps({k: v["acc"] for k, v in res["summary"]["by_kind"].items()}))
