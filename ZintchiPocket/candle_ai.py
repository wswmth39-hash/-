# -*- coding: utf-8 -*-
"""
candle_ai — محرك قراءة الشموع اليابانية لـ Zintchi Pocket (مكتبات بايثون الأساسية فقط).

يقرأ الشموع مثل المتداول المحترف، بالترتيب نفسه:
  1) السياق: وين السعر؟ (ترند صاعد/نازل/عرضي، قريب من دعم أو مقاومة، تقلب عالي أو هادي)
  2) تشريح الشمعة: الجسم، الذيول، مكان الإغلاق داخل الشمعة، حجمها مقارنة بالعادة
  3) الأنماط: 46 نمطًا (الكلاسيكية + أنماط من مكتبة TA-Lib + أنماط حركة السعر مثل الكسر الكاذب)
  4) جودة النمط: النمط الانعكاسي ما له قيمة إلا بعد حركة معاكسة وعند مستوى، والاستمراري لازم يكون مع الترند
  5) التأكيد: هل الشمعة اللي بعد النمط أكدته؟
  6) ضغط المشترين/البايعين: من أماكن الإغلاق والذيول بآخر الشموع، ومن الشمعة الحالية اللي لسا تتكوّن
  7) توافق الأطر: 15ث و30ث و1د و5د، هل متفقة؟
  8) الاستنتاج: اتجاه + قوة + شرح عربي بالأسباب

الشمعة = [وقت، فتح، أعلى، أدنى، إغلاق].
كل نمط يرجع بالشكل (المفتاح، الاتجاه ±1، القوة 0..1). القوة هنا «أولية»، والبوت بعدين يتعلّم
نسبة نجاح كل نمط الحقيقية لكل إطار ولكل مدة صفقة ويعطيه وزنه الصح.
"""
import math

# ---------------- أسماء الأنماط ----------------
PATTERN_AR = {
    # انعكاسية بشمعة وحدة
    "hammer": "مطرقة", "hanging": "الرجل المشنوق", "shooting": "النجمة الساقطة", "inv_hammer": "المطرقة المقلوبة",
    "dragonfly": "دوجي اليعسوب", "gravestone": "دوجي شاهد القبر", "doji_low": "دوجي بالقاع", "doji_high": "دوجي بالقمة",
    "rej_low": "رفض القاع", "rej_high": "رفض القمة", "belt_bull": "الحزام الشرائي", "belt_bear": "الحزام البيعي",
    "climax_bot": "ذروة بيع (انفجار لتحت)", "climax_top": "ذروة شراء (انفجار لفوق)",
    # انعكاسية بشمعتين
    "bull_engulf": "ابتلاع شرائي", "bear_engulf": "ابتلاع بيعي", "piercing": "الاختراق", "dark_cloud": "الغيمة السوداء",
    "bull_harami": "هارامي شرائي", "bear_harami": "هارامي بيعي", "tweezer_bot": "قاع الملقط", "tweezer_top": "قمة الملقط",
    "counter_bull": "الهجوم المعاكس الشرائي", "counter_bear": "الهجوم المعاكس البيعي",
    "kicker_bull": "الركلة الشرائية", "kicker_bear": "الركلة البيعية",
    # انعكاسية بثلاث شموع
    "morning_star": "نجمة الصباح", "evening_star": "نجمة المساء",
    "three_in_up": "الثلاثة الداخلية الصاعدة", "three_in_dn": "الثلاثة الداخلية الهابطة",
    "three_out_up": "الثلاثة الخارجية الصاعدة", "three_out_dn": "الثلاثة الخارجية الهابطة",
    "stick_sandwich": "الساندويتش", "stick_sandwich_top": "الساندويتش المقلوب",
    "double_rej_low": "قاع مزدوج بالذيول", "double_rej_high": "قمة مزدوجة بالذيول",
    # استمرارية
    "soldiers": "الجنود الثلاثة", "crows": "الغربان الثلاثة", "bull_marubozu": "ماروبوزو شرائي", "bear_marubozu": "ماروبوزو بيعي",
    "inside_up": "كسر الشمعة الداخلية لفوق", "inside_dn": "كسر الشمعة الداخلية لتحت",
    "rising_three": "الطرق الثلاثة الصاعدة", "falling_three": "الطرق الثلاثة الهابطة",
    # حركة السعر
    "fake_up": "كسر كاذب لفوق (فخ مشترين)", "fake_dn": "كسر كاذب لتحت (فخ بايعين)",
}

# نوع كل نمط: R = انعكاسي (يحتاج حركة معاكسة قبله + مستوى)، C = استمراري (يحتاج ترند معه)
KIND = {k: "R" for k in PATTERN_AR}
for _k in ("soldiers", "crows", "bull_marubozu", "bear_marubozu", "inside_up", "inside_dn",
           "rising_three", "falling_three", "kicker_bull", "kicker_bear"):
    KIND[_k] = "C"

# شرح نفسية كل نمط (يدخل بالاستنتاج)
PSYCH = {
    "hammer": "البايعين نزّلوا السعر بقوة والمشترين رجّعوه — رفض واضح للأسعار المنخفضة",
    "shooting": "المشترين طلّعوا السعر والبايعين ردّوه — رفض واضح للأسعار العالية",
    "hanging": "ذيل سفلي طويل بعد صعود — أول علامة إن المشترين تعبوا",
    "inv_hammer": "محاولة شراء بعد نزول — تحتاج تأكيد",
    "bull_engulf": "شمعة خضراء ابتلعت الحمراء كاملة — المشترين أخذوا السيطرة",
    "bear_engulf": "شمعة حمراء ابتلعت الخضراء كاملة — البايعين أخذوا السيطرة",
    "piercing": "المشترين رجّعوا أكثر من نص الشمعة الحمراء",
    "dark_cloud": "البايعين نزّلوا أكثر من نص الشمعة الخضراء",
    "bull_harami": "الشمعة الحمراء الكبيرة انحبست — البيع فقد زخمه",
    "bear_harami": "الشمعة الخضراء الكبيرة انحبست — الشراء فقد زخمه",
    "morning_star": "نزول ← تردد ← صعود قوي: انعكاس من القاع",
    "evening_star": "صعود ← تردد ← نزول قوي: انعكاس من القمة",
    "three_in_up": "هارامي شرائي وتأكّد بإغلاق فوق الشمعة الأم",
    "three_in_dn": "هارامي بيعي وتأكّد بإغلاق تحت الشمعة الأم",
    "three_out_up": "ابتلاع شرائي وتأكّد بشمعة خضراء بعده",
    "three_out_dn": "ابتلاع بيعي وتأكّد بشمعة حمراء بعده",
    "soldiers": "ثلاث شموع خضراء قوية — المشترين مسيطرين",
    "crows": "ثلاث شموع حمراء قوية — البايعين مسيطرين",
    "bull_marubozu": "شمعة خضراء بدون ذيول — شراء كامل من الفتح للإغلاق",
    "bear_marubozu": "شمعة حمراء بدون ذيول — بيع كامل من الفتح للإغلاق",
    "tweezer_bot": "قاعين بنفس المستوى — المستوى صامد",
    "tweezer_top": "قمتين بنفس المستوى — المستوى صامد",
    "dragonfly": "السعر نزل ورجع لنفس الفتح — رفض القاع",
    "gravestone": "السعر طلع ورجع لنفس الفتح — رفض القمة",
    "fake_up": "السعر كسر القمة وأغلق تحتها — المشترين انحبسوا فوق",
    "fake_dn": "السعر كسر القاع وأغلق فوقه — البايعين انحبسوا تحت",
    "climax_bot": "شمعة حمراء ضخمة بعد نزول طويل — غالبًا آخر البيع",
    "climax_top": "شمعة خضراء ضخمة بعد صعود طويل — غالبًا آخر الشراء",
    "double_rej_low": "ذيلين سفليين على نفس المستوى — دعم يرفض النزول",
    "double_rej_high": "ذيلين علويين على نفس المستوى — مقاومة ترفض الصعود",
    "kicker_bull": "انقلاب مفاجئ وقوي لصالح المشترين",
    "kicker_bear": "انقلاب مفاجئ وقوي لصالح البايعين",
    "rising_three": "استراحة قصيرة داخل ترند صاعد ثم استكمال",
    "falling_three": "استراحة قصيرة داخل ترند نازل ثم استكمال",
    "counter_bull": "الشمعة الخضراء رجعت لنفس إغلاق الحمراء — البيع توقف",
    "counter_bear": "الشمعة الحمراء رجعت لنفس إغلاق الخضراء — الشراء توقف",
    "belt_bull": "فتحت عند القاع وطلعت بقوة",
    "belt_bear": "فتحت عند القمة ونزلت بقوة",
    "stick_sandwich": "إغلاقين على نفس القاع — دعم قوي",
    "stick_sandwich_top": "إغلاقين على نفس القمة — مقاومة قوية",
}

TF_AR = {5: "5ث", 15: "15ث", 30: "30ث", 60: "1د", 300: "5د"}
TF_W = {15: 0.7, 30: 0.9, 60: 1.0, 300: 0.8}


def pat_name(k):
    """اسم عربي للنمط (يدعم اللاحقة _ok = نمط مؤكَّد)."""
    if k.endswith("_ok"):
        return PATTERN_AR.get(k[:-3], k[:-3]) + " ✓مؤكد"
    return PATTERN_AR.get(k, k)


def _clamp(v, a=-1.0, b=1.0):
    return a if v < a else b if v > b else v


def _mean(x):
    return sum(x) / len(x) if x else 0.0


def parts(c):
    """(الجسم بإشارته، المدى، الذيل العلوي، الذيل السفلي)."""
    o, h, l, cl = c[1], c[2], c[3], c[4]
    return cl - o, h - l, h - max(o, cl), min(o, cl) - l


def atr(cs, n=14):
    rs = [c[2] - c[3] for c in cs[-n:]]
    a = _mean(rs)
    if a <= 0 and cs:
        a = abs(cs[-1][4]) * 1e-5 or 1e-9
    return a or 1e-9


def ema(x, n):
    if not x:
        return 0.0
    k, e = 2.0 / (n + 1), x[0]
    for v in x[1:]:
        e += k * (v - e)
    return e


def swings(cs, k=2):
    hs, ls = [], []
    for i in range(k, len(cs) - k):
        h, l = cs[i][2], cs[i][3]
        if all(h >= cs[j][2] for j in range(i - k, i + k + 1)):
            hs.append((i, h))
        if all(l <= cs[j][3] for j in range(i - k, i + k + 1)):
            ls.append((i, l))
    return hs, ls


# ---------------- 1) السياق ----------------
def context(cs):
    """وين السعر: الترند، مكانه بالمدى، قربه من الدعم/المقاومة، التقلب."""
    a = atr(cs[:-1] if len(cs) > 15 else cs)
    last = cs[-1]
    closes = [c[4] for c in cs]
    prior = (cs[-2][4] - cs[-7][4]) / a if len(cs) >= 8 else 0.0     # الحركة قبل آخر شمعة
    e_fast, e_slow = ema(closes[-30:], 8), ema(closes[-40:], 21)
    slope = (ema(closes[-30:], 21) - ema(closes[-34:-4], 21)) / a if len(closes) >= 34 else 0.0
    trend = _clamp(math.tanh((e_fast - e_slow) / a + slope * 0.5))
    look = cs[-20:]
    hi, lo = max(c[2] for c in look), min(c[3] for c in look)
    loc = (last[4] - lo) / (hi - lo) if hi > lo else 0.5
    hs, ls = swings(cs[:-1][-60:], 2)
    p = last[4]
    sup = max([v for _, v in ls if v <= p + 0.1 * a], default=None)
    res = min([v for _, v in hs if v >= p - 0.1 * a], default=None)
    d_sup = (p - sup) / a if sup is not None else 9.0
    d_res = (res - p) / a if res is not None else 9.0
    long_a = atr(cs[:-1], 50) if len(cs) > 30 else a
    vol_ratio = a / long_a if long_a > 0 else 1.0
    return {"atr": a, "prior": prior, "trend": trend, "loc": loc, "sup": sup, "res": res,
            "d_sup": d_sup, "d_res": d_res, "near_sup": d_sup < 0.8 or loc < 0.2, "near_res": d_res < 0.8 or loc > 0.8,
            "down": prior < -0.6 or loc < 0.3, "up": prior > 0.6 or loc > 0.7, "vol_ratio": vol_ratio,
            "hs": hs, "ls": ls}


# ---------------- 2) تشريح الشمعة ----------------
def anatomy(c, a):
    """أرقام تصف الشمعة: الجسم/المدى، الذيول/المدى، مكان الإغلاق (−1 عند القاع، +1 عند القمة)، الحجم/ATR."""
    b, r, u, w = parts(c)
    if r <= 0:
        return {"body": 0.0, "uw": 0.0, "lw": 0.0, "clv": 0.0, "size": 0.0}
    return {"body": b / r, "uw": u / r, "lw": w / r, "clv": ((c[4] - c[3]) - (c[2] - c[4])) / r,
            "size": min(r / a, 4.0)}


def shape_word(c, a):
    """وصف عربي سريع لشكل الشمعة."""
    b, r, u, w = parts(c)
    if r <= 0:
        return "شمعة بدون حركة"
    col = "خضراء" if b > 0 else "حمراء" if b < 0 else "محايدة"
    size = "ضخمة" if r > 1.8 * a else "كبيرة" if r > 1.1 * a else "صغيرة" if r < 0.5 * a else "عادية"
    if abs(b) <= 0.1 * r:
        return "دوجي %s (تردد)" % size
    if w >= 0.55 * r:
        return "%s %s بذيل سفلي طويل (رفض للنزول)" % (col, size)
    if u >= 0.55 * r:
        return "%s %s بذيل علوي طويل (رفض للصعود)" % (col, size)
    if abs(b) >= 0.85 * r:
        return "%s %s بجسم كامل (سيطرة)" % (col, size)
    return "%s %s" % (col, size)


# ---------------- 3) الأنماط ----------------
def detect(cs, ctx=None):
    """كل الأنماط عند آخر شمعة مقفلة. يرجع [(المفتاح، الاتجاه، القوة الأولية)]."""
    if len(cs) < 8:
        return []
    ctx = ctx or context(cs)
    a = ctx["atr"]
    c1, c2, c3 = cs[-1], cs[-2], cs[-3]
    b1, r1, u1, w1 = parts(c1)
    b2, r2, u2, w2 = parts(c2)
    b3, r3, u3, w3 = parts(c3)
    if r1 <= 0:
        return []
    down_ctx, up_ctx, loc = ctx["down"], ctx["up"], ctx["loc"]
    out = []
    ab1, ab2, ab3 = abs(b1), abs(b2), abs(b3)

    # ---- شمعة وحدة ----
    if r1 >= 0.6 * a:
        if w1 >= 2 * ab1 and u1 <= 0.3 * r1:
            out.append(("hammer", 1, 0.8) if down_ctx else ("hanging", -1, 0.4) if up_ctx else ("rej_low", 1, 0.4))
        if u1 >= 2 * ab1 and w1 <= 0.3 * r1:
            out.append(("shooting", -1, 0.8) if up_ctx else ("inv_hammer", 1, 0.4) if down_ctx else ("rej_high", -1, 0.4))
    if ab1 <= 0.1 * r1 and r1 > 0.3 * a:
        if w1 > 0.65 * r1:
            out.append(("dragonfly", 1, 0.6))
        elif u1 > 0.65 * r1:
            out.append(("gravestone", -1, 0.6))
        elif loc < 0.25:
            out.append(("doji_low", 1, 0.4))
        elif loc > 0.75:
            out.append(("doji_high", -1, 0.4))
    if ab1 >= 0.9 * r1 and ab1 > 1.0 * a:
        out.append(("bull_marubozu", 1, 0.6) if b1 > 0 else ("bear_marubozu", -1, 0.6))
    if b1 > 0.7 * r1 and w1 <= 0.05 * r1 and r1 > a and down_ctx:
        out.append(("belt_bull", 1, 0.55))
    if b1 < -0.7 * r1 and u1 <= 0.05 * r1 and r1 > a and up_ctx:
        out.append(("belt_bear", -1, 0.55))
    if r1 > 2.2 * a and ab1 > 0.6 * r1:          # ذروة: شمعة ضخمة بعد حركة طويلة بنفس الاتجاه
        if b1 < 0 and ctx["prior"] < -1.5:
            out.append(("climax_bot", 1, 0.5))
        elif b1 > 0 and ctx["prior"] > 1.5:
            out.append(("climax_top", -1, 0.5))

    # ---- شمعتين ----
    if b2 < 0 < b1 and c1[1] <= c2[4] + 0.05 * a and c1[4] >= c2[1] and ab1 > ab2:
        out.append(("bull_engulf", 1, 0.9 if down_ctx else 0.6))
    if b2 > 0 > b1 and c1[1] >= c2[4] - 0.05 * a and c1[4] <= c2[1] and ab1 > ab2:
        out.append(("bear_engulf", -1, 0.9 if up_ctx else 0.6))
    if b2 < -0.6 * a and b1 > 0 and c1[1] <= c2[4] + 0.05 * a and c2[4] + ab2 / 2 < c1[4] < c2[1]:
        out.append(("piercing", 1, 0.7))
    if b2 > 0.6 * a and b1 < 0 and c1[1] >= c2[4] - 0.05 * a and c2[1] < c1[4] < c2[4] - ab2 / 2:
        out.append(("dark_cloud", -1, 0.7))
    if ab2 > 0.8 * a and ab1 < 0.5 * ab2 and min(c2[1], c2[4]) <= min(c1[1], c1[4]) and max(c1[1], c1[4]) <= max(c2[1], c2[4]):
        out.append(("bull_harami", 1, 0.5) if b2 < 0 else ("bear_harami", -1, 0.5))
    if abs(c1[3] - c2[3]) <= 0.1 * a and b2 < 0 < b1 and loc < 0.35:
        out.append(("tweezer_bot", 1, 0.7))
    if abs(c1[2] - c2[2]) <= 0.1 * a and b2 > 0 > b1 and loc > 0.65:
        out.append(("tweezer_top", -1, 0.7))
    if b2 < -0.8 * a and b1 > 0.8 * a and abs(c1[4] - c2[4]) <= 0.1 * a:
        out.append(("counter_bull", 1, 0.5))
    if b2 > 0.8 * a and b1 < -0.8 * a and abs(c1[4] - c2[4]) <= 0.1 * a:
        out.append(("counter_bear", -1, 0.5))
    if b2 < -0.6 * a and b1 > 0.9 * a and c1[1] >= c2[1] - 0.05 * a and w1 < 0.15 * r1:
        out.append(("kicker_bull", 1, 0.75))
    if b2 > 0.6 * a and b1 < -0.9 * a and c1[1] <= c2[1] + 0.05 * a and u1 < 0.15 * r1:
        out.append(("kicker_bear", -1, 0.75))

    # ---- ثلاث شموع ----
    if b3 < -0.6 * a and ab2 < 0.3 * a and b1 > 0.5 * a and c1[4] > c3[4] + ab3 / 2:
        out.append(("morning_star", 1, 0.9))
    if b3 > 0.6 * a and ab2 < 0.3 * a and b1 < -0.5 * a and c1[4] < c3[4] - ab3 / 2:
        out.append(("evening_star", -1, 0.9))
    if b3 < -0.8 * a and 0 < b2 < 0.5 * ab3 and min(c2[1], c2[4]) >= c3[4] and max(c2[1], c2[4]) <= c3[1] and b1 > 0 and c1[4] > c3[1]:
        out.append(("three_in_up", 1, 0.8))
    if b3 > 0.8 * a and -0.5 * ab3 < b2 < 0 and max(c2[1], c2[4]) <= c3[4] and min(c2[1], c2[4]) >= c3[1] and b1 < 0 and c1[4] < c3[1]:
        out.append(("three_in_dn", -1, 0.8))
    if b3 < 0 < b2 and c2[1] <= c3[4] and c2[4] >= c3[1] and ab2 > ab3 and b1 > 0 and c1[4] > c2[4]:
        out.append(("three_out_up", 1, 0.8))
    if b3 > 0 > b2 and c2[1] >= c3[4] and c2[4] <= c3[1] and ab2 > ab3 and b1 < 0 and c1[4] < c2[4]:
        out.append(("three_out_dn", -1, 0.8))
    if all(parts(c)[0] > 0.4 * a for c in (c1, c2, c3)) and c1[4] > c2[4] > c3[4] and u1 < 0.3 * r1:
        out.append(("soldiers", 1, 0.7))
    if all(parts(c)[0] < -0.4 * a for c in (c1, c2, c3)) and c1[4] < c2[4] < c3[4] and w1 < 0.3 * r1:
        out.append(("crows", -1, 0.7))
    if b3 < 0 < b2 and b1 < 0 and abs(c1[4] - c3[4]) <= 0.1 * a and loc < 0.4:
        out.append(("stick_sandwich", 1, 0.5))
    if b3 > 0 > b2 and b1 > 0 and abs(c1[4] - c3[4]) <= 0.1 * a and loc > 0.6:
        out.append(("stick_sandwich_top", -1, 0.5))
    if c2[2] <= c3[2] and c2[3] >= c3[3]:
        if c1[4] > c2[2]:
            out.append(("inside_up", 1, 0.6))
        elif c1[4] < c2[3]:
            out.append(("inside_dn", -1, 0.6))

    # ---- خمس شموع: الطرق الثلاثة ----
    if len(cs) >= 6:
        c5 = cs[-5]
        b5 = parts(c5)[0]
        mids = cs[-4:-1]
        if b5 > 0.8 * a and b1 > 0.8 * a and c1[4] > c5[4] and all(abs(parts(m)[0]) < 0.6 * b5 and m[3] >= c5[3] and m[2] <= c5[2] for m in mids) \
                and mids[-1][4] < mids[0][1] + 0.1 * a:
            out.append(("rising_three", 1, 0.7))
        if b5 < -0.8 * a and b1 < -0.8 * a and c1[4] < c5[4] and all(abs(parts(m)[0]) < 0.6 * abs(b5) and m[3] >= c5[3] and m[2] <= c5[2] for m in mids) \
                and mids[-1][4] > mids[0][1] - 0.1 * a:
            out.append(("falling_three", -1, 0.7))

    # ---- حركة السعر: الكسر الكاذب ورفض المستوى المزدوج ----
    hs, ls = ctx["hs"], ctx["ls"]
    if hs:
        lvl = hs[-1][1]
        if c1[2] > lvl + 0.05 * a and c1[4] < lvl and u1 > 0.4 * r1:
            out.append(("fake_up", -1, 0.75))
    if ls:
        lvl = ls[-1][1]
        if c1[3] < lvl - 0.05 * a and c1[4] > lvl and w1 > 0.4 * r1:
            out.append(("fake_dn", 1, 0.75))
    recent = cs[-6:-1]
    if w1 > 0.45 * r1 and r1 > 0.5 * a:
        for c in recent:
            bb, rr, uu, ww = parts(c)
            if rr > 0 and ww > 0.45 * rr and abs(c[3] - c1[3]) <= 0.12 * a and loc < 0.4:
                out.append(("double_rej_low", 1, 0.6))
                break
    if u1 > 0.45 * r1 and r1 > 0.5 * a:
        for c in recent:
            bb, rr, uu, ww = parts(c)
            if rr > 0 and uu > 0.45 * rr and abs(c[2] - c1[2]) <= 0.12 * a and loc > 0.6:
                out.append(("double_rej_high", -1, 0.6))
                break
    return out


# ---------------- 4) جودة النمط حسب مكانه ----------------
def grade(k, d, ctx):
    """0..1: النمط الانعكاسي قوي بعد حركة معاكسة وعند مستوى، والاستمراري قوي مع الترند."""
    tr = ctx["trend"]
    if KIND.get(k, "R") == "R":
        q = 0.35
        if (d > 0 and ctx["down"]) or (d < 0 and ctx["up"]):
            q += 0.3
        if (d > 0 and ctx["near_sup"]) or (d < 0 and ctx["near_res"]):
            q += 0.35
    else:
        q = 0.4 + 0.35 * max(0.0, tr * d)
        if (d > 0 and ctx["d_res"] < 0.5) or (d < 0 and ctx["d_sup"] < 0.5):
            q -= 0.25                       # استمراري يصطدم بمستوى قريب
        else:
            q += 0.15
    if ctx["vol_ratio"] > 2.5:
        q -= 0.15                           # تقلب مجنون = الأنماط أقل موثوقية
    return _clamp(q, 0.0, 1.0)


def confirmed(cs):
    """أنماط الشمعة اللي قبل الأخيرة اللي أكدتها الشمعة الأخيرة: [(المفتاح_ok، الاتجاه، القوة، جودة المكان)]."""
    if len(cs) < 9:
        return []
    prev = cs[:-1]
    ctx = context(prev)
    c_pat, c_new = prev[-1], cs[-1]
    mid = (c_pat[2] + c_pat[3]) / 2
    out = []
    for k, d, w in detect(prev, ctx):
        ok = (d > 0 and c_new[4] > max(mid, c_pat[4]) and c_new[4] > c_new[1]) or \
             (d < 0 and c_new[4] < min(mid, c_pat[4]) and c_new[4] < c_new[1])
        if ok:
            q = grade(k, d, ctx)
            out.append((k + "_ok", d, min(1.0, w * (0.6 + q)), q))
    return out


# ---------------- 6) ضغط المشترين والبايعين ----------------
def pressure(cs, a, n=8):
    """−1..+1: من أماكن الإغلاق والذيول بآخر n شموع (الأحدث أثقل)."""
    seg = cs[-n:]
    num = den = 0.0
    for i, c in enumerate(seg):
        an = anatomy(c, a)
        w = (i + 1) * (0.5 + min(an["size"], 2.0))
        num += w * (0.6 * an["clv"] + 0.4 * an["body"] + 0.3 * (an["lw"] - an["uw"]))
        den += w
    return _clamp(num / den if den else 0.0)


def live_pressure(c, a, tf, now):
    """الشمعة اللي لسا تتكون: وين السعر داخلها الحين، وكم باقي على إغلاقها."""
    if not c:
        return 0.0, 0.0
    c = c[-1]
    b, r, u, w = parts(c)
    elapsed = max(0.0, min(1.0, (now - c[0]) / float(tf)))
    if r <= 0:
        return 0.0, elapsed
    v = _clamp((b / a) * 0.6 + ((c[4] - c[3]) - (c[2] - c[4])) / r * 0.4)
    return v * (0.4 + 0.6 * elapsed), elapsed


# ---------------- قراءة إطار واحد ----------------
def read_tf(cs, tf):
    """قراءة كاملة لإطار واحد: السياق، الأنماط بجودتها، التأكيد، الضغط، تشريح آخر شمعتين."""
    if len(cs) < 12:
        return None
    ctx = context(cs)
    a = ctx["atr"]
    pats = []
    for k, d, w in detect(cs, ctx):
        q = grade(k, d, ctx)
        pats.append((k, d, round(min(1.0, w * (0.5 + q)), 3), q))
    for k, d, w, q in confirmed(cs):
        pats.append((k, d, round(w, 3), q))
    pr = pressure(cs, a)
    an1, an2 = anatomy(cs[-1], a), anatomy(cs[-2], a)
    pat_score = sum(d * w for k, d, w, q in pats)
    score = _clamp(math.tanh(pat_score / 1.2) * 0.65 + pr * 0.35)
    return {"tf": tf, "ctx": ctx, "patterns": pats, "pressure": pr, "a1": an1, "a2": an2,
            "score": score, "shape": shape_word(cs[-1], a)}


def trend_word(t):
    return "صاعد قوي" if t > 0.6 else "صاعد" if t > 0.2 else "نازل قوي" if t < -0.6 else "نازل" if t < -0.2 else "عرضي"


# ---------------- 7 + 8) توافق الأطر والاستنتاج ----------------
def read_all(cs_by_tf, live_by_tf=None, now=None):
    """القراءة الشاملة: كل الأطر ← توافق ← اتجاه وقوة ← ميزات للتعلّم ← شرح عربي بالأسباب."""
    reads = {}
    for tf in (15, 30, 60, 300):
        cs = cs_by_tf.get(tf) or []
        r = read_tf(cs[-80:], tf) if len(cs) >= 12 else None
        if r:
            reads[tf] = r
    feats, patterns = {}, []
    if not reads:
        return {"score": 0.0, "confluence": 0.0, "feats": feats, "patterns": patterns, "story": [], "reads": reads,
                "verdict": "بيانات الشموع ما تكفي"}
    tot = wsum = 0.0
    for tf, r in reads.items():
        w = TF_W[tf]
        tot += r["score"] * w
        wsum += w
        feats["cs%d" % tf] = r["score"]
        feats["cp%d" % tf] = r["pressure"]
        for k, d, s, q in r["patterns"]:
            patterns.append((k, tf, d, s))
    for tf in (15, 60):
        r = reads.get(tf)
        if r:
            a1 = r["a1"]
            feats["ab%d" % tf] = a1["body"]
            feats["aclv%d" % tf] = a1["clv"]
            feats["awk%d" % tf] = a1["lw"] - a1["uw"]
            feats["asz%d" % tf] = (a1["size"] - 1.0) * (1 if a1["body"] >= 0 else -1) / 2.0
            feats["loc%d" % tf] = r["ctx"]["loc"] * 2 - 1
    score = tot / wsum if wsum else 0.0
    signs = [1 if r["score"] > 0.1 else -1 if r["score"] < -0.1 else 0 for r in reads.values()]
    main = 1 if score > 0 else -1
    agree = sum(1 for s in signs if s == main)
    against = sum(1 for s in signs if s == -main)
    confluence = (agree - against) / float(len(signs))
    feats["cconf"] = confluence * main
    lp = 0.0
    if live_by_tf and now is not None:
        for tf in (15, 60):
            r = reads.get(tf)
            if r and live_by_tf.get(tf):
                v, el = live_pressure(live_by_tf[tf], r["ctx"]["atr"], tf, now)
                feats["lp%d" % tf] = v
                lp += v * (0.4 if tf == 15 else 0.6)
    final = _clamp(score * (0.75 + 0.25 * abs(confluence)) + lp * 0.15)
    story = narrate(reads, final, confluence, agree, len(signs), lp)
    if abs(final) < 0.15:
        verdict = "الشموع ما تعطي اتجاه واضح"
    else:
        verdict = "%s · قوة %d%% · توافق الأطر %d/%d" % ("ميل للصعود ▲" if final > 0 else "ميل للنزول ▼",
                                                          round(abs(final) * 100), agree, len(signs))
    return {"score": final, "confluence": confluence, "feats": feats, "patterns": patterns, "story": story,
            "reads": reads, "verdict": verdict, "live": lp}


def narrate(reads, final, confluence, agree, n, lp):
    """الاستنتاج المكتوب: سياق ← شمعة ← نمط ← تأكيد ← ضغط ← توافق ← خلاصة."""
    L = []
    big = reads.get(60) or reads.get(300) or reads.get(30) or next(iter(reads.values()))
    ctx = big["ctx"]
    where = "عند دعم" if ctx["near_sup"] else "عند مقاومة" if ctx["near_res"] else "بنص المدى"
    L.append("السياق (%s): الترند %s، والسعر %s." % (TF_AR[big["tf"]], trend_word(ctx["trend"]), where))
    small = reads.get(15) or reads.get(30) or big
    L.append("آخر شمعة (%s): %s." % (TF_AR[small["tf"]], small["shape"]))
    best = []
    for tf, r in reads.items():
        for k, d, s, q in r["patterns"]:
            best.append((s, k, d, tf, q))
    best.sort(reverse=True)
    for s, k, d, tf, q in best[:2]:
        base = k[:-3] if k.endswith("_ok") else k
        why = PSYCH.get(base, "")
        qual = "مكانه ممتاز" if q >= 0.75 else "مكانه مقبول" if q >= 0.5 else "مكانه ضعيف (يحتاج حذر)"
        L.append("النمط: %s على %s — %s%s." % (pat_name(k), TF_AR[tf], (why + "، ") if why else "", qual))
    if not best:
        L.append("ما فيه نمط شموع واضح الحين.")
    pr = small["pressure"]
    L.append("ضغط الشموع: %s (%+.2f)." % ("المشترين أقوى" if pr > 0.15 else "البايعين أقوى" if pr < -0.15 else "متوازن", pr))
    if abs(lp) > 0.1:
        L.append("الشمعة الحالية: %s." % ("تدفع لفوق" if lp > 0 else "تدفع لتحت"))
    L.append("توافق الأطر: %d من %d %s." % (agree, n, "✓ متفقة" if confluence > 0.4 else "⚠️ مختلفة" if confluence < 0.1 else "شبه متفقة"))
    if abs(final) < 0.15:
        L.append("الخلاصة: ما فيه أفضلية واضحة من الشموع — الأفضل الانتظار.")
    else:
        L.append("الخلاصة: الشموع تميل %s بقوة %d%%." % ("للصعود" if final > 0 else "للنزول", round(abs(final) * 100)))
    return L
