# -*- coding: utf-8 -*-
"""ZINTCHI WORLD MODEL (5.6) — نموذج داخلي قابل للقياس لحالة السوق. ما يدّعي يعرف المستقبل: كل توقع ينقاس مقابل خط أساس بسيط،
ولو ما تفوّق عليه ينعرض كذا بصراحة.

1) حالة السوق لكل شمعة دقيقة (من الماضي بس): مستوى التقلب (منخفض/عادي/عالي — التقلب القصير مقابل وسيط طويل) × اتجاهية الحركة (ترند/تذبذب).
2) ديناميكيات: مصفوفة انتقال (ماركوف) بين الحالات كل 30 دقيقة — تتعلّم من أول 75% من كل بيانات، وتنقاس على آخر 25% (ما شافتها).
   القياس: Brier للتوقع مقابل خط أساس «تبقى كما هي» و«التوزيع العام» + توقع التقلب القادم (MAE) مقابل «نفس التقلب الحالي».
3) المحاكاة المضادة (Counterfactual):
   • قيمة النقاش: الإشارات اللي نفّذها مقابل اللي رفضها — لو نفّذ كل شي كان أحسن؟ (يقيس هل البوابة تضيف قيمة فعلًا)
   • قيد النظام: أداء كل استراتيجية مباشرة حسب حالة السوق وقت الإشارة — ماذا لو اشتغلت بس بالحالة الأفضل؟
   • سيناريوهات الضغط: نفس الاستراتيجية لو العائد نزل أو تأخر الدخول — هل تبقى رابحة؟"""
import math
import statistics
import time

from . import lab
from .store import jl

VOL = ("low", "mid", "high")
TR = ("range", "trend")
STATES = tuple("%s|%s" % (v, t) for v in VOL for t in TR)
STATE_AR = {"low": "تقلب منخفض", "mid": "تقلب عادي", "high": "تقلب عالي", "range": "تذبذب", "trend": "ترند"}
STEP = 30          # دقائق بين كل حالة والثانية (أفق التوقع)
SHORT, LONG = 30, 600
V_LO, V_HI = 0.8, 1.25
ER_TREND = 0.3


def state_ar(st):
    if not st:
        return "—"
    v, t = st.split("|")
    return "%s · %s" % (STATE_AR[v], STATE_AR[t])


def states(c, step=STEP):
    """إغلاقات شموع الدقيقة ← [(index, الحالة، التقلب القصير)] كل step دقيقة. كل قيمة من الشموع لين index بس."""
    m = len(c)
    if m < LONG + SHORT + 2:
        return []
    ad = [0.0] + [abs(c[i] / c[i - 1] - 1) if c[i - 1] > 0 else 0.0 for i in range(1, m)]
    pre = [0.0] * (m + 1)
    for i in range(m):
        pre[i + 1] = pre[i] + ad[i]
    out = []
    hist = []
    for i in range(LONG, m, step):
        vs = (pre[i + 1] - pre[i - SHORT + 1]) / SHORT
        hist.append(vs)
        ref = statistics.median(hist[-(LONG // step):]) if len(hist) >= 3 else vs
        r = vs / ref if ref > 0 else 1.0
        vol = "low" if r < V_LO else "high" if r > V_HI else "mid"
        path = sum(abs(c[j] - c[j - 1]) for j in range(i - SHORT + 1, i + 1))
        er = abs(c[i] - c[i - SHORT]) / path if path > 0 else 0.0
        out.append((i, "%s|%s" % (vol, "trend" if er > ER_TREND else "range"), vs))
    return out


def brier(p, y):
    return sum((p.get(s, 0.0) - (1.0 if s == y else 0.0)) ** 2 for s in STATES)


def fit(seqs, alpha=1.0):
    """مصفوفة الانتقال (مع تنعيم لابلاس) + التوزيع العام."""
    T = {a: {b: alpha for b in STATES} for a in STATES}
    marg = {s: alpha for s in STATES}
    for sq in seqs:
        for a, b in zip(sq, sq[1:]):
            T[a][b] += 1
            marg[b] += 1
    P = {a: {b: v / sum(row.values()) for b, v in row.items()} for a, row in T.items()}
    tot = sum(marg.values())
    return P, {s: v / tot for s, v in marg.items()}


def persistence(cur, eps=0.3):
    return {s: (1 - eps) + eps / len(STATES) if s == cur else eps / len(STATES) for s in STATES}


def evaluate_datasets(dsets, train_frac=0.75):
    """تدريب على أول 75% من كل بيانات واختبار على الباقي (اللي ما شافه النموذج). ترجع المقاييس + التوقع الحالي لكل أصل."""
    train, test, vol_pairs, now = [], [], [], {}
    for ds in dsets:
        _, _, _, _, c = ds.candles(60)
        st = states(c)
        if len(st) < 8:
            continue
        cut = int(len(st) * train_frac)
        train.append([x[1] for x in st[:cut]])
        test.append(st[max(0, cut - 1):])
        now[ds.sym] = {"state": st[-1][1], "vol": st[-1][2], "real": ds.real}
    if not train:
        return None
    P, marg = fit(train)
    bm = bp = bc = 0.0
    n = 0
    hit_m = hit_p = 0
    mae_m = mae_n = 0.0
    nv = 0
    for sq in test:
        for (i0, a, v0), (i1, b, v1) in zip(sq, sq[1:]):
            pm = P[a]
            bm += brier(pm, b)
            bp += brier(persistence(a), b)
            bc += brier(marg, b)
            hit_m += max(pm, key=pm.get) == b
            hit_p += a == b
            n += 1
        vs = [x[2] for x in sq]
        for k in range(3, len(vs)):         # توقع التقلب القادم: متوسط آخر 3 (يرجع للمتوسط) مقابل «نفس الحالي»
            pred = 0.5 * vs[k - 1] + 0.5 * statistics.mean(vs[k - 3:k])
            mae_m += abs(pred - vs[k])
            mae_n += abs(vs[k - 1] - vs[k])
            nv += 1
    if not n:
        return None
    for sym, x in now.items():
        p = P[x["state"]]
        x["next"] = sorted(p.items(), key=lambda kv: -kv[1])[:3]
        x["stay"] = round(p[x["state"]], 3)
    return {"n_test": n, "brier_model": round(bm / n, 4), "brier_persist": round(bp / n, 4), "brier_clim": round(bc / n, 4),
            "acc_model": round(hit_m / n, 3), "acc_persist": round(hit_p / n, 3),
            "skill": round(1 - (bm / n) / min(bp / n, bc / n), 3) if min(bp, bc) > 0 else 0.0,
            "vol_mae_ratio": round(mae_m / mae_n, 3) if mae_n > 0 else None, "n_vol": nv,
            "transitions": {a: {b: round(v, 3) for b, v in row.items() if v >= 0.05} for a, row in P.items()},
            "marginal": {s: round(v, 3) for s, v in marg.items()}, "now": now, "datasets": len(train)}


# ---------- المحاكاة المضادة ----------
def gate_value(st, payout):
    """قيمة النقاش: لو نفّذنا كل الإشارات مقابل اللي قال «ادخل» بس. مبني على نتائج الإشارات الفعلية (الورقية)."""
    out = {}
    for dec in ("take", "skip"):
        w, l = (st.val("SELECT COUNT(*) FROM debates WHERE decision=? AND outcome=?", (dec, r), 0) or 0 for r in ("win", "loss"))
        n = w + l
        out[dec] = {"n": n, "w": w, "wr": round(100.0 * w / n, 1) if n else None, "ev": round((w * payout - l) / n, 4) if n else None}
    t, k = out["take"], out["skip"]
    n_all = t["n"] + k["n"]
    out["all_ev"] = round(((t["ev"] or 0) * t["n"] + (k["ev"] or 0) * k["n"]) / n_all, 4) if n_all else None
    if t["n"] >= 20 and k["n"] >= 20:
        out["verdict"] = "adds" if t["ev"] > k["ev"] + 0.03 else "hurts" if t["ev"] < k["ev"] - 0.03 else "neutral"
    else:
        out["verdict"] = "insufficient"
    return out


def regime_restriction(st, payout, min_n=15):
    """لكل استراتيجية لها إشارات محسومة: الأداء حسب حالة السوق وقت الإشارة — ماذا لو اشتغلت بس بالحالة الأفضل؟"""
    rows = st.rows("SELECT d.strategy_id, d.opinions, s.result FROM debates d JOIN live_signals s ON s.id=d.signal_id "
                   "WHERE s.result IN ('win','loss') ORDER BY d.id DESC LIMIT 5000")
    by = {}
    for sid, ops, res in rows:
        ops = jl(ops, []) or []
        reg = ops[-1].get("regime") if ops and isinstance(ops[-1], dict) else None
        by.setdefault(sid, {}).setdefault(reg or "unknown", []).append(res)
    out = []
    for sid, regs in by.items():
        tot = [r for v in regs.values() for r in v]
        ev_all = (sum(1 for r in tot if r == "win") * payout - sum(1 for r in tot if r == "loss")) / len(tot)
        best = None
        for reg, v in regs.items():
            if len(v) < min_n:
                continue
            ev = (sum(1 for r in v if r == "win") * payout - sum(1 for r in v if r == "loss")) / len(v)
            if best is None or ev > best[1]:
                best = (reg, round(ev, 4), len(v))
        out.append({"sid": sid, "n": len(tot), "ev_all": round(ev_all, 4), "best": best})
    return out


def stress(spec, dsets, skills, base_payout=None):
    """سيناريوهات «ماذا لو» على فترات البحث: تأخير الدخول (5/10/20ث) والعائد (−10%، −20%). EV لكل سيناريو."""
    out = []
    for delay in (5, 10, 20):
        tr = []
        for ds in dsets:
            for nm in ("fold1", "fold2", "fold3"):
                tr += [(x, ds.payout) for x in lab.run_trades(spec, ds, skills, ds.period(nm), delay=delay)]
        n = len(tr)
        if not n:
            continue
        pay0 = base_payout or statistics.mean(p for _, p in tr)
        for dp in (0.0, -0.10, -0.20):
            pay = pay0 * (1 + dp)
            ev = sum(pay if x[1] == "win" else -1.0 if x[1] == "loss" else 0.0 for x, _ in tr) / n
            out.append({"delay": delay, "payout": round(pay, 3), "n": n, "ev": round(ev, 4)})
    robust = bool(out) and all(o["ev"] > 0 for o in out if o["delay"] <= 10 and o["payout"] >= 0.9 * (base_payout or out[0]["payout"]) - 1e-9)
    return {"scenarios": out, "robust": robust}


class WorldModel:
    def __init__(s, core):
        s.core = core

    def update(s, max_strats=5):
        c = s.core
        dsets = [d for d in c.datasets() if d.quality()["ok"]]
        t0 = time.time()
        m = evaluate_datasets(dsets) or {}
        pay = c.host.payout_ref() if c.host is not None else lab.DEFAULT_PAYOUT
        m["gate"] = gate_value(c.st, pay)
        m["restrict"] = regime_restriction(c.st, pay)
        stressed = []
        for sid, in c.st.rows("SELECT id FROM strategies WHERE status IN ('validated','forward','live') ORDER BY id DESC LIMIT ?", (max_strats,)):
            stg = c.strat(sid)
            r = stress(stg["spec"], dsets, c.skills)
            c.strat_set(sid, metrics=dict(stg["metrics"], stress=r))
            stressed.append({"sid": sid, "robust": r["robust"]})
        m["stressed"] = stressed
        m["ts"] = time.time()
        m["sec"] = round(time.time() - t0, 1)
        hist = c.st.kv_get("world_hist", []) or []
        if m.get("n_test"):
            hist.append({"ts": m["ts"], "skill": m["skill"], "brier": m["brier_model"], "persist": m["brier_persist"], "vol": m.get("vol_mae_ratio")})
        c.st.kv_set("world_hist", hist[-100:])
        c.st.kv_set("world_model", m)
        if m.get("n_test"):
            c.st.log("world_model", "🌍 نموذج العالم: Brier %.3f مقابل «تبقى كما هي» %.3f و«التوزيع العام» %.3f (مهارة %+.0f%%، n=%d)%s" % (
                m["brier_model"], m["brier_persist"], m["brier_clim"], 100 * m["skill"], m["n_test"],
                " — ما يتفوق على خط الأساس" if m["skill"] <= 0 else ""), agent="market")
        return m

    def latest(s):
        return s.core.st.kv_get("world_model", {}) or {}
