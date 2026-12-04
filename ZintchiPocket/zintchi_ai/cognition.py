# -*- coding: utf-8 -*-
"""🧠 ZINTCHI META-BRAIN — طبقة فوق العقل المركزي تحلل «طريقة التفكير» وتطوّرها بأدلة:

  • تحليل الفشل: كل مهمة فاشلة بجدول المهام ← توقيع خطأ موحّد (بدون أرقام ومسارات) ← الأخطاء المتكررة وأسبابها.
  • صحة كل نوع مهمة: نسبة النجاح، الوقت، الانتظار.
  • اختيار طريقة الحل: لكل نوع مشكلة عدة طرق، ونختار بسحب Thompson. **المكافأة من متحقق مستقل** (مو من الطريقة نفسها).
    مع الوقت يتعلّم «أفضل طريقة لكل نوع مهمة» — ونقارن الطرق بنفس المشكلة.
  • «هل معلوماتي تكفي؟»: الذاكرة فيها دليل مؤكد كافي؟ لو لا ← يحدد الحاجة: بحث / تجربة / حساب / برمجة.
  • الحلقة المعرفية: خطّط ← نفّذ ← تحقّق ← راجع ← تعلّم ← أعد التخطيط (طريقة ثانية مع سبب الفشل) — كل حلقة تنحفظ بالذاكرة.
  • خط زمني للقدرات: لقطات من المقاييس المستقلة عشان نشوف هل القدرات تتطور فعلًا."""
import random
import re
import statistics
import time

from .store import jd

_NUM = re.compile(r"0x[0-9a-f]+|\d+(\.\d+)?", re.I)
_PATH = re.compile(r"(/|[A-Za-z]:\\)[^\s'\":]+")
COMPUTE = re.compile(r"(\d+\s*[-+*/^]\s*\d+|احسب|كم يساوي|compute|calculate|solve|معادلة|متوسط|نسبة)", re.I)
CODE = re.compile(r"(برمج|كود|أداة|سكربت|script|code|tool|function|دالة)", re.I)


def signature(err):
    """توقيع الخطأ: نوع الاستثناء + الرسالة بدون أرقام/مسارات + آخر سطر من ملفاتنا (المكان)."""
    if not err:
        return "?"
    first = err.strip().splitlines()[0]
    first = _NUM.sub("#", _PATH.sub("<path>", first))[:120]
    loc = ""
    for m in re.finditer(r'File "([^"]+)", line \d+, in (\w+)', err):
        if "zintchi_ai" in m.group(1) or "pocket_bot" in m.group(1):
            loc = "%s:%s" % (m.group(1).replace("\\", "/").split("/")[-1], m.group(2))
    return first + (" @ " + loc if loc else "")


class MetaBrain:
    def __init__(s, core):
        s.core = core
        s.st = core.st

    # ================= تحليل المهام والفشل =================
    def task_health(s, days=7):
        since = time.time() - days * 86400
        out = {}
        for kind, status, created, started, finished in s.st.rows(
                "SELECT kind, status, created, started, finished FROM tasks WHERE created > ? AND status IN ('done','failed')", (since,)):
            d = out.setdefault(kind, {"n": 0, "ok": 0, "dur": [], "wait": []})
            d["n"] += 1
            d["ok"] += status == "done"
            if started and finished:
                d["dur"].append(finished - started)
            if started and created:
                d["wait"].append(started - created)
        return {k: {"n": v["n"], "ok_rate": round(v["ok"] / float(v["n"]), 3), "dur_med": round(statistics.median(v["dur"]), 2) if v["dur"] else None,
                    "wait_med": round(statistics.median(v["wait"]), 2) if v["wait"] else None} for k, v in out.items()}

    def failures(s, days=7, min_n=2):
        """الأخطاء المتكررة: (نوع المهمة، التوقيع) ← العدد + آخر مرة + سبب محتمل."""
        agg = {}
        for kind, err, fin in s.st.rows("SELECT kind, err, finished FROM tasks WHERE status='failed' AND finished > ?", (time.time() - days * 86400,)):
            k = (kind, signature(err))
            n, last = agg.get(k, (0, 0))
            agg[k] = (n + 1, max(last, fin or 0))
        rows = [{"kind": k[0], "sig": k[1], "n": n, "last": last, "cause": s.cause(k[1])} for k, (n, last) in agg.items() if n >= min_n]
        return sorted(rows, key=lambda r: -r["n"])

    @staticmethod
    def cause(sig):
        rules = [("KeyError", "مفتاح ناقص بالبيانات — مدخلات بشكل غير متوقع"), ("NoneType", "قيمة فاضية (None) ما انعالجت"),
                 ("ZeroDivision", "قسمة على صفر — عينة فاضية"), ("Timeout", "مهمة أبطأ من حدها — مورد أو شبكة"),
                 ("URLError", "شبكة/موقع ما يرد"), ("database is locked", "تزاحم على قاعدة البيانات"), ("MemoryError", "ذاكرة الجهاز ما كفت"),
                 ("IndexError", "قائمة أقصر من المتوقع — بيانات قليلة"), ("JSON", "مخرجات غير صالحة (غالبًا من النموذج اللغوي)")]
        for k, why in rules:
            if k.lower() in sig.lower():
                return why
        return "غير معروف — يحتاج تحليل المصحح"

    # ================= اختيار طريقة الحل =================
    def _arms(s):
        return s.st.kv_get("meta_methods", {}) or {}

    def choose(s, problem, methods, rng=None):
        rng = rng or random.Random()
        A = s._arms()
        best, bv = None, -1.0
        for m in methods:
            a, b = A.get("%s|%s" % (problem, m), (1.0, 1.0))
            v = rng.betavariate(a, b)
            if v > bv:
                best, bv = m, v
        return best

    def rank(s, problem, methods, rng=None):
        rng = rng or random.Random()
        A = s._arms()
        sc = {m: rng.betavariate(*A.get("%s|%s" % (problem, m), (1.0, 1.0))) for m in methods}
        return sorted(methods, key=lambda m: -sc[m])

    def reward(s, problem, method, ok):
        A = s._arms()
        k = "%s|%s" % (problem, method)
        a, b = A.get(k, (1.0, 1.0))
        A[k] = [round(a + (1 if ok else 0), 3), round(b + (0 if ok else 1), 3)]
        s.st.kv_set("meta_methods", A)

    def best_methods(s, min_n=3):
        """أفضل طريقة لكل نوع مشكلة (من أدلة المتحقق المستقل)."""
        by = {}
        for k, (a, b) in s._arms().items():
            prob, m = k.split("|", 1)
            n = a + b - 2
            if n >= min_n:
                by.setdefault(prob, []).append((round(a / (a + b), 3), int(n), m))
        return {p: sorted(v, reverse=True) for p, v in by.items()}

    # ================= هل معلوماتي تكفي؟ =================
    def sufficiency(s, question, need_conf=0.6, need_n=1, scope=None):
        if COMPUTE.search(question or ""):
            return {"enough": False, "need": "compute", "why": "سؤال حسابي ← أداة حساب أدق من الذاكرة"}
        if CODE.search(question or ""):
            return {"enough": False, "need": "code", "why": "يحتاج أداة/برمجة ← مصنع الأدوات"}
        hits = s.core.mem2.recall(question, k=5, scope=scope) if hasattr(s.core, "mem2") else []
        hits = [h for h in hits if h["score"] >= 0.25]
        strong = [h for h in hits if h["kind"] in ("verified", "experimental") and (h["confidence"] or 0) >= need_conf]
        if len(strong) >= need_n:
            return {"enough": True, "need": "none", "why": "%d دليل قوي بالذاكرة" % len(strong), "hits": strong}
        if hits:
            return {"enough": False, "need": "experiment", "why": "فيه معلومات بس غير مؤكدة (%d) ← تجربة تتحقق" % len(hits), "hits": hits}
        return {"enough": False, "need": "research", "why": "ما فيه شي بالذاكرة ← بحث", "hits": []}

    # ================= الحلقة المعرفية =================
    def solve(s, goal, problem, methods, verify, max_rounds=3, rng=None, agent="meta_brain", scope="shared"):
        """methods: {اسم: دالة(goal, ctx) ← نتيجة}. verify: دالة(نتيجة) ← (نجح؟، سبب) — مستقلة عن الطريقة.
        يرجع {"ok", "result", "method", "trace"} — والتعلّم (مكافأة الطريقة + حلقة بالذاكرة) يصير هنا."""
        rng = rng or random.Random()
        plan = s.rank(problem, list(methods), rng)                       # خطّط: ترتيب الطرق حسب الخبرة
        ctx = {"failures": []}
        trace = [{"step": "plan", "order": plan}]
        for rnd, m in enumerate(plan[:max_rounds]):
            t0 = time.time()
            try:
                res = methods[m](goal, ctx)                                # نفّذ
                err = None
            except Exception as e:                                         # noqa: BLE001 — الفشل جزء من التعلّم
                res, err = None, "%s: %s" % (type(e).__name__, e)
            ok, why = (False, err) if err else verify(res)                 # تحقّق (مستقل)
            trace.append({"step": "execute+verify", "method": m, "ok": bool(ok), "why": why, "sec": round(time.time() - t0, 3)})
            s.reward(problem, m, bool(ok))                                 # تعلّم
            if hasattr(s.core, "mem2"):
                s.core.mem2.episode(agent, problem, m, ok, why or "", scope=scope)
            if ok:
                trace.append({"step": "review", "note": "نجحت بالجولة %d" % (rnd + 1)})
                return {"ok": True, "result": res, "method": m, "trace": trace}
            ctx["failures"].append({"method": m, "why": why})               # راجع ← أعد التخطيط بطريقة ثانية مع سبب الفشل
            trace.append({"step": "replan", "why": why})
        return {"ok": False, "result": None, "method": None, "trace": trace}

    # ================= خط زمني للقدرات =================
    def snapshot(s, version=None):
        c = s.core
        b2 = (c.st.kv_get("bench2_history", []) or [])[-1:] or [{}]
        b1 = (c.st.kv_get("bench_history", []) or [])[-1:] or [{}]
        th = s.task_health(1)
        ok = [v["ok_rate"] for v in th.values() if v["n"] >= 3]
        snap = {"ts": time.time(), "version": version, "zcap": (b2[0].get("score") or {}).get("total"),
                "ziq": (b1[0].get("score") or {}).get("ziq"), "task_ok": round(statistics.mean(ok), 3) if ok else None,
                "methods": {p: v[0] for p, v in s.best_methods().items()}}
        tl = c.st.kv_get("cap_timeline", []) or []
        tl.append(snap)
        c.st.kv_set("cap_timeline", tl[-365:])
        return snap

    def view(s):
        return {"failures": s.failures()[:8], "health": s.task_health(), "methods": s.best_methods(),
                "timeline": (s.st.kv_get("cap_timeline", []) or [])[-14:]}


def dump(x):
    return jd(x)
