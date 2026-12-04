# -*- coding: utf-8 -*-
"""EXPERIMENT INTELLIGENCE — تجارب تحسين النظام نفسه (مو تجارب الاستراتيجيات — هذي بالمختبر lab.py):
  المشكلة ← الفرضية ← طريقة الاختبار ← البيانات ← التشغيل ← القياس ← المقارنة بالأساس وبالنتائج السابقة ← القرار ← الحفظ.
كل ذراع (الأساس / المرشّح) يشتغل على نسخته الخاصة من الإعداد وبذوره الخاصة — فتجربتين بنفس الوقت ما تختلط بياناتهم
(كل نتيجة تنحفظ برقم تجربتها، وما فيه حالة مشتركة تتعدّل أثناء التشغيل).
القرار: المرشّح يتبنّى بس لو أفضل بالمتوسط بفرق واضح *و* فاز بأغلب البذور (مو صدفة بذرة وحدة).
بعد التبنّي: لو القياس الحقيقي ساء ← رجوع (revert) والتجربة تنعلّم «rolled_back» — والسجل ما ينحذف أبدًا."""
import json
import math
import statistics
import threading
import time

from .store import jd, jl


def _copy(x):
    return json.loads(json.dumps(x))


class ExperimentLab:
    def __init__(s, core):
        s.core = core
        s.st = core.st
        s.lk = threading.Lock()
        s.reverts = {}          # رقم التجربة ← دالة الرجوع (بالذاكرة؛ والوصف بالقاعدة)

    def run(s, problem, hypothesis, method, metric, baseline, candidate, seeds=(1, 2, 3), better="higher", min_gain=0.0,
            data="", cycle_id=None, ctx=None):
        """baseline/candidate = دوال (seed, ctx_copy) ← رقم أو None. ctx ينسخ لكل ذراع ولكل بذرة (عزل)."""
        t0 = time.time()
        eid = s.st.exec("INSERT INTO improvements (ts, cycle_id, problem, hypothesis, method, data, metric, better, status) "
                        "VALUES (?,?,?,?,?,?,?,?,?)", (t0, cycle_id, problem[:400], hypothesis[:400], method[:400], str(data)[:400], metric,
                                                     better, "running")).lastrowid
        arms = {"baseline": [], "candidate": []}
        for sd in seeds:
            for name, fn in (("baseline", baseline), ("candidate", candidate)):
                try:
                    v = fn(sd, _copy(ctx) if ctx is not None else None)
                except Exception as e:                  # فشل ذراع = نتيجة مسجّلة، مو انهيار
                    v = None
                    s.st.log("experiment", "تجربة #%d: الذراع %s فشل (%s)" % (eid, name, e), agent="experiments", ref=eid)
                arms[name].append(None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v))
        pairs = [(a, b) for a, b in zip(arms["baseline"], arms["candidate"]) if a is not None and b is not None]
        sign = 1 if better == "higher" else -1
        if not pairs:
            dec, base, res, wins, note = "insufficient_data", None, None, 0, "ما طلع قياس صالح من الذراعين"
        else:
            base = statistics.mean(a for a, _ in pairs)
            res = statistics.mean(b for _, b in pairs)
            wins = sum(1 for a, b in pairs if (b - a) * sign > 0)
            gain = (res - base) * sign
            need = math.ceil(2 * len(pairs) / 3)
            if gain > min_gain and wins >= need:
                dec, note = "adopt", "أفضل بـ %.4f وفاز بـ %d من %d بذور" % (gain, wins, len(pairs))
            else:
                dec, note = "reject", "الفرق %.4f (المطلوب > %.4f) وفاز بـ %d من %d (المطلوب %d)" % (gain, min_gain, wins, len(pairs), need)
        prev = s.st.one("SELECT result FROM improvements WHERE metric=? AND decision='adopt' AND id<? ORDER BY id DESC LIMIT 1", (metric, eid))
        if prev and prev[0] is not None and res is not None:
            note += " · آخر تحسين متبنّى على نفس المقياس: %.4f" % prev[0]
        s.st.exec("UPDATE improvements SET arms=?, baseline=?, result=?, wins=?, seeds=?, decision=?, note=?, finished=?, status=? WHERE id=?",
                  (jd(arms), base, res, wins, len(pairs), dec, note, time.time(), "done", eid))
        s.st.log("experiment", "%s تجربة تحسين #%d (%s): %s — %s" % ({"adopt": "✅", "reject": "❌"}.get(dec, "⚪"), eid, metric, dec, note),
                 agent="experiments", ref=eid)
        return {"id": eid, "decision": dec, "baseline": base, "result": res, "wins": wins, "n": len(pairs), "note": note, "arms": arms}

    def record_rule(s, problem, hypothesis, method, decision, note, cycle_id=None):
        """قرار بقاعدة ثابتة (مثل التشديد — مسموح دايمًا) بدون A/B: ينسجل بنفس السجل عشان يكون قابل للمراجعة."""
        eid = s.st.exec("INSERT INTO improvements (ts, cycle_id, problem, hypothesis, method, data, metric, better, decision, note, finished, status) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (time.time(), cycle_id, problem[:400], hypothesis[:400], method[:400], "قاعدة",
                                                           "rule", "", decision, str(note)[:300], time.time(), "applied" if decision == "adopt" else "done")).lastrowid
        s.st.log("experiment", "📏 قرار بقاعدة #%d: %s — %s" % (eid, method, decision), agent="experiments", ref=eid)
        return eid

    def applied(s, eid, what, revert=None):
        """سجّل وش انطبق فعليًا بعد التبنّي (ودالة الرجوع)."""
        s.st.exec("UPDATE improvements SET applied=?, status='applied' WHERE id=?", (jd(what), eid))
        if revert:
            s.reverts[eid] = revert

    def rollback(s, eid, why):
        fn = s.reverts.pop(eid, None)
        r = s.get(eid)
        if fn is None and r and r["applied"] and r["applied"].get("revert_cfg") is not None:
            cfg = r["applied"]["revert_cfg"]
            fn = lambda: s.core.set_cfg(cfg)          # noqa: E731 — الإعداد السابق محفوظ بالسجل نفسه (يصمد بعد إعادة التشغيل)
        ok = False
        if fn:
            fn()
            ok = True
        s.st.exec("UPDATE improvements SET status='rolled_back', note=COALESCE(note,'') || ? WHERE id=?", (" · ↩️ رجوع: " + why, eid))
        s.st.log("experiment", "↩️ رجوع عن تحسين #%d: %s" % (eid, why), agent="experiments", ref=eid)
        return ok

    def get(s, eid):
        r = s.st.one("SELECT id, ts, cycle_id, problem, hypothesis, method, data, metric, better, arms, baseline, result, wins, seeds, decision, note, "
                     "applied, finished, status FROM improvements WHERE id=?", (eid,))
        if not r:
            return None
        k = ("id", "ts", "cycle_id", "problem", "hypothesis", "method", "data", "metric", "better", "arms", "baseline", "result", "wins", "seeds",
             "decision", "note", "applied", "finished", "status")
        d = dict(zip(k, r))
        d["arms"], d["applied"] = jl(d["arms"], {}), jl(d["applied"], {})
        return d

    def history(s, limit=15):
        return s.st.rows("SELECT id, ts, metric, decision, baseline, result, wins, seeds, status, problem FROM improvements ORDER BY id DESC LIMIT ?",
                         (limit,))

    def stats(s):
        return dict(s.st.rows("SELECT COALESCE(status,'?') || ':' || COALESCE(decision,'?'), COUNT(*) FROM improvements GROUP BY 1"))
