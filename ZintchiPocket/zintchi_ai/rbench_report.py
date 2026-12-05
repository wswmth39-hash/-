# -*- coding: utf-8 -*-
"""تحليل نتائج Z-RB من الملفات الخام (rbench_results/*.json + *.trace.jsonl) — يقدر أي أحد يعيد تشغيله ويراجع.
تشغيل:  python -m zintchi_ai.rbench_report [مجلد_النتائج]   ← يكتب analysis.md + problems.csv + failures.md داخل نفس المجلد.

ما يحسبه:
 1) تصنيف المسائل الـ96 حسب النوع والصعوبة: «بنيوية» (حجم المسألة) و«تجريبية» (كم تشغيل استدعاء-واحد حلّها — مستقلة عن المنسّق).
 2) أين أخطأ المنسّق ولماذا (من الخطوات والسجل الخام، تصنيف آلي للسبب + الأدلة).
 3) استدعاءات النموذج والرموز لكل مسألة (من السجل الخام، نفس الطريقة لكل التشغيلات).
 4) الزمن مفصول: فهم / استرجاع / تخطيط / تنفيذ / تصحيح / تحقق / قرار / تعلّم — زمن النموذج وزمن الأدوات.
 5) هل الإجابات الصحيحة مدعومة بدليل أو صحيحة بالصدفة.
 6) مقارنات مزدوجة على **نفس المسائل** (McNemar الدقيق) تفصل: أثر النموذج، أثر المنسّق، أثر كثرة الاستدعاءات، أثر التعلّم.
"""
import csv
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict

RUNS = [("baseline_current", "النسخة الحالية 0.8b (تشغيل 1)"), ("baseline_current_r2", "النسخة الحالية 0.8b (تشغيل 2)"),
        ("baseline_2b", "2b استدعاء واحد"), ("baseline_4b", "4b استدعاء واحد"), ("dro", "المنسّق الجديد (الموجّه يختار)"),
        ("dro_nofb", "المنسّق بدون تعلّم"), ("dro_2b", "المنسّق مقيّد بـ 2b"), ("vote_2b", "2b بنفس عدد الاستدعاءات + تصويت")]
SINGLE = ("baseline_current", "baseline_current_r2", "baseline_2b", "baseline_4b")   # للصعوبة التجريبية (ما فيها المنسّق)
KINDS = ["logic", "math", "data", "bug_find", "bug_fix", "research", "ambiguous", "planning", "contradiction", "learn"]
EXPECT_TYPE = {"logic": {"logic_order"}, "math": {"compute"}, "data": {"table"}, "bug_find": {"code_find_bug"}, "bug_fix": {"code_fix"},
               "research": {"sources"}, "ambiguous": {"compute"}, "planning": {"schedule"}, "contradiction": {"consistency"}, "learn": {"compute"}}
TOOL_METHODS = {"program", "program_alt", "relations", "dag", "triples", "source_audit", "spec_tests", "fix_tests", "missing"}
STAGES = [("understanding", "فهم"), ("retrieval", "استرجاع"), ("planning", "تخطيط"), ("execution", "تنفيذ"), ("correction", "تصحيح"),
          ("verification", "تحقق"), ("decision", "قرار/صياغة"), ("learning", "تعلّم"), ("single_call", "استدعاء واحد")]
# احتمال إصابة الجواب بالتخمين (للمقارنة مع «صح بالصدفة»)
CHANCE = {"bug_find": 1 / 3.0, "logic": 1 / 5.0, "contradiction": 1 / 28.0}


def load(D, label):
    p = os.path.join(D, "%s_test.json" % label)
    if not os.path.exists(p):
        return None
    R = json.load(open(p, encoding="utf-8"))
    tr = {}
    tp = os.path.join(D, "%s_test.trace.jsonl" % label)
    if os.path.exists(tp):
        for line in open(tp, encoding="utf-8"):
            e = json.loads(line)
            tr[(e["id"], e["phase"])] = e
    st = os.path.join(D, "%s_test.state.json" % label)
    R["state"] = json.load(open(st, encoding="utf-8")) if os.path.exists(st) else None
    R["traces"] = tr
    return R


def pid(r):
    return "%s|%s" % (r["id"], r["phase"])


def scored(R):
    """السجلات اللي تدخل الدرجة (مرحلة «أ» بالتعلّم تمرين مع تغذية، ما تنحسب)."""
    return [r for r in R["records"] if not (r["kind"] == "learn" and r["phase"] == "a")]


# ---------------- 1) الصعوبة ----------------
def structural(r):
    q, k = r["question"], r["kind"]
    if k == "planning":
        T = re.findall(r"^([A-Z]): \d+ days?, after (.+)$", q, re.M)
        edges = sum(0 if d.strip() == "nothing" else len(d.split(",")) for _, d in T)
        return "%d مهام/%d اعتماد" % (len(T), edges)
    if k in ("math", "ambiguous", "learn"):
        return "%d رقم" % len(re.findall(r"\d+(?:\.\d+)?", q.split("Answer")[0]))
    if k == "data":
        return "%d صف" % len([l for l in q.splitlines() if l.count(",") >= 2])
    if k == "contradiction":
        return "%d جملة" % len(re.findall(r"^\(\d+\)", q, re.M))
    if k == "research":
        return "%d مصدر" % len(re.findall(r"^\[S\d+\]", q, re.M))
    if k == "logic":
        return "%d علاقة" % len(re.findall(r" than ", q))
    if k in ("bug_find", "bug_fix"):
        return "%d دالة" % len(re.findall(r"^def ", q, re.M))
    return "-"


def empirical(P, runs):
    have = [l for l in SINGLE if l in runs]
    out = {}
    for key in P:
        s = sum(1 for l in have if runs[l]["ok"].get(key))
        n = len(have)
        out[key] = ("سهلة" if s >= max(1, math.ceil(0.75 * n)) else "صعبة" if s == 0 else "متوسطة", s, n)
    return out


# ---------------- 2) أسباب الخطأ ----------------
def stage_summ(r, n):
    return [s["summary"] for s in r.get("steps", []) if isinstance(s, dict) and s.get("n") == n]


def failure_cause(r):
    st1 = " ".join(stage_summ(r, 1))
    m = re.search(r"النوع (\w+)", st1)
    typ = m.group(1) if m else None
    ver = " ".join(stage_summ(r, 9))
    exe = stage_summ(r, 8) + stage_summ(r, 10)
    final = " ".join(stage_summ(r, 11))
    stopped = any(isinstance(s, dict) and s.get("stage") == "توقف" for s in r.get("steps", []))
    meth = re.search(r"الطريقة (\w+)", final)
    meth = meth.group(1) if meth else None
    causes = []
    if r.get("error"):
        causes.append("انهيار: " + r["error"][:80])
    if typ and typ not in EXPECT_TYPE.get(r["kind"], {typ}):
        causes.append("فهم خاطئ لنوع المسألة (%s بدل %s)" % (typ, "/".join(EXPECT_TYPE[r["kind"]])))
    if stopped:
        causes.append("الميزانية خلصت قبل الدليل")
    if r.get("verified") and not r["ok"]:
        causes.append("المنتقد قبل جواب غلط (تحقق كاذب)")
    if not r.get("verified"):
        if "✓" not in ver:
            causes.append("ولا مسار انقبل عند المنتقد ← جواب غير متحقق")
    if meth and meth not in TOOL_METHODS:
        causes.append("الجواب النهائي من طريقة بدون أداة (%s)" % meth)
    if re.search(r"ERR|Error|خطأ|فشل", " ".join(exe)):
        causes.append("أداة/برنامج فشل أثناء التنفيذ")
    if r["kind"] in ("math", "learn", "data", "planning", "ambiguous") and r.get("answer") not in (None, "None"):
        a = re.findall(r"-?\d+(?:\.\d+)?", str(r["answer"]).replace(",", ""))
        if a and str(r["truth"]).replace(",", "") in [x.rstrip("0").rstrip(".") if "." in x else x for x in a]:
            causes.append("الرقم الصحيح موجود بالجواب لكن الصيغة غلط")
    return causes or ["غير مصنّف آليًا — شوف الخطوات"], typ, meth


# ---------------- 5) دعم الإجابات الصحيحة ----------------
def evidence_class(r, trace):
    """A مدعوم ومتحقق: ناتج أداة + المنتقد قبله + الجواب يطلع من مخرج أداة بالسجل الخام
    B مدعوم بأداة لكن ما تأكد | C متحقق بدون أداة (اتفاق مسارات) | D بدون دليل (استدعاء واحد أو مسار نصي غير متحقق)."""
    final = " ".join(stage_summ(r, 11))
    m = re.search(r"الطريقة (\w+)", final)
    meth = m.group(1) if m else None
    tool_backed = meth in TOOL_METHODS or bool(r.get("tools"))
    traced = None
    hard = None
    if trace:
        ev = trace.get("events", [])
        outs = " ".join(e.get("output", "") for e in ev if e["type"] == "tool")
        keyn = re.findall(r"-?\d+(?:\.\d+)?", str(r["truth"]).replace(",", ""))
        traced = bool(str(r["truth"]).strip() and (str(r["truth"]) in outs or (keyn and keyn[-1] in outs)))
        # برنامج «يكتب الجواب بيده»: الجواب رقم حرفي بالكود بدون أي عملية حسابية
        codes = [e["input"][0] for e in ev if e["type"] == "tool" and e["tool"] == "pyexec" and e.get("input")]
        if codes and keyn:
            hard = all(re.search(r"ANSWER:'?,?\s*'?%s\b" % re.escape(keyn[-1]), c) and not re.search(r"[-+*/]|sum\(|max\(|min\(|len\(", c)
                       for c in codes)
    if tool_backed and r.get("verified"):
        cls = "A"
    elif tool_backed:
        cls = "B"
    elif r.get("verified"):
        cls = "C"
    else:
        cls = "D"
    return cls, traced, hard


# ---------------- 6) اختبار McNemar الدقيق ----------------
def mcnemar(a_ok, b_ok, keys):
    b = sum(1 for k in keys if a_ok.get(k) and not b_ok.get(k))   # الأول صح والثاني غلط
    c = sum(1 for k in keys if b_ok.get(k) and not a_ok.get(k))   # الثاني صح والأول غلط
    n = b + c
    if n == 0:
        return b, c, 1.0
    p = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2.0 ** n
    return b, c, min(1.0, 2 * p)


# ---------------- إحصاء (حسب الخطة المسجّلة مسبقًا) ----------------
LEAK_DUP = {"learn_b-bizdays-956|b"}           # مكررة حرفيًا من learn_a-bizdays-903 ← تنستبعد من مقياس التعلّم الأساسي


def wilson(x, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    ph = x / float(n)
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def boot_diff(a_ok, b_ok, keys, B=10000, seed=58):
    """فرق الدقة (الثاني − الأول) بنقاط مئوية + فاصل 95% بـ bootstrap مزدوج على المسائل."""
    import random as _r
    rnd = _r.Random(seed)
    d = [int(bool(b_ok.get(k))) - int(bool(a_ok.get(k))) for k in keys]
    n = len(d)
    if not n:
        return 0.0, (0.0, 0.0)
    obs = 100.0 * sum(d) / n
    bs = sorted(100.0 * sum(d[rnd.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return obs, (bs[int(0.025 * B)], bs[int(0.975 * B) - 1])


def cohen_h(p1, p2):
    return 2 * math.asin(math.sqrt(p2)) - 2 * math.asin(math.sqrt(p1))


def holm(ps):
    """تصحيح Holm: يرجع p المعدّلة بنفس الترتيب."""
    idx = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for r, i in enumerate(idx):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


def cand_keys(r):
    """مفاتيح المرشحين اللي ولّدها المنسّق (من ملخص التنفيذ/التصحيح)."""
    ks = []
    for s0 in r.get("steps", []):
        if isinstance(s0, dict) and s0.get("n") in (8, 10):
            m = re.search(r"(?:النتيجة|←) ([^·(]+)", s0.get("summary", ""))
            if m:
                ks.append(m.group(1).strip())
    return ks


def same_key(a, b):
    try:
        from .reason import _key
    except Exception:                                   # noqa: BLE001
        _key = lambda x: str(x).strip().lower()
    return a is not None and b is not None and _key(a) == _key(b) and _key(a) is not None


def attribute(r, trace, solved_by_any):
    """مصدر الفشل حسب القاعدة المسجّلة مسبقًا (من السجل الخام). يرجع (المصدر، التفصيل)."""
    if not solved_by_any:
        sc = "سقف النموذج"
    else:
        sc = None
    causes, typ, meth = failure_cause(r)
    if r.get("error"):
        return "الأدوات/التشغيل", causes[0]
    ev = (trace or {}).get("events", [])
    if any(isinstance(x, dict) and x.get("stage") == "توقف" for x in r.get("steps", [])):
        return "الميزانية (المنسّق)", "توقف قبل الدليل"
    if typ and typ not in EXPECT_TYPE.get(r["kind"], {typ}):
        return "الفهم (المنسّق)", "فهم النوع %s" % typ
    if any(c.startswith("الرقم الصحيح موجود") for c in causes):
        return "الصياغة (المنسّق)", "القيمة صح والصيغة غلط"
    good_cand = any(same_key(k, r["truth"]) for k in cand_keys(r))
    if good_cand or r.get("verified"):
        return "التحقق", ("مرشح صحيح انولّد وما انختار" if good_cand else "المنتقد قبل جواب غلط")
    tool_err = [x for x in ev if x["type"] == "tool" and x["tool"] == "pyexec" and "'ok': False" in x.get("output", "")]
    rejected = [x for x in tool_err if "ممنوع" in x.get("output", "") or "غير مسموح" in x.get("output", "") or "تجاوز" in x.get("output", "")]
    if rejected and len(rejected) == len(tool_err) and tool_err:
        return "الأدوات", "العزل رفض/قطع البرنامج"
    if r["kind"] == "learn":
        st2 = " ".join(stage_summ(r, 2))
        m = re.search(r"(\d+) درس", st2)
        if m and m.group(1) == "0":
            return "الذاكرة/التعلّم", "ما فيه درس مثبت مسترجع"
        return "الذاكرة/التعلّم", "الدرس انسترجع وما أثّر"
    return sc or "النموذج الأساسي", "ولا مرشح صحيح (منطق/استخراج النموذج)"


def single_cause(r, all_ok):
    """أسباب فشل «استدعاء واحد» (بدون منسّق)."""
    a = str(r.get("answer") or "")
    if r.get("error"):
        return "انهيار/خطأ تشغيل"
    if not a.strip() or a == "None":
        return "ما فيه جواب (النموذج ما رد أو الرد فاضي)"
    if r["kind"] == "ambiguous":
        return "ما انتبه إن المعلومة ناقصة (اخترع رقم)" if "insufficient" not in a.lower() else "قال ناقص وهي مو ناقصة / الصيغة غلط"
    if r["kind"] == "bug_find" and r.get("tools"):
        return "مراجعة القواعد اختارت الدالة الغلط"
    if r["kind"] == "contradiction" and r.get("tools") and not r.get("llm_calls"):
        return "كشف التعارض بالذاكرة ما لقى/لقى غلط"
    nums = re.findall(r"-?\d+(?:\.\d+)?", a.replace(",", ""))
    if str(r["truth"]) in nums[:-1]:
        return "الرقم الصحيح ظهر وسط الكلام والجواب الأخير غلط (صياغة)"
    if len(a) > 1400:
        return "رد طويل بدون جواب واضح (انقطع/ثرثرة)"
    if r["kind"] == "learn":
        return "ما يعرف القاعدة المحلية (ما فيه تعلّم)"
    return "استنتاج/حساب غلط من النموذج"


def pct(x, n):
    return "%d/%d (%.0f%%)" % (x, n, 100.0 * x / n) if n else "-"


def main(D):
    runs = {}
    for label, name in RUNS:
        R = load(D, label)
        if R is None:
            continue
        S = scored(R)
        R["name"] = name
        R["ok"] = {pid(r): bool(r["ok"]) for r in S}
        R["by"] = {pid(r): r for r in S}
        runs[label] = R
    if not runs:
        sys.exit("ما فيه نتائج")
    ref = runs.get("baseline_current") or next(iter(runs.values()))
    P = [pid(r) for r in scored(ref)]
    REC = {pid(r): r for r in scored(ref)}
    EMP = empirical(P, runs)
    L = [l for l, _ in RUNS if l in runs]
    out = []
    w = out.append
    w("# تحليل Z-RB — من الملفات الخام\n")
    w("التشغيلات الموجودة: " + "، ".join("`%s` (%s، %d مسألة)" % (l, runs[l]["name"], len(runs[l]["ok"])) for l in L) + "\n")
    missing = [l for l, _ in RUNS if l not in runs]
    if missing:
        w("**ناقص (لسا ما خلص):** " + "، ".join("`%s`" % m for m in missing) + "\n")

    # ---- 1) التصنيف ----
    w("\n## 1) تصنيف المسائل (%d مسألة محسوبة)\n" % len(P))
    w("الصعوبة التجريبية = كم تشغيل «استدعاء واحد» حلّها من %d (%s) — مستقلة عن المنسّق.\n" % (
        len([l for l in SINGLE if l in runs]), "، ".join(l for l in SINGLE if l in runs)))
    w("| النوع | العدد | الحجم البنيوي | سهلة | متوسطة | صعبة |\n|---|---|---|---|---|---|")
    for k in KINDS:
        ks = [p for p in P if REC[p]["kind"] == k]
        if not ks:
            continue
        sz = Counter(structural(REC[p]) for p in ks)
        c = Counter(EMP[p][0] for p in ks)
        w("| %s | %d | %s | %d | %d | %d |" % (k, len(ks), "، ".join("%s×%d" % kv for kv in sorted(sz.items())), c["سهلة"], c["متوسطة"], c["صعبة"]))

    # ---- الدقة حسب النوع ----
    w("\n## الدقة لكل تشغيل حسب النوع (نفس المسائل، نفس المدقّق)\n")
    w("| النوع | " + " | ".join(L) + " |\n|---|" + "---|" * len(L))
    for k in KINDS:
        ks = [p for p in P if REC[p]["kind"] == k]
        if ks:
            w("| %s | %s |" % (k, " | ".join(pct(sum(runs[l]["ok"].get(p, False) for p in ks), len([p for p in ks if p in runs[l]["ok"]])) for l in L)))
    w("| **الكل** | %s |" % " | ".join("**%s**" % pct(sum(runs[l]["ok"].values()), len(runs[l]["ok"])) for l in L))
    w("\n### حسب الصعوبة التجريبية\n")
    w("| الصعوبة | " + " | ".join(L) + " |\n|---|" + "---|" * len(L))
    for tier in ("سهلة", "متوسطة", "صعبة"):
        ks = [p for p in P if EMP[p][0] == tier]
        w("| %s (%d) | %s |" % (tier, len(ks), " | ".join(pct(sum(runs[l]["ok"].get(p, False) for p in ks), len(ks)) for l in L)))

    # ---- 3+4) الاستدعاءات والرموز والزمن ----
    w("\n## 3) الاستدعاءات والرموز لكل مسألة (من السجل الخام)\n")
    w("| التشغيل | استدعاءات/مسألة | رموز مرسلة/مسألة | رموز مولّدة/مسألة | زمن/مسألة (ث) | دقة لكل 10 آلاف رمز |\n|---|---|---|---|---|---|")
    for l in L:
        rs = list(runs[l]["by"].values())
        T = [r.get("trace") for r in rs if r.get("trace")]
        if T:
            calls = sum(t["calls"] for t in T) / len(T)
            pt, ct = sum(t["prompt_tokens"] for t in T) / len(T), sum(t["completion_tokens"] for t in T) / len(T)
            eff = "%.2f" % (sum(r["ok"] for r in rs) / max(1.0, sum(t["prompt_tokens"] + t["completion_tokens"] for t in T) / 1e4))
            w("| %s | %.1f | %.0f | %.0f | %.0f | %s |" % (l, calls, pt, ct, sum(r["sec"] for r in rs) / len(rs), eff))
        else:
            w("| %s | %.1f | (بدون سجل خام) | - | %.0f | - |" % (l, sum(r["llm_calls"] or 0 for r in rs) / len(rs), sum(r["sec"] for r in rs) / len(rs)))
    w("\n## 4) الزمن مفصول حسب المرحلة (مجموع كل المسائل، ثواني) — النموذج / الأدوات\n")
    w("| التشغيل | " + " | ".join(n for _, n in STAGES) + " | غيره |\n|---|" + "---|" * (len(STAGES) + 1))
    for l in L:
        T = [r.get("trace") for r in runs[l]["by"].values() if r.get("trace")]
        if not T:
            continue
        agg = defaultdict(lambda: [0, 0])
        for t in T:
            for st, d in t["by_stage"].items():
                agg[st][0] += d["llm_ms"]
                agg[st][1] += d["tool_ms"]
        w("| %s | %s | %.0f |" % (l, " | ".join("%.0f / %.0f" % (agg[s][0] / 1e3, agg[s][1] / 1e3) if s in agg else "-" for s, _ in STAGES),
                                  sum(t["other_ms"] for t in T) / 1e3))

    # ---- 5) الدعم ----
    w("\n## 5) هل الإجابات الصحيحة مدعومة بدليل؟\n")
    w("A = ناتج أداة + المنتقد قبله · B = ناتج أداة بدون تأكيد المنتقد · C = متحقق بدون أداة · D = بدون أي دليل (استدعاء واحد/نص غير متحقق).\n"
      "«من مخرج أداة» = الجواب الصحيح ظاهر حرفيًا بمخرج أداة بالسجل الخام. «مكتوب باليد» = برنامج يطبع الرقم بدون أي حساب.\n")
    w("| التشغيل | صح | A | B | C | D | من مخرج أداة | مكتوب باليد | قال «متحقق» وطلع غلط |\n|---|---|---|---|---|---|---|---|---|")
    for l in L:
        rs = list(runs[l]["by"].values())
        good = [r for r in rs if r["ok"]]
        cls = Counter()
        tr_ok = hard = 0
        for r in good:
            c, t, h = evidence_class(r, runs[l]["traces"].get((r["id"], r["phase"])))
            cls[c] += 1
            tr_ok += bool(t)
            hard += bool(h)
        fv = sum(1 for r in rs if r.get("verified") and not r["ok"])
        w("| %s | %d | %d | %d | %d | %d | %d | %d | %d |" % (l, len(good), cls["A"], cls["B"], cls["C"], cls["D"], tr_ok, hard, fv))
    w("\nاحتمال التخمين العشوائي: " + "، ".join("%s %.0f%%" % (k, 100 * v) for k, v in CHANCE.items()) + ".\n")

    # ---- 6) المقارنات المزدوجة (حسب الخطة المسجّلة مسبقًا) ----
    w("\n## 6) مقارنات مزدوجة على نفس المسائل — فاصل ثقة 95% وحجم التأثير\n")
    w("الفرق = الثاني − الأول (نقاط مئوية)، فاصل الثقة: bootstrap مزدوج (10,000، البذرة 58). Cohen's h: ~0.2 صغير، ~0.5 متوسط، ~0.8 كبير. "
      "b = الأول صح والثاني غلط، c = العكس. p: McNemar الدقيق؛ H2–H5 مصحّحة بـ Holm.\n")
    w("| # | السؤال | الأول ← الثاني | n | دقة الأول [95%] | دقة الثاني [95%] | الفرق [95%] | h | c/b | p | p (Holm) | الحكم |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
    PAIRS = [("H1", "الأثر الكلي: الحالي ← الجديد", "baseline_current", "dro", None),
             ("H2", "طريقة التفكير ضد كثرة الاستدعاءات (نفس 2b ونفس العدد)", "vote_2b", "dro_2b", None),
             ("H3", "أثر المنسّق وحده (نفس 2b)", "baseline_2b", "dro_2b", None),
             ("H4", "أثر التعلّم (مسائل التعلّم ب النظيفة)", "dro_nofb", "dro", "learn_clean"),
             ("H5a", "أثر النموذج: 0.8b ← 2b", "baseline_current", "baseline_2b", None),
             ("H5b", "أثر النموذج: 2b ← 4b", "baseline_2b", "baseline_4b", None),
             ("—", "أثر التعلّم (الـ16 كاملة، ثانوي)", "dro_nofb", "dro", "learn"),
             ("—", "أثر الموجّه (2b ثابت ← اختيار حسب المرحلة)", "dro_2b", "dro", None),
             ("—", "ثبات القياس: الحالي مرتين", "baseline_current", "baseline_current_r2", None),
             ("—", "ثبات المنسّق (غير مسائل التعلّم)", "dro_nofb", "dro", "nolearn")]
    rows, praw = [], {}
    for hid, name, a_, b_, only in PAIRS:
        if a_ not in runs or b_ not in runs:
            rows.append((hid, name, a_, b_, None))
            continue
        ks = [p for p in P if p in runs[a_]["ok"] and p in runs[b_]["ok"]]
        if only == "learn":
            ks = [p for p in ks if REC[p]["kind"] == "learn"]
        elif only == "learn_clean":
            ks = [p for p in ks if REC[p]["kind"] == "learn" and p not in LEAK_DUP]
        elif only == "nolearn":
            ks = [p for p in ks if REC[p]["kind"] != "learn"]
        A_, B_ = sum(runs[a_]["ok"][k] for k in ks), sum(runs[b_]["ok"][k] for k in ks)
        x, y, pv = mcnemar(runs[a_]["ok"], runs[b_]["ok"], ks)
        d, ci = boot_diff(runs[a_]["ok"], runs[b_]["ok"], ks)
        h = cohen_h(A_ / float(len(ks)), B_ / float(len(ks))) if ks else 0
        res = {"n": len(ks), "A": A_, "B": B_, "b": x, "c": y, "p": pv, "d": d, "ci": ci, "h": h}
        rows.append((hid, name, a_, b_, res))
        if hid in ("H2", "H3", "H4", "H5a", "H5b"):
            praw[hid] = pv
    hk = list(praw)
    hadj = dict(zip(hk, holm([praw[k] for k in hk]))) if hk else {}
    VERDICT = {}
    for hid, name, a_, b_, res in rows:
        if res is None:
            w("| %s | %s | %s ← %s | لسا | | | | | | | | |" % (hid, name, a_, b_))
            continue
        n = res["n"]
        wa, wb = wilson(res["A"], n), wilson(res["B"], n)
        padj = hadj.get(hid, res["p"] if hid == "H1" else None)
        if hid == "H1":
            ok = res["ci"][0] > 0 and res["p"] < 0.05
        elif hid in hadj:
            ok = res["ci"][0] > 0 and padj < 0.05
        else:
            ok = None
        v = "—" if ok is None else ("✅ تحسّن مثبت" if ok else ("❌ تراجع مثبت" if res["ci"][1] < 0 and (padj or 1) < 0.05 else "⚪ ما انثبت"))
        VERDICT[hid] = (ok, res)
        w("| %s | %s | %s ← %s | %d | %.0f%% [%.0f–%.0f] | %.0f%% [%.0f–%.0f] | %+.1f [%+.1f، %+.1f] | %+.2f | %d/%d | %.3g | %s | %s |" % (
            hid, name, a_, b_, n, 100.0 * res["A"] / n, 100 * wa[0], 100 * wa[1], 100.0 * res["B"] / n, 100 * wb[0], 100 * wb[1],
            res["d"], res["ci"][0], res["ci"][1], res["h"], res["c"], res["b"], res["p"], ("%.3g" % padj) if padj is not None else "—", v))

    # ---- حسب النوع مع فواصل الثقة (الحالي ضد الجديد، والضوابط) ----
    KEY = [l for l in ("baseline_current", "baseline_2b", "baseline_4b", "vote_2b", "dro_2b", "dro") if l in runs]
    w("\n## 2) النتائج حسب نوع المهمة — مع فاصل Wilson 95%\n")
    w("| النوع | " + " | ".join(KEY) + " | الفرق الحالي←الجديد [95%] |\n|---|" + "---|" * (len(KEY) + 1))
    for k in KINDS:
        ks = [p for p in P if REC[p]["kind"] == k]
        cells = []
        for l in KEY:
            x = sum(runs[l]["ok"].get(p, False) for p in ks)
            lo, hi = wilson(x, len(ks))
            cells.append("%d/%d [%.0f–%.0f]" % (x, len(ks), 100 * lo, 100 * hi))
        dd = ""
        if "baseline_current" in runs and "dro" in runs:
            d, ci = boot_diff(runs["baseline_current"]["ok"], runs["dro"]["ok"], ks)
            dd = "%+.0f [%+.0f، %+.0f]" % (d, ci[0], ci[1])
        w("| %s | %s | %s |" % (k, " | ".join(cells), dd))
    w("\n### النوع × الصعوبة التجريبية (الحالي ← الجديد)\n")
    if "dro" in runs:
        w("| النوع | سهلة | متوسطة | صعبة |\n|---|---|---|---|")
        for k in KINDS:
            cells = []
            for tier in ("سهلة", "متوسطة", "صعبة"):
                ks = [p for p in P if REC[p]["kind"] == k and EMP[p][0] == tier]
                cells.append("%d→%d /%d" % (sum(runs["baseline_current"]["ok"].get(p, 0) for p in ks), sum(runs["dro"]["ok"].get(p, 0) for p in ks), len(ks))
                             if ks else "—")
            w("| %s | %s |" % (k, " | ".join(cells)))

    # ---- التكلفة مقابل التحسّن ----
    w("\n## 5) التكلفة الحاسوبية مقابل التحسّن\n")
    w("كل شي محلي (التكلفة بالمال = 0). التكلفة هنا = رموز + زمن نموذج + زمن كلي على نفس الجهاز (4 أنوية، نموذج واحد بنفس الوقت).\n")
    w("| التشغيل | صح | رموز/مسألة | زمن نموذج/مسألة (ث) | زمن كلي/مسألة (ث) | رموز لكل جواب صح | Δصح مقابل الحالي | Δرموز لكل جواب صح إضافي | Δثواني لكل جواب صح إضافي |\n|---|---|---|---|---|---|---|---|---|")
    base = runs.get("baseline_current_r2") or runs.get("baseline_current")
    def costs(R):
        rs = list(R["by"].values())
        T = [r.get("trace") for r in rs if r.get("trace")]
        tok = sum(t["prompt_tokens"] + t["completion_tokens"] for t in T) / len(T) if T else None
        lm = sum(t["llm_ms"] for t in T) / len(T) / 1e3 if T else None
        return sum(r["ok"] for r in rs), len(rs), tok, lm, sum(r["sec"] for r in rs) / len(rs)
    bc = costs(base) if base else None
    for l in L:
        ok_, n, tok, lm, sec = costs(runs[l])
        dc = ok_ - bc[0] if bc else 0
        mt = ("%.0f" % ((tok - bc[2]) * n / dc)) if (bc and tok is not None and bc[2] is not None and dc > 0) else "—"
        ms_ = ("%.0f" % ((sec - bc[4]) * n / dc)) if (bc and dc > 0) else "—"
        w("| %s | %d/%d | %s | %s | %.0f | %s | %+d | %s | %s |" % (l, ok_, n, "%.0f" % tok if tok is not None else "—", "%.0f" % lm if lm is not None else "—", sec,
                                                                   "%.0f" % (tok * n / max(1, ok_)) if tok is not None else "—", dc, mt, ms_))
    w("\nالمرجع للفرق: `%s` (أول تشغيل للحالي ما فيه سجل رموز).\n" % ("baseline_current_r2" if "baseline_current_r2" in runs else "baseline_current"))

    # ---- أسباب الفشل: أكثر 10 + نسبتها للمصدر ----
    w("\n## أكثر 10 أسباب لفشل الوكلاء (كل التشغيلات)\n")
    any_ok = {p: any(runs[l]["ok"].get(p) for l in L) for p in P}
    C, src = Counter(), defaultdict(Counter)
    for l in L:
        for r in runs[l]["by"].values():
            if r["ok"]:
                continue
            if l.startswith("dro"):
                sc_, det = attribute(r, runs[l]["traces"].get((r["id"], r["phase"])), any_ok[pid(r)])
                C["[%s] %s" % (sc_, det)] += 1
                src[l][sc_] += 1
            else:
                C[single_cause(r, any_ok[pid(r)])] += 1
                src[l]["النموذج الأساسي (استدعاء واحد)" if any_ok[pid(r)] else "سقف النموذج"] += 1
    w("| # | السبب | المرات |\n|---|---|---|")
    for i, (c0, n) in enumerate(C.most_common(10), 1):
        w("| %d | %s | %d |" % (i, c0, n))
    w("\n## مصدر الفشل: النموذج أو المنسّق أو الأدوات أو الذاكرة أو التحقق\n")
    SRC = ["النموذج الأساسي", "النموذج الأساسي (استدعاء واحد)", "سقف النموذج", "الفهم (المنسّق)", "الصياغة (المنسّق)", "الميزانية (المنسّق)", "الأدوات",
           "الأدوات/التشغيل", "الذاكرة/التعلّم", "التحقق"]
    w("| التشغيل | أخطاء | " + " | ".join(SRC) + " |\n|---|---|" + "---|" * len(SRC))
    for l in L:
        nb = sum(1 for r in runs[l]["by"].values() if not r["ok"])
        w("| %s | %d | %s |" % (l, nb, " | ".join(str(src[l].get(x, 0)) or "0" for x in SRC)))
    w("\n«سقف النموذج» = ولا تشغيل (ولا حتى 4b أو المنسّق) حل المسألة.\n")

    # ---- تسرّب التعلّم: فحص من السجل الخام ----
    w("\n## 3) منع التسرّب في تقييم التعلّم\n")
    w("- مسائل التعلّم ب المستبعدة من المقياس الأساسي (مكررة حرفيًا من أ): %s" % "، ".join(sorted(LEAK_DUP)))
    for l in ("dro", "dro_2b"):
        if l not in runs:
            continue
        st = runs[l].get("state") or {}
        bodies = [str(x[2]) for x in (st.get("lessons") or []) if x and len(x) > 2 and x[2]]
        truths_a = {}
        leaks = 0
        checked = 0
        for (rid, ph), e in runs[l]["traces"].items():
            if ph != "b":
                continue
            for x in e.get("events", []):
                if x["type"] == "llm":
                    checked += 1
                    if any(bd and bd in (x.get("prompt") or "") for bd in bodies) or "الصحيح" in (x.get("prompt") or ""):
                        leaks += 1
        w("- `%s`: فحصت %d برومبت بمرحلة ب — فيها نص «الجواب الصحيح المخزّن» من مرحلة أ: **%d**." % (l, checked, leaks))

    # ---- عينة المراجعة اليدوية (البذرة 2026) ----
    import random as _r
    rr = _r.Random(2026)
    sample = []
    for l in ("dro", "dro_2b", "vote_2b", "baseline_current"):
        if l in runs:
            good = sorted(p for p, r in runs[l]["by"].items() if r["ok"])
            sample += [(l, p, True) for p in rr.sample(good, min(12, len(good)))]
    if "dro" in runs:
        bad = sorted(p for p, r in runs["dro"]["by"].items() if not r["ok"])
        sample += [("dro", p, False) for p in rr.sample(bad, min(12, len(bad)))]
    rv = ["# عينة المراجعة اليدوية (البذرة 2026، محددة بالخطة المسبقة)\n",
          "لكل بند: (أ) فيه دليل؟ (ب) الاستنتاج يطلع من الدليل؟ (ج) صح بالصدفة؟ — الحكم اليدوي بملف `manual_review.json`.\n"]
    for l, p, good in sample:
        r = runs[l]["by"][p]
        e = runs[l]["traces"].get((r["id"], r["phase"])) or {}
        cls = evidence_class(r, e)
        rv.append("\n## %s · %s · %s · تصنيف آلي %s\n" % (l, p, "صح" if good else "غلط", cls[0]))
        rv.append("**السؤال:**\n```\n%s\n```\n**الصحيح:** `%s` · **الجواب:** `%s` · متحقق: %s" % (r["question"][:1500], r["truth"][:300],
                                                                                         str(r["answer"])[:600], r.get("verified")))
        for s0 in r.get("steps", []):
            rv.append("- %s" % (("[%s] %s: %s" % (s0.get("n"), s0.get("stage"), str(s0.get("summary"))[:400])) if isinstance(s0, dict) else str(s0)[:400]))
        for x in e.get("events", []):
            if x["type"] == "llm":
                rv.append("\n<details><summary>LLM · %s · %s · %s · %dms</summary>\n\n```\n%s\n```\n</details>" % (
                    x["stage"], x.get("role"), x.get("model"), x["ms"], str(x.get("response"))[:2500]))
            elif x["tool"] != "check_code":
                rv.append("- أداة `%s` (%s): مدخل `%s` ← مخرج `%s`" % (x["tool"], x["stage"], " | ".join(x.get("input", []))[:600].replace("\n", "⏎"),
                                                                     x.get("output", "")[:400].replace("\n", "⏎")))
    open(os.path.join(D, "review_sample.md"), "w", encoding="utf-8").write("\n".join(rv) + "\n")
    MR = os.path.join(D, "manual_review.json")
    if os.path.exists(MR):
        J = json.load(open(MR, encoding="utf-8"))
        w("\n## 4) المراجعة اليدوية (%d بند) مقابل التصنيف الآلي\n" % len(J))
        w("| التشغيل | البنود | فيه دليل (يدوي) | الاستنتاج يطلع من الدليل | صح بالصدفة | تصنيف آلي A/B بس الاستنتاج غلط أو صدفة |\n|---|---|---|---|---|---|")
        for l in ("dro", "dro_2b", "vote_2b", "baseline_current"):
            js = [j for j in J if j["run"] == l and j["correct"]]
            if js:
                w("| %s | %d | %d | %d | %d | %d |" % (l, len(js), sum(j["evidence"] for j in js), sum(j["valid"] for j in js), sum(j["luck"] for j in js),
                                                    sum(1 for j in js if j["auto"] in ("A", "B") and (not j["valid"] or j["luck"]))))
        jb = [j for j in J if not j["correct"]]
        if jb:
            w("\nأخطاء المنسّق المراجَعة يدويًا: %d — السبب اليدوي يطابق الآلي في %d." % (len(jb), sum(1 for j in jb if j.get("auto_cause_ok"))))

    # ---- التعلّم: الدروس ----
    for l in ("dro", "dro_2b"):
        if l in runs and runs[l]["state"]:
            st = runs[l]["state"]
            w("\n### الدروس في `%s`\n" % l)
            for t in st.get("lesson_trials") or []:
                w("- درس %s (نوع %s): بدونه %s ← معه %s على %s مسألة تحقق ← **%s**" % (t.get("lesson"), t.get("type"), t.get("base"), t.get("with"),
                                                                                  t.get("probes"), "اعتُمد" if t.get("adopted") else "رُفض"))
            for row in st.get("lessons") or []:
                w("  - [%s] %s — %s" % (row[0], str(row[1])[:120], row[3]))
            if st.get("model_quality"):
                w("- جودة النماذج المقاسة من الحقيقة: `%s`" % json.dumps(st["model_quality"], ensure_ascii=False))

    open(os.path.join(D, "analysis.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")

    # ---- CSV لكل مسألة ----
    with open(os.path.join(D, "problems.csv"), "w", encoding="utf-8", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(["id", "phase", "kind", "structural", "empirical", "single_solved"] + ["ok_" + l for l in L] +
                    ["dro_calls", "dro_tokens", "dro_sec", "dro_verified", "dro_evidence", "dro_type", "dro_method", "dro_answer", "truth"])
        for p in P:
            r = REC[p]
            d = runs.get("dro", {}).get("by", {}).get(p) if "dro" in runs else None
            ev = evidence_class(d, runs["dro"]["traces"].get((d["id"], d["phase"])))[0] if d else ""
            ty = failure_cause(d)[1:] if d else ("", "")
            t = (d or {}).get("trace") or {}
            cw.writerow([r["id"], r["phase"], r["kind"], structural(r), EMP[p][0], "%d/%d" % EMP[p][1:]] +
                        [int(runs[l]["ok"].get(p, 0)) for l in L] +
                        [t.get("calls", (d or {}).get("llm_calls", "")), (t.get("prompt_tokens", 0) + t.get("completion_tokens", 0)) if t else "",
                         (d or {}).get("sec", ""), (d or {}).get("verified", ""), ev, ty[0] or "", ty[1] or "",
                         str((d or {}).get("answer", ""))[:200].replace("\n", " "), r["truth"][:200].replace("\n", " ")])

    # ---- 2) أخطاء المنسّق بالتفصيل ----
    fo = ["# أين أخطأ المنسّق ولماذا\n"]
    for l in ("dro", "dro_2b"):
        if l not in runs:
            continue
        bad = [r for r in runs[l]["by"].values() if not r["ok"]]
        cc = Counter()
        fo.append("\n## `%s` — %d خطأ من %d\n" % (l, len(bad), len(runs[l]["by"])))
        rows = []
        for r in bad:
            causes, typ, meth = failure_cause(r)
            for c0 in causes:
                cc[c0.split(" (")[0].split(":")[0]] += 1
            rows.append((r, causes, typ, meth))
        fo.append("| السبب | العدد |\n|---|---|")
        for c0, n in cc.most_common():
            fo.append("| %s | %d |" % (c0, n))
        for r, causes, typ, meth in rows:
            fo.append("\n### %s (%s، صعوبة %s)\n" % (pid(r), r["kind"], EMP.get(pid(r), ("?",))[0]))
            fo.append("- **الصحيح:** `%s`\n- **جواب المنسّق:** `%s`\n- **النوع المفهوم:** %s · **الطريقة:** %s · **متحقق:** %s" % (
                r["truth"][:200], str(r["answer"])[:300].replace("\n", " ⏎ "), typ, meth, r.get("verified")))
            fo.append("- **السبب (آلي):** " + " · ".join(causes))
            for s in r.get("steps", []):
                if isinstance(s, dict) and s.get("n") in (1, 8, 9, 10, 11, 0):
                    fo.append("  - [%s] %s: %s" % (s.get("t"), s.get("stage"), str(s.get("summary"))[:300].replace("\n", " ")))
            fo.append("- السجل الخام: `%s_test.trace.jsonl` ← id=`%s` phase=`%s`" % (l, r["id"], r["phase"]))
    open(os.path.join(D, "failures.md"), "w", encoding="utf-8").write("\n".join(fo) + "\n")
    return "\n".join(out)


if __name__ == "__main__":
    print(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rbench_results")))
