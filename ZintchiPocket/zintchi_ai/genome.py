# -*- coding: utf-8 -*-
"""🧬 ZINTCHI STRATEGY GENOME 2.0 — تحليل تطور الاستراتيجيات من سجلها الحقيقي (قراءة بس — ما يغيّر حدود المخاطر ولا الحساب):

  • العائلات: نفس المؤشرات + الاتجاه + الإطار ← حجم العائلة، أفضل EV، نسبة الواعدة.
  • مقارنة الأجيال: متوسط EV البحث ونسبة الواعدة لكل جيل.
  • أثر الطفرات: ابن مقابل أبوه ← وش الجين اللي تغيّر (عتبة/مؤشر/إطار/مدة/اتجاه/شرط مضاف) ← متوسط تغيّر EV ونسبة التحسّن.
  • الأنماط المتكررة: «رفع» كل مؤشر (احتمال الواعدة لما يكون موجود ÷ الاحتمال العام).
  • التصنيف حسب السوق: أفضل نظام سوق لكل استراتيجية من نتائج البحث.
  • المتدهورة: CUSUM على النتائج المباشرة (محرك التعلّم).
  • خارج العينة: فرق EV البحث ← العينة المحجوزة (كم البحث يبالغ)."""
import json
import statistics

PROM = ("promising", "validated", "forward", "live")
TESTED = PROM + ("rejected", "risk_vetoed", "suspended")


def _ev(m, stage="search"):
    return ((m or {}).get(stage) or {}).get("ev")


def genes(a, b):
    """وش تغيّر من a (الأب) إلى b (الابن)."""
    ch = []
    for k in ("tf", "h", "dir"):
        if a.get(k) != b.get(k):
            ch.append(k)
    fa = {c["f"]: c for c in a["conds"]}
    fb = {c["f"]: c for c in b["conds"]}
    if set(fb) - set(fa) and len(fb) > len(fa):
        ch.append("add_cond")
    elif set(fb) != set(fa):
        ch.append("feature_swap")
    for f in set(fa) & set(fb):
        if fa[f]["th"] != fb[f]["th"] or fa[f]["op"] != fb[f]["op"]:
            ch.append("threshold")
        if (fa[f].get("p") or {}) != (fb[f].get("p") or {}):
            ch.append("params")
    return ch or ["none"]


class Genome:
    def __init__(s, core):
        s.core = core

    def _rows(s):
        return [{"id": r[0], "spec": json.loads(r[1]), "parent": r[2], "origin": r[3], "status": r[4], "gen": r[5] or 0,
                 "metrics": json.loads(r[6] or "{}")} for r in s.core.st.rows(
            "SELECT id, spec, parent, origin, status, generation, metrics FROM strategies WHERE status IN (%s)" % ",".join("'%s'" % x for x in TESTED))]

    def analyze(s):
        R = s._rows()
        byid = {r["id"]: r for r in R}
        base = sum(1 for r in R if r["status"] in PROM) / float(len(R)) if R else 0.0
        fam = {}
        for r in R:
            k = "%s|%s|%d" % ("+".join(sorted({c["f"] for c in r["spec"]["conds"]})), r["spec"]["dir"], r["spec"]["tf"])
            fam.setdefault(k, []).append(r)
        families = sorted([{"family": k, "n": len(v), "prom": round(sum(1 for x in v if x["status"] in PROM) / float(len(v)), 3),
                            "best_ev": max((_ev(x["metrics"]) or -9 for x in v))} for k, v in fam.items()], key=lambda f: (-f["prom"], -f["n"]))
        gens = {}
        for r in R:
            gens.setdefault(min(r["gen"], 6), []).append(r)
        generations = [{"gen": g, "n": len(v), "ev": round(statistics.mean([_ev(x["metrics"]) or 0 for x in v]), 4),
                        "prom": round(sum(1 for x in v if x["status"] in PROM) / float(len(v)), 3)} for g, v in sorted(gens.items())]
        mut = {}
        for r in R:
            p = byid.get(r["parent"])
            if p is None or _ev(p["metrics"]) is None or _ev(r["metrics"]) is None:
                continue
            for g in genes(p["spec"], r["spec"]):
                mut.setdefault(g, []).append(_ev(r["metrics"]) - _ev(p["metrics"]))
        mutations = sorted([{"gene": g, "n": len(v), "d_ev": round(statistics.mean(v), 4), "improve": round(sum(1 for d in v if d > 0) / float(len(v)), 3)}
                            for g, v in mut.items()], key=lambda m: -m["d_ev"])
        feat = {}
        for r in R:
            for f in {c["f"] for c in r["spec"]["conds"]}:
                n, p = feat.get(f, (0, 0))
                feat[f] = (n + 1, p + (r["status"] in PROM))
        patterns = sorted([{"feature": f, "n": n, "lift": round((p / float(n)) / base, 2) if base else None} for f, (n, p) in feat.items() if n >= 5],
                          key=lambda x: -(x["lift"] or 0))
        regimes = []
        for r in R:
            rg = ((r["metrics"].get("search") or {}).get("regimes") or {})
            good = {k: v for k, v in rg.items() if isinstance(v, dict) and (v.get("n") or 0) >= 20}
            if good and r["status"] in PROM:
                best = max(good, key=lambda k: good[k].get("ev") or -9)
                regimes.append({"id": r["id"], "best_regime": best, "ev": good[best].get("ev")})
        oos = [{"id": r["id"], "search": _ev(r["metrics"]), "holdout": _ev(r["metrics"], "holdout"),
                "gap": round(_ev(r["metrics"]) - _ev(r["metrics"], "holdout"), 4)} for r in R
               if _ev(r["metrics"]) is not None and _ev(r["metrics"], "holdout") is not None]
        degrading = []
        for (sid,) in s.core.st.rows("SELECT id FROM strategies WHERE status IN ('forward','live')"):
            alarm, at, S = s.core.learn.drift(sid)
            if alarm:
                degrading.append({"id": sid, "at": at, "S": S})
        out = {"n": len(R), "base_rate": round(base, 3), "families": families[:15], "generations": generations, "mutations": mutations,
               "patterns": patterns[:12], "regimes": regimes[:20], "oos": oos[-20:],
               "oos_gap": round(statistics.mean([o["gap"] for o in oos]), 4) if oos else None, "degrading": degrading}
        s.core.st.kv_set("genome", {k: out[k] for k in ("n", "base_rate", "mutations", "oos_gap")})
        return out
