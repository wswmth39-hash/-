# -*- coding: utf-8 -*-
"""اختبارات 5.9 (بدون نموذج لغوي): التحقق المستقل الحقيقي، نوع الجواب، المعقولية، الإصلاح من الخطأ، فحص النقص، التعلّم حسب الصلة،
وZ-RB2 (المقياس المحجوز). تشغيل: python -m zintchi_ai.tests_v59"""
import os
import shutil
import tempfile

from . import reason as RZ
from .core import Core
from .tests_reason import FakeRouter


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_v59_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (5.9): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


CHK_GOOD = "```python\ndef check(answer):\n    import re\n    n = re.findall(r'-?\\d+', answer)\n    return bool(n) and int(n[-1]) == 42\n```"
CHK_YES = "```python\ndef check(answer):\n    return True\n```"


def _run(check):
    # ---------- أدوات حتمية ----------
    check(RZ.plausibility("A tank ... After how many minutes will it hold 300 liters?", "-149") != [], "زمن سالب ← مرفوض كغير معقول")
    check(RZ.plausibility("How many bottles can be filled?", "12.5") != [], "عدّ أشياء بكسر ← مرفوض")
    check(RZ.plausibility("How many hours does the job take?", "6.5") == [], "ساعات بكسر ← مقبول (مو عدّ أشياء)")
    check(RZ.plausibility("What is the temperature change?", "-3") == [], "تغيّر سالب ← مقبول")
    check(RZ.expected_kind("On which weekday does it arrive? Answer with the weekday only.", "Answer with the weekday only.") == "weekday",
          "نوع الجواب المطلوب: يوم أسبوع")
    check(RZ.expected_kind("x", "Answer as: REGION, NUMBER.") == "template" and RZ.expected_kind("x", "Answer with a number.") == "number",
          "نوع الجواب المطلوب: قالب / رقم")
    fee = "The platform's standard withdrawal fee is 2% of the amount with a minimum fee of 3 dollars."
    check(RZ.applies(fee, "A user withdraws 50 dollars and the platform deducts its standard withdrawal fee. How much does the user receive?"),
          "الدرس ينطبق على مسألة من نفس القاعدة")
    check(not RZ.applies(fee, "Orders ship on the company's standard delivery schedule. An order placed on Monday has a delivery time of 4 days."),
          "الدرس ما ينطبق على مسألة قاعدة ثانية من نفس النوع (compute)")

    c = Core(host=None, path="v59.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    T = {"question": "What is six times seven? Answer with a number."}

    def P(**k):
        d = {"type": "compute", "missing_confirmed": False, "expect": "number", "parse": RZ.parse_task(T["question"])}
        d.update(k)
        return d

    # ---------- المنتقد 5.9 ----------
    c.router = FakeRouter([])
    o = RZ.Orchestrator(c)
    S = {"t0": __import__("time").time(), "calls": 0, "tokens": 0, "models": {}, "steps": [], "tools": [], "stopped": None}
    a = {"method": "program", "answer": "42", "key": "42", "tool_ok": True}
    check(not o.critic.check(T, P(_S=S), a, [a])["ok"], "برنامج نُفّذ لحاله (بدون تأكيد مستقل) ← ما يكفي للتحقق")
    o_old = RZ.Orchestrator(c, cfg={"verify2": False})
    check(o_old.critic.check(T, P(), a, [a])["ok"], "مع إطفاء verify2 يرجع سلوك 5.8 (للمقارنة A/B)")
    c.router = FakeRouter([("Write a Python function check", CHK_GOOD)])
    o = RZ.Orchestrator(c)
    S["calls"] = 0
    v = o.critic.check(T, P(_S=S), a, [a])
    check(v["ok"] and any("فاحص مستقل" in r for r in v["reasons"]), "فاحص مستقل كُتب من السؤال قبله ورفض القيم القريبة ← متحقق")
    bad = {"method": "program", "answer": "41", "key": "41", "tool_ok": True}
    pp = P(_S=S)
    check(not o.critic.check(T, pp, bad, [bad])["ok"] and pp["_verdicts"]["41"] == "fail", "الفاحص المستقل يرفض جواب غلط")
    calls = len(c.router.calls)
    o.critic.check(T, pp, a, [a])
    check(len(c.router.calls) == calls, "الفاحص ينبني مرة وحدة لكل مسألة (ما يكرر الاستدعاء لكل مرشح)")
    c.router = FakeRouter([("Write a Python function check", CHK_YES)])
    o = RZ.Orchestrator(c)
    check(not o.critic.check(T, P(_S=S), a, [a])["ok"], "فاحص يقبل أي شي (ما يميّز) ← ما يُحسب دليل")
    neg = {"method": "program", "answer": "-133", "key": "-133", "tool_ok": True}
    b2 = dict(neg, method="program_alt")
    TQ = {"question": "Ali buys 7 jackets. How much does Ali pay? Answer with the number."}
    check(not o.critic.check(TQ, P(_S=S), neg, [neg, b2])["ok"], "حتى مع اتفاق مسارين: سعر سالب ← مرفوض")
    wd = {"method": "program", "answer": "4", "key": "4", "tool_ok": True}
    check(not o.critic.check(T, P(expect="weekday"), wd, [wd])["ok"], "سؤال يطلب يوم أسبوع وجواب رقم ← مرفوض مباشرة")

    # ---------- تمديد الإخراج المقطوع (adapt2) ----------
    class TruncRouter(FakeRouter):
        def call(s2, model, prompt, system="", want_json=False, max_tokens=700, temperature=0.2, think=False, timeout=600, seed=0):
            s2.calls.append((model, max_tokens))
            return ("partial" if max_tokens < 3000 else "full"), {"model": model, "tokens": 5, "ms": 1, "err": None,
                                                                   "truncated": max_tokens < 3000}
    c.router = TruncRouter([])
    o = RZ.Orchestrator(c)
    S2 = {"t0": __import__("time").time(), "calls": 0, "tokens": 0, "models": {}, "steps": [], "tools": [], "stopped": None}
    out = o.llm(S2, "program", "x", max_tokens=700)
    check([m for _, m in c.router.calls] == [1600, 3000] and out == "full" and S2["truncated"] == 1,
          "حد الإخراج للكود 1600 (كان 700)، والمقطوع يتمدد مرة وحدة لـ 3000 بدل ما ينقبل نص برنامج")
    c.router = TruncRouter([])
    o = RZ.Orchestrator(c, cfg={"adapt2": False})
    S2.update(calls=0, truncated=0)
    o.llm(S2, "program", "x", max_tokens=700)
    check([m for _, m in c.router.calls] == [700], "مع إطفاء adapt2: سلوك 5.8 (بدون تمديد)")

    # ---------- الإصلاح من الخطأ (repair2) ----------
    seen = []

    def prog(p):
        seen.append(p)
        return "I think the answer is 42." if len(seen) == 1 else "```python\nprint('ANSWER:', 6*7)\n```"
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [], "hard": False}), ("Break the problem", {"steps": []}),
                           ("Write a Python function check", CHK_GOOD), ("Write a short Python", prog)])
    o = RZ.Orchestrator(c)
    out = o.solve({"id": "r1", "question": T["question"]})
    check(out["answer"] == "42" and out["verified"] and len(seen) >= 2, "ما طلع كود ← يعيد الطلب بدل ما يستسلم، ويتحقق بالفاحص")
    check(any("Write the numbers given in the task directly" in p for p in seen), "مسألة قصيرة: الأرقام تنكتب متغيرات (بدل تحليل النص وانهيار البرنامج)")

    # ---------- فحص النقص دائمًا لما السؤال يعرض الخيار (ask2) ----------
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [{"item": "qty", "given": True, "quote": "buys 3"}], "hard": False}),
                           ("List every quantity", {"needed": [{"item": "price", "stated": False}]}),
                           ("Can the question below", {"answerable": False, "missing": "price"}), ("Break the problem", {"steps": []}),
                           ("Write a short Python", "```python\nprint('ANSWER:', 3*0.9)\n```")])
    o = RZ.Orchestrator(c)
    out = o.solve({"id": "m1", "question": "Jackets are 10% off. Ali buys 3. How much does he pay? If the information is insufficient, answer "
                                            "'INSUFFICIENT: <x>'."})
    check(str(out["answer"]).startswith("INSUFFICIENT") and out["verified"], "الفهم الأول ما لاحظ النقص، لكن السؤال يعرض الخيار ← فحص مستقل ← «ناقص»")
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [], "hard": False}),
                           ("List every quantity", {"needed": [{"item": "price", "stated": False}]}),
                           ("Can the question below", {"answerable": True, "missing": ""}), ("Break the problem", {"steps": []}),
                           ("Write a Python function check", CHK_GOOD), ("Write a short Python", "```python\nprint('ANSWER:', 42)\n```")])
    o = RZ.Orchestrator(c)
    out = o.solve({"id": "m2", "question": "Six boxes of seven. How many? If the information is insufficient, answer 'INSUFFICIENT: <x>'. "
                                            "Otherwise answer with the number."})
    check(not str(out["answer"]).startswith("INSUFFICIENT"), "فحص واحد يقول ناقص والثاني يقول كافي ← ما نعلن نقص (يحتاج اتفاق)")

    # ---------- التعلّم حسب الصلة (learn2) ----------
    def prog2(p):
        return "```python\nprint('ANSWER:', %d)\n```" % (11 if "Fence posts" in p else 10)
    c.router = FakeRouter([("Classify the task", {"type": "compute", "needed": [], "hard": False}), ("Break the problem", {"steps": []}),
                           ("Is this rule about", {"applies": False}), ("Write a short Python", prog2)])
    o = RZ.Orchestrator(c, cfg={"verify2": False})
    for i in range(3):
        q = "A fence is %d meters long with a post every meter. Count the fence posts. Answer with a number." % (10 + i)
        o.solve({"id": "f%d" % i, "question": q})
        o.feedback({"id": "f%d" % i, "question": q, "ok": False, "truth": "11", "lesson": "Fence posts: count the intervals plus one post.", "answer": "10"})
    st = c.st.kv_get("lesson_trials", []) or []
    check(st and st[-1]["adopted"], "الدرس انختبر على مسائل من نفس القاعدة وانعتمد")
    out = o.solve({"id": "new", "question": "A fence is 99 meters long with a post every meter. Count the fence posts. Answer with a number."})
    check(out["answer"] == "11", "الدرس المعتمد ينطبق على مسألة جديدة من نفس القاعدة")
    n0 = len(c.router.calls)
    out = o.solve({"id": "oth", "question": "A shop counts its posts on social media: 10 posts per day. How many posts in one day? Answer with a number."})
    check(out["answer"] == "10" and any(x[1].startswith("Rule: Fence") for x in c.router.calls[n0:]) and
          not any(x[1].startswith("Proven lessons") for x in c.router.calls[n0:]),
          "مسألة تشترك بكلمة (posts) بس قاعدتها مختلفة ← النموذج يحكم إن الدرس ما ينطبق، وما ينحقن")
    c.close()

    # ---------- Z-RB2 ----------
    from . import zrb2 as Z
    held = [t for p in ("A", "B", "La", "Lb") for t in Z.tasks(p, "held")]
    check(len(held) == 120 and all(t["check"](str(t["truth"])) for t in held), "Z-RB2: 120 مسألة محجوزة، كل جواب صحيح ينجح بمدقّقه")
    check(not any(t["check"]("ANSWER: 99991") for t in held), "Z-RB2: المدقّق ما يقبل جواب عشوائي")
    devq = {t["question"] for p in ("A", "B", "La", "Lb") for t in Z.tasks(p, "dev")}
    novel = [t for t in held if t["kind"] != "bug_fix"]
    check(not any(t["question"] in devq or t["question"] in Z._zrb_questions() for t in novel),
          "Z-RB2: ولا مسألة محجوزة (غير bug_fix) موجودة بالتطوير أو بـ Z-RB")
    check(Z.fingerprint()["held_tasks"] == "a3ad951e096752a5", "Z-RB2: بصمة المسائل المحجوزة = المسجّلة مسبقًا (ما تغيّرت)")


if __name__ == "__main__":
    print("✅ %d فحص" % run())
