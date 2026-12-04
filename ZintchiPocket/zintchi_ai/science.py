# -*- coding: utf-8 -*-
"""🔬 ZINTCHI SCIENCE ENGINE — دورة بحث علمي كاملة، بتسجيل مسبق وتكرار مستقل:

سؤال ← مراجعة اللي نعرفه (الذاكرة) ← الفجوة ← فرضيات (Hypothesis Generator) ← تصميم مسجّل قبل رؤية النتائج (Experiment Designer)
← بيانات: نصف «اكتشاف» ونصف «تكرار» ما ينلمس ← تحليل (Statistical Analyzer = causal.analyze) ← تفسيرات بديلة (عوامل مشتركة، خلط وهمي، العكس)
← تكرار على النصف المستقل (Reproducibility Engine) ← مراجع علمي يرفض أي ادعاء أقوى من الدليل (Scientific Reviewer)
← درجة الدليل (Evidence Evaluator) ← تقرير + ذاكرة.

الحالات النهائية: refuted / unsupported / supported (بالاكتشاف بس) / replicated (تكرر بالبيانات المستقلة).
**ولا وحدة منها = «حقيقة»**. حتى المتكررة تنحفظ «نتيجة تجريبية» بثقة محدودة، مع حدود الاستنتاج."""
import time

from . import causal

GRADE_W = {"none": 0, "insufficient": 0, "confounded": 1, "associational": 2, "causal_candidate": 3}


def generate_hypotheses(data, candidates, y, k=3):
    """من بيانات الاكتشاف بس: أقوى k ارتباطات (بالقيمة المطلقة). عدد المرشحين ينحفظ عشان تصحيح الاختبارات المتعددة."""
    sc = []
    for v in candidates:
        xs = [(d[v], d[y]) for d in data if d.get(v) is not None and d.get(y) is not None]
        if len(xs) >= 50:
            sc.append((abs(causal.corr([a for a, _ in xs], [b for _, b in xs])), v))
    sc.sort(reverse=True)
    return [v for _, v in sc[:k]], len(sc)


def design(question, x, y, confounders, n_candidates, alpha=0.05):
    return {"question": question, "hypothesis": "%s يؤثر على %s (بعد التحكم بـ %s)" % (x, y, "، ".join(confounders) or "لا شي"),
            "x": x, "y": y, "confounders": list(confounders), "split": "زمني: أول 50% اكتشاف، آخر 50% تكرار (ما ينلمس قبل)",
            "alpha": alpha, "bonferroni": n_candidates, "t_needed": round(_t_for(alpha / max(1, n_candidates)), 2),
            "preregistered": time.time()}


def _t_for(p):
    """قيمة t (طرفين، تقريب طبيعي) لمستوى p."""
    lo, hi = 0.0, 10.0
    import math
    for _ in range(60):
        m = (lo + hi) / 2
        if math.erfc(m / math.sqrt(2)) > p:
            lo = m
        else:
            hi = m
    return hi


def review(d, disc, rep):
    """المراجع العلمي: يمنع الادعاء الأقوى من الدليل. يرجع (الحالة، ملاحظات)."""
    notes = []
    if not d.get("preregistered"):
        notes.append("ما فيه تسجيل مسبق ← مرفوض")
        return "unsupported", notes
    if disc["grade"] in ("none", "insufficient"):
        return "refuted" if disc["grade"] == "none" else "unsupported", ["ما فيه أثر بالاكتشاف" if disc["grade"] == "none" else disc["why"]]
    if disc["grade"] == "confounded":
        return "refuted", ["الارتباط يفسّره عامل مشترك: " + disc["why"]]
    if abs(disc["adj_t"]) < d["t_needed"]:
        return "unsupported", ["الأثر ما يعدّي حد تصحيح %d اختبار (t=%.1f < %.1f)" % (d["bonferroni"], abs(disc["adj_t"]), d["t_needed"])]
    if rep is None:
        return "supported", ["ما تكرر بعد ← «مدعومة» بس"]
    same = (rep["adjusted"] > 0) == (disc["adjusted"] > 0)
    if rep["grade"] in ("associational", "causal_candidate") and same and abs(rep["adj_t"]) >= 2.0:
        notes.append("تكررت بالبيانات المستقلة (t=%.1f)" % rep["adj_t"])
        if min(GRADE_W[disc["grade"]], GRADE_W[rep["grade"]]) < 3:
            notes.append("درجة الدليل: ارتباط ثابت — مو مرشح سببي كامل")
        return "replicated", notes
    return "supported", ["ما تكررت بالبيانات المستقلة (%s) ← تبقى «مدعومة بالاكتشاف بس»" % rep["grade"]]


def evidence_level(status, disc, rep):
    g = min(GRADE_W.get(disc.get("grade"), 0), GRADE_W.get((rep or {}).get("grade"), 0)) if rep else GRADE_W.get(disc.get("grade"), 0)
    return {"refuted": 0.0, "unsupported": 0.1, "supported": 0.3 + 0.05 * g, "replicated": 0.5 + 0.08 * g}[status]


class Science:
    def __init__(s, core):
        s.core = core

    def run(s, question, data, y, candidates, confounders=(), k=2, scope="shared", agent="scientist"):
        """data مرتبة زمنيًا. يرجع تقرير الدورة كامل (ويحفظ كل فرضية بالذاكرة بحالتها)."""
        c = s.core
        prior = c.mem2.recall(question, k=3, scope=scope) if hasattr(c, "mem2") else []
        known = [p for p in prior if p["kind"] == "verified" and p["score"] > 0.4]
        gap = "فيه معرفة مؤكدة قريبة ← نعيد التحقق بس" if known else "ما فيه معرفة مؤكدة ← فجوة"
        h = len(data) // 2
        disc_d, rep_d = data[:h], data[h:]
        hyps, n_c = generate_hypotheses(disc_d, [v for v in candidates if v not in confounders], y, k)
        out = []
        for x in hyps:
            d = design(question, x, y, confounders, n_c)                     # التصميم قبل أي تحليل
            disc = causal.analyze(disc_d, x, y, confounders)
            status, notes = review(d, disc, None)
            rep = None
            if status == "supported":
                rep = causal.analyze(rep_d, x, y, confounders)               # التكرار: البيانات المستقلة تنفتح هنا بس
                status, notes = review(d, disc, rep)
            lvl = evidence_level(status, disc, rep)
            alt = {"عامل مشترك": disc.get("attenuation"), "خلط وهمي p": disc.get("p_placebo"), "اتجاه معاكس r": disc.get("reverse_corr")}
            title = "%s: %s" % ({"refuted": "مدحوضة", "unsupported": "غير مدعومة", "supported": "مدعومة (بدون تكرار)",
                                 "replicated": "متكررة"}[status], d["hypothesis"])
            kid = None
            if hasattr(c, "mem2"):
                kid = c.mem2.put("experimental", title, "%s · %s · حدود: %s" % (disc["why"], "؛ ".join(notes), "؛ ".join(causal.LIMITS[:1])),
                                 source="science", reliability=0.9, scope=scope, kind="refuted" if status == "refuted" else "experimental",
                                 confidence=lvl, agent=agent)["id"]
            out.append({"x": x, "design": d, "discovery": disc, "replication": rep, "status": status, "notes": notes, "evidence": lvl,
                        "alternatives": alt, "knowledge_id": kid})
        rep_md = s.report(question, gap, prior, out)
        res = {"question": question, "gap": gap, "prior": [p["title"] for p in prior], "candidates": n_c, "results": out, "report": rep_md,
               "ts": time.time()}
        hist = c.st.kv_get("science_history", []) or []
        hist.append(dict({k: v for k, v in res.items() if k not in ("report", "results")},
                         results=[{k: r[k] for k in ("x", "status", "evidence", "notes")} for r in out]))
        c.st.kv_set("science_history", hist[-100:])
        c.st.log("science", "🔬 بحث «%s»: %s" % (question[:60], " · ".join("%s=%s" % (r["x"], r["status"]) for r in out) or "ما فيه فرضيات"),
                 agent=agent)
        return res

    @staticmethod
    def report(question, gap, prior, results):
        L = ["# تقرير علمي: %s" % question, "", "**المعروف قبل:** %s" % ("؛ ".join(p["title"][:80] for p in prior) or "لا شي"),
             "**الفجوة:** %s" % gap, ""]
        for r in results:
            d, ds = r["design"], r["discovery"]
            L += ["## %s — %s (دليل %.2f)" % (d["hypothesis"], r["status"], r["evidence"]),
                  "- التصميم (مسجّل مسبقًا): %s · تصحيح %d اختبار (t ≥ %.2f)" % (d["split"], d["bonferroni"], d["t_needed"]),
                  "- الاكتشاف: خام t=%s · معدّل t=%s · خلط وهمي p=%s · جرعة %s · ثابت=%s" % (
                      ds.get("raw_t"), ds.get("adj_t"), ds.get("p_placebo"), ds.get("dose"), ds.get("stable")),
                  "- التكرار: %s" % ("t=%s (%s)" % (r["replication"]["adj_t"], r["replication"]["grade"]) if r["replication"] else "ما انعمل"),
                  "- المراجع: %s" % "؛ ".join(r["notes"]), "- الحدود: %s" % "؛ ".join(causal.LIMITS), ""]
        L.append("> ولا نتيجة هنا «حقيقة مثبتة». أعلى حالة = «متكررة»، وتبقى قابلة للدحض.")
        return "\n".join(L)
