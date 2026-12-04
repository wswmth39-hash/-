# -*- coding: utf-8 -*-
"""🔗 ZINTCHI CAUSAL INTELLIGENCE — يفرّق بين «X يرافق Y» و«X ممكن يسبب Y» بالبيانات المتاحة، ويقول حدود استنتاجه.

لكل علاقة X ← Y (مع متغيرات مشتركة محتملة Z):
  1) الأثر الخام: الفرق بمتوسط Y بين X عالي ومنخفض + إحصائية t.
  2) الأثر المعدّل: نفس الفرق **داخل طبقات Z** (تقسيم طبقي)، ومتوسط موزون ← لو اختفى = الارتباط جاي من Z (عامل مشترك).
  3) اختبار وهمي (placebo): نخلط X داخل كل طبقة 200 مرة ← هل الأثر المعدّل أكبر من الصدفة؟ (p بالتبديل)
  4) الجرعة والاستجابة: Y يتغيّر بانتظام مع درجات X؟ (ارتباط رتبي بين خُمس X ومتوسط Y)
  5) الثبات عبر الزمن: نفس إشارة الأثر بالنصف الأول والثاني؟
  6) الاتجاه الزمني: X محسوب قبل Y (مسؤولية من يجهّز البيانات — ونسجّله)، ونفحص العكس (Y السابق ← X).
الدرجة: none / confounded (ارتباط يفسّره عامل مشترك) / associational (ارتباط باقي بس فشل فحص) / causal_candidate (اجتاز كل الفحوص).
**ما فيه درجة «سبب مثبت»**: عوامل مشتركة ما انقاست ممكن تفسّر أي نتيجة رصدية — هذا ينكتب مع كل نتيجة."""
import math
import random
import statistics

LIMITS = ("بيانات رصدية: عوامل مشتركة غير مقاسة ممكن تفسّر النتيجة", "التقسيم الطبقي يتحكم بالمتغيرات المحددة بس",
          "الاتجاه الزمني يعتمد على إن X انحسب قبل Y")


def _qbins(v, k):
    s = sorted(x for x in v if x is not None)
    if not s:
        return lambda x: 0
    cuts = [s[int(len(s) * i / k)] for i in range(1, k)]
    return lambda x: sum(1 for c in cuts if x >= c)


def _diff(rows):
    """rows: [(x_bin 0/1, y)] ← (فرق المتوسطين، الخطأ المعياري، n1، n0)."""
    a = [y for b, y in rows if b]
    z = [y for b, y in rows if not b]
    if len(a) < 5 or len(z) < 5:
        return None
    va, vz = statistics.pvariance(a), statistics.pvariance(z)
    return statistics.mean(a) - statistics.mean(z), math.sqrt(va / len(a) + vz / len(z)) or 1e-12, len(a), len(z)


def _adjusted(xb, y, strata):
    """متوسط موزون للفرق داخل الطبقات (وزن = 1/التباين)."""
    by = {}
    for b, yy, st in zip(xb, y, strata):
        by.setdefault(st, []).append((b, yy))
    num = den = 0.0
    for rows in by.values():
        d = _diff(rows)
        if d:
            w = 1.0 / (d[1] ** 2)
            num += w * d[0]
            den += w
    if not den:
        return None, None
    return num / den, math.sqrt(1.0 / den)


def _spearman(a, b):
    ra = {v: i for i, v in enumerate(sorted(a))}
    rb = {v: i for i, v in enumerate(sorted(b))}
    x, y = [ra[v] for v in a], [rb[v] for v in b]
    n = len(x)
    if n < 3:
        return 0.0
    mx, my = sum(x) / n, sum(y) / n
    num = sum((p - mx) * (q - my) for p, q in zip(x, y))
    den = math.sqrt(sum((p - mx) ** 2 for p in x) * sum((q - my) ** 2 for q in y)) or 1.0
    return num / den


def corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    num = sum((p - ma) * (q - mb) for p, q in zip(a, b))
    den = math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b)) or 1.0
    return num / den


def analyze(data, x, y, confounders=(), n_bins=4, perms=200, seed=7, t_sig=2.5):
    """data: قائمة dict مرتبة زمنيًا. يرجع تقرير كامل مع الدرجة والحدود."""
    rows = [d for d in data if d.get(x) is not None and d.get(y) is not None and all(d.get(z) is not None for z in confounders)]
    n = len(rows)
    if n < 200:
        return {"x": x, "y": y, "n": n, "grade": "insufficient", "why": "عينة صغيرة (%d < 200)" % n, "limits": LIMITS}
    X = [r[x] for r in rows]
    Y = [r[y] for r in rows]
    med = statistics.median(X)
    xb = [1 if v > med else 0 for v in X]
    raw = _diff(list(zip(xb, Y)))
    raw_t = raw[0] / raw[1]
    zb = [_qbins([r[z] for r in rows], n_bins) for z in confounders]
    strata = [tuple(f(r[z]) for f, z in zip(zb, confounders)) for r in rows]
    adj, adj_se = _adjusted(xb, Y, strata) if confounders else (raw[0], raw[1])
    adj_t = adj / adj_se if adj is not None else 0.0
    # placebo: خلط X داخل كل طبقة
    rng = random.Random(seed)
    idx = {}
    for i, st in enumerate(strata):
        idx.setdefault(st, []).append(i)
    beat = 0
    for _ in range(perms):
        xp = list(xb)
        for ii in idx.values():
            vals = [xb[i] for i in ii]
            rng.shuffle(vals)
            for i, v in zip(ii, vals):
                xp[i] = v
        e, _se = _adjusted(xp, Y, strata)
        if e is not None and abs(e) >= abs(adj or 0):
            beat += 1
    p_perm = (beat + 1.0) / (perms + 1.0)
    # الجرعة والاستجابة
    qf = _qbins(X, 5)
    byq = {}
    for v, yy in zip(X, Y):
        byq.setdefault(qf(v), []).append(yy)
    qs = sorted(byq)
    dose = _spearman(qs, [statistics.mean(byq[q]) for q in qs]) if len(qs) >= 3 else 0.0
    # الثبات عبر الزمن
    h = n // 2
    halves = []
    for part in (slice(0, h), slice(h, n)):
        e, _ = _adjusted(xb[part], Y[part], strata[part]) if confounders else (_diff(list(zip(xb[part], Y[part]))) or (None,))[:2]
        halves.append(e)
    stable = all(e is not None for e in halves) and (halves[0] > 0) == (halves[1] > 0) == ((adj or 0) > 0)
    # الاتجاه المعاكس: Y السابق يتنبأ بـ X الحالي؟
    rev = corr(Y[:-1], X[1:]) if n > 3 else 0.0
    att = 1 - abs(adj or 0) / abs(raw[0]) if raw[0] else 0.0
    if abs(raw_t) < t_sig and abs(adj_t) < t_sig:
        grade, why = "none", "ما فيه ارتباط واضح (t=%.1f)" % raw_t
    elif confounders and abs(adj_t) < t_sig:
        grade, why = "confounded", "الارتباط الخام (t=%.1f) يختفي بعد التحكم بـ %s (t=%.1f، انخفض %.0f%%) ← عامل مشترك" % (
            raw_t, "، ".join(confounders), adj_t, 100 * att)
    elif p_perm < 0.01 and stable and abs(dose) >= 0.8:
        grade, why = "causal_candidate", "باقي بعد التحكم (t=%.1f)، يتفوق على الخلط الوهمي (p=%.3f)، ثابت زمنيًا، وجرعة/استجابة منتظمة (%.2f)" % (
            adj_t, p_perm, dose)
    else:
        fails = [w for w, c in (("الخلط الوهمي p=%.3f" % p_perm, p_perm >= 0.01), ("غير ثابت زمنيًا", not stable),
                                ("الجرعة/الاستجابة %.2f" % dose, abs(dose) < 0.8)) if c]
        grade, why = "associational", "ارتباط باقي بعد التحكم بس فشل: " + "، ".join(fails)
    return {"x": x, "y": y, "n": n, "confounders": list(confounders), "raw": round(raw[0], 5), "raw_t": round(raw_t, 2),
            "adjusted": round(adj or 0, 5), "adj_t": round(adj_t, 2), "attenuation": round(att, 3), "p_placebo": round(p_perm, 4),
            "dose": round(dose, 3), "halves": [round(e, 5) if e is not None else None for e in halves], "stable": stable,
            "reverse_corr": round(rev, 3), "grade": grade, "why": why, "limits": LIMITS}


def graph(data, variables, y, **kw):
    """رسم سببي مبسّط: لكل متغير ← Y، والباقين متغيرات مشتركة. الحواف بدرجتها (ما فيه حافة «مثبتة»)."""
    edges = []
    for v in variables:
        others = [o for o in variables if o != v]
        r = analyze(data, v, y, others, **kw)
        edges.append({"from": v, "to": y, "grade": r["grade"], "adj_t": r.get("adj_t"), "why": r["why"]})
    return {"y": y, "edges": edges, "limits": LIMITS}


def synth(n=4000, seed=1):
    """بيانات اختبار حقيقتها معروفة: vol يسبب y، وx_conf يرافق vol (بدون أثر على y)، وx_true يسبب y فعلًا، وnoise ما له علاقة."""
    r = random.Random(seed)
    out = []
    for _ in range(n):
        vol = r.random()
        x_conf = vol + r.gauss(0, 0.15)
        x_true = r.random()
        y = 0.8 * vol + 0.5 * x_true + r.gauss(0, 0.5)
        out.append({"vol": vol, "x_conf": x_conf, "x_true": x_true, "noise": r.random(), "y": y})
    return out


def market_rows(ds, skills, features, tf=60, h=60, period=None):
    """صفوف من بيانات سوق: قيم المؤشرات عند إغلاق الشمعة (الماضي بس) + y = عائد بعد h ثانية (المستقبل) + التقلب والساعة كمتغيرات مشتركة."""
    t, o, hi, lo, c = ds.candles(tf)
    vals = {f: skills.compute(f, (t, o, hi, lo, c), None, key=(ds.key, tf, len(t))) for f in list(features) + ["atr_rank"]}
    lo_t, hi_t = period or (t[0] if t else 0, ds.t_end)
    out = []
    for i in range(len(t)):
        tc = t[i] + tf
        if tc < lo_t or tc + h + 10 > hi_t:
            continue
        p0 = ds.price_at(tc)
        p1 = ds.price_at(tc + h)
        if not p0 or not p1:
            continue
        row = {f: vals[f][i] for f in vals}
        row["hour"] = (int(tc) // 3600) % 24
        row["ret"] = (p1 / p0 - 1) * 1e4
        out.append(row)
    return out
