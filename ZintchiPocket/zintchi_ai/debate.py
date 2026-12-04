# -*- coding: utf-8 -*-
"""AGENT DEBATE — نقاش متعدد الوكلاء قبل كل إشارة تداول (الورقية والتنفيذ):
  المحلل (يدافع بالأدلة) · المحلل المضاد (يدوّر أقوى دليل ضد) · ناقد الاستراتيجية (إفراط تحسين؟ ثبات؟) · المراجع الإحصائي (الأداء المباشر،
  المعايرة، كشف التدهور) · مراجع المخاطر (فيتو: بيانات قديمة، خسائر متتالية) · المقيّم النهائي.
كل رأي = احتمال فوز + أدلة لها «جودة» (حجم العينة، خارج العينة؟، بيانات حقيقية؟). القرار = متوسط موزون بالجودة × وزن الدور
(اللي يتعلّمه من دقة كل دور بالنتائج الفعلية — Brier) — **مو تصويت أغلبية**: دور واحد بدليل قوي يغلب ثلاثة بأدلة ضعيفة.
لو الآراء متعارضة بقوة ← يطلب أدلة إضافية (أداء حديث، نفس السوق، نفس الساعة) ويعيد التقييم.
كل نقاش ينحفظ، وبعد ما تنحسم الصفقة تنحسب دقة كل دور — وهذا اللي يعدّل أوزانهم (عبر تجربة تحسين، مو مباشرة)."""
import math
import statistics
import time

from . import lab
from .learning import cusum
from .store import jd, jl

ROLES = [("analyst", "المحلل"), ("counter", "المحلل المضاد"), ("critic", "ناقد الاستراتيجية"), ("stat", "المراجع الإحصائي"),
         ("risk", "مراجع المخاطر"), ("final", "المقيّم النهائي")]
ROLE_AR = dict(ROLES)
PRIOR_K = 40              # قوة الشك: كل تقدير ينسحب نحو نقطة التعادل كأن عندنا 40 صفقة متعادلة
MARGIN = 0.01             # لازم الاحتمال النهائي يتجاوز التعادل بهالفرق
DISAGREE = 0.04           # انحراف الآراء اللي يستدعي أدلة إضافية
STALE_S = 45              # بيانات أقدم من كذا = قديمة
EVIDENCE_MASS = 1.0       # مجموع جودة الأدلة اللي فوقه نثق بالتقدير كامل


def quality(n, oos, real):
    """جودة الدليل 0..1: العينة (تشبع عند 300) × خارج العينة × حقيقية."""
    return round(min(1.0, (max(0, n) / 300.0)) ** 0.5 * (1.0 if oos else 0.5) * (1.0 if real else 0.4), 3)


def post(w, n, be, k=PRIOR_K):
    """تقدير احتمال الفوز بعد سحبه نحو التعادل (شك مبدئي)."""
    return (w + k * be) / (n + k) if n >= 0 else be


class Debate:
    def __init__(s, core):
        s.core = core
        s.st = core.st

    # ---------- أوزان الأدوار ----------
    def weights(s):
        w = s.st.kv_get("debate_weights") or {}
        return {r: float(w.get(r, 1.0)) for r, _ in ROLES if r not in ("risk", "final")}

    # ---------- الأدلة ----------
    def _fw(s, sid, sym=None, hour=None, last=None):
        q = "SELECT ts, result FROM live_signals WHERE strategy_id=? AND result IN ('win','loss') AND mode IN ('paper','exec')"
        a = [sid]
        if sym:
            q += " AND sym=?"
            a.append(sym)
        rows = s.st.rows(q + " ORDER BY id", a)
        if hour is not None:
            rows = [r for r in rows if time.gmtime(r[0]).tm_hour == hour]
        if last:
            rows = rows[-last:]
        return [r[1] for r in rows]

    def regime_now(s, sym):
        h = s.core.host
        try:
            bars = h.live_bars(sym) if h is not None else []
            if len(bars) < 200:
                return None, None
            t, o, hi, lo, c = lab.aggregate(bars, 60)
            return lab.regime_label(c), bars[-1][0]
        except Exception:
            return None, None

    # ---------- الأدوار ----------
    def analyst(s, m, be):
        ho, se = m.get("holdout") or {}, m.get("search") or {}
        ev = []
        if ho.get("n"):
            wr = (ho.get("wr") or 0) / 100.0
            ev.append({"what": "العينة المحجوزة (خارج العينة)", "n": ho["n"], "wr": ho.get("wr"), "q": quality(ho["n"], True, ho.get("real_data", True))})
            p = post(wr * ho["n"], ho["n"], be)
        elif se.get("n"):
            wr = (se.get("wr") or 0) / 100.0
            ev.append({"what": "فترات البحث (داخل العينة)", "n": se["n"], "wr": se.get("wr"), "q": quality(se["n"], False, se.get("real_data", True))})
            p = post(wr * se["n"], se["n"], be)
        else:
            return {"role": "analyst", "p": be, "q": 0.0, "stance": 0, "evidence": [], "text": "ما عندي أدلة تاريخية"}
        q = max(e["q"] for e in ev)
        return {"role": "analyst", "p": round(p, 4), "q": q, "stance": 1 if p > be else -1, "evidence": ev,
                "text": "الاختبار: فوز %s%% على %d صفقة ← تقديري %.1f%% (التعادل %.1f%%)" % (ev[0]["wr"], ev[0]["n"], 100 * p, 100 * be)}

    def counter(s, m, be, regime):
        ev, weak = [], []
        for stage, oos in (("holdout", True), ("search", False)):
            rg = ((m.get(stage) or {}).get("regimes") or {}).get(regime) if regime else None
            if rg and rg.get("n", 0) >= 10 and rg.get("wr") is not None:
                nd = rg["w"] + rg["l"]
                ev.append({"what": "أداؤها بنظام السوق الحالي (%s) [%s]" % (lab.REGIMES.get(regime, regime), stage), "n": nd, "wr": rg["wr"],
                           "p": post(rg["w"], nd, be), "q": quality(nd, oos, True)})
        ho, se = m.get("holdout") or {}, m.get("search") or {}
        if ho.get("wilson_lo") is not None and ho["wilson_lo"] < 100 * be:
            weak.append("الحد الأدنى لفترة الثقة (%.1f%%) تحت التعادل — الأفضلية ممكن تكون صفر" % ho["wilson_lo"])
        if se.get("ev") is not None and ho.get("ev") is not None and se["ev"] - ho["ev"] > 0.05:
            weak.append("EV نزل من %.3f (بحث) إلى %.3f (محجوزة) — علامة إفراط تحسين" % (se["ev"], ho["ev"]))
        if not ev:
            return {"role": "counter", "p": None, "q": 0.0, "stance": 0, "evidence": [], "weak": weak,
                    "text": "ما لقيت دليل مضاد بعينة كافية" + ("؛ نقاط ضعف: " + "؛ ".join(weak) if weak else "")}
        worst = min(ev, key=lambda e: e["p"])
        return {"role": "counter", "p": round(worst["p"], 4), "q": worst["q"], "stance": -1 if worst["p"] <= be else 0, "evidence": ev, "weak": weak,
                "text": "%s: فوز %s%% على %d ← %.1f%%" % (worst["what"], worst["wr"], worst["n"], 100 * worst["p"])}

    def critic(s, st, m, be, p_ref):
        ho, se = m.get("holdout") or {}, m.get("search") or {}
        weak = []
        shrink = 1.0
        if se.get("ev") is not None and ho.get("ev") is not None:
            gap = se["ev"] - ho["ev"]
            if gap > 0:
                shrink *= max(0.0, 1 - gap / 0.15)
                if gap > 0.03:
                    weak.append("فجوة بحث/محجوزة %.3f" % gap)
        fp = se.get("fold_pos")
        if fp is not None and fp < 1.0:
            shrink *= 0.5 + 0.5 * fp
            weak.append("رابحة في %d%% من الفترات بس" % round(100 * fp))
        nc = len(st["spec"]["conds"])
        if nc >= 3:
            shrink *= 0.85
            weak.append("%d شروط (خطر تفصيل على الماضي)" % nc)
        sim = s.core.similar_failures(st["spec"])
        if sim:
            shrink *= max(0.5, 1 - 0.1 * sim)
            weak.append("تشبه %d استراتيجيات فشلت" % sim)
        p = be + (p_ref - be) * shrink
        return {"role": "critic", "p": round(p, 4), "q": 0.35, "stance": 1 if p > be + MARGIN else -1 if p < be else 0, "evidence": [],
                "weak": weak, "text": "معامل الثقة بالبنية %.2f%s" % (shrink, (" (" + "؛ ".join(weak) + ")") if weak else "")}

    def stat(s, st, m, be, p_ref):
        c = s.core
        res = s._fw(st["id"])
        ev = []
        w = res.count("win")
        n = len(res)
        p_parts = []
        if n:
            q = quality(n, True, True)
            pf = post(w, n, be)
            ev.append({"what": "النتائج المباشرة (على الهواء)", "n": n, "wr": round(100.0 * w / n, 1), "p": pf, "q": q})
            p_parts.append((pf, q))
        cal = c.learn.calib()
        if cal["n"] >= 3:
            pc = be + (p_ref - be) * cal["shrink"]
            ev.append({"what": "المعايرة الذاتية (×%.2f من %d استراتيجية)" % (cal["shrink"], cal["n"]), "n": cal["n"], "p": pc, "q": 0.4})
            p_parts.append((pc, 0.4))
        ho = m.get("holdout") or {}
        weak = []
        if n >= 10 and ho.get("wr"):
            alarm, at, S = cusum(res, ho["wr"] / 100.0)
            if alarm:
                weak.append("كشف تدهور CUSUM=%.1f" % S)
                p_parts.append((min(be - 0.02, post(w, n, be)), 0.6))
        if not p_parts:
            return {"role": "stat", "p": None, "q": 0.0, "stance": 0, "evidence": ev, "weak": weak, "text": "ما فيه نتائج مباشرة بعد"}
        p = sum(a * b for a, b in p_parts) / sum(b for _, b in p_parts)
        return {"role": "stat", "p": round(p, 4), "q": round(max(b for _, b in p_parts), 3), "stance": 1 if p > be else -1, "evidence": ev, "weak": weak,
                "text": "؛ ".join("%s: %.1f%%" % (e["what"], 100 * e["p"]) for e in ev if "p" in e) + (" ؛ " + "؛ ".join(weak) if weak else "")}

    def risk(s, st, sym, last_bar, now):
        c = s.core
        veto = []
        if last_bar is not None and now - last_bar > STALE_S:
            veto.append("بيانات السعر قديمة (%.0f ث)" % (now - last_bar))
        pause = c.st.kv_get("risk_pause") or {}
        if pause.get("until", 0) > now:
            veto.append("توقف مؤقت بعد خسائر متتالية (لين %s)" % time.strftime("%H:%M", time.localtime(pause["until"])))
        rec = [r[0] for r in c.st.rows("SELECT result FROM live_signals WHERE strategy_id=? AND mode='exec' AND result IN ('win','loss') "
                                        "ORDER BY id DESC LIMIT 5", (st["id"],))]
        if len(rec) == 5 and all(r == "loss" for r in rec):
            veto.append("آخر 5 صفقات تنفيذ لهالاستراتيجية خسرت")
        return {"role": "risk", "p": None, "q": 1.0 if veto else 0.0, "stance": -1 if veto else 0, "veto": veto, "evidence": [],
                "text": "فيتو: " + "؛ ".join(veto) if veto else "ما فيه مانع مخاطر"}

    # ---------- التقييم النهائي ----------
    def combine(s, ops, be, W=None):
        W = W or s.weights()
        parts = [(o["p"], o["q"] * W.get(o["role"], 1.0)) for o in ops if o.get("p") is not None and o["q"] > 0]
        if not parts:
            return be, 0.0, 0.0
        tot = sum(w for _, w in parts)
        p = sum(a * w for a, w in parts) / tot
        sd = math.sqrt(sum(w * (a - p) ** 2 for a, w in parts) / tot)
        p = be + (p - be) * min(1.0, tot / EVIDENCE_MASS)      # كمية الأدلة الكلية قليلة ← نقرب للتعادل (رقم عالي بعينة صغيرة ما يقنع)
        return p, sd, tot

    def extra_evidence(s, st, sym, be):
        """أدلة إضافية لما الآراء تتعارض: أداء حديث + نفس السوق + نفس الساعة."""
        out = []
        for what, res in (("آخر 15 نتيجة مباشرة", s._fw(st["id"], last=15)), ("على نفس السوق %s" % sym, s._fw(st["id"], sym=sym)),
                          ("بنفس الساعة (UTC %02d)" % time.gmtime().tm_hour, s._fw(st["id"], hour=time.gmtime().tm_hour))):
            if len(res) >= 5:
                w = res.count("win")
                out.append({"what": what, "n": len(res), "wr": round(100.0 * w / len(res), 1), "p": post(w, len(res), be),
                            "q": quality(len(res), True, True)})
        return out

    def run(s, st, sym, signal_id=None, now=None):
        c = s.core
        now = now or time.time()
        m = st.get("metrics") or {}
        pay = c.host.payout_ref() if c.host is not None else lab.DEFAULT_PAYOUT
        be = 1.0 / (1.0 + pay)
        regime, last_bar = s.regime_now(sym)
        a = s.analyst(m, be)
        p_ref = a["p"]
        ops = [a, s.counter(m, be, regime), s.critic(st, m, be, p_ref), s.stat(st, m, be, p_ref)]
        rk = s.risk(st, sym, last_bar, now)
        p, sd, tot = s.combine(ops, be)
        rounds, extra = 1, []
        pros = [o for o in ops if o["stance"] > 0 and o["q"] >= 0.3]
        cons = [o for o in ops if o["stance"] < 0 and o["q"] >= 0.3]
        if sd > DISAGREE or (pros and cons):
            extra = s.extra_evidence(st, sym, be)          # الجولة الثانية: نطلب أدلة إضافية ونعيد التقييم
            rounds = 2
            if extra:
                best = max(extra, key=lambda e: e["q"])
                ops.append({"role": "stat", "p": round(statistics.mean(e["p"] for e in extra), 4), "q": best["q"], "stance": 0,
                            "evidence": extra, "text": "أدلة إضافية (جولة 2): " + "؛ ".join("%s %s%% (n=%d)" % (e["what"], e["wr"], e["n"]) for e in extra),
                            "round": 2})
                p, sd, tot = s.combine(ops, be)
        veto = rk.get("veto") or []
        take = not veto and p > be + MARGIN
        conf = round(min(1.0, abs(p - be) / 0.08) * min(1.0, tot / 1.5), 3)
        reasons = []
        if veto:
            reasons += veto
        reasons.append("الاحتمال الموزون بجودة الأدلة %.1f%% مقابل التعادل %.1f%%%s" % (100 * p, 100 * be, " + هامش" if not take and not veto else ""))
        top = max([o for o in ops if o.get("p") is not None] or [a], key=lambda o: o["q"] * s.weights().get(o["role"], 1.0))
        reasons.append("أقوى دليل: %s (%s، جودة %.2f)" % (top.get("text", "")[:120], ROLE_AR.get(top["role"]), top["q"]))
        final = {"role": "final", "p": round(p, 4), "q": round(tot, 3), "stance": 1 if take else -1, "sd": round(sd, 4), "regime": regime,
                 "text": ("✅ ادخل" if take else "⛔ لا") + " — " + reasons[-2]}
        ops_all = ops + [rk, final]
        did = s.st.exec("INSERT INTO debates (ts, strategy_id, sym, dir, signal_id, rounds, opinions, extra, p_final, breakeven, decision, confidence, "
                        "reasons) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (now, st["id"], sym, st["spec"]["dir"], signal_id, rounds, jd(ops_all), jd(extra), round(p, 4), round(be, 4),
                         "take" if take else "skip", conf, jd(reasons))).lastrowid
        return {"id": did, "take": take, "p": round(p, 4), "be": round(be, 4), "confidence": conf, "rounds": rounds, "veto": veto, "reasons": reasons,
                "opinions": ops_all, "regime": regime}

    # ---------- الحسم والتعلّم ----------
    def settle(s, signal_id, result):
        r = s.st.one("SELECT id, opinions, p_final FROM debates WHERE signal_id=? AND outcome IS NULL", (signal_id,))
        if not r:
            return None
        if result not in ("win", "loss"):
            s.st.exec("UPDATE debates SET outcome=? WHERE id=?", (result, r[0]))
            return None
        y = 1.0 if result == "win" else 0.0
        br = {}
        for o in jl(r[1], []):
            if o.get("p") is not None and o["role"] not in ("risk",) and not o.get("round"):
                br[o["role"]] = round((o["p"] - y) ** 2, 4)
        br["final"] = round((r[2] - y) ** 2, 4)
        s.st.exec("UPDATE debates SET outcome=?, brier=? WHERE id=?", (result, jd(br), r[0]))
        return br

    def settled(s, limit=2000):
        out = []
        for did, ops, outcome, be in s.st.rows("SELECT id, opinions, outcome, breakeven FROM debates WHERE outcome IN ('win','loss') ORDER BY id DESC LIMIT ?",
                                               (limit,)):
            out.append({"id": did, "ops": [o for o in jl(ops, []) if o["role"] not in ("risk", "final")], "y": 1.0 if outcome == "win" else 0.0, "be": be})
        return out[::-1]

    def role_accuracy(s):
        """دقة كل دور على النتائج الفعلية: Brier (أقل = أدق؛ 0.25 = عملة) وعدد المرات."""
        acc = {}
        for d in s.settled():
            for o in d["ops"]:
                if o.get("p") is None or o.get("round"):
                    continue
                a = acc.setdefault(o["role"], [0.0, 0])
                a[0] += (o["p"] - d["y"]) ** 2
                a[1] += 1
        return {r: {"brier": round(v[0] / v[1], 4), "n": v[1]} for r, v in acc.items() if v[1]}

    def brier_with(s, rows, W):
        if not rows:
            return None
        return sum((s.combine(d["ops"], d["be"], W)[0] - d["y"]) ** 2 for d in rows) / len(rows)

    @staticmethod
    def fit_weights(rows, min_n=10):
        acc = {}
        for d in rows:
            for o in d["ops"]:
                if o.get("p") is None or o.get("round"):
                    continue
                a = acc.setdefault(o["role"], [0.0, 0])
                a[0] += (o["p"] - d["y"]) ** 2
                a[1] += 1
        W = {}
        for r, (b, n) in acc.items():
            if n >= min_n:
                W[r] = round(min(3.0, max(0.3, 0.25 / max(1e-4, b / n))), 3)
        return W

    def stats(s):
        r = s.st.one("SELECT COUNT(*), SUM(CASE WHEN decision='take' THEN 1 ELSE 0 END), SUM(CASE WHEN rounds>1 THEN 1 ELSE 0 END), "
                     "SUM(CASE WHEN outcome IN ('win','loss') THEN 1 ELSE 0 END) FROM debates")
        return {"n": r[0] or 0, "take": r[1] or 0, "two_rounds": r[2] or 0, "settled": r[3] or 0}
