# -*- coding: utf-8 -*-
"""AUTONOMOUS TRADING RESEARCH LAB + ADVANCED BACKTESTING ENGINE.

طبقة البيانات: الأرشيف الحقيقي من بوكت (po/live)، أسعار عالمية حقيقية (Dukascopy/Binance)، استيراد CSV — وبيانات المحاكاة (sim)
موسومة كغير حقيقية وما تنحسب معرفة عن الأسواق الحقيقية. ما فيه أي تعويض لبيانات ناقصة: الصفقة اللي ما لها سعر حقيقي تنحذف.

تقسيم كل بيانات (زمنيًا، بدون خلط):
  [ fold0: تعدين الأنماط | fold1 | fold2 | fold3 : اختبار البحث (Walk-Forward) | holdout 25%: محجوزة للتأكيد النهائي ]
  • البحث والتحسين يشوفون fold0..fold3 بس. الـ holdout ما ينفتح إلا مرة وحدة لكل استراتيجية واعدة، والعدد ينحسب (تصحيح Bonferroni).
منع تسرّب المستقبل: القرار عند إغلاق الشمعة بمؤشرات محسوبة من الشموع لين الشمعة نفسها، والدخول بعد تأخير 5 ثواني بسعر حقيقي لاحق،
والخروج بعد مدة الصفقة بالضبط، والصفقات ما تتداخل (عشان العينة ما تتضخم بصفقات مترابطة)."""
import bisect
import hashlib
import json
import math
import random
import statistics
import time

from . import security

TFS = (15, 30, 60, 300)
HS = (15, 30, 60, 120, 180, 300)
DEFAULT_PAYOUT = 0.85
REAL_SRC = ("po", "live", "duka", "binance", "csv")


def spec_hash(spec):
    k = {"tf": spec["tf"], "h": spec["h"], "dir": spec["dir"],
         "conds": sorted([[c["f"], sorted((c.get("p") or {}).items()), c["op"], round(float(c["th"]), 4)] for c in spec["conds"]])}
    return hashlib.sha1(json.dumps(k, sort_keys=True, default=str).encode()).hexdigest()[:16]


def spec_text(spec, names=None):
    nm = names or {}
    cs = " و ".join("%s%s %s %s" % (nm.get(c["f"], c["f"]), ("(%s)" % ",".join("%s" % v for v in c["p"].values())) if c.get("p") else "",
                                   c["op"], round(c["th"], 3)) for c in spec["conds"])
    return "%s لمدة %ds — إطار %ds: لو %s" % ("شراء" if spec["dir"] == "BUY" else "بيع", spec["h"], spec["tf"], cs)


def aggregate(bars, tf):
    """شموع 5ث ← شموع tf. يرجع t,o,h,l,c (t = بداية الشمعة)."""
    t, o, h, l, c = [], [], [], [], []
    for b in bars:
        k = int(b[0]) // tf * tf
        if t and t[-1] == k:
            h[-1], l[-1], c[-1] = max(h[-1], b[2]), min(l[-1], b[3]), b[4]
        else:
            t.append(k)
            o.append(b[1])
            h.append(b[2])
            l.append(b[3])
            c.append(b[4])
    return t, o, h, l, c


class Dataset:
    def __init__(s, key, sym, src, bars, payout=None):
        s.key, s.sym, s.src = key, sym, src
        s.real = src in REAL_SRC
        s.bars = bars                          # [[t,o,h,l,c]] بشموع 5ث، مرتبة
        s.ct = [b[0] + 5 for b in bars]        # وقت إغلاق كل شمعة 5ث
        s.cp = [b[4] for b in bars]
        s.payout = payout or DEFAULT_PAYOUT
        s.payout_assumed = payout is None
        s._agg = {}
        n = len(bars)
        hold = int(n * (1 - security.LIMITS["holdout_frac"]))
        s.t_hold = bars[hold][0] if n else 0
        q = hold // 4
        s.t_folds = [bars[0][0] if n else 0] + [bars[q * k][0] for k in (1, 2, 3)] + [s.t_hold]
        s.t_end = bars[-1][0] + 5 if n else 0

    def candles(s, tf):
        if tf not in s._agg:
            s._agg[tf] = aggregate(s.bars, tf)
        return s._agg[tf]

    def price_after(s, t, max_gap=10):
        """أول سعر إغلاق حقيقي بعد الوقت t (أو None لو فيه فجوة — ما نخترع سعر)."""
        i = bisect.bisect_left(s.ct, t)
        if i >= len(s.ct) or s.ct[i] - t > max_gap:
            return None, None
        return s.ct[i], s.cp[i]

    def price_at(s, t, max_gap=10):
        i = bisect.bisect_right(s.ct, t) - 1
        if i < 0 or t - s.ct[i] > max_gap:
            return None
        return s.cp[i]

    def period(s, name):
        """فترات الزمن: fold0 / search (fold1-3) / holdout / all_search (fold0-3)."""
        f = s.t_folds
        return {"fold0": (f[0], f[1]), "fold1": (f[1], f[2]), "fold2": (f[2], f[3]), "fold3": (f[3], f[4]), "search": (f[1], f[4]),
                "holdout": (f[4], s.t_end), "all_search": (f[0], f[4])}[name]

    def quality(s):
        """فحص جودة البيانات: الحجم، الفجوات، التكرار، الأسعار الثابتة، القفزات الشاذة."""
        n = len(s.bars)
        if n < 2:
            return {"n": n, "ok": False, "why": "بيانات قليلة جدًا"}
        gaps = sum(1 for a, b in zip(s.bars, s.bars[1:]) if b[0] - a[0] > 60)
        dup = n - len(set(b[0] for b in s.bars))
        flat = sum(1 for b in s.bars if b[2] == b[3]) / n
        rets = [abs(b[4] / a[4] - 1) for a, b in zip(s.bars, s.bars[1:]) if a[4] > 0]
        med = statistics.median(rets) if rets else 0
        jumps = sum(1 for r in rets if med > 0 and r > 50 * med)
        hours = n * 5 / 3600.0
        ok = n >= 2000 and dup == 0 and flat < 0.9 and jumps < max(5, n * 0.001)
        why = [] if ok else [w for w, c in (("أقل من 3 ساعات بيانات", n < 2000), ("أوقات مكررة", dup > 0), ("أسعار ثابتة أغلب الوقت", flat >= 0.9),
                                            ("قفزات سعر شاذة", jumps >= max(5, n * 0.001))) if c]
        return {"n": n, "hours": round(hours, 1), "gaps": gaps, "dup": dup, "flat": round(flat, 3), "jumps": jumps, "ok": ok, "why": "، ".join(why),
                "real": s.real, "src": s.src, "payout_assumed": s.payout_assumed}


# ---------- تنفيذ الاستراتيجية على البيانات ----------
def signals(spec, ds, skills, period=None):
    """أوقات القرار (إغلاق الشمعة) اللي تتحقق فيها كل الشروط — المؤشرات محسوبة من الماضي بس."""
    t, o, h, l, c = ds.candles(spec["tf"])
    vals = []
    for cd in spec["conds"]:
        vals.append(skills.compute(cd["f"], (t, o, h, l, c), cd.get("p"), key=(ds.key, spec["tf"], len(t))))
    lo, hi = period or (t[0] if t else 0, ds.t_end)
    out = []
    for i in range(len(t)):
        tc = t[i] + spec["tf"]                # لحظة القرار = إغلاق الشمعة
        if tc < lo or tc + spec["h"] + 10 > hi:
            continue
        ok = True
        for cd, v in zip(spec["conds"], vals):
            x = v[i]
            if x is None or not ((x < cd["th"]) if cd["op"] == "<" else (x > cd["th"])):
                ok = False
                break
        if ok:
            out.append(tc)
    return out


def run_trades(spec, ds, skills, period, delay=5, rng=None, n_random=None):
    """الصفقات: دخول بعد delay ثواني بأول سعر حقيقي، خروج بعد h بالضبط. ما تتداخل. ترجع [(وقت، نتيجة، ربح لكل 1$)]."""
    if n_random is not None:
        lo, hi = period
        sig = sorted(rng.uniform(lo, hi - spec["h"] - 20) for _ in range(n_random))
    else:
        sig = signals(spec, ds, skills, period)
    trades, busy = [], 0.0
    for tc in sig:
        if tc < busy:
            continue
        te, pe = ds.price_after(tc + delay)
        if te is None:
            continue
        px = ds.price_at(te + spec["h"])
        if px is None:
            continue
        busy = te + spec["h"]
        d = px - pe
        if d == 0:
            trades.append((te, "tie", 0.0))
        elif (d > 0) == (spec["dir"] == "BUY"):
            trades.append((te, "win", ds.payout))
        else:
            trades.append((te, "loss", -1.0))
    return trades


def z_for(alpha):
    return statistics.NormalDist().inv_cdf(1 - alpha)


def wilson(w, n, z):
    if n <= 0:
        return 0.0, 1.0
    p = w / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - r) / d, (c + r) / d


def stats(trades, payout, alpha=0.05, folds=None):
    """STATISTICAL AGENT: كل المقاييس — نسبة الفوز لحالها ما تكفي أبدًا."""
    n = len(trades)
    w = sum(1 for x in trades if x[1] == "win")
    lo_ = sum(1 for x in trades if x[1] == "loss")
    nd = w + lo_
    pnl = [x[2] for x in trades]
    be = 1.0 / (1.0 + payout)
    z = z_for(alpha)
    wl, wh = wilson(w, nd, z)
    cum = peak = dd = 0.0
    for v in pnl:
        cum += v
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    ev = sum(pnl) / n if n else 0.0
    sd = statistics.pstdev(pnl) if n > 1 else 0.0
    pz = ((w / nd - be) / math.sqrt(be * (1 - be) / nd)) if nd else 0.0
    pval = 1 - statistics.NormalDist().cdf(pz) if nd else 1.0
    out = {"n": n, "w": w, "l": lo_, "tie": n - nd, "wr": round(100.0 * w / nd, 2) if nd else None, "wilson_lo": round(100 * wl, 2),
           "wilson_hi": round(100 * wh, 2), "breakeven": round(100 * be, 2), "ev": round(ev, 4), "sd": round(sd, 4), "pnl": round(sum(pnl), 2),
           "max_dd": round(dd, 2), "p_value": round(pval, 6), "alpha": alpha, "payout": payout,
           "n_needed": int(math.ceil((z + 0.84) ** 2 * be * (1 - be) / 0.03 ** 2))}   # صفقات تكفي لكشف أفضلية 3% بقوة 80%
    if folds:
        evs = [f["ev"] for f in folds if f["n"] > 0]
        out["folds"] = folds
        out["fold_pos"] = round(sum(1 for e in evs if e > 0) / len(evs), 2) if evs else 0.0
        out["fold_cv"] = round(statistics.pstdev(evs) / (abs(statistics.mean(evs)) or 1e-9), 2) if len(evs) > 1 else None
    return out


# ---------- نظام السوق (لكل صفقة: وش كان وضع السوق وقتها؟) ----------
REGIMES = {"trend": "ترند", "range": "تذبذب", "volatile": "تقلب عالي"}
REG_N = 30          # نافذة دقائق


def regime_series(c, n=REG_N):
    """تصنيف كل شمعة دقيقة: volatile (التقلب القصير > 1.6× الطويل) / trend (كفاءة الحركة > 0.3) / range. من الماضي بس."""
    m = len(c)
    out = [None] * m
    if m < 3 * n + 1:
        return out
    ad = [0.0] + [abs(c[i] - c[i - 1]) for i in range(1, m)]
    pre = [0.0] * (m + 1)
    for i in range(m):
        pre[i + 1] = pre[i] + ad[i]
    for i in range(3 * n, m):
        path = pre[i + 1] - pre[i - n + 1]
        long_ = (pre[i + 1] - pre[i - 3 * n + 1]) / 3.0
        er = abs(c[i] - c[i - n]) / path if path > 0 else 0.0
        out[i] = "volatile" if long_ > 0 and path / long_ > 1.6 else "trend" if er > 0.3 else "range"
    return out


def regime_label(c):
    """نظام السوق الحالي من إغلاقات شموع الدقيقة (للمباشر)."""
    s = regime_series(c[-(3 * REG_N + 5):])
    return s[-1] if s else None


def regime_at(ds, t):
    if "_reg" not in ds.__dict__:
        tt, _, _, _, cc = ds.candles(60)
        ds._reg = ([x + 60 for x in tt], regime_series(cc))
    ts, lab_ = ds._reg
    i = bisect.bisect_right(ts, t) - 1
    return lab_[i] if i >= 0 else None


def regime_stats(trades_by_reg, payout):
    out = {}
    for r, tr in trades_by_reg.items():
        w = sum(1 for x in tr if x[1] == "win")
        lo_ = sum(1 for x in tr if x[1] == "loss")
        out[r] = {"n": len(tr), "w": w, "l": lo_, "wr": round(100.0 * w / (w + lo_), 1) if w + lo_ else None,
                  "ev": round(sum(x[2] for x in tr) / len(tr), 4) if tr else 0.0}
    return out


# ---------- الاكتشاف المشروط (5.6): الاستراتيجية الخاسرة إجمالًا ممكن تكون رابحة بسياق معيّن ----------
# شروط سياق مرشّحة (نظام السوق): مستوى التقلب واتجاهية الحركة. نفس صيغة شروط الاستراتيجيات — فالابن المشروط يمر بنفس الاختبارات.
CTX = (("atr_rank", {"n": 100}, "<", 0.4), ("atr_rank", {"n": 100}, ">", 0.6),
       ("eff_ratio", {"n": 20}, "<", 0.3), ("eff_ratio", {"n": 20}, ">", 0.5))
CTX_EV = 0.05          # أقل قيمة متوقعة للسياق
CTX_GAIN = 0.05        # وأفضل من الاستراتيجية كاملة بهالفرق على الأقل


def _ctx_of(ds, spec, skills, trades):
    """لكل صفقة: قيم شروط السياق عند لحظة القرار (شمعة الإشارة نفسها — من الماضي بس)."""
    t, o, h, l, c = ds.candles(spec["tf"])
    tcl = [x + spec["tf"] for x in t]
    vals = []
    for f, p, _, _ in CTX:
        try:
            vals.append(skills.compute(f, (t, o, h, l, c), p, key=(ds.key, spec["tf"], len(t))))
        except Exception:
            vals.append(None)
    out = []
    for te, _, _ in trades:
        i = bisect.bisect_right(tcl, te - 5) - 1
        row = []
        for (f, p, op, th), v in zip(CTX, vals):
            x = v[i] if v is not None and 0 <= i < len(v) else None
            row.append(x is not None and ((x < th) if op == "<" else (x > th)))
        out.append(row)
    return out


def context_split(ctx_rows):
    """ctx_rows: [(اسم الفترة، الصفقة، [هل كل شرط سياق متحقق])] ← أداء كل سياق (n، EV، ثبات الفترات)."""
    out = []
    for k, (f, p, op, th) in enumerate(CTX):
        sel = [(fn, tr) for fn, tr, row in ctx_rows if row[k]]
        n = len(sel)
        if not n:
            continue
        byf = {}
        for fn, tr in sel:
            byf.setdefault(fn, []).append(tr[2])
        evs = [sum(v) / len(v) for v in byf.values() if v]
        out.append({"cond": {"f": f, "p": dict(p), "op": op, "th": th}, "n": n, "ev": round(sum(tr[2] for _, tr in sel) / n, 4),
                    "fold_pos": round(sum(1 for e in evs if e > 0) / len(evs), 2) if evs else 0.0})
    return out


def _quantile(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    return xs[min(len(xs) - 1, max(0, int(q * (len(xs) - 1))))]


def fit_frequency(spec, datasets, skills, need, feats=None, max_iter=5, margin=1.25, cap=0.5):
    """🎯 ضبط التكرار (5.7): فكرة شروطها نادرة = «بيانات غير كافية» بعد ما نصرف عليها اختبار كامل (ثلث الأفكار كان يضيع كذا).
    قبل البحث: نعدّ صفقاتها على fold0 **بس** (فترة التعدين — البحث والعينة المحجوزة ما ينلمسون)، ونتوقع عدد صفقات البحث (fold1-3 = 3× fold0).
    لو أقل من المطلوب: نرخي أكثر شرط نادر (نضاعف نسبة مروره، بحد أقصى 50%) ونعيد العد. يرجع (المواصفات، معلومات) — نفس المواصفات لو كافية."""
    dsets = [d for d in datasets if d.quality()["ok"]]
    if not dsets or not spec.get("conds"):
        return spec, None
    out = json.loads(json.dumps(spec))

    def projected(sp):
        return 3 * sum(len(run_trades(sp, d, skills, d.period("fold0"))) for d in dsets)

    n0 = projected(out)
    if n0 >= need * margin:
        return spec, None
    n, changes = n0, []
    for _ in range(max_iter):
        rates = []
        for j, cd in enumerate(out["conds"]):
            xs = []
            for d in dsets:
                t, o, h, l, c = d.candles(out["tf"])
                v = skills.compute(cd["f"], (t, o, h, l, c), cd.get("p"), key=(d.key, out["tf"], len(t)))
                lo, hi = d.period("fold0")
                xs += [v[i] for i in range(len(t)) if lo <= t[i] + out["tf"] < hi and v[i] is not None]
            if len(xs) < 50:
                continue
            r = sum(1 for x in xs if (x < cd["th"] if cd["op"] == "<" else x > cd["th"])) / len(xs)
            rates.append((r, j, xs))
        cand = [z for z in rates if z[0] < cap]
        if not cand:
            break
        r, j, xs = min(cand, key=lambda z: z[0])
        tgt = min(cap, max(2 * r, 0.02))
        cd = out["conds"][j]
        th = _quantile(xs, tgt if cd["op"] == "<" else 1 - tgt)
        meta = ((feats or {}).get(cd["f"]) or {}).get("meta") or {}
        if meta.get("thr"):
            a, b = meta["thr"]
            th = min(max(th, a), b)
        th = round(th, 4)
        if th == cd["th"]:
            break
        changes.append({"f": cd["f"], "from": cd["th"], "to": th, "rate": round(r, 3)})
        cd["th"] = th
        n = projected(out)
        if n >= need * margin:
            break
    if not changes:
        return spec, None
    return out, {"before": n0, "after": n, "need": need, "changes": changes}


def conditional_child(spec, res, min_n=None):
    """لو فيه سياق رابح بعينة كافية وثابت عبر الفترات ← مواصفات استراتيجية «ابن» عليها شرط السياق (ترجع None لو ما فيه).
    الابن ما يُعتبر نتيجة: يمر بالناقد والبحث والعينة المحجوزة من جديد — والعينة المحجوزة ما شافها أحد."""
    L = security.LIMITS
    min_n = min_n or int(0.75 * L["min_trades_validation"])
    if len(spec["conds"]) >= 3:
        return None, None
    have = {(c["f"], tuple(sorted((c.get("p") or {}).items()))) for c in spec["conds"]}
    best = None
    for cx in res.get("contexts") or []:
        cd = cx["cond"]
        if (cd["f"], tuple(sorted(cd["p"].items()))) in have:
            continue
        if cx["n"] >= min_n and cx["ev"] >= CTX_EV and cx["ev"] - res["ev"] >= CTX_GAIN and cx["fold_pos"] >= L["min_folds_positive"]:
            if best is None or cx["ev"] * math.sqrt(cx["n"]) > best["ev"] * math.sqrt(best["n"]):
                best = cx
    if best is None:
        return None, None
    child = json.loads(json.dumps(spec))
    child["conds"].append(dict(best["cond"]))
    return child, best


def evaluate(spec, datasets, skills, stage="search", alpha=0.05, rng_seed=1):
    """Walk-Forward على fold1..fold3 (أو holdout) لكل بيانات حقيقية + مجموعة ضابطة عشوائية بنفس عدد الصفقات."""
    rng = random.Random(rng_seed)
    allt, ctrl, folds, used, byreg, ctx_rows = [], [], [], [], {}, []
    names = ("fold1", "fold2", "fold3") if stage == "search" else ("holdout",) if stage == "holdout" else ("fold0",)
    for ds in datasets:
        q = ds.quality()
        if not q["ok"]:
            continue
        used.append({"key": ds.key, "real": ds.real, "payout": ds.payout, "assumed": ds.payout_assumed})
        for nm in names:
            per = ds.period(nm)
            tr = run_trades(spec, ds, skills, per)
            folds.append(dict(stats(tr, ds.payout), name="%s/%s" % (ds.sym, nm)))
            allt += tr
            for x in tr:
                byreg.setdefault(regime_at(ds, x[0]) or "unknown", []).append(x)
            if stage == "search" and tr:
                ctx_rows += [(nm, x, row) for x, row in zip(tr, _ctx_of(ds, spec, skills, tr))]
            if tr:
                ctrl += run_trades(spec, ds, skills, per, rng=rng, n_random=len(tr))
    pay = statistics.mean([u["payout"] for u in used]) if used else DEFAULT_PAYOUT
    res = stats(allt, pay, alpha, [{"name": f["name"], "n": f["n"], "ev": f["ev"], "wr": f["wr"]} for f in folds])
    res["control"] = stats(ctrl, pay, alpha)
    res["regimes"] = regime_stats(byreg, pay)
    res["windows"] = {ds.key: list(ds.period(names[0] if len(names) == 1 else "search")) for ds in datasets if ds.quality()["ok"]}
    if stage == "search":
        res["contexts"] = context_split(ctx_rows)
    res["datasets"] = used
    res["stage"] = stage
    res["real_data"] = bool(used) and all(u["real"] for u in used)
    return res


def overlaps(wa, wb):
    """هل اختبارين استخدموا نفس البيانات؟ (نفس الأصل وفترات زمنية متداخلة)"""
    for k, (a0, a1) in (wa or {}).items():
        b = (wb or {}).get(k)
        if b and a0 < b[1] and b[0] < a1:
            return True
    return False


def family_size(cur_windows, past_windows):
    """تصحيح الاختبارات المتعددة على «العائلة» الصحيحة (5.6): كل اختبارات العينة المحجوزة اللي استخدمت **نفس البيانات** (+ هذا الاختبار).
    الاختبار على بيانات جديدة ما تداخلت مع القديمة ما يضخّم احتمال الصدفة عليها — فما ينحسب. وبدون نوافذ (نتائج قديمة) ينحسب احتياطًا."""
    return 1 + sum(1 for w in past_windows if w is None or not cur_windows or overlaps(cur_windows, w))


def verdict(res, n_tests=1, stage="search"):
    """الحكم العلمي (قواعد ثابتة من security.LIMITS — ما يقدر النظام يخففها):
    insufficient_data / rejected / promising (اجتاز البحث) / validated (اجتاز العينة المحجوزة بعد تصحيح الاختبارات المتعددة)."""
    L = security.LIMITS
    need = L["min_trades_validation"] if stage == "search" else L["min_trades_holdout"]
    if res["n"] < need:
        return "insufficient_data", "صفقات قليلة (%d من %d المطلوبة) — ما نقدر نحكم" % (res["n"], need)
    reasons = []
    if res["ev"] <= 0:
        reasons.append("القيمة المتوقعة سالبة (%.3f لكل 1$)" % res["ev"])
    if res["max_dd"] > L["max_drawdown_units"]:
        reasons.append("تراجع كبير (%.1f وحدة)" % res["max_dd"])
    if stage == "search":
        if res.get("fold_pos", 0) < L["min_folds_positive"]:
            reasons.append("غير ثابتة: رابحة في %d%% من الفترات بس" % round(100 * res.get("fold_pos", 0)))
        if res["control"]["n"] and res["ev"] - res["control"]["ev"] < 0.02:
            reasons.append("ما تتفوق على الدخول العشوائي")
        if res["wr"] is not None and res["wr"] <= res["breakeven"]:
            reasons.append("نسبة الفوز %.1f%% تحت نقطة التعادل %.1f%%" % (res["wr"], res["breakeven"]))
        return ("rejected", "؛ ".join(reasons)) if reasons else ("promising", "اجتازت البحث — تحتاج تأكيد على العينة المحجوزة")
    alpha = L["alpha"] / max(1, n_tests)
    if res["p_value"] > alpha:
        reasons.append("مو دالة إحصائيًا بعد تصحيح %d اختبار (p=%.4f > %.5f)" % (n_tests, res["p_value"], alpha))
    if not res.get("real_data"):
        reasons.append("بيانات غير حقيقية (محاكاة) — ما تعتبر دليل")
    return ("rejected", "؛ ".join(reasons)) if reasons else ("validated", "اجتازت العينة المحجوزة بدلالة إحصائية")


# ---------- توليد الاستراتيجيات ----------
def random_cond(rng, feats, family=None):
    pool = [f for f in feats if family is None or (f["meta"].get("family") == family)] or feats
    f = rng.choice(pool)
    meta = f["meta"]
    p = {k: rng.choice(v) for k, v in (meta.get("space") or {}).items()}
    lo, hi = meta.get("thr") or (-1, 1)
    q = rng.choice((0.1, 0.2, 0.3, 0.7, 0.8, 0.9))
    th = round(lo + (hi - lo) * q, 4)
    return {"f": f["id"], "p": p, "op": "<" if q < 0.5 else ">", "th": th}


def random_spec(rng, feats, cfg, focus=None):
    focus = focus or {}
    k = rng.choice(range(1, int(cfg.get("max_conds", 2)) + 1))
    tfw = cfg.get("tf_weights") or {str(t): 1 for t in TFS}
    tf = focus.get("tf") or int(rng.choices(list(tfw), weights=list(tfw.values()))[0])
    h = focus.get("h") or rng.choice([x for x in HS if x >= tf // 2] or HS)
    return {"tf": tf, "h": h, "dir": focus.get("dir") or rng.choice(("BUY", "SELL")), "conds": [random_cond(rng, feats, focus.get("family")) for _ in range(k)]}


def mutate(spec, rng, feats):
    """يغيّر متغيّر واحد بس (EXPERIMENT DESIGN: عشان نعرف سبب أي تحسّن). يرجع (المواصفات الجديدة، وش تغيّر)."""
    s2 = json.loads(json.dumps(spec))
    what = rng.choice(["th", "th", "param", "h", "dir", "add", "drop"])
    if what == "drop" and len(s2["conds"]) < 2:
        what = "th"
    if what == "add" and len(s2["conds"]) >= 3:
        what = "th"
    i = rng.randrange(len(s2["conds"]))
    cd = s2["conds"][i]
    fmeta = next((f["meta"] for f in feats if f["id"] == cd["f"]), {})
    if what == "th":
        lo, hi = fmeta.get("thr") or (-1, 1)
        cd["th"] = round(min(hi, max(lo, cd["th"] + rng.choice((-1, 1)) * 0.1 * (hi - lo))), 4)
        return s2, "عتبة الشرط %d" % (i + 1)
    if what == "param" and fmeta.get("space"):
        k = rng.choice(list(fmeta["space"]))
        cd.setdefault("p", {})[k] = rng.choice(fmeta["space"][k])
        return s2, "باراميتر %s" % k
    if what == "h":
        s2["h"] = rng.choice([x for x in HS if x != spec["h"]])
        return s2, "مدة الصفقة"
    if what == "dir":
        s2["dir"] = "SELL" if spec["dir"] == "BUY" else "BUY"
        return s2, "الاتجاه"
    if what == "add":
        s2["conds"].append(random_cond(rng, feats))
        return s2, "إضافة شرط"
    if what == "drop":
        s2["conds"].pop(i)
        return s2, "حذف شرط"
    lo, hi = fmeta.get("thr") or (-1, 1)
    cd["th"] = round(min(hi, max(lo, cd["th"] + 0.1 * (hi - lo))), 4)
    return s2, "عتبة الشرط %d" % (i + 1)


def mine_patterns(ds, skills, feats, tf=60, h=60, top=5):
    """PRICE ACTION: يدرس fold0 بس (عشان الاختبار بعده يكون نزيه): لكل مؤشر وعتبة، كم مرة السعر طلع/نزل بعد h.
    يرجع أقوى الشروط كفرضيات (مو نتائج)."""
    t, o, h_, l, c = ds.candles(tf)
    lo_t, hi_t = ds.period("fold0")
    out = []
    for f in feats:
        lo, hi = f["meta"].get("thr") or (-1, 1)
        try:
            v = skills.compute(f["id"], (t, o, h_, l, c), None, key=(ds.key, tf, len(t)))
        except Exception:
            continue
        for q in (0.1, 0.25, 0.75, 0.9):
            th = lo + (hi - lo) * q
            op = "<" if q < 0.5 else ">"
            up = dn = 0
            for i in range(len(t)):
                tc = t[i] + tf
                if tc < lo_t or tc + h + 10 > hi_t or v[i] is None or not ((v[i] < th) if op == "<" else (v[i] > th)):
                    continue
                p0 = ds.price_at(tc)
                p1 = ds.price_at(tc + h)
                if p0 is None or p1 is None or p1 == p0:
                    continue
                up += p1 > p0
                dn += p1 < p0
            n = up + dn
            if n < 40:
                continue
            wr = max(up, dn) / n
            score = (wr - 0.5) * math.sqrt(n)
            out.append((score, {"tf": tf, "h": h, "dir": "BUY" if up > dn else "SELL", "conds": [{"f": f["id"], "p": {}, "op": op, "th": round(th, 4)}]},
                        {"n": n, "wr": round(100 * wr, 1), "feature": f["name"]}))
    out.sort(key=lambda z: -z[0])
    return out[:top]


def market_scan(ds, tf=60):
    """MARKET ANALYST: نظام السوق الحالي من آخر البيانات — اتجاه، تقلب، زخم، دعم/مقاومة."""
    t, o, h, l, c = ds.candles(tf)
    if len(c) < 60:
        return None
    w = c[-60:]
    net = abs(w[-1] - w[0])
    path = sum(abs(b - a) for a, b in zip(w, w[1:])) or 1e-12
    er = net / path
    rets = [b / a - 1 for a, b in zip(c[-200:], c[-199:]) if a > 0]
    vol = statistics.pstdev(rets) if len(rets) > 2 else 0.0
    vol_old = statistics.pstdev([b / a - 1 for a, b in zip(c[-400:-200], c[-399:-199]) if a > 0]) if len(c) > 400 else vol
    return {"sym": ds.sym, "real": ds.real, "trend": "صاعد" if w[-1] > w[0] and er > 0.3 else "نازل" if w[-1] < w[0] and er > 0.3 else "عرضي",
            "efficiency": round(er, 2), "vol": vol, "vol_change": round(vol / vol_old, 2) if vol_old else None,
            "support": min(l[-60:]), "resistance": max(h[-60:]), "price": c[-1], "t": t[-1]}


def live_signal(spec, candles, skills, now):
    """طبقة الاستراتيجية على البيانات المباشرة: هل الشمعة اللي قفلت توها تحقق الشروط؟"""
    t, o, h, l, c = candles
    if len(t) < 30:
        return False
    i = len(t) - 1
    if now < t[i] + spec["tf"]:
        i -= 1                                   # الشمعة الأخيرة لسا ما قفلت
    if i < 20 or now - (t[i] + spec["tf"]) > 6:
        return False
    for cd in spec["conds"]:
        v = skills.compute(cd["f"], (t[:i + 1], o[:i + 1], h[:i + 1], l[:i + 1], c[:i + 1]), cd.get("p"))
        x = v[-1]
        if x is None or not ((x < cd["th"]) if cd["op"] == "<" else (x > cd["th"])):
            return False
    return t[i] + spec["tf"]


def now():
    return time.time()
