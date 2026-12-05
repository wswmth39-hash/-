# -*- coding: utf-8 -*-
"""اختبارات منسّق التفكير (بدون نموذج لغوي): الأدوات، العزل، المنتقد، الموجّه، التعلّم المثبت، وحدود الميزانية.
تشغيل: python -m zintchi_ai.tests_reason"""
import os
import shutil
import sys
import tempfile

from . import reason as RZ
from .core import Core


class FakeRouter:
    """موجّه وهمي: يرجع ردود مبرمجة حسب المرحلة (عشان نختبر منطق المنسّق نفسه بدون نموذج)."""
    enabled = True

    def __init__(s, script):
        s.script, s.calls = script, []

    def probe(s, force=False):
        return [{"name": "m:2b", "b": 2.0}, {"name": "m:4b", "b": 4.0}]

    def call(s, model, prompt, system="", want_json=False, max_tokens=700, temperature=0.2, think=False, timeout=600, seed=0):
        s.calls.append((model, prompt[:60]))
        for key, out in s.script:
            if key in prompt:
                return (out(prompt) if callable(out) else out), {"model": model, "tokens": 10, "ms": 1, "err": None}
        return None, {"model": model, "tokens": 0, "ms": 1, "err": "none"}


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_rz_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (التفكير): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


def _run(check):
    # ---------- الأدوات والعزل ----------
    check(RZ.answer_line(RZ.pyexec("from fractions import Fraction\nprint('ANSWER:', Fraction(7, 2) * 2)")["out"]) == "7", "تنفيذ بايثون معزول يرجع الجواب")
    for bad in ("import os\nprint(os.listdir('/'))", "open('x','w')", "__import__('socket')", "print(().__class__.__bases__)"):
        check(not RZ.pyexec(bad)["ok"], "العزل يرفض: %s" % bad.split("\n")[0][:30])
    check(RZ.pyexec("while True: pass", timeout=2)["err"] == "تجاوز الوقت", "حلقة لا نهائية تنقطع")
    check(RZ.pyexec("print('ANSWER:', len(TASK))", "abcd")["out"].strip() == "ANSWER: 4", "البرنامج يقرا نص المهمة من TASK")
    check(RZ.order_solver(["a", "b", "c"], [("a", "b"), ("b", "c")]) == [["a", "b", "c"]], "حلّال الترتيب: ترتيب وحيد")
    check(len(RZ.order_solver(["a", "b", "c"], [("a", "b")])) == 3, "حلّال الترتيب: يكشف إن العلاقات ما تكفي (أكثر من ترتيب)")
    check(RZ.dag_finish({"A": {"d": 3, "deps": []}, "B": {"d": 2, "deps": ["A"]}, "C": {"d": 4, "deps": []}}) == 5, "المسار الحرج صح")
    check(RZ.dag_finish({"A": {"d": 1, "deps": ["B"]}, "B": {"d": 1, "deps": ["A"]}}) is None, "الجدولة تكشف الدورة")
    check(RZ.triple_conflicts([("Kavo", "founded #", "1990", "1"), ("the company Kavo", "founded #", "1995", "4"), ("Mirel", "founded #", "1990", "2")])
          == [(1, 4)], "كشف تعارض الحقائق مع توحيد الاسم")
    P = RZ.parse_task("Sources:\n[S1] a\n[S2] b\nAnswer as: VALUE; sources: IDS.")
    check(P["sources"] == ["S1", "S2"] and "Answer as" in P["format"], "التحليل الحتمي للنص (مصادر + صيغة)")

    c = Core(host=None, path="rz.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    o = RZ.Orchestrator(c)
    P = {"type": "compute", "missing_confirmed": False}
    T = {"question": "x"}
    # ---------- المنتقد ----------
    d = {"method": "direct", "answer": "12", "key": "12"}
    v = o.critic.check(T, P, d, [d])
    check(not v["ok"], "المنتقد يرفض جواب بدون أي دليل (كلام النموذج بس)")
    a = {"method": "program", "answer": "12", "key": "12", "tool_ok": True}
    b = {"method": "program_alt", "answer": "15", "key": "15", "tool_ok": True}
    va = o.critic.check(T, P, a, [a, b])
    check(va["support"] < o.critic.check(T, P, a, [a])["support"], "المنتقد يخفض الثقة لما مسار مدعوم بأداة يعطي نتيجة ثانية")
    a2 = dict(a, code="print('ANSWER: 13')", raw="12")
    check(not o.critic.check(T, P, a2, [a2])["ok"], "المنتقد يعيد تشغيل البرنامج ويكشف النتيجة المزيّفة")
    ins = {"method": "missing", "answer": "INSUFFICIENT", "insufficient": True}
    check(not o.critic.check(T, P, ins, [ins])["ok"], "ادعاء «المعلومات ناقصة» بدون تأكيد مستقل ← مرفوض")
    fx = {"method": "fix_tests", "answer": "def f(): pass", "tests_failed": 2}
    check(not o.critic.check(T, {"type": "code_fix", "missing_confirmed": False}, fx, [fx])["ok"], "إصلاح يفشل اختباراته ← مرفوض")
    cv = {"method": "triples", "answer": "1,2", "key": "1,2", "tool_ok": True, "coverage": 0.25}
    check(not o.critic.check(T, {"type": "consistency", "missing_confirmed": False}, cv, [cv])["ok"], "استخراج يغطي ربع النص ← ما يكفي للحكم")

    # ---------- الموجّه ----------
    c.router = FakeRouter([])
    o = RZ.Orchestrator(c)
    check(o.pick("program") == "m:2b" and o.pick("review") == "m:4b", "بدون قياس: المراجعة بنموذج أكبر، والبرمجة بالمناسب")
    c.st.kv_set("model_quality", {"program": {"m:2b": {"acc": 0.70, "sec": 20, "n": 9}, "m:4b": {"acc": 0.90, "sec": 80, "n": 9}}})
    check(o.pick("program") == "m:4b", "مع القياس: الأدق يفوز لو الفرق كبير")
    c.st.kv_set("model_quality", {"program": {"m:2b": {"acc": 0.88, "sec": 20, "n": 9}, "m:4b": {"acc": 0.90, "sec": 80, "n": 9}}})
    check(o.pick("program") == "m:2b", "مع القياس: الأسرع لو الدقة متقاربة (الأكبر مو دائمًا أفضل)")
    c.st.kv_set("model_quality", {"review": {"m:2b": {"acc": 1.0, "sec": 5, "n": 1}}})
    check(o.pick("review") == "m:4b", "نتيجة وحدة (أقل من 3 مسائل) ما تغيّر الاختيار")
    c.st.kv_set("model_quality", {})

    # ---------- مسار كامل بموجّه وهمي: برنامج ← تنفيذ ← تحقق ----------
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [], "hard": False}), ("Break the problem", {"steps": ["a", "b"]}),
                           ("Write a short Python", "```python\nprint('ANSWER:', 6*7)\n```")])
    o = RZ.Orchestrator(c)
    out = o.solve({"id": "t1", "question": "What is six times seven? Answer with a number."})
    check(out["answer"] == "42" and out["verified"] and "python" in out["tools"], "مسار كامل: الجواب من أداة ومتحقق منه")
    check([s["n"] for s in out["steps"] if s["n"]][:3] == [1, 2, 3] and any(s["n"] == 9 for s in out["steps"]) and any(s["n"] == 12 for s in out["steps"]),
          "المراحل مسجّلة كملخصات (فهم، سياق، تفكيك… تحقق… تعلّم)")
    # برنامج يطيح ← تصحيح ذاتي من رسالة الخطأ الحقيقية
    seen = []

    def prog(p):
        seen.append(p)
        return "```python\nprint('ANSWER:', 1/0)\n```" if len(seen) == 1 else "```python\nprint('ANSWER:', 5)\n```"
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [], "hard": False}), ("Break the problem", {"steps": []}),
                           ("This program failed", lambda p: "```python\nprint('ANSWER:', 5)\n```"), ("Write a short Python", prog)])
    o = RZ.Orchestrator(c)
    out = o.solve({"id": "t2", "question": "What is 10 divided by 2? Answer with a number."})
    check(out["answer"] == "5" and any("ZeroDivisionError" in x[1] or "failed" in x[1] for x in c.router.calls), "البرنامج طاح ← صحّح نفسه من رسالة الخطأ")
    # الميزانية: حد استدعاءات ← يوقف ويقول
    o = RZ.Orchestrator(c, max_calls=1)
    out = o.solve({"id": "t3", "question": "What is 3 plus 4? Answer with a number."})
    check(out["llm_calls"] <= 1 and any(s["stage"] == "توقف" for s in out["steps"]), "حد الميزانية يوقف التحليل ويسجّل السبب")
    # المعلومات الناقصة: يحتاج تأكيدين مستقلين
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [{"item": "price", "given": True, "quote": "costs 40 dollars"}], "hard": False}),
                           ("Can the question below", {"answerable": False, "missing": "price"}), ("Break the problem", {"steps": []}),
                           ("Write a short Python", "```python\nprint('ANSWER:', 3*0.9)\n```")])
    o = RZ.Orchestrator(c)
    out = o.solve({"id": "t4", "question": "Jackets are 10% off. Ali buys 3. How much does he pay? If the information is insufficient, answer 'INSUFFICIENT: <x>'."})
    check(str(out["answer"]).startswith("INSUFFICIENT") and out["verified"], "معلومة ناقصة (الاقتباس مو موجود بالنص + تأكيد ثاني) ← «ناقص» بدل اختراع رقم")

    # ---------- التعلّم المثبت ----------
    rule = {"on": False}

    def prog2(p):
        rule["on"] = "Proven lessons" in p
        return "```python\nprint('ANSWER:', %d)\n```" % (11 if rule["on"] else 10)
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [], "hard": False}), ("Break the problem", {"steps": []}),
                           ("Write a short Python", prog2)])
    o = RZ.Orchestrator(c)
    for i in range(3):
        o.solve({"id": "f%d" % i, "question": "Count posts on fence number %d. Answer with a number." % i})
        r = o.feedback({"id": "f%d" % i, "question": "Count posts on fence number %d. Answer with a number." % i, "ok": False, "truth": "11",
                        "lesson": "Fence posts: intervals plus one.", "answer": "10"})
    st = c.st.kv_get("lesson_trials", []) or []
    check(st and st[-1]["adopted"] and st[-1]["with"] > st[-1]["base"], "الدرس انعتمد بعد ما رفع النجاح على مسائل ثانية (بدونه %d ← معه %d)" % (
        st[-1]["base"], st[-1]["with"]) if st else "الدرس انعتمد")
    out = o.solve({"id": "new", "question": "Count posts on fence number 99. Answer with a number."})
    check(out["answer"] == "11", "الدرس المعتمد غيّر السلوك على مسألة جديدة")
    mq = (c.st.kv_get("model_quality", {}) or {}).get("program", {})
    check(mq and all(v["n"] >= 1 for v in mq.values()), "جودة النموذج لكل دور تتحدّث من الحقيقة (صح/غلط) بعد التغذية الراجعة")
    # درس ما يفيد ← ينرفض
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [], "hard": False}), ("Break the problem", {"steps": []}),
                           ("Write a short Python", "```python\nprint('ANSWER:', 7)\n```")])
    o = RZ.Orchestrator(c)
    for i in range(3):
        o.solve({"id": "g%d" % i, "question": "Widget question %d. Answer with a number." % i})
        o.feedback({"id": "g%d" % i, "question": "Widget question %d. Answer with a number." % i, "ok": False, "truth": "8",
                    "lesson": "Widgets always come in pairs of something unrelated.", "answer": "7"})
    st = c.st.kv_get("lesson_trials", []) or []
    check(not st[-1]["adopted"], "درس ما غيّر النتيجة ← ما انعتمد (تخزين الجواب مو تعلّم)")
    c.close()

    # ---------- المقياس نفسه صادق ----------
    from . import rbench as RB
    allt = [t for sp in ("dev", "test") for t in RB.tasks(sp)] + RB.learn_tasks("learn_a") + RB.learn_tasks("learn_b")
    check(all(t["check"](t["truth"]) for t in allt), "كل إجابات المقياس الصحيحة تنجح بمدقّقها (%d مسألة)" % len(allt))
    check(sum(1 for t in allt if t["check"]("42")) <= 2, "المدقّق ما يقبل جواب عشوائي")
    ids = [t["id"] for t in allt]
    # حد معروف: «إصلاح الكود» من مجموعة 6 دوال فقط، فتتكرر بين التطوير والاختبار (موثّق بالتقرير). الباقي لازم ينفصل.
    nd = lambda sp: set(t["question"] for t in RB.tasks(sp) if t["kind"] != "bug_fix")
    check(len(ids) == len(set(ids)) and not nd("dev") & nd("test"), "مسائل الاختبار منفصلة عن مسائل التطوير (عدا مجموعة إصلاح الكود الصغيرة)")


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
