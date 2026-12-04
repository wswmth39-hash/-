# -*- coding: utf-8 -*-
"""🥊 ZINTCHI SELF-PLAY LAB — نسخ مختلفة تتنافس وتتعاون على نفس المشكلة، والحكم **مستقل تمامًا** (مستقبل العالم اللي ما شافه أحد):

  A «مستكشف عشوائي»   : أفكار عشوائية ← أفضلها على فترات البحث.
  B «مُصفّي»          : يمسح المؤشرات على فترة التعدين (fold0) بس ← يختبر أقوى المرشحين على البحث.
  C «خصم»             : يهاجم أفضل الحلول: تأخير دخول 15ث + عائد أقل 5% + كل نظام سوق لحاله ← يعلّم الهش.
  D «محسّن» (تعاون)   : ياخذ أفضل حل من A أو B ويحسّنه (طفرة متغيّر واحد، تسلّق) على البحث بس.
  E «مختبر بظروف جديدة»: الحكم: bench.truth على بيانات مستقبلية جديدة — ولا وكيل شافها أو يقدر يأثر عليها.
النتيجة: الطريقة الفايزة لكل نوع عالم ← مكافأة للعقل الأعلى (meta-brain) + حلقة بالذاكرة ← بعد التكرار تصير «إجراء» (نقل معرفة).
ولا وكيل يحكم على نجاح نفسه: «نجح بالبحث» ≠ «نجح»."""
import json
import random
import time

from . import bench, lab

MIN_N = 60


def _ev(res):
    return res["ev"] if res and res["n"] >= MIN_N else -9.0


class SelfPlay:
    def __init__(s, core):
        s.core = core

    def _eval(s, spec, dsets, stage="search"):
        return lab.evaluate(spec, dsets, s.core.skills, stage=stage)

    def play(s, kind="simple", seed=1, budget=24, n_bars=60_000, judge_bars=60_000, rng_seed=None):
        c = s.core
        rng = random.Random(rng_seed if rng_seed is not None else seed)
        dsets = [lab.Dataset("csv:SP%d" % a, "SP%d" % a, "csv", bench.world(kind, n_bars, seed * 100 + a), bench.PAYOUT) for a in range(2)]
        feats = c.feats()
        t0 = time.time()
        # A: عشوائي
        A = []
        for _ in range(budget):
            sp = lab.random_spec(rng, feats, c.cfg)
            A.append((_ev(s._eval(sp, dsets)), sp))
        a_best = max(A, key=lambda z: z[0])
        # B: مسح على fold0 بس ← أقوى المرشحين ← البحث
        cand = []
        for _ in range(budget * 3):
            sp = lab.random_spec(rng, feats, dict(c.cfg, max_conds=1))
            r0 = s._eval(sp, dsets, stage="fold0")
            if r0["n"] >= 20:
                cand.append((r0["ev"], sp))
        cand.sort(key=lambda z: -z[0])
        B = [(_ev(s._eval(sp, dsets)), sp) for _, sp in cand[:budget // 2]] or [(-9.0, a_best[1])]
        b_best = max(B, key=lambda z: z[0])
        # D: يحسّن أفضل حل (تعاون) — على البحث بس
        cur_ev, cur = max((a_best, b_best), key=lambda z: z[0])
        d_from = "A" if cur is a_best[1] else "B"
        for _ in range(budget // 2):
            sp, _w = lab.mutate(cur, rng, feats)
            e = _ev(s._eval(sp, dsets))
            if e > cur_ev:
                cur_ev, cur = e, sp
        finals = {"A": a_best[1], "B": b_best[1], "D": cur}
        search = {"A": a_best[0], "B": b_best[0], "D": cur_ev}
        # C: الخصم — ضغط على أفضل الحلول
        adv = {}
        for k, sp in finals.items():
            stress = []
            for ds in dsets:
                lo, hi = ds.period("search")
                stress += lab.run_trades(sp, ds, c.skills, (lo, hi), delay=15)
            ev_s = sum((x[2] * 0.95 / bench.PAYOUT if x[2] > 0 else x[2]) for x in stress) / len(stress) if stress else -9.0
            adv[k] = {"stress_ev": round(ev_s, 4), "fragile": ev_s <= 0}
        # E: الحكم المستقل
        judge = {}
        for k, sp in finals.items():
            ok, ev_t, n_t = bench.truth(sp, kind, c.skills, seed, n=judge_bars)
            judge[k] = {"true_ev": ev_t, "n": n_t, "real": bool(ok)}
        win = max(judge, key=lambda k: judge[k]["true_ev"])
        for k in finals:                     # التعلّم: كل طريقة تتكافأ من الحكم المستقل بس
            name = {"A": "random", "B": "fold0_screen", "D": "improve_" + d_from}[k]
            c.brain.reward("strategy_search:" + kind, name, judge[k]["real"])
            if hasattr(c, "mem2"):
                c.mem2.episode("selfplay", "strategy_search:" + kind, name, judge[k]["real"], "EV حقيقي %+.3f (البحث %+.3f)" % (
                    judge[k]["true_ev"], search[k]))
        overfit = {k: round(search[k] - judge[k]["true_ev"], 4) for k in finals if search[k] > -9}
        out = {"world": kind, "seed": seed, "budget": budget, "search_ev": search, "adversary": adv, "judge": judge, "winner": win,
               "d_improved": d_from, "overfit_gap": overfit, "sec": round(time.time() - t0, 1),
               "specs": {k: lab.spec_text(v, c.names()) for k, v in finals.items()}}
        hist = c.st.kv_get("selfplay", []) or []
        hist.append({k: out[k] for k in ("world", "seed", "winner", "judge", "adversary", "sec")})
        c.st.kv_set("selfplay", hist[-60:])
        c.st.log("selfplay", "🥊 مباراة ذاتية (%s): الفايز %s · EV حقيقي %s" % (
            bench.WORLD_AR.get(kind, kind), win, " ".join("%s=%+.3f" % (k, judge[k]["true_ev"]) for k in judge)), agent="evaluator")
        return out

    def league(s):
        """جدول الطرق عبر كل المباريات: كم مرة فازت + نسبة الحلول الحقيقية."""
        h = s.core.st.kv_get("selfplay", []) or []
        tab = {}
        for g in h:
            for k, j in g["judge"].items():
                t = tab.setdefault(k, {"games": 0, "wins": 0, "real": 0})
                t["games"] += 1
                t["wins"] += g["winner"] == k
                t["real"] += bool(j["real"])
        return tab


def dumps(x):
    return json.dumps(x, ensure_ascii=False)
