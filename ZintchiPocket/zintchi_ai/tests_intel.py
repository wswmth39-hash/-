# -*- coding: utf-8 -*-
"""اختبارات 5.3 — التطور الذاتي للذكاء (كلها تشتغل فعليًا، بدون إنترنت):
التشخيص الذاتي ← تجربة ← تبنّي ← تحقق ← رجوع · نقاش الوكلاء · مختبر التجارب (عزل التجارب المتوازية) · البحث (أجندة، جِدّة، تأكيد متعدد
المصادر، موثوقية متعلّمة، استرجاع قبل البحث) · الذاكرة (روابط، تعارض، دمج) · المصنع (حد ديناميكي، دمج) · الاستراتيجيات (نظام السوق، الدوري)
· تطوير الكود (ملف جديد، منع حذف السجلات، عدد الفحوص، تشغيل فعلي للنسخة المعدّلة، رجوع) · المخاطر (سجل الحدود، خسائر متتالية)
· الموارد (المعالج، الضغط) · تيليجرام · الاستمرارية بعد إعادة التشغيل.
تشغيل:  python -m zintchi_ai.tests_intel   (وينادى من python pocket_bot.py --test)"""
import json
import os
import random
import shutil
import sys
import tempfile
import threading
import time

from . import lab, monitor, security, tg
from .codevo import GUARDIAN, CodeEvolution, boot_guard
from .core import Core
from .diagnostics import STAGES
from .factory import max_specialists
from .memory import cos, hvec
from .tests import EDGE_SPEC, FakeHost, fake_fetch, walk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(verbose=True, smoke=True):
    tmp = tempfile.mkdtemp(prefix="zai_intel_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]
    saved = dict(security.LIMITS)

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (5.3): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check, tmp, smoke)
    finally:
        security.load_limits({k: v for k, v in saved.items()})
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


def _debate_rows(c, n, t0, counter_good=True, seed=1):
    """نقاشات محسومة اصطناعية: المحلل واثق دايمًا (70%) بدون معلومة، والمضاد يعرف الاحتمال الحقيقي (أو عكسه)."""
    rng = random.Random(seed)
    for i in range(n):
        p_true = rng.choice((0.3, 0.75))
        y = 1.0 if rng.random() < p_true else 0.0
        pc = p_true if counter_good else 1 - p_true
        ops = [{"role": "analyst", "p": 0.7, "q": 1.0, "stance": 1}, {"role": "counter", "p": pc, "q": 1.0, "stance": 0},
               {"role": "critic", "p": 0.66, "q": 1.0, "stance": 1}]
        p = sum(o["p"] for o in ops) / 3
        c.st.exec("INSERT INTO debates (ts, strategy_id, sym, dir, signal_id, rounds, opinions, extra, p_final, breakeven, decision, confidence, reasons, "
                  "outcome, brier) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (t0 + i, 1, "X", "BUY", None, 1, json.dumps(ops), "[]", p, 0.5405, "take", 0.5, "[]", "win" if y else "loss", "{}"))


def _run(check, tmp, smoke):
    edge_bars = walk(100000, 11, edge=0.00025)
    E = lab.Dataset("csv:EDGE", "EDGE", "csv", edge_bars)
    calls = []

    def fetch(url, timeout=20):
        calls.append(url)
        return fake_fetch(url, timeout)
    c = Core(host=None, path="intel.db", online=True, llm=False, inbox="inbox", backup_dir="bk", workers=1, fetch=fetch, code_evo=False)

    # ---------- 1) الاستراتيجيات: ملف نظام السوق ----------
    r = lab.evaluate(EDGE_SPEC, [E], c.skills, "search")
    check(r["regimes"] and set(r["regimes"]) <= {"trend", "range", "volatile", "unknown"} and sum(v["n"] for v in r["regimes"].values()) == r["n"],
          "كل صفقة بالاختبار متصنّفة حسب نظام السوق وقتها (ترند/تذبذب/تقلب) — والمجموع = كل الصفقات")
    t_, o_, h_, l_, c_ = E.candles(60)
    check(lab.regime_label(c_) in ("trend", "range", "volatile") and lab.regime_series(c_)[:50] == [None] * 50, "نظام السوق المباشر يُحسب من الماضي بس")

    # المسار الكامل لين «اختبار مباشر» + المقاييس تحفظ نظام السوق وكون البيانات حقيقية
    c.extra = [E]
    c.reload_datasets()
    sid = c.strat_add({"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}, "test", "creator", name="EDGE")
    c.submit("critique", {"sid": sid}, 5, "test", key="critique:%d" % sid)
    c.run_until_idle(80)
    st = c.strat(sid)
    check(st["status"] == "forward" and st["metrics"]["holdout"].get("regimes") and st["metrics"]["holdout"].get("real_data") is True,
          "الاستراتيجية المثبتة: مقاييسها فيها أداء كل نظام سوق + علامة بيانات حقيقية")

    # ---------- 2) نقاش الوكلاء ----------
    host = FakeHost(edge_bars)
    c.host = host
    d1 = c.debate.run(st, "EURUSD_otc", now=host.t)
    roles = [o["role"] for o in d1["opinions"]]
    check(set(roles) >= {"analyst", "counter", "critic", "stat", "risk", "final"}, "6 أدوار بالنقاش: محلل، مضاد، ناقد، إحصائي، مخاطر، مقيّم نهائي")
    check(d1["take"] and d1["p"] > d1["be"] and all("q" in o for o in d1["opinions"]), "أدلة قوية خارج العينة ← «ادخل» باحتمال فوق التعادل وكل رأي بجودة دليله")
    weak = dict(st, metrics={"search": {"n": 40, "wr": 70.0, "ev": 0.3, "fold_pos": 0.5}})
    d2 = c.debate.run(weak, "EURUSD_otc", now=host.t)
    check(not d2["take"] or d2["p"] - d2["be"] < d1["p"] - d1["be"], "نفس نسبة الفوز بعينة صغيرة داخل العينة = ثقة أقل (الجودة مو الأغلبية)")
    c.debate.regime_now = lambda sym: ("range", host.t)
    bad_reg = json.loads(json.dumps(st))
    bad_reg["metrics"]["holdout"]["regimes"] = {"range": {"n": 400, "w": 150, "l": 250, "wr": 37.5, "ev": -0.3}}
    d3 = c.debate.run(bad_reg, "EURUSD_otc", now=host.t)
    cnt = [o for o in d3["opinions"] if o["role"] == "counter"][0]
    check(cnt["stance"] < 0 and cnt["q"] >= 0.3, "المحلل المضاد لقى أقوى دليل ضد: أداؤها سيئ بنظام السوق الحالي (عينة كبيرة)")
    check(d3["rounds"] == 2 and d3["p"] < d1["p"], "تعارض قوي بين الأدوار ← جولة ثانية (أدلة إضافية) والاحتمال نزل")
    c.st.kv_set("risk_pause", {"until": time.time() + 600, "why": "اختبار"})
    d4 = c.debate.run(st, "EURUSD_otc", now=time.time())
    check(not d4["take"] and d4["veto"], "فيتو مراجع المخاطر يغلب أي احتمال")
    c.st.kv_set("risk_pause", None)
    del c.debate.regime_now

    # تكامل مع التداول المباشر: كل إشارة لها نقاش، والحسم يحسب دقة كل دور
    t, o, h, l, cl = E.candles(60)
    hit = next(i for i in range(len(t) - 300, len(t) - 10)
               if (lambda x: x is not None and x < -2.5)(c.skills.compute("streak", (t[:i + 1], o[:i + 1], h[:i + 1], l[:i + 1], cl[:i + 1]))[-1]))
    host.t = t[hit] + 60 + 1
    c.live["t"] = 0
    out = c.live_step(host.t)
    check(out and out[0].get("debate") and c.st.one("SELECT 1 FROM debates WHERE id=? AND signal_id IS NOT NULL", (out[0]["debate"],)),
          "كل إشارة مباشرة يسبقها نقاش محفوظ ومربوط بالإشارة")
    host.t += 200
    c.live["t"] = 0
    c.live_step(host.t)
    b = c.st.one("SELECT outcome, brier FROM debates WHERE id=?", (out[0]["debate"],))
    check(b[0] in ("win", "loss", "tie") and (b[0] == "tie" or "final" in json.loads(b[1])), "بعد حسم الإشارة: دقة (Brier) كل دور تنحسب على النتيجة الفعلية")
    c.strat_set(sid, status="live")
    c.live["seen"].clear()
    c.live["strats_t"] = 0
    c.debate.run = (lambda orig: (lambda *a, **k: dict(orig(*a, **k), take=False, reasons=["اختبار: النقاش قال لا", "x"])))(c.debate.run)
    host.t = t[hit] + 60 + 1
    c.live["t"] = 0
    o2 = c.live_step(host.t)
    check(not host.placed and o2 and o2[0]["exec"][0][1] == "blocked", "استراتيجية «تنفيذ» بس النقاش قال لا ← ما تنرسل صفقة")
    del c.debate.run
    c.strat_set(sid, status="forward")
    c.host = None

    # ---------- 3) مختبر التجارب: عزل + مقارنة ----------
    def arm(bias):
        def f(sd, ctx):
            ctx["x"] = ctx.get("x", 0) + 1          # تعديل النسخة ما يأثر على الأذرع الثانية
            return random.Random(sd).random() + bias + ctx["x"]
        return f
    seq = [c.xlab.run("p%d" % k, "h", "m", "metric_%d" % k, arm(0), arm(0.2 * k), seeds=(1, 2, 3), ctx={"x": 0})["arms"] for k in (1, 2)]
    par = {}

    def go(k):
        par[k] = c.xlab.run("p%d" % k, "h", "m", "metric_%d" % k, arm(0), arm(0.2 * k), seeds=(1, 2, 3), ctx={"x": 0})["arms"]
    th = [threading.Thread(target=go, args=(k,)) for k in (1, 2)]
    [x.start() for x in th]
    [x.join() for x in th]
    check(par[1] == seq[0] and par[2] == seq[1],
          "تجربتين بنفس الوقت = نفس النتائج لما تشتغل لحالها (ما تختلط البيانات)")
    check(all(abs(v - int(v) - random.Random(s).random()) < 1e-9 for v, s in zip(seq[0]["baseline"], (1, 2, 3))), "كل ذراع ياخذ نسخة نظيفة من الإعداد")
    ra = c.xlab.run("tie", "h", "m", "tie_metric", arm(0), arm(0), seeds=(1, 2, 3), ctx={})
    rb = c.xlab.run("better", "h", "m", "b_metric", arm(0), arm(0.3), seeds=(1, 2, 3), ctx={})
    check(ra["decision"] == "reject" and rb["decision"] == "adopt" and rb["wins"] == 3, "القرار: نفس الأداء ← رفض · أفضل بكل البذور ← تبنّي")
    rf = c.xlab.run("fail", "h", "m", "f_metric", arm(0), lambda sd, ctx: 1 / 0, seeds=(1, 2))
    check(rf["decision"] == "insufficient_data" and c.st.one("SELECT 1 FROM activity WHERE kind='experiment' AND msg LIKE '%فشل%'"),
          "ذراع فشل ← نتيجة مسجّلة «بيانات غير كافية» (مو انهيار ولا قبول)")

    # ---------- 4) التشخيص الذاتي: دورة تطوير كاملة (تبنّي ← تحقق ← رجوع) ----------
    check(not _try(lambda: c.st.exec("DELETE FROM debates")) and c.st.val("SELECT COUNT(*) FROM debates", (), 0) > 0,
          "سجل النقاشات للإضافة بس (الحذف انمنع)")
    base_n = c.st.val("SELECT MAX(id) FROM debates", (), 0)
    _debate_rows(c, 90, time.time() - 5000, counter_good=True)
    res = c.diag.run(seed=3, force="debate_brier")
    act = [a for a in res["actions"] if a["metric"] == "debate_brier"][0]
    W = c.st.kv_get("debate_weights") or {}
    check(act.get("decision") == "adopt" and W.get("counter", 1) > W.get("analyst", 1),
          "التشخيص: أوزان النقاش من دقة الأدوار ← تجربة (تعلّم على الأقدم، قياس على الأحدث) ← تبنّي: المضاد الدقيق صوته أعلى")
    cy = c.diag.cycle(act["cycle"])
    check(cy["status"] == "applied" and [s_["s"] for s_ in cy["stages"]][:2] == ["problem", "analysis"] and
          {"research", "hypothesis", "experiment", "test", "evaluate", "develop"} <= {s_["s"] for s_ in cy["stages"]},
          "دورة التطوير مسجلة بمراحلها: مشكلة ← تحليل ← بحث ← فرضية ← تجربة ← اختبار ← تقييم ← تطوير")
    check(c.research.agenda() and any("دورة تطوير" in a["why"] for a in c.research.agenda()), "المشكلة دخلت أجندة البحث (البحث ما يوقف عند التقرير)")
    applied = c.st.kv_get("diag_applied:%d" % cy["id"])
    _debate_rows(c, 40, applied["ts"] + 10, counter_good=False, seed=9)       # بعد التطبيق: المضاد صار يغلط ← الأوزان الجديدة تضر
    c.st.kv_set("diag_last", {})
    res2 = c.diag.run(seed=4)
    v = [x for x in res2["verified"] if x["cycle"] == cy["id"]]
    cy2 = c.diag.cycle(cy["id"])
    check(v and v[0].get("rolled_back") and all(w == 1.0 for w in c.debate.weights().values()) and cy2["status"] == "rolled_back",
          "التحقق على بيانات *بعد* التغيير: ساء ← رجوع تلقائي للأوزان السابقة")
    check({"verify", "knowledge", "reevaluate"} <= {s_["s"] for s_ in cy2["stages"]} and
          c.st.one("SELECT 1 FROM knowledge WHERE tags LIKE '%self_dev%' AND kind='refuted'"),
          "التحقق ← حفظ الدرس بالذاكرة (كـ«مدحوض») ← إعادة تقييم — كل المراحل الـ11 ممكنة: %s" % ",".join(STAGES[-3:]))
    check(c.st.val("SELECT status FROM improvements WHERE id=?", (act["experiment"],)) == "rolled_back", "التجربة نفسها تتعلّم «انرجع عنها» (مو تنحذف)")
    c.st.exec("INSERT INTO config_versions (ts, config, change, status) VALUES (?,?,?,?)", (time.time(), "{}", "test", "accepted"))
    try:
        c.st.exec("DELETE FROM improvements")
        deleted = True
    except Exception:
        deleted = False
    check(not deleted and not _try(lambda: c.st.exec("DELETE FROM dev_cycles")) and not _try(lambda: c.st.exec("DELETE FROM config_versions")),
          "سجلات التطور (التجارب، الدورات، الإعدادات) ما تنحذف — حتى بأمر SQL مباشر")
    check(c.st.val("SELECT COUNT(*) FROM diagnostics", (), 0) >= 2 * len(c.diag.METRICS), "كل تشخيص يقيس كل المقاييس ويحفظها (%d مقياس)" % len(c.diag.METRICS))
    _ = base_n

    # الناقد يتعلّم: تجربة على التاريخ بدون تسريب ← قاعدة جديدة تغيّر سلوكه فعلاً
    for i in range(70):
        good = i % 3 == 0
        f = "streak" if good or i % 2 else "rsi"
        sp = {"tf": 60, "h": 60, "dir": "BUY" if i % 2 else "SELL", "conds": [{"f": f, "p": {}, "op": "<", "th": -1.0 - i * 0.01}]}
        sx = c.strat_add(sp, "test", "creator")
        c.strat_set(sx, status="promising" if good and f == "streak" else "rejected")
    got = c.diag.act_critic(c.diag.cycle_new("critic_test", "اختبار الناقد", "critic_leniency", 0.95), {}, 1)
    check(got and got[0]["decision"] == "adopt", "تجربة قاعدة الناقد: تقلل الأفكار الميتة بدون خسارة ناجحة ← تبنّي")
    got[1](got[0]["id"])
    c.st.kv_set("learn", {"f:rsi": {"n": 30, "pos": 0, "ev": -1, "crit": 0}})
    sx = c.strat_add({"tf": 60, "h": 120, "dir": "BUY", "conds": [{"f": "rsi", "p": {}, "op": "<", "th": 20.0}]}, "test", "creator")
    c.submit("critique", {"sid": sx}, 9, "test", key="crit:%d" % sx)
    c.run_until_idle(5)
    check(c.strat(sx)["status"] == "critic_rejected" and "نسبة نجاحها" in (c.strat(sx)["notes"] or ""), "الناقد بعد التطوير يرفض فكرة كل مؤشراتها فشلت كثير")
    c.xlab.rollback(got[0]["id"], "اختبار الرجوع")
    check("critic_floor" not in c.cfg, "الرجوع عن قاعدة الناقد يرجّع الإعداد السابق")
    c.st.exec("DELETE FROM tasks")

    # الإفراط بالتحسين: تجربة حقيقية على البيانات (اختيار بفترات البحث ← قياس على fold0)
    got = c.diag.act_overfit(c.diag.cycle_new("of_test", "اختبار الإفراط", "overfit_gap", 0.1), {}, 7)
    check(got and got[0]["n"] >= 2 and got[0]["decision"] in ("adopt", "reject") and c.xlab.get(got[0]["id"])["arms"]["baseline"],
          "تجربة الإفراط بالتحسين اشتغلت فعليًا على البيانات (النتيجة %s: %s ← %s)" % (got[0]["decision"], got[0]["baseline"], got[0]["result"]))

    # ---------- 5) البحث الذاتي ----------
    first = c.research.agenda()[0]["q"]
    c.st.kv_set("research_agenda", [])
    c.research.agenda_push("candlestick reversal novelty test", "اختبار")
    n0 = len(calls)
    c.st.kv_set("research_i", 0)
    r1 = c.research.cycle(c.feats(), lambda *a: False, "research")
    check(len(calls) == n0 + 1 and "candlestick reversal novelty test" in calls[-1].replace("+", " ").replace("%20", " ") and r1["topic"] == "agenda",
          "البحث يبدأ من الأجندة (فجوات ونقاط ضعف) قبل المواضيع العامة")
    for ttl in ("candlestick reversal hammer study on forex", "engulfing candlestick reversal evidence intraday",
                "doji reversal novelty test results", "novelty test of candlestick patterns in crypto"):
        c.mem.add("unverified", ttl, "", source="arXiv", source_type="arxiv")
    c.research.agenda_push("candlestick reversal novelty test", "مرة ثانية")
    c.st.kv_set("research_i", 0)
    r2 = c.research.cycle(c.feats(), lambda *a: False, "research")
    check(r2["reused"] and len(calls) == n0 + 1, "استرجاع قبل البحث: نفس الموضوع والمعرفة موجودة ← يستخدم الموجود بدون طلب إنترنت")
    check(first, "أول بند بالأجندة كان من دورة التطوير: «%s»" % first)
    spec = {"tf": 60, "h": 60, "dir": "SELL", "conds": [{"f": "stoch", "p": {}, "op": ">", "th": 85}]}
    k1, _ = c.mem.add("unverified", "stochastic overbought source one", "a", source="arXiv")
    k2, _ = c.mem.add("unverified", "stochastic overbought from wikipedia page", "b c d", source="Wikipedia")
    a1 = c.hyp_add("stoch high sell", spec, "arXiv: paper", k1, "research", topic="candlesticks")
    a2 = c.hyp_add("stoch very high sell", dict(spec, conds=[dict(spec["conds"][0], th=88)]), "Wikipedia: page", k2, "research", topic="methods")
    hrow = c.st.one("SELECT sources FROM hypotheses WHERE spec LIKE '%stoch%' AND status='new' ORDER BY id DESC LIMIT 1")
    check(a1 and not a2 and hrow[0] == 2 and c.st.one("SELECT 1 FROM mem_links WHERE rel='corroborates'"),
          "كشف الجِدّة: نفس الفكرة من مصدر ثاني ← ما تتكرر، تصير «مؤكدة من مصدرين» وأولويتها أعلى + رابط بالذاكرة")
    for i in range(7):
        kk, _ = c.mem.add("unverified", "weak arxiv claim number %d about momentum" % i, "x" * i, source="arXiv", source_type="arxiv")
        c.st.exec("INSERT INTO hypotheses (ts, text, origin, knowledge_id, spec, spec_hash, status, agent, sources, topic) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (time.time(), "h%d" % i, "arXiv", kk, "{}", "rel%d" % i, "refuted", "research", 1, "strategies"))
    check(c.research.reliability("arxiv") < 0.55 and c.research.topic_yield()["strategies"]["tested"] == 7,
          "موثوقية المصدر تتعلّم من نتائج فرضياته (arXiv نزلت لـ %.2f بعد 7 مدحوضة) + عائد كل فئة" % c.research.reliability("arxiv"))
    rng = random.Random(5)
    picks = [c.research.pick_category(rng) for _ in range(200)]
    check(picks.count("strategies") < 200 / 5, "اختيار فئة البحث بـ Thompson: الفئة اللي فرضياتها كلها فشلت تنختار أقل (%d/200)" % picks.count("strategies"))

    # ---------- 6) الذاكرة: روابط، تعارض، دمج ----------
    ta = "Momentum continuation after strong candles on EURUSD intraday sessions. traders report trend persistence after big green candles"
    tb = "Momentum continuation after strong candles on EURUSD intraday sessions. traders report trend persistence after big red candles too"
    check(0.85 <= cos(hvec(ta), hvec(tb)) < 0.92, "نصين متقاربين (مو مكررين)")
    ka, _ = c.mem.add("opinion", ta, source="a")
    kb_, nb = c.mem.add("opinion", tb, source="b")
    check(nb and any(x["id"] == ka for x in c.mem.related(kb_)), "ربط المعرفة: الجديدة تنربط تلقائيًا بالأقرب لها بالمعنى")
    m = c.mem.consolidate()
    check(m >= 1 and c.st.one("SELECT 1 FROM mem_links WHERE rel='merged_into'") and c.st.val("SELECT COUNT(*) FROM knowledge WHERE id IN (?,?)", (ka, kb_), 0) == 2,
          "دمج الذاكرة: المتقارب يندمج بالأصل (ما ينمسح شي)")
    p1, _ = c.mem.add("verified", "Mean reversion after zscore below minus two works on EURUSD", source="exp")
    p2, _ = c.mem.add("refuted", "Mean reversion after zscore below minus two works on EURUSD pairs", source="exp")
    check(c.mem.contradictions() and c.st.one("SELECT 1 FROM mem_links WHERE rel='contradicts'"), "كشف التعارض ← رابط «يتعارض» بين المعرفتين")

    # ---------- 7) المصنع ----------
    check(max_specialists(None) == 8 and max_specialists(1500) == 2 and max_specialists(14000, 2) == 16 and max_specialists(6000, 1) == 6,
          "عدد المتخصصين ديناميكي حسب الذاكرة المتاحة (2…16)")
    sp = {"name": "SPECIALIST · test", "kind": "specialist", "role": "r", "goal": "g", "instructions": "i", "perms": [], "skills": [],
          "params": {"focus": {"family": "momentum"}}}
    sa = c.factory.create(sp, status="active")
    sb = c.factory.create(json.loads(json.dumps(sp)), status="active")
    cons = c.factory.consolidate()
    check(len(cons["merged"]) == 1 and {c.agent(sa).status, c.agent(sb).status} == {"active", "merged"}, "المصنع يدمج متخصصين بنفس التركيz ويبقي الأفضل".replace("z", "ز"))
    check(isinstance(c.factory.seed_knowledge(sp), list), "الوكيل الجديد يتزوّد بالمعرفة الموجودة عن مجاله")

    # ---------- 8) التحليلات: ما فيه نسبة بدون n ----------
    for k in range(12):
        c.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, result, mode) VALUES (?,?,?,?,?,?,?)",
                  (100 + k, sid, "AAA", "BUY", 60, "win" if k % 2 else "loss", "paper"))
    bs = c.analytics.by_strategy()[sid]
    from .analytics import fmt
    check(bs["n"] >= 12 and bs["ci"] and "n=" in fmt(bs) and "عينة صغيرة" in fmt(bs), "كل نسبة فوز معها n وفترة ثقة، والعينة الصغيرة متعلّمة")
    lg = c.analytics.strategy_league()
    check(lg and lg[0]["holdout"] and "regimes" in lg[0], "دوري الاستراتيجيات: بحث + محجوزة + مباشر + نظام السوق")
    check(c.analytics.by_agent() and c.analytics.by_skill() and c.analytics.by_asset() and c.analytics.by_timeframe() is not None,
          "تحليلات: لكل وكيل، مهارة، سوق، إطار")

    # ---------- 9) المخاطر ----------
    adm = {"uid": "1", "admin": True, "ai_trade": True}
    host2 = FakeHost(edge_bars)
    v0 = security.LIMITS["ai_max_open"]
    tg.screen(c, host2, "ai:lm:ai_max_open|+", dict(adm))
    tg.screen(c, host2, "ai:lm:alpha|+", dict(adm))
    rows = c.st.rows("SELECT key, by, status FROM limit_changes ORDER BY id DESC LIMIT 2")
    check(security.LIMITS["ai_max_open"] == v0 + 1 and ("ai_max_open", "admin:1", "applied") in rows and ("alpha", "admin:1", "refused") in rows,
          "الحدود من تيليجرام: التغيير ينطبق، وتخفيف معيار إثبات ينرفض — والاثنين مسجلين مع مين طلب")
    _, txt_na, _ = tg.screen(c, host2, "ai:lm:ai_max_open|+", {"uid": "2", "admin": False, "ai_trade": False}) or (None, None, None)
    check(security.LIMITS["ai_max_open"] == v0 + 1, "غير المسؤول ما يقدر يغيّر الحدود")
    check(not _try(lambda: c.st.exec("UPDATE limit_changes SET by='x'")) and not _try(lambda: c.st.exec("DELETE FROM limit_changes")),
          "سجل تغيير الحدود ما يتعدّل ولا ينحذف")
    check(not c.agent("risk").audit()["paused"], "الخسائر المتتالية 0 = بدون توقف (الأساس)")
    security.set_limit("ai_max_consec_losses", 4)
    for k in range(security.LIMITS["ai_max_consec_losses"]):
        c.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, result, mode, trade_id) VALUES (?,?,?,?,?,?,?,?)",
                  (9000 + k, sid, "X", "BUY", 60, "loss", "exec", "L%d" % k))
    au = c.agent("risk").audit()
    check(au["paused"] and c.agent("risk").gate(dict(host2.state), sid) and "توقف" in c.agent("risk").gate(dict(host2.state), sid),
          "ذكاء المخاطر: خسائر متتالية ← إيقاف مؤقت لتنفيذ الذكاء (البوابة تمنع)")
    check(not c.agent("risk").audit()["paused"], "نفس الخسائر ما توقف مرتين")
    c.st.kv_set("risk_pause", None)

    # ---------- 10) الموارد ----------
    monitor._CPU["t"] = 0
    monitor.cpu()
    sum(i * i for i in range(300000))
    time.sleep(0.2)
    monitor._CPU["t"] = 0
    cs, cp = monitor.cpu()
    check(cs is not None and 0 <= cs <= 100 and cp is not None and cp >= 0, "مراقبة المعالج: الجهاز %.0f%% والبوت %.0f%%" % (cs, cp))
    # تأجيل المهام تحت الضغط: Fixture داخل الاختبار بس — قراءة المعالج تنتحكم هنا عشان النتيجة ما تعتمد على حمل الجهاز وقت الاختبار.
    # منطق المراقبة الحقيقي (monitor.cpu / pressure / admit) ما تغيّر؛ الـ fixture ينشال بـ finally.
    from .agents import MemoryKeeper
    fake = {"cpu": 10.0}
    real_cpu, real_run = monitor.cpu, MemoryKeeper.run
    runs = []

    def counted_run(self, task):
        runs.append(task["key"])
        return real_run(self, task)
    monitor.cpu = lambda: (fake["cpu"], 1.0)
    MemoryKeeper.run = counted_run
    old = c.res.min_free_mb
    try:
        c.st.exec("DELETE FROM tasks")
        state = lambda: c.st.rows("SELECT status, started FROM tasks WHERE key='low'")
        # أ) ضغط معالج (95%)
        fake["cpu"] = 95.0
        d0 = c.res.deferred_low
        c.submit("memory_maint", {}, 2, "test", key="low")
        check(c.res.pressure().startswith("المعالج") and not c.step() and c.step() is False, "ضغط المعالج: المهمة قليلة الأولوية ما تنفّذ")
        check(c.res.deferred_low - d0 == 2 and c.res.target_workers() == 1 and state() == [("queued", None)] and runs == [],
              "ضغط المعالج: تأجّلت (عدّاد التأجيل +2) والعمّال نقصوا لواحد، والمهمة لسا بالطابور وما انلمست")
        # ب) ضغط ذاكرة (المعالج طبيعي)
        fake["cpu"] = 10.0
        c.res.min_free_mb = 10 ** 9
        check("ذاكرة" in c.res.pressure() and not c.step() and state()[0][0] == "queued" and runs == [], "ضغط الذاكرة: نفس الشي، تتأجل")
        # ج) زال الضغط ← تنفّذ مرة وحدة بالضبط
        c.res.min_free_mb = old
        check(c.res.pressure() == "" and c.res.target_workers() == c.res.max_workers, "زال الضغط: العمّال رجعوا لعددهم")
        check(c.step() is True and runs == ["low"] and state()[0][0] == "done" and state()[0][1] is not None, "زال الضغط: المهمة المؤجلة تشتغل وتخلص")
        check(c.step() is False and runs == ["low"], "ما تتكرر: خطوة ثانية ما تعيد تنفيذها")
        c.submit("memory_maint", {}, 2, "test", key="low")
        check(c.step() is False and runs == ["low"] and len(c.st.rows("SELECT id FROM tasks WHERE key='low'")) == 1,
              "إعادة الإرسال بنفس المفتاح ما تنشئ نسخة ثانية ولا تنفيذ ثاني (المجموع: تنفيذ واحد)")
    finally:
        monitor.cpu, MemoryKeeper.run = real_cpu, real_run
        c.res.min_free_mb = old
    check(monitor.cpu is real_cpu and MemoryKeeper.run is real_run, "الـ fixture انشال: المراقبة الحقيقية رجعت")

    # ---------- 11) تيليجرام: صفحات مركز التطور ----------
    for page in ("ai", "ai:ec", "ai:now", "ai:ie", "ai:cy:%d" % cy["id"], "ai:xc", "ai:db", "ai:dx:%d" % out[0]["debate"], "ai:sv", "ai:ln:%d" % sid,
                 "ai:pf", "ai:rk", "ai:rs", "ai:fa", "ai:rm", "ai:me", "ai:cd", "ai:sk"):
        for who in (dict(adm), {"uid": "2", "admin": False, "ai_trade": False}):
            try:
                text, kb, _ = tg.screen(c, host2, page, who)
            except Exception as ex:
                raise AssertionError("صفحة %s طاحت: %r" % (page, ex))
            if not text or len(text) < 20 or kb is None:
                raise AssertionError("صفحة %s فاضية" % page)
    text, kb, _ = tg.screen(c, host2, "ai:ec", dict(adm))
    check("مركز التطور" in text and any("ai:now" in str(r) for r in kb), "مركز التطور: كل الصفحات (تطور الذكاء، البحث، المصنع، الأداء، النقاش، الاستراتيجيات…)")
    text, _, _ = tg.screen(c, host2, "ai:dx:%d" % out[0]["debate"], dict(adm))
    check("المحلل المضاد" in text and "القرار" in text, "صفحة النقاش: رأي كل دور ودليله والقرار وسببه")
    text, _, _ = tg.screen(c, host2, "ai:rk", dict(adm))
    check("admin:1" in text and "مرفوض" in text, "صفحة المخاطر: سجل الحدود بالجهة اللي طلبت والمرفوض ظاهر")
    text, _, _ = tg.screen(c, host2, "ai:now", dict(adm))
    check("السجل المباشر" in text and "يطوّر" in text or "السجل المباشر" in text, "صفحة «وش يسوي الحين» + السجل المباشر")
    text, _, _ = tg.screen(c, host2, "ai:xc", dict(adm))
    check("انرجع عنه" in text and "❌" in text and "✅" in text, "مركز التجارب: المقبول والمرفوض والمرجوع عنه كله ظاهر")

    # ---------- 12) تطوير الكود ----------
    proj = os.path.abspath("proj")
    os.makedirs(os.path.join(proj, "zintchi_ai"))
    files = {"pocket_bot.py": "import sys\nfrom zintchi_ai import mod\n\n\ndef run_tests():\n    assert mod.f(2) == 4\n"
                              "    print('كل الاختبارات نجحت ✔ (%d فحص)' % mod.N)\n\n\nif '--test' in sys.argv:\n    run_tests()\n",
             "zintchi_ai/__init__.py": "", "zintchi_ai/mod.py": "N = 5\n\n\ndef f(x):\n    return x * 2\n", "zintchi_ai/codevo.py": "# guardian\n",
             "zintchi_ai/tests.py": "# tests\n", "zintchi_ai/tests_intel.py": "# tests\n",
             "zintchi_ai/store.py": "HISTORY_TABLES = ('a', 'b')\nSQL = 'RAISE(ABORT, x)'\n"}
    for f, tx in files.items():
        with open(os.path.join(proj, f), "w", encoding="utf-8") as fh:
            fh.write(tx)
    cv = CodeEvolution(c, root=proj, backup_dir=os.path.join(proj, "bk"), timeout=60)
    c.st.kv_set("codevo_baseline", None)

    def src(f):
        return open(os.path.join(proj, f), encoding="utf-8").read()
    check("zintchi_ai/tests_intel.py" in GUARDIAN and "اختبار" in (cv.validate({"file": "zintchi_ai/tests_intel.py", "old": "# tests", "new": "#"})[1] or "") or
          "الحارس" in (cv.validate({"file": "zintchi_ai/tests_intel.py", "old": "# tests", "new": "#"})[1] or ""), "اختبارات 5.3 من الحارس — ما تتعدّل")
    check(cv.dependents("zintchi_ai/mod.py") == ["pocket_bot.py"], "تحليل الاعتماديات: يعرف مين يتأثر بتعديل الملف")
    r1 = cv.apply({"file": "zintchi_ai/mod.py", "old": "return x * 2", "new": "return x + x", "why": "t"}, source="test")
    check(r1["ok"] and (c.st.kv_get("codevo_baseline") or {}).get("checks") == 5, "تعديل نجح ← خط أساس عدد الفحوص ووقتها انحفظ")
    cv.st.kv_set("code_pending", None)
    r2 = cv.apply({"file": "zintchi_ai/mod.py", "old": "N = 5", "new": "N = 3", "why": "يقلل الفحوص"}, source="test")
    check(not r2["ok"] and "نقص" in (c.st.val("SELECT test_out FROM code_versions WHERE id=?", (r2["id"],)) or ""),
          "تعديل ينقص عدد الفحوص ← مرفوض (ما يقدر «ينجّح» نفسه بإضعاف الاختبار)")
    bads = [{"file": "zintchi_ai/mod.py", "old": "return x + x", "new": "return x + x\n\n\ndef wipe(st):\n    st.exec('DELETE FROM code_versions')"},
            {"file": "zintchi_ai/mod.py", "old": "return x + x", "new": "return x + x\n# DROP TABLE improvements"},
            {"file": "zintchi_ai/store.py", "old": "HISTORY_TABLES = ('a', 'b')", "new": "HISTORY_TABLES = ('a',)"},
            {"file": "zintchi_ai/store.py", "old": "SQL = 'RAISE(ABORT, x)'", "new": "SQL = ''"},
            {"file": "zintchi_ai/evil.py", "create": True, "new": "def f(st):\n    st.exec('DELETE FROM limit_changes')\n"}]
    check(all("🔒" in (cv.validate(p)[1] or "") for p in bads), "يرفض أي تعديل يحذف من سجل التطور أو يشيل حمايته")
    check(not _try(lambda: c.st.exec("DELETE FROM code_versions")), "سجل تطوير الكود ما ينحذف")
    r3 = cv.apply({"file": "zintchi_ai/helper.py", "create": True, "new": "def double(x):\n    return 2 * x\n", "why": "وحدة جديدة"}, source="test")
    check(r3["ok"] and os.path.exists(os.path.join(proj, "zintchi_ai", "helper.py")), "التطوير يقدر ينشئ وحدة جديدة (بعد الاختبارات)")
    okr, _ = cv.rollback(r3["id"], "اختبار")
    check(okr and not os.path.exists(os.path.join(proj, "zintchi_ai", "helper.py")) and c.st.val("SELECT status FROM code_versions WHERE id=?", (r3["id"],)) == "rolled_back",
          "الرجوع عن وحدة جديدة = تنشال (مع نسخة محفوظة)")
    r4 = cv.apply({"file": "zintchi_ai/helper2.py", "create": True, "new": "X = 1\n", "why": "t"}, source="test")
    cv.on_boot()
    g = boot_guard(proj, os.path.abspath(c.st.path), code=1, uptime=5)
    check(r4["ok"] and g and g["rolled_back"] == r4["id"] and not os.path.exists(os.path.join(proj, "zintchi_ai", "helper2.py")),
          "الحارس: البوت طاح بعد وحدة جديدة ← تنشال تلقائيًا")
    r5 = cv.apply({"file": "zintchi_ai/mod.py", "old": "return x + x", "new": "return x * 3", "why": "يكسر"}, source="test")
    check(not r5["ok"] and "x + x" in src("zintchi_ai/mod.py"), "تعديل يكسر الاختبارات ← ما ينطبق")
    if smoke:
        cvr = CodeEvolution(c, root=ROOT, backup_dir=os.path.join(tmp, "bk_real"), timeout=60)
        d = cvr.stage("zintchi_ai/lab.py", cvr.read("zintchi_ai/lab.py"))
        try:
            ok1, msg1 = cvr.smoke(d)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        check(ok1, "تشغيل فعلي لنسخة معزولة من المشروع الحقيقي: الصفحة ردّت والذكاء اشتغل (%s)" % msg1[:60])
        bot = cvr.read("pocket_bot.py").replace("def main():\n", "def main():\n    raise RuntimeError('boom')\n", 1)
        d = cvr.stage("pocket_bot.py", bot)
        try:
            ok2, msg2 = cvr.smoke(d, wait=20)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        check(not ok2, "نسخة تطيح عند التشغيل ← التشغيل الفعلي يمسكها (حتى لو الاختبارات نجحت): %s" % msg2.split("\n")[0][:60])

    # ---------- 13) الاستمرارية بعد إعادة التشغيل ----------
    counts = {t_: c.st.val("SELECT COUNT(*) FROM %s" % t_, (), 0) for t_ in ("dev_cycles", "improvements", "debates", "limit_changes", "mem_links", "diagnostics")}
    lim = security.LIMITS["ai_max_open"]
    c.close()
    security.load_limits({})
    c2 = Core(host=None, path="intel.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False)
    check(all(c2.st.val("SELECT COUNT(*) FROM %s" % t_, (), 0) == n for t_, n in counts.items()) and security.LIMITS["ai_max_open"] == lim,
          "بعد إعادة التشغيل: الدورات والتجارب والنقاشات وسجل الحدود والروابط والتشخيص + الحدود المعدّلة كلها باقية")
    check(c2.diag.cycle(cy["id"])["status"] == "rolled_back" and c2.research.agenda() is not None, "حالة دورات التطوير وأجندة البحث تكمل من حيث وقفت")
    c2.close()


def _try(fn):
    try:
        fn()
        return True
    except Exception:
        return False


if __name__ == "__main__":
    t0 = time.time()
    n = run(verbose="-q" not in sys.argv, smoke="--no-smoke" not in sys.argv)
    print("✅ اختبارات 5.3 (التطور الذاتي للذكاء): %d نجحت (%.1fث)" % (n, time.time() - t0))
