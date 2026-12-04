# -*- coding: utf-8 -*-
"""DYNAMIC SKILL ECOSYSTEM — مكتبة مهارات قابلة للتوسع.
نوعين:
  • feature: مؤشر/قراءة تحسب قيمة لكل شمعة (تستخدمها الاستراتيجيات). المولّدة تشتغل ببيئة معزولة.
  • tool:    قدرة تحليلية (اختبار تاريخي، إحصاء، مخاطر، تنظيف بيانات…) — مربوطة بكود النظام.
ما تنضاف مهارة للمكتبة المعتمدة (approved) إلا بعد ما تنجح اختباراتها، ومنها اختبار «ما تشوف المستقبل» (causality)."""
import math
import random
import time

from . import security
from .store import jd, jl


# ---------- مؤشرات أساسية (موثوقة — من كود النظام) ----------
def _ema(x, n):
    out, e, k = [], None, 2.0 / (n + 1)
    for v in x:
        e = v if e is None else e + k * (v - e)
        out.append(e)
    return out


def _atr(h, l, c, n=14):
    out, a = [], None
    for i in range(len(c)):
        tr = h[i] - l[i] if i == 0 else max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        a = tr if a is None else (a * (n - 1) + tr) / n
        out.append(a if i >= n else None)
    return out


def f_rsi(t, o, h, l, c, n=14):
    out, ag, al = [None] * len(c), None, None
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        g, lo = max(d, 0.0), max(-d, 0.0)
        ag, al = (g, lo) if ag is None else ((ag * (n - 1) + g) / n, (al * (n - 1) + lo) / n)
        if i >= n:
            out[i] = 100.0 if al == 0 else 100.0 - 100.0 / (1 + ag / al)
    return out


def f_ema_dist(t, o, h, l, c, n=20):
    e, a = _ema(c, n), _atr(h, l, c)
    return [None if a[i] in (None, 0) or i < n else (c[i] - e[i]) / a[i] for i in range(len(c))]


def f_ema_cross(t, o, h, l, c, fast=5, slow=20):
    f, s_, a = _ema(c, fast), _ema(c, slow), _atr(h, l, c)
    return [None if a[i] in (None, 0) or i < slow else (f[i] - s_[i]) / a[i] for i in range(len(c))]


def f_zscore(t, o, h, l, c, n=20):
    out = []
    for i in range(len(c)):
        if i < n - 1:
            out.append(None)
            continue
        w = c[i - n + 1:i + 1]
        m = sum(w) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in w) / n)
        out.append((c[i] - m) / sd if sd > 0 else 0.0)
    return out


def f_roc(t, o, h, l, c, n=5):
    a = _atr(h, l, c)
    return [None if i < n or a[i] in (None, 0) else (c[i] - c[i - n]) / a[i] for i in range(len(c))]


def f_streak(t, o, h, l, c):
    out, s_ = [], 0
    for i in range(len(c)):
        d = 1 if c[i] > o[i] else -1 if c[i] < o[i] else 0
        s_ = (s_ + d if s_ * d > 0 else d) if d else 0
        out.append(float(s_))
    return out


def f_wick_lower(t, o, h, l, c):
    return [None if h[i] == l[i] else (min(o[i], c[i]) - l[i]) / (h[i] - l[i]) for i in range(len(c))]


def f_wick_upper(t, o, h, l, c):
    return [None if h[i] == l[i] else (h[i] - max(o[i], c[i])) / (h[i] - l[i]) for i in range(len(c))]


def f_body(t, o, h, l, c):
    return [None if h[i] == l[i] else (c[i] - o[i]) / (h[i] - l[i]) for i in range(len(c))]


def f_range_pos(t, o, h, l, c, n=20):
    out = []
    for i in range(len(c)):
        if i < n - 1:
            out.append(None)
            continue
        hi, lo = max(h[i - n + 1:i + 1]), min(l[i - n + 1:i + 1])
        out.append((c[i] - lo) / (hi - lo) if hi > lo else 0.5)
    return out


def f_atr_rank(t, o, h, l, c, n=100):
    a = _atr(h, l, c)
    out = []
    for i in range(len(c)):
        w = [x for x in a[max(0, i - n + 1):i + 1] if x is not None]
        out.append(None if len(w) < n // 2 or a[i] is None else sum(1 for x in w if x <= a[i]) / len(w))
    return out


def f_bb_pos(t, o, h, l, c, n=20, k=2.0):
    z = f_zscore(t, o, h, l, c, n)
    return [None if v is None else v / k for v in z]


def f_stoch(t, o, h, l, c, n=14):
    return [None if v is None else 100 * v for v in f_range_pos(t, o, h, l, c, n)]


def f_engulf(t, o, h, l, c):
    out = [None]
    for i in range(1, len(c)):
        up = c[i] > o[i] and c[i - 1] < o[i - 1] and c[i] >= o[i - 1] and o[i] <= c[i - 1]
        dn = c[i] < o[i] and c[i - 1] > o[i - 1] and c[i] <= o[i - 1] and o[i] >= c[i - 1]
        out.append(1.0 if up else -1.0 if dn else 0.0)
    return out


def f_hour(t, o, h, l, c):
    return [float(int(x) // 3600 % 24) for x in t]


def f_eff_ratio(t, o, h, l, c, n=20):
    """نظام السوق: نسبة الكفاءة (Kaufman) — قريب من 1 = ترند نظيف، قريب من 0 = تذبذب."""
    out = []
    for i in range(len(c)):
        if i < n:
            out.append(None)
            continue
        noise = sum(abs(c[j] - c[j - 1]) for j in range(i - n + 1, i + 1))
        out.append(abs(c[i] - c[i - n]) / noise if noise > 0 else 0.0)
    return out


def f_regime(t, o, h, l, c, n=20):
    """نظام السوق باتجاه: نسبة الكفاءة × اتجاه الحركة (موجب = ترند صاعد، سالب = هابط، قرب الصفر = تذبذب)."""
    er = f_eff_ratio(t, o, h, l, c, n)
    return [None if v is None else (v if c[i] >= c[i - n] else -v) for i, v in enumerate(er)]


BUILTIN_FEATURES = {
    # id: (fn, params الافتراضية, مجال كل باراميتر, مجال العتبة، الاسم، الوصف، العائلة)
    "rsi": (f_rsi, {"n": 14}, {"n": [7, 14, 21]}, (10, 90), "RSI", "مؤشر القوة النسبية (تشبع شراء/بيع)", "oscillator"),
    "ema_dist": (f_ema_dist, {"n": 20}, {"n": [10, 20, 50]}, (-3, 3), "بعد السعر عن المتوسط", "المسافة عن EMA بوحدات ATR", "trend"),
    "ema_cross": (f_ema_cross, {"fast": 5, "slow": 20}, {"fast": [3, 5, 8], "slow": [13, 20, 34]}, (-2, 2), "تقاطع المتوسطات", "الفرق بين EMA سريع وبطيء/ATR", "trend"),
    "zscore": (f_zscore, {"n": 20}, {"n": [10, 20, 40]}, (-3, 3), "Z-Score", "انحراف السعر عن متوسطه (ارتداد للمتوسط)", "meanrev"),
    "roc": (f_roc, {"n": 5}, {"n": [3, 5, 10]}, (-3, 3), "الزخم", "معدل التغير/ATR", "momentum"),
    "streak": (f_streak, {}, {}, (-6, 6), "سلسلة الشموع", "عدد الشموع بنفس اللون ورا بعض (موجب=خضراء)", "candles"),
    "wick_lower": (f_wick_lower, {}, {}, (0, 1), "الذيل السفلي", "نسبة الذيل السفلي من مدى الشمعة", "candles"),
    "wick_upper": (f_wick_upper, {}, {}, (0, 1), "الذيل العلوي", "نسبة الذيل العلوي من مدى الشمعة", "candles"),
    "body": (f_body, {}, {}, (-1, 1), "جسم الشمعة", "الجسم/المدى (موجب=صاعدة)", "candles"),
    "range_pos": (f_range_pos, {"n": 20}, {"n": [10, 20, 50]}, (0, 1), "موقع السعر بالمدى", "وين السعر بين أعلى وأدنى N شمعة (كسر)", "breakout"),
    "atr_rank": (f_atr_rank, {"n": 100}, {"n": [60, 100]}, (0, 1), "ترتيب التقلب", "التقلب الحالي مقارنة بالسابق (نظام السوق)", "volatility"),
    "bb_pos": (f_bb_pos, {"n": 20, "k": 2.0}, {"n": [20], "k": [2.0, 2.5]}, (-1.5, 1.5), "بولينجر", "موقع السعر من نطاق بولينجر", "meanrev"),
    "stoch": (f_stoch, {"n": 14}, {"n": [9, 14]}, (5, 95), "ستوكاستك", "%K", "oscillator"),
    "engulf": (f_engulf, {}, {}, (-1, 1), "الابتلاع", "1 ابتلاع شرائي، -1 بيعي", "candles"),
    "hour": (f_hour, {}, {}, (0, 23), "الساعة", "ساعة اليوم (UTC) — لاختبار أثر التوقيت", "time"),
    "eff_ratio": (f_eff_ratio, {"n": 20}, {"n": [10, 20, 40]}, (0, 1), "نظام السوق (ترند/تذبذب)", "نسبة الكفاءة: 1 ترند نظيف، 0 تذبذب", "regime"),
    "regime": (f_regime, {"n": 20}, {"n": [10, 20, 40]}, (-1, 1), "نظام السوق باتجاه", "ترند صاعد (+) / هابط (-) / تذبذب (≈0)", "regime"),
}

TOOLS = [  # المهارات التحليلية (أدوات النظام) — id، الاسم، الهدف
    ("technical_analysis", "Technical Analysis", "قراءة المؤشرات الفنية على الشموع"),
    ("price_action", "Price Action", "اكتشاف سلوكيات السعر المتكررة إحصائيًا"),
    ("candlestick_analysis", "Candlestick Analysis", "قراءة الشموع اليابانية وأنماطها (candle_ai)"),
    ("trend_detection", "Trend Detection", "تحديد الاتجاه وقوته"),
    ("volatility_analysis", "Volatility Analysis", "قياس التقلب ونظامه"),
    ("pattern_recognition", "Pattern Recognition", "تعدين الأنماط الشرطية من البيانات"),
    ("statistical_analysis", "Statistical Analysis", "فترات ثقة، قيمة متوقعة، تباين، تراجع"),
    ("probability_analysis", "Probability Analysis", "نقطة التعادل مع العائد، احتمال الصدفة"),
    ("backtesting", "Backtesting", "اختبار تاريخي بدون تسرّب مستقبل + Walk-Forward + عينة محجوزة"),
    ("risk_management", "Risk Management", "حدود المخاطر والفيتو"),
    ("strategy_optimization", "Strategy Optimization", "تحسين الاستراتيجيات بتغيير متغيّر واحد كل مرة"),
    ("market_regime", "Market Regime Detection", "ترند/تذبذب، تقلب عالي/منخفض"),
    ("data_cleaning", "Data Cleaning", "كشف الفجوات والتكرار والقيم الشاذة"),
    ("python_analysis", "Python Analysis", "تشغيل كود تحليلي مولّد ببيئة معزولة"),
    ("research", "Research", "البحث في المصادر المجانية وتوثيقها"),
    ("scientific_validation", "Scientific Validation", "تصميم تجارب عادلة، تسجيل مسبق، تصحيح الاختبارات المتعددة"),
    ("performance_monitoring", "Performance Monitoring", "مراقبة أداء الوكلاء والاستراتيجيات"),
    ("trading_journal", "Trading Journal", "دفتر الصح والغلط"),
]


def synth_bars(n=400, seed=3):
    """بيانات اختبار للمهارات بس (مو بيانات سوق — ما تدخل أي تحليل)."""
    r = random.Random(seed)
    t, o, h, l, c = [], [], [], [], []
    p = 1.0
    for i in range(n):
        q = p * (1 + r.gauss(0, 0.001))
        hi, lo = max(p, q) * (1 + abs(r.gauss(0, 0.0004))), min(p, q) * (1 - abs(r.gauss(0, 0.0004)))
        t.append(1.7e9 + 60 * i)
        o.append(p)
        h.append(hi)
        l.append(lo)
        c.append(q)
        p = q
    return t, o, h, l, c


class Skills:
    def __init__(s, store):
        s.st = store
        s.cache = {}
        s.seed_builtins()

    # ---------- التسجيل ----------
    def seed_builtins(s):
        for sid, (fn, dp, space, thr, nm, desc, fam) in BUILTIN_FEATURES.items():
            if not s.st.one("SELECT 1 FROM skills WHERE id=?", (sid,)):
                s._insert(sid, 1, nm, desc, "حساب مؤشر لكل شمعة بدون استخدام بيانات المستقبل", "feature",
                          {"params": dp, "space": space, "thr": thr, "family": fam}, None, "builtin", 0.9, "system")
                ok, rep = s.test(sid, 1)
                s._set_status(sid, 1, "approved" if ok else "failed", rep)
        for sid, nm, goal in TOOLS:
            if not s.st.one("SELECT 1 FROM skills WHERE id=?", (sid,)):
                s._insert(sid, 1, nm, goal, goal, "tool", {}, None, "builtin", 0.9, "system")
                s._set_status(sid, 1, "approved", {"note": "أداة نظام — تنختبر ضمن اختبارات النظام (tests.py)"})

    def _insert(s, sid, ver, name, desc, goal, kind, meta, code, source, conf, author, tests=None):
        s.st.exec("INSERT OR REPLACE INTO skills (id, version, name, descr, goal, usage, reqs, inputs, outputs, tests, code, kind, source, confidence, "
                  "status, perf, ts, author) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (sid, ver, name, desc, goal, jd(meta), "Python stdlib", "t,o,h,l,c (شموع)" if kind == "feature" else "حسب الأداة",
                   "قيمة لكل شمعة" if kind == "feature" else "تقرير", jd(tests or {}), code, kind, source, conf, "testing", jd({}), time.time(), author))

    def _set_status(s, sid, ver, status, report):
        s.st.exec("UPDATE skills SET status=?, tests=? WHERE id=? AND version=?", (status, jd(report), sid, ver))

    def get(s, sid, ver=None):
        q = "SELECT id, version, name, descr, goal, usage, kind, code, source, confidence, status, perf, tests, author, ts FROM skills WHERE id=?"
        r = s.st.one(q + (" AND version=?" if ver else " AND status='approved' ORDER BY version DESC LIMIT 1"), (sid, ver) if ver else (sid,))
        if not r:
            return None
        return {"id": r[0], "version": r[1], "name": r[2], "descr": r[3], "goal": r[4], "meta": jl(r[5], {}), "kind": r[6], "code": r[7],
                "source": r[8], "confidence": r[9], "status": r[10], "perf": jl(r[11], {}), "tests": jl(r[12], {}), "author": r[13], "ts": r[14]}

    def features(s):
        return [s.get(r[0]) for r in s.st.rows("SELECT DISTINCT id FROM skills WHERE kind='feature' AND status='approved'")]

    def listing(s, limit=60):
        return s.st.rows("SELECT id, MAX(version), name, kind, status, source, confidence, author FROM skills GROUP BY id ORDER BY kind, id LIMIT ?", (limit,))

    # ---------- الحساب ----------
    def compute(s, sid, bars, params=None, key=None):
        sk = s.get(sid)
        if sk is None:
            raise KeyError("مهارة غير معتمدة: %s" % sid)
        p = dict(sk["meta"].get("params") or {})
        p.update(params or {})
        ck = (sid, sk["version"], key, tuple(sorted(p.items())))
        if key is not None and ck in s.cache:
            return s.cache[ck]
        t, o, h, l, c = bars
        if sk["source"] == "builtin":
            v = BUILTIN_FEATURES[sid][0](t, o, h, l, c, **p)
        else:
            ok, out = security.run_sandboxed(sk["code"], [{"t": t, "o": o, "h": h, "l": l, "c": c}], timeout=60)
            if not ok or isinstance(out[0], dict):
                raise RuntimeError("المهارة %s فشلت: %s" % (sid, out if not ok else out[0].get("error")))
            v = out[0]
        if key is not None:
            if len(s.cache) > 400:
                s.cache.clear()
            s.cache[ck] = v
        return v

    # ---------- الاختبارات الإلزامية ----------
    def test(s, sid, ver):
        """طول المخرجات، قيم صالحة، الحتمية، و«ما تشوف المستقبل»: الحساب على جزء من البيانات لازم يطابق نفس القيم بالحساب الكامل."""
        sk = s.get(sid, ver)
        rep = {"ts": time.time(), "checks": {}}
        if sk is None or sk["kind"] != "feature":
            return True, rep
        bars = synth_bars(400)
        cut = [x[:250] for x in bars]
        try:
            if sk["source"] == "builtin":
                fn, p = BUILTIN_FEATURES[sid][0], sk["meta"].get("params") or {}
                full, part, again = fn(*bars, **p), fn(*cut, **p), fn(*bars, **p)
            else:
                ok, out = security.run_sandboxed(sk["code"], [dict(zip("tohlc", bars)), dict(zip("tohlc", cut)), dict(zip("tohlc", bars))])
                if not ok:
                    rep["checks"]["sandbox"] = out
                    return False, rep
                if any(isinstance(x, dict) for x in out):
                    rep["checks"]["runtime"] = [x for x in out if isinstance(x, dict)][0]["error"]
                    return False, rep
                full, part, again = out
        except Exception as e:
            rep["checks"]["runtime"] = "%s: %s" % (type(e).__name__, e)
            return False, rep
        rep["checks"]["length"] = len(full) == 400 and len(part) == 250
        vals = [v for v in full if v is not None]
        rep["checks"]["values"] = len(vals) >= 200 and all(isinstance(v, float) and math.isfinite(v) for v in vals)
        rep["checks"]["varies"] = len(set(round(v, 9) for v in vals)) > 1
        rep["checks"]["deterministic"] = full == again
        rep["checks"]["causal"] = all((a is None and b is None) or (a is not None and b is not None and abs(a - b) < 1e-9) for a, b in zip(full[:250], part))
        return all(rep["checks"].values()), rep

    def create(s, sid, name, desc, code, author, source="generated", confidence=0.3, goal="", meta=None):
        """مهارة جديدة: تنكتب ← تنفحص بالبيئة المعزولة ← تنختبر ← تنعتمد بس لو نجحت (وإلا تنحفظ كفاشلة مع السبب)."""
        ver = (s.st.val("SELECT MAX(version) FROM skills WHERE id=?", (sid,), 0) or 0) + 1
        ok, why = security.validate_code(code)
        s._insert(sid, ver, name, desc, goal or desc, "feature", meta or {}, code, source, confidence, author)
        if not ok:
            s._set_status(sid, ver, "failed", {"checks": {"static": why}})
            s.st.log("skill_failed", "مهارة %s v%d رفضها الفحص: %s" % (sid, ver, why), agent=author, ref=sid)
            return False, {"static": why}
        passed, rep = s.test(sid, ver)
        s._set_status(sid, ver, "approved" if passed else "failed", rep)
        s.st.log("skill_created" if passed else "skill_failed", "%s مهارة %s v%d (%s)" % ("✅ اعتمدت" if passed else "❌ فشلت", sid, ver, name),
                 agent=author, ref=sid, data=rep)
        return passed, rep

    def record_use(s, sid, useful):
        sk = s.get(sid)
        if not sk:
            return
        p = sk["perf"]
        p["n"] = p.get("n", 0) + 1
        p["useful"] = p.get("useful", 0) + (1 if useful else 0)
        s.st.exec("UPDATE skills SET perf=? WHERE id=? AND version=?", (jd(p), sid, sk["version"]))

    # ---------- منظومة المهارات (5.6): كشف التكرار وعديمة الفائدة ----------
    def redundancy(s, bars, thr=0.95, min_pts=200):
        """أزواج المؤشرات اللي تعطي نفس المعلومة تقريبًا (|ارتباط| ≥ thr على نفس الشموع). العدد مو مقياس ذكاء — التكرار يشتت البحث."""
        vals = {}
        for f in s.features():
            try:
                vals[f["id"]] = (f, s.compute(f["id"], bars, None))
            except Exception:
                continue
        ids = sorted(vals)
        out = []
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                xa, xb = vals[a][1], vals[b][1]
                pts = [(x, y) for x, y in zip(xa, xb) if x is not None and y is not None]
                if len(pts) < min_pts:
                    continue
                n = len(pts)
                ma = sum(p[0] for p in pts) / n
                mb_ = sum(p[1] for p in pts) / n
                va = sum((p[0] - ma) ** 2 for p in pts)
                vb = sum((p[1] - mb_) ** 2 for p in pts)
                if va <= 0 or vb <= 0:
                    continue
                r = sum((p[0] - ma) * (p[1] - mb_) for p in pts) / (va * vb) ** 0.5
                if abs(r) >= thr:
                    out.append({"a": a, "b": b, "r": round(r, 4), "src_a": vals[a][0]["source"], "src_b": vals[b][0]["source"]})
        return out

    def prune(s, bars, by="skill_creator", min_uses=30):
        """المولّدة المكررة لمؤشر موجود ← «merged» (ما تنحذف — تنحفظ مع السبب). المولّدة المستخدمة كثير بدون أي فائدة ← «retired».
        المهارات الأساسية (builtin) ما تنلمس."""
        done = {"merged": [], "retired": []}
        for p in s.redundancy(bars):
            gen = [x for x in (("a", p["src_a"]), ("b", p["src_b"])) if x[1] != "builtin"]
            if not gen:
                continue
            victim = p[gen[-1][0]]                     # لو الاثنين مولّدين: الأحدث بالترتيب الأبجدي
            keep = p["b" if victim == p["a"] else "a"]
            if victim in done["merged"]:
                continue
            sk = s.get(victim)
            if sk:
                s._set_status(victim, sk["version"], "merged", dict(sk["tests"], merged_into=keep, corr=p["r"]))
                s.st.log("skill_merged", "🔗 مهارة «%s» تعطي نفس معلومة «%s» (ارتباط %.2f) ← دمج (تبقى الأصلية)" % (victim, keep, p["r"]),
                         agent=by, ref=victim)
                done["merged"].append(victim)
        for f in s.features():
            if f["source"] == "builtin":
                continue
            pf = f["perf"]
            if pf.get("n", 0) >= min_uses and pf.get("useful", 0) == 0:
                s._set_status(f["id"], f["version"], "retired", dict(f["tests"], retired="%d استخدام بدون أي فائدة" % pf["n"]))
                s.st.log("skill_retired", "🏁 مهارة «%s» تقاعدت: %d استخدام وولا مرة طلعت فكرة واعدة" % (f["id"], pf["n"]), agent=by, ref=f["id"])
                done["retired"].append(f["id"])
        if done["merged"] or done["retired"]:
            s.cache.clear()
        return done

    def stats(s):
        return {"approved": s.st.val("SELECT COUNT(DISTINCT id) FROM skills WHERE status='approved'", (), 0),
                "generated": s.st.val("SELECT COUNT(DISTINCT id) FROM skills WHERE source!='builtin' AND status='approved'", (), 0),
                "failed": s.st.val("SELECT COUNT(*) FROM skills WHERE status='failed'", (), 0),
                "new_24h": s.st.val("SELECT COUNT(*) FROM skills WHERE source!='builtin' AND ts > ?", (time.time() - 86400,), 0)}


# ---------- قوالب توليد مهارات جديدة (بدون نموذج لغوي) ----------
SKILL_TEMPLATES = {
    "slope": ("ميل {name} خلال {n} شموع", "def feature(t, o, h, l, c):\n    x = {expr}\n    return [None if i < {n} or x[i] is None or x[i-{n}] is None else x[i] - x[i-{n}] for i in range(len(x))]\n"),
    "smooth": ("{name} منعّم (EMA {n})", "def feature(t, o, h, l, c):\n    x = {expr}\n    y = ema([v if v is not None else 0.0 for v in x], {n})\n    return [None if x[i] is None else y[i] for i in range(len(x))]\n"),
    "rank": ("ترتيب {name} بآخر {n} شمعة", "def feature(t, o, h, l, c):\n    x = {expr}\n    out = []\n    for i in range(len(x)):\n        w = [v for v in x[max(0, i-{n}+1):i+1] if v is not None]\n        out.append(None if len(w) < {n} // 2 or x[i] is None else sum(1 for v in w if v <= x[i]) / len(w))\n    return out\n"),
}
SANDBOX_EXPR = {  # مؤشرات متاحة داخل البيئة المعزولة
    "rsi": ("RSI", "rsi(c, 14)"), "close": ("الإغلاق", "list(c)"), "range": ("مدى الشمعة", "[h[i] - l[i] for i in range(len(c))]"),
    "body": ("جسم الشمعة", "[(c[i] - o[i]) / (h[i] - l[i]) if h[i] > l[i] else 0.0 for i in range(len(c))]"),
    "dev": ("انحراف السعر عن متوسطه", "[None if m is None else c[i] - m for i, m in enumerate(sma(c, 20))]"),
}


def template_code(tpl, base, n):
    nm, expr = SANDBOX_EXPR[base]
    title, code = SKILL_TEMPLATES[tpl]
    return title.format(name=nm, n=n), code.format(expr=expr, n=n)
