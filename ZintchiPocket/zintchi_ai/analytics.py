# -*- coding: utf-8 -*-
"""PERFORMANCE ANALYTICS — أداء كل: وكيل، مهارة، استراتيجية، سوق، إطار زمني، تجربة تحسين، وإصدار كود.
المقاييس: نسبة الفوز **دايمًا مع عدد الصفقات (n) وفترة الثقة**، الربحية، التراجع، القيمة المتوقعة (Expectancy)، نسبة العائد/المخاطرة،
الثبات (تذبذب الفترات)، والأداء خارج العينة. النتائج السلبية تنعرض مثل الإيجابية — ما ينخفى شي.
لو n صغير: يقول «عينة صغيرة» بدل ما يعطي رقم يغرّ."""
import statistics
import time

from . import lab
from .store import jl

MIN_N = 20


def summarize(results, payout):
    """results = قائمة 'win'/'loss'/'tie' بالترتيب ← كل المقاييس."""
    w = results.count("win")
    l_ = results.count("loss")
    n = len(results)
    nd = w + l_
    pnl = [payout if r == "win" else -1.0 if r == "loss" else 0.0 for r in results]
    cum = peak = dd = 0.0
    for v in pnl:
        cum += v
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    lo, hi = lab.wilson(w, nd, 1.96)
    halves = [pnl[:n // 2], pnl[n // 2:]] if n >= 2 * MIN_N else []
    stab = None
    if halves and all(halves):
        a, b = (sum(h) / len(h) for h in halves)
        stab = round(abs(a - b), 4)
    return {"n": n, "w": w, "l": l_, "wr": round(100.0 * w / nd, 1) if nd else None, "ci": (round(100 * lo, 1), round(100 * hi, 1)) if nd else None,
            "ev": round(sum(pnl) / n, 4) if n else None, "pnl": round(sum(pnl), 2), "max_dd": round(dd, 2), "rr": round(payout / 1.0, 2),
            "be": round(100.0 / (1 + payout), 1), "stability": stab, "small": nd < MIN_N}


def fmt(m, unit="صفقة"):
    """سطر عرض: ما يعرض نسبة فوز بدون n وفترة الثقة."""
    if not m or not m["n"]:
        return "ما فيه نتائج"
    if m["wr"] is None:
        return "n=%d (كلها تعادل)" % m["n"]
    s = "فوز %.1f%% (n=%d %s، ثقة 95%%: %.0f–%.0f%%) · EV %+.3f · تراجع %.1f" % (m["wr"], m["n"], unit, m["ci"][0], m["ci"][1], m["ev"], m["max_dd"])
    if m["small"]:
        s += " ⚠️ عينة صغيرة"
    return s


class Analytics:
    def __init__(s, core):
        s.core = core
        s.st = core.st

    def pay(s):
        return s.core.host.payout_ref() if s.core.host is not None else lab.DEFAULT_PAYOUT

    def _group(s, sql, args=()):
        g = {}
        for k, r in s.st.rows(sql, args):
            g.setdefault(k, []).append(r)
        return {k: summarize(v, s.pay()) for k, v in g.items()}

    # ---------- الصفقات (مباشر/تنفيذ) ----------
    def by_strategy(s, mode=None):
        q = "SELECT strategy_id, result FROM live_signals WHERE result IN ('win','loss','tie')"
        return s._group(q + (" AND mode=?" if mode else "") + " ORDER BY id", (mode,) if mode else ())

    def by_asset(s, mode=None):
        q = "SELECT sym, result FROM live_signals WHERE result IN ('win','loss','tie')"
        return s._group(q + (" AND mode=?" if mode else "") + " ORDER BY id", (mode,) if mode else ())

    def by_timeframe(s):
        g = {}
        for spec, r in s.st.rows("SELECT st.spec, ls.result FROM live_signals ls JOIN strategies st ON st.id=ls.strategy_id "
                                 "WHERE ls.result IN ('win','loss','tie') ORDER BY ls.id"):
            sp = jl(spec, {})
            g.setdefault("%ds/%ds" % (sp.get("tf", 0), sp.get("h", 0)), []).append(r)
        return {k: summarize(v, s.pay()) for k, v in g.items()}

    def by_experiment(s):
        out = {}
        for i, metric, dec, b, r, w, n, st_ in s.st.rows("SELECT id, metric, decision, baseline, result, wins, seeds, status FROM improvements ORDER BY id"):
            out[i] = {"metric": metric, "decision": dec, "baseline": b, "result": r, "wins": w, "seeds": n, "status": st_}
        return out

    def by_code_version(s):
        out = {}
        cv = s.core.codevo
        for i, ts, f, st_, eb, ap in s.st.rows("SELECT id, ts, file, status, err_before, applied FROM code_versions ORDER BY id DESC LIMIT 30"):
            after = cv.err_rate(ap, min(time.time(), ap + 6 * 3600)) if ap else None
            out[i] = {"file": f, "status": st_, "err_before": eb, "err_after": round(after, 2) if after is not None else None}
        return out

    # ---------- البحث (الاستراتيجيات المختبرة) ----------
    def _ideas(s, rows):
        """rows = [(مفتاح، الحالة)] ← نسبة الأفكار الواعدة مع n وفترة الثقة."""
        g = {}
        for k, st_ in rows:
            g.setdefault(k, [0, 0])
            g[k][1] += 1
            g[k][0] += 1 if st_ in ("promising", "validated", "forward", "live") else 0
        out = {}
        for k, (p, n) in g.items():
            lo, hi = lab.wilson(p, n, 1.96)
            out[k] = {"n": n, "pos": p, "rate": round(100.0 * p / n, 1), "ci": (round(100 * lo, 1), round(100 * hi, 1)), "small": n < MIN_N}
        return out

    TESTED = "('promising','validated','forward','live','rejected','risk_vetoed','suspended')"

    def by_agent(s):
        ideas = s._ideas(s.st.rows("SELECT agent, status FROM strategies WHERE status IN %s" % s.TESTED))
        tasks = {}
        for ag, st_, ms in s.st.rows("SELECT agent, status, (finished-started)*1000 FROM tasks WHERE status IN ('done','failed') AND finished>?",
                                     (time.time() - 7 * 86400,)):
            t = tasks.setdefault(ag, {"done": 0, "failed": 0, "ms": []})
            t[st_] += 1
            if ms:
                t["ms"].append(ms)
        out = {}
        for ag in set(ideas) | set(tasks):
            t = tasks.get(ag, {"done": 0, "failed": 0, "ms": []})
            n = t["done"] + t["failed"]
            out[ag] = {"ideas": ideas.get(ag), "tasks": n, "fail_rate": round(100.0 * t["failed"] / n, 1) if n else None,
                       "ms": int(statistics.median(t["ms"])) if t["ms"] else None}
        return out

    def by_skill(s):
        rows = []
        for spec, st_ in s.st.rows("SELECT spec, status FROM strategies WHERE status IN %s" % s.TESTED):
            for cd in jl(spec, {}).get("conds", []):
                rows.append((cd["f"], st_))
        return s._ideas(rows)

    def strategy_league(s, limit=10):
        """دوري الاستراتيجيات: البحث + المحجوزة (خارج العينة) + المباشر، مع n وفترة الثقة لكل واحد."""
        live = s.by_strategy()
        out = []
        for (sid,) in s.st.rows("SELECT id FROM strategies WHERE status IN ('validated','forward','live','suspended','promising') ORDER BY id DESC LIMIT 60"):
            st = s.core.strat(sid)
            m = st["metrics"]
            ho = m.get("holdout") or {}
            se = m.get("search") or {}
            lv = live.get(sid)
            score = (lv["ev"] if lv and not lv["small"] else ho.get("ev") if ho.get("ev") is not None else se.get("ev") or -1)
            out.append({"id": sid, "name": st["name"], "status": st["status"], "gen": st["generation"], "parent": st["parent"], "search": se,
                        "holdout": ho, "live": lv, "score": score, "oos_gap": round(se["ev"] - ho["ev"], 4) if se.get("ev") is not None and ho.get("ev") is not None else None,
                        "regimes": ho.get("regimes") or se.get("regimes") or {}})
        out.sort(key=lambda r: -(r["score"] or -1))
        return out[:limit]

    def lineage(s, sid, depth=6):
        out = []
        cur = sid
        while cur and len(out) < depth:
            r = s.st.one("SELECT id, name, status, origin, parent, generation FROM strategies WHERE id=?", (cur,))
            if not r:
                break
            out.append(r)
            cur = r[4]
        return out

    def concentration(s, days=7):
        """هل النظام معتمد على استراتيجية وحدة؟ نسبة أكبر استراتيجية من صفقات التنفيذ."""
        rows = s.st.rows("SELECT strategy_id, COUNT(*) FROM live_signals WHERE mode='exec' AND ts>? GROUP BY strategy_id ORDER BY 2 DESC",
                         (time.time() - days * 86400,))
        tot = sum(r[1] for r in rows)
        if not tot:
            return {"n": 0, "top_share": None, "top": None, "strategies": 0}
        return {"n": tot, "top_share": round(rows[0][1] / tot, 3), "top": rows[0][0], "strategies": len(rows)}
