# -*- coding: utf-8 -*-
"""SELF EVOLUTION ENGINE — النظام يحسّن إعدادات البحث عنده بنفسه، بأمان:
  نسخة احتياطية ← اقتراح تغيير (متغيّر واحد من قائمة مسموحة) ← تجربة معزولة (نفس البذرة ونفس البيانات للقديم والجديد)
  ← مقارنة ← قبول لو أفضل، وإلا رجوع تلقائي. وبعد القبول يراقب: لو العائد الحقيقي ساء ← رجوع تلقائي.
وكمان يضبط حدود الذكاء نفسها (adapt_limits) من نتائج صفقاته الفعلية: يشدّد لو خسر، ويوسّع بحذر لو ربح — بقواعد security.LIMIT_RULES
(معايير الإثبات تتشدد بس). وتعديل الكود نفسه بـ codevo.py.
ممنوع عليه: حدود حسابك أنت (المبلغ، حد الخسارة…)، المفاتيح والتوكنات، صلاحيات الحسابات، موافقة الحساب الحقيقي (security.is_protected)."""
import json
import math
import random
import time

from . import lab, security
from .factory import batch_score
from .store import jd

DEFAULT_CFG = {"max_conds": 2, "explore": 0.3, "tf_weights": {"15": 1.0, "30": 1.0, "60": 1.5, "300": 1.0}}
# المسموح تغييره فقط (ونطاقه)
WHITELIST = {"max_conds": (1, 3, 1), "explore": (0.05, 0.6, 0.1), "tf_weights.15": (0.2, 4, 0.5), "tf_weights.30": (0.2, 4, 0.5),
             "tf_weights.60": (0.2, 4, 0.5), "tf_weights.300": (0.2, 4, 0.5)}
BENCH_N = 8


def get_path(cfg, key):
    cur = cfg
    for k in key.split("."):
        cur = cur[k]
    return cur


def set_path(cfg, key, v):
    cur = cfg
    ks = key.split(".")
    for k in ks[:-1]:
        cur = cur[k]
    cur[ks[-1]] = v


class Evolution:
    def __init__(s, core):
        s.core = core

    def propose(s, rng, key=None, value=None):
        cfg = json.loads(json.dumps(s.core.cfg))
        key = key or rng.choice(sorted(WHITELIST))
        if security.is_protected(key) or key not in WHITELIST:
            s.core.st.log("evolution_refused", "🔒 رفض تعديل «%s»: إعداد محمي أو مو بالقائمة المسموحة" % key, agent="evolution")
            return None, key, None
        lo, hi, step = WHITELIST[key]
        old = get_path(cfg, key)
        if value is None:
            value = old + rng.choice((-1, 1)) * step
        value = type(old)(min(hi, max(lo, value))) if isinstance(old, int) else round(min(hi, max(lo, value)), 3)
        if value == old:
            value = type(old)(min(hi, max(lo, old - step if value >= hi else old + step))) if isinstance(old, int) else round(
                min(hi, max(lo, old - step if old + step > hi else old + step)), 3)
        set_path(cfg, key, value)
        return cfg, key, (old, value)

    def benchmark(s, cfg, seed, dsets):
        rng = random.Random(seed)
        feats = s.core.weighted_feats(rng, None, cfg)
        res = [lab.evaluate(lab.random_spec(rng, feats, cfg), dsets, s.core.skills, stage="search", rng_seed=seed + i) for i in range(BENCH_N)]
        return batch_score(res)

    def run(s, key=None, value=None, seed=None):
        c = s.core
        dsets = [d for d in c.datasets() if d.quality()["ok"]]
        if not dsets:
            return {"skipped": "ما فيه بيانات"}
        rb = s.post_check()
        if rb:
            return rb
        rng = random.Random(seed)
        cand, key, ch = s.propose(rng, key, value)
        if cand is None:
            return {"refused": key}
        bk = c.backup("pre-evolution")
        seed = seed if seed is not None else rng.randrange(10 ** 6)
        old_s = s.benchmark(c.cfg, seed, dsets)
        new_s = s.benchmark(cand, seed, dsets)
        accept = old_s is not None and new_s is not None and new_s > old_s + 0.003
        note = "%s: %s → %s" % (key, ch[0], ch[1])
        c.st.exec("INSERT INTO config_versions (ts, config, change, score_old, score_new, status, note) VALUES (?,?,?,?,?,?,?)",
                  (time.time(), jd(cand if accept else c.cfg), note, old_s, new_s, "accepted" if accept else "rolled_back",
                   "النسخة الاحتياطية: %s" % bk))
        if accept:
            prev = json.loads(json.dumps(c.cfg))
            c.set_cfg(cand)
            c.st.kv_set("evo_watch", {"ts": time.time(), "prev": prev, "change": note, "base_rate": s.yield_rate(0, time.time())})
        c.st.log("evolution", "%s تطوير ذاتي — %s (النتيجة %s مقابل %s)" % ("✅ قبول" if accept else "↩️ رجوع تلقائي", note, new_s, old_s),
                 agent="evolution", data={"seed": seed})
        return {"accepted": accept, "change": note, "old": old_s, "new": new_s, "backup": bk}

    def yield_rate(s, t0, t1):
        r = s.core.st.one("SELECT COUNT(*), SUM(CASE WHEN status IN ('promising','validated','forward','live') THEN 1 ELSE 0 END) FROM strategies "
                          "WHERE ts BETWEEN ? AND ? AND status IN ('promising','validated','forward','live','rejected','risk_vetoed')", (t0, t1))
        return (r[1] or 0) / r[0] if r and r[0] else None

    def post_check(s):
        """مراقبة ما بعد القبول: بعد 30 استراتيجية مختبرة لو نسبة الواعدة نزلت للنص ← رجوع تلقائي للإعداد السابق."""
        c = s.core
        w = c.st.kv_get("evo_watch")
        if not w:
            return None
        n = c.st.val("SELECT COUNT(*) FROM strategies WHERE ts > ? AND status IN ('promising','validated','forward','live','rejected','risk_vetoed')",
                     (w["ts"],), 0)
        if n < 30:
            return None
        rate = s.yield_rate(w["ts"], time.time())
        c.st.kv_set("evo_watch", None)
        if w.get("base_rate") and rate is not None and rate < 0.5 * w["base_rate"]:
            c.set_cfg(w["prev"])
            c.st.exec("INSERT INTO config_versions (ts, config, change, score_old, score_new, status, note) VALUES (?,?,?,?,?,?,?)",
                      (time.time(), jd(w["prev"]), "رجوع: " + w["change"], w["base_rate"], rate, "auto_rollback", "الأداء الحقيقي ساء بعد التغيير"))
            c.st.log("evolution", "↩️ رجوع تلقائي عن «%s»: الأداء الحقيقي ساء (%.2f → %.2f)" % (w["change"], w["base_rate"], rate), agent="evolution")
            return {"auto_rollback": w["change"]}
        return None

    def rollback_last(s, by="admin"):
        c = s.core
        r = c.st.rows("SELECT id, config, note FROM config_versions WHERE status='accepted' ORDER BY id DESC LIMIT 2")
        if not r:
            return False, "ما فيه تغيير مقبول نرجع عنه"
        prev = c.st.one("SELECT config FROM config_versions WHERE status IN ('accepted','manual_rollback') AND id < ? ORDER BY id DESC LIMIT 1", (r[0][0],))
        cfg = json.loads(prev[0]) if prev else json.loads(json.dumps(DEFAULT_CFG))
        c.set_cfg(cfg)
        c.st.exec("UPDATE config_versions SET status='reverted' WHERE id=?", (r[0][0],))
        c.st.log("evolution", "↩️ رجوع يدوي عن: %s" % r[0][2], agent=by)
        return True, "رجع عن: %s" % r[0][2]

    def exec_stats(s, days=7):
        """نتائج صفقات الذكاء الفعلية (التنفيذ، مو الورقية) بآخر أيام."""
        rows = s.core.st.rows("SELECT result FROM live_signals WHERE mode='exec' AND result IN ('win','loss') AND ts > ?",
                              (time.time() - days * 86400,))
        pay = s.core.host.payout_ref() if s.core.host is not None else lab.DEFAULT_PAYOUT
        w = sum(1 for r in rows if r[0] == "win")
        n = len(rows)
        if not n:
            return {"n": 0}
        ev = (w * pay - (n - w)) / n
        be = 1 / (1 + pay)                          # نسبة الفوز اللازمة للتعادل
        z = (w - n * be) / max(1e-9, math.sqrt(n * be * (1 - be)))
        return {"n": n, "w": w, "ev": round(ev, 4), "z": round(z, 2)}

    def adapt_limits(s, min_n=30):
        """يضبط حدود الذكاء من نتائجه الحقيقية: خسارة واضحة ← يشدّد (أقل صفقات + إثبات أقوى)، ربح واضح ← صفقة زيادة بالساعة.
        كل تغيير ينحفظ كإصدار (يقدر يرجع عنه) وحدود حسابك أنت تبقى فوقه دايمًا."""
        c = s.core
        st = s.exec_stats()
        if st["n"] < min_n:
            return {"skipped": "صفقات الذكاء الفعلية قليلة (%d من %d)" % (st["n"], min_n)}
        last = c.st.kv_get("limits_adapt_n", 0) or 0
        if st["n"] - last < min_n // 2:
            return {"skipped": "ينتظر نتائج جديدة"}
        L = security.LIMITS
        ch = {}
        if st["z"] < -1.0:          # أسوأ من التعادل بشكل واضح
            ch = {"ai_max_trades_hour": max(1, L["ai_max_trades_hour"] - 2), "alpha": round(max(0.001, L["alpha"] * 0.5), 4),
                  "min_forward_trades": min(500, L["min_forward_trades"] + 20), "ai_daily_loss_frac": round(max(0.1, L["ai_daily_loss_frac"] - 0.1), 2)}
        elif st["z"] > 2.0 and st["ev"] > 0:
            ch = {"ai_max_trades_hour": min(30, L["ai_max_trades_hour"] + 1)}
        lim = dict(c.cfg.get("limits") or {})
        applied = {}
        for k in [k for k in ch if k in ("ai_max_trades_hour", "ai_max_open") and L[k] == 0]:
            ch.pop(k)                # «بدون حد» اختيارك — التطور ما يحط حد من نفسه
        for k, v in ch.items():
            nv, bad = security.check_limit(k, v)
            if bad is None and nv != L[k]:
                applied[k] = (L[k], nv)
                lim[k] = nv
        c.st.kv_set("limits_adapt_n", st["n"])
        if not applied:
            return {"unchanged": st}
        note = "حدود: " + "، ".join("%s %s→%s" % (k, a, b) for k, (a, b) in applied.items())
        for k, (a, b) in applied.items():          # كل تغيير حد ينسجل مع الجهة (التطور) والسبب
            c.change_limit(k, b, "evolution", "من نتائج %d صفقة فعلية (z=%.2f، EV %.3f)" % (st["n"], st["z"], st["ev"]))
        c.st.exec("INSERT INTO config_versions (ts, config, change, score_old, score_new, status, note) VALUES (?,?,?,?,?,?,?)",
                  (time.time(), jd(c.cfg), note, st["z"], None, "accepted", "من نتائج %d صفقة فعلية (EV %.3f)" % (st["n"], st["ev"])))
        c.st.log("evolution", "🧬 %s — %s" % ("شدّد حدوده بعد نتائج ضعيفة" if st["z"] < 0 else "وسّع حدوده بحذر بعد نتائج قوية", note),
                 agent="evolution", data=st)
        return {"applied": {k: list(v) for k, v in applied.items()}, "stats": st}

    def history(s, limit=20):
        return s.core.st.rows("SELECT id, ts, change, score_old, score_new, status FROM config_versions ORDER BY id DESC LIMIT ?", (limit,))
