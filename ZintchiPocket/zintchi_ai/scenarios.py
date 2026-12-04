# -*- coding: utf-8 -*-
"""🌐 ZINTCHI WORLD SIMULATOR + SCENARIO GENERATOR — آلاف السيناريوهات الخفيفة، بميزانية وقت، على دفعات (مو بالتوازي).

  • أسواق: عوالم bench (بدون أفضلية/بسيطة/نظام سوق/تختفي) × قوة الأفضلية × عائد المنصة × تأخير الدخول × طول البيانات.
    ← متانة استراتيجية: نسبة السيناريوهات اللي تربح فيها، أسوأ 5%، وهل «تربح» بعالم ما فيه أفضلية (= إنذار إفراط تحسين).
  • قرارات: خيارات (دوال: سيناريو ← عائد) ← متوسط، أسوأ 5%، الندم ← اختيار متين مو بس الأعلى متوسطًا.
  • أداء/موارد/وكلاء/أعطال: عبر التوأم الرقمي (twin.simulate) مع ضغط حمل متدرّج ← نقطة الانهيار (السعة).
كل النتائج: "simulated": True."""
import random
import statistics
import time

from . import bench, lab, twin

KINDS = ("null", "simple", "regime", "decay")


def generate(n, seed=1):
    r = random.Random(seed)
    return [{"id": i, "kind": r.choice(KINDS), "strength": round(r.uniform(0.5, 1.5), 2), "payout": round(r.uniform(0.75, 0.92), 3),
             "delay": r.choice((0, 5, 10, 15)), "bars": r.randint(6000, 14000), "seed": r.randrange(1, 10 ** 6)} for i in range(n)]


def run_spec(spec, sc, skills):
    bars = bench.world(sc["kind"], sc["bars"], sc["seed"], part="future" if sc["kind"] == "decay" else "past", strength=sc["strength"])
    ds = lab.Dataset("csv:SC%d" % sc["id"], "SC", "csv", bars, sc["payout"])
    tr = lab.run_trades(spec, ds, skills, (bars[0][0], ds.t_end), delay=max(1, sc["delay"]))
    n = len(tr)
    return {"n": n, "ev": round(sum(x[2] for x in tr) / n, 4) if n else None}


def percentile(v, q):
    v = sorted(v)
    return v[int(q * (len(v) - 1))] if v else None


class WorldSim:
    def __init__(s, core):
        s.core = core

    def robustness(s, spec, n=400, time_budget=60.0, seed=1, min_trades=15):
        t0 = time.time()
        res = []
        for sc in generate(n, seed):
            if time.time() - t0 > time_budget:
                break
            r = run_spec(spec, sc, s.core.skills)
            if r["n"] >= min_trades:
                res.append(dict(sc, **r))
        by = {}
        for r in res:
            by.setdefault(r["kind"], []).append(r["ev"])
        evs = [r["ev"] for r in res]
        out = {"simulated": True, "scenarios": len(res), "sec": round(time.time() - t0, 1),
               "win_share": round(sum(1 for e in evs if e > 0) / float(len(evs)), 3) if evs else None,
               "worst5": percentile(evs, 0.05), "median": percentile(evs, 0.5),
               "by_kind": {k: {"n": len(v), "mean": round(statistics.mean(v), 4), "win": round(sum(1 for e in v if e > 0) / float(len(v)), 3)}
                           for k, v in by.items()},
               "by_delay": {d: round(statistics.mean([r["ev"] for r in res if r["delay"] == d]), 4) for d in (0, 5, 10, 15)
                            if any(r["delay"] == d for r in res)}}
        nul = out["by_kind"].get("null")
        out["warning"] = "تربح بعالم ما فيه أفضلية (%.0f%% من سيناريوهاته) ← احتمال إفراط تحسين" % (100 * nul["win"]) if nul and nul["n"] >= 10 and nul["win"] > 0.6 else ""
        return out

    @staticmethod
    def decide(options, scenarios, worst_floor=None):
        """options: {اسم: دالة(سيناريو) ← عائد}. يرجع ترتيب متين: المتوسط، أسوأ 5%، أقصى ندم."""
        pay = {k: [f(sc) for sc in scenarios] for k, f in options.items()}
        best_each = [max(pay[k][i] for k in pay) for i in range(len(scenarios))]
        rows = []
        for k, v in pay.items():
            rows.append({"option": k, "mean": round(statistics.mean(v), 4), "worst5": round(percentile(v, 0.05), 4),
                         "max_regret": round(max(b - x for b, x in zip(best_each, v)), 4)})
        ok = [r for r in rows if worst_floor is None or r["worst5"] >= worst_floor] or rows
        pick = min(ok, key=lambda r: (r["max_regret"], -r["mean"]))
        return {"simulated": True, "rows": rows, "pick": pick["option"], "rule": "أقل ندم أقصى (ضمن حد الخسارة)"}

    def capacity(s, profile=None, design=None, hours=4, mults=(0.5, 1, 1.5, 2, 3, 4)):
        """ضغط حمل متدرّج على التوأم ← وين ينهار الانتظار (أكثر من 10× الأساس)."""
        P = profile or twin.Twin(s.core).profile()
        if not P:
            return {"simulated": True, "ok": False, "why": "ما فيه سجل مهام للملف الشخصي"}
        rows = []
        for m in mults:
            r = twin.simulate(P, dict(design or {}, rate_mult={k: m for k in P}), hours, 1)
            rows.append({"load": m, "wait": r["wait_mean"], "done": r["done"], "backlog": r["backlog"], "bottleneck": r["bottleneck"]})
        base = rows[0]["wait"] or 0.01
        brk = next((r["load"] for r in rows if (r["wait"] or 0) > 10 * max(base, 1.0)), None)
        return {"simulated": True, "ok": True, "rows": rows, "breaks_at": brk}
