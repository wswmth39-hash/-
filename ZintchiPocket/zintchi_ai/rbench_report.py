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

    # ---- 6) المقارنات المزدوجة ----
    w("\n## 6) مقارنات مزدوجة على نفس المسائل (McNemar الدقيق)\n")
    w("b = الأول صح والثاني غلط · c = الثاني صح والأول غلط · p < 0.05 = فرق غالبًا حقيقي (مو صدفة).\n")
    w("| السؤال | الأول | الثاني | دقة الأول | دقة الثاني | b | c | p |\n|---|---|---|---|---|---|---|---|")
    PAIRS = [("الأثر الكلي (قبل ← بعد)", "baseline_current", "dro", None), ("تباين النسخة الحالية (نفس الشي مرتين)", "baseline_current", "baseline_current_r2", None),
             ("أثر النموذج: 0.8b ← 2b", "baseline_current", "baseline_2b", None), ("أثر النموذج: 2b ← 4b", "baseline_2b", "baseline_4b", None),
             ("أثر المنسّق وحده (نفس 2b)", "baseline_2b", "dro_2b", None), ("طريقة التفكير ضد كثرة الاستدعاءات (نفس 2b ونفس العدد)", "vote_2b", "dro_2b", None),
             ("أثر الموجّه (2b ثابت ← اختيار حسب المرحلة)", "dro_2b", "dro", None),
             ("أثر التعلّم (مسائل التعلّم ب فقط)", "dro_nofb", "dro", "learn"), ("إعادة إنتاج المنسّق (غير مسائل التعلّم)", "dro_nofb", "dro", "nolearn")]
    for name, a, b, only in PAIRS:
        if a not in runs or b not in runs:
            w("| %s | %s | %s | لسا | | | | |" % (name, a, b))
            continue
        ks = [p for p in P if p in runs[a]["ok"] and p in runs[b]["ok"]]
        if only == "learn":
            ks = [p for p in ks if REC[p]["kind"] == "learn"]
        elif only == "nolearn":
            ks = [p for p in ks if REC[p]["kind"] != "learn"]
        x, y, p = mcnemar(runs[a]["ok"], runs[b]["ok"], ks)
        w("| %s | %s | %s | %s | %s | %d | %d | %.3g |" % (name, a, b, pct(sum(runs[a]["ok"][k] for k in ks), len(ks)),
                                                          pct(sum(runs[b]["ok"][k] for k in ks), len(ks)), x, y, p))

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
