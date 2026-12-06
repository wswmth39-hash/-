# -*- coding: utf-8 -*-
"""اختبارات نظام الذكاء (بدون إنترنت — الشبكة مُحاكاة). تشغيل:  python -m zintchi_ai.tests   أو   python pocket_bot.py --test"""
import json
import os
import random
import shutil
import sys
import tempfile
import time
import urllib.error

from . import lab, security
from .core import Core
from .evolution import DEFAULT_CFG
from .factory import TRIAL_K
from .monitor import Resources
from . import tg

EDGE_SPEC = {"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.4}]}


def walk(n, seed, t0=1_700_000_000, edge=0.0):
    """سلسلة أسعار اختبار. edge>0 يزرع أفضلية معروفة: بعد 3 شموع دقيقة حمراء السعر يميل يطلع — عشان نتأكد إن النظام يكتشف الحقيقي ويرفض الضجيج."""
    r = random.Random(seed)
    p, out, reds, drift, cur = 1.1, [], 0, 0.0, None
    for i in range(n):
        if i % 12 == 0:
            if cur is not None:
                reds = reds + 1 if cur > p else 0
            cur = p
            drift = edge if reds >= 3 else 0.0
        o = hi = lo = p
        for _ in range(3):
            p *= 1 + r.gauss(drift / 12, 0.00008)
            hi, lo = max(hi, p), min(lo, p)
        out.append([t0 + 5 * i, o, hi, lo, p])
    return out


class FakeHost:
    """بديل البوت بالاختبار: بيانات حية من سلسلة معروفة + حساب تجريبي يسجّل الصفقات."""

    def __init__(s, bars):
        s.bars, s.t = bars, bars[-1][0] + 5
        s.placed = []
        s.state = {"demo": True, "ai_hour": 0, "open": 0, "pnl": 0.0, "stop_loss": 50}
        s.ai_on = True
        s.toggles = {}

    def now(s):
        return s.t

    def datasets(s):
        return []

    def live_symbols(s):
        return ["EURUSD_otc"]

    def live_bars(s, sym):
        return [b for b in s.bars if b[0] + 5 <= s.t]

    def price_at(s, sym, t):
        if t > s.t:
            return None
        best = None
        for b in s.bars:
            if b[0] + 5 <= t:
                best = b[4]
            else:
                break
        return best

    def ai_accounts(s):
        return ["acc1"] if s.ai_on else []

    def acc_state(s, acc):
        return dict(s.state)

    def acc_id(s, acc):
        return acc

    def place(s, acc, sym, sig, dur, why):
        s.placed.append((acc, sym, sig, dur, why))
        return True, "T%d" % len(s.placed), "accepted"

    def trade_result(s, tid):
        return "win"

    def payout_ref(s):
        return 0.85

    def button(s, t, d):
        return {"text": t, "callback_data": d}

    def set_user_ai(s, uid, on):
        s.ai_on = on
        return True, "ok"

    def toggle_ai(s, key):
        s.toggles[key] = not s.toggles.get(key, False)
        return True, key

    def await_text(s, uid, what):
        s.awaiting = what


ATOM = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/1234.5678</id>
<published>2021-05-01T00:00:00Z</published><title>Short horizon mean reversion in FX</title>
<summary>We document mean reversion after large deviations and test RSI oversold rules. Data snooping is controlled with out-of-sample tests.</summary>
</entry></feed>"""


def fake_fetch(url, timeout=20):
    if "arxiv" in url:
        return ATOM
    if "wikipedia" in url:
        return json.dumps({"title": "Bollinger Bands", "extract": "Bollinger bands measure volatility; touching the band may signal reversal.",
                           "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Bollinger_Bands"}}, "timestamp": "2024-01-01T00:00:00Z"})
    raise urllib.error.URLError("blocked")


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_test_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (الذكاء): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check, tmp)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


def _run(check, tmp):
    edge_bars = walk(100000, 11, edge=0.00025)
    noise_bars = walk(80000, 12)
    os.makedirs("inbox", exist_ok=True)
    with open(os.path.join("inbox", "notes.md"), "w", encoding="utf-8") as f:
        f.write("ملاحظاتي: stochastic oversold bounce, and engulfing candles near support.")

    # ---------- 1) التشغيل + الوكلاء ----------
    c = Core(host=None, path="ai.db", online=True, llm=False, inbox="inbox", backup_dir="bk", workers=1, fetch=fake_fetch, code_evo=False)
    from .agentnet import SPECS as _AN_SPECS
    check(sum(1 for a in c.agents.values() if a.is_core and a.kind != "svc") == 16 and sum(1 for a in c.agents.values() if a.kind == "role") == 10
          and sum(1 for a in c.agents.values() if a.kind == "svc") == len(_AN_SPECS) == 19
          and len(c.agents) == 26 + 19 and all(a.status == "active" for a in c.agents.values()),
          "16 وكيل أساسي + 10 أدوار للفرق (5.8) + 19 وكيل وظيفي للأدوار المطلوبة (6.x) — نشطين بهويات وأهداف وصلاحيات")
    check(all(a.goal and a.instructions and a.perms and a.skills for a in c.agents.values()), "كل وكيل له هدف وتعليمات وصلاحيات ومهارات")
    check(c.skills.stats()["approved"] >= 30, "مكتبة المهارات: المؤشرات والأدوات معتمدة بعد اختباراتها")

    # ---------- 2) الذاكرة ----------
    kid, new = c.mem.add("unverified", "RSI oversold bounce on EURUSD", "claim from a blog", source="test", confidence=0.3)
    kid2, new2 = c.mem.add("unverified", "RSI oversold bounce on EURUSD", "claim from a blog", source="test", confidence=0.3)
    check(new and not new2 and kid == kid2, "الذاكرة: تحفظ وتمنع التكرار")
    res = c.mem.search("oversold RSI", k=3)
    check(res and res[0]["id"] == kid and res[0]["source"] == "test", "الذاكرة: بحث بالمعنى يرجّع المعلومة مع مصدرها")
    v2 = c.mem.revise(kid, kind="refuted", confidence=0.1, evidence={"exp": 1})
    check(c.st.val("SELECT status FROM knowledge WHERE id=?", (kid,)) == "superseded" and c.st.val("SELECT version FROM knowledge WHERE id=?", (v2,)) == 2,
          "الذاكرة: الإصدارات محفوظة (القديم ما ينمسح)")
    c.mem.stm_put("market", "regime:X", {"trend": "up"}, ttl=60)
    check(c.mem.stm_get("market", "regime:X")[0][3]["trend"] == "up", "الذاكرة قصيرة المدى")

    # ---------- 3) منع التكرار والتعارض ----------
    t1 = c.submit("data_check", {"x": 1}, 5, "test")
    t2 = c.submit("data_check", {"x": 1}, 5, "test")
    check(t1 and t2 is None and c.counters["dup"] >= 1, "منع تكرار المهام")
    sid0 = c.strat_add(EDGE_SPEC, "test", "creator")
    check(sid0 and c.strat_add(json.loads(json.dumps(EDGE_SPEC)), "test", "creator") is None, "منع تكرار الاستراتيجيات (نفس المواصفات)")
    c.st.exec("DELETE FROM tasks")
    c.submit("critique", {"sid": sid0}, 5, "test")
    c.locks.add(sid0)
    check(not c.step() and c.counters["conflicts"] >= 1, "منع التعارض: ما يشتغل وكيلين على نفس الاستراتيجية")
    c.locks.discard(sid0)
    c.st.exec("DELETE FROM tasks")

    # ---------- 4) طلب مساعدة بين وكيلين (بدون بيانات) ----------
    c.submit("design", {"sid": sid0, "stage": "search"}, 5, "test", key="design:x")
    c.step()
    check(c.st.one("SELECT 1 FROM tasks WHERE kind='data_check' AND origin='designer'") and
          c.st.one("SELECT 1 FROM messages WHERE frm='designer' AND to_='data_quality' AND kind='help'"),
          "تعاون وكيلين: مصمم التجارب طلب مساعدة مراقب البيانات (مهمة + رسالة)")
    c.st.exec("DELETE FROM tasks")
    c.strat_set(sid0, status="rejected")

    # ---------- 5) البحث (شبكة مُحاكاة) ----------
    r = c.research.cycle(c.feats(), lambda why, spec, d, k: c.hyp_add(why, spec, d["source"], k, "research"), "research")
    check(r["docs"] >= 2 and r["hypotheses"] >= 2, "البحث: arXiv + ملفاتك ← معرفة وفرضيات")
    src = c.st.one("SELECT source, url, confidence, kind, ts FROM knowledge WHERE source='arXiv'")
    check(src and "arxiv.org" in src[1] and src[3] == "unverified" and src[2] < 0.5 and src[4], "كل معلومة بمصدرها وتاريخها وثقتها وتبدأ «غير مؤكدة»")
    check(c.st.one("SELECT 1 FROM knowledge WHERE kind='opinion'"), "الدروس المنهجية تنحفظ كرأي منفصل عن الحقائق")
    check(c.st.one("SELECT 1 FROM hypotheses WHERE spec LIKE '%zscore%' OR spec LIKE '%rsi%'") and
          c.st.one("SELECT 1 FROM hypotheses WHERE spec LIKE '%stoch%'"), "الأفكار تتحوّل لفرضيات قابلة للاختبار")
    c.research.fetch = lambda url, timeout=20: (_ for _ in ()).throw(urllib.error.URLError("offline"))
    r2 = c.research.cycle(c.feats(), lambda *a: False, "research")
    check(r2["err"] and c.st.one("SELECT 1 FROM activity WHERE kind='research_error'"), "انقطاع الإنترنت ينسجّل كخطأ ظاهر والنظام يكمل")
    c.st.exec("UPDATE hypotheses SET status='parked'")

    # ---------- 6) مختبر الاختبار التاريخي ----------
    E = lab.Dataset("csv:EDGE", "EDGE", "csv", edge_bars)
    N = lab.Dataset("csv:NOISE", "NOISE", "csv", noise_bars)
    S = lab.Dataset("sim:EDGE", "EDGE", "sim", edge_bars)
    tr = lab.run_trades(EDGE_SPEC, E, c.skills, E.period("fold1"))
    sig = lab.signals(EDGE_SPEC, E, c.skills, E.period("fold1"))
    check(tr and all(te >= tc + 5 for (te, _, _), tc in zip(tr, sig)) and all(b[0] >= a[0] + 60 for a, b in zip(tr, tr[1:])),
          "بدون تسرّب مستقبل: الدخول بعد القرار بـ5ث، والصفقات ما تتداخل")
    re_ = lab.evaluate(EDGE_SPEC, [E], c.skills, "search")
    rn = lab.evaluate(EDGE_SPEC, [N], c.skills, "search")
    check(lab.verdict(re_, 1, "search")[0] == "promising" and re_["ev"] > re_["control"]["ev"], "يكتشف أفضلية حقيقية ويقارنها بالدخول العشوائي")
    check(lab.verdict(rn, 1, "search")[0] == "rejected", "يرفض الضجيج (ما فيه أفضلية)")
    check(all(k in re_ for k in ("ev", "wilson_lo", "max_dd", "fold_pos", "p_value", "n_needed", "breakeven")), "مقاييس كاملة: EV، فترة ثقة، تراجع، ثبات، دلالة، حجم عينة")
    small = lab.Dataset("csv:SMALL", "S", "csv", edge_bars[:3000])
    check(lab.verdict(lab.evaluate(EDGE_SPEC, [small], c.skills, "search"), 1, "search")[0] == "insufficient_data", "يكشف البيانات غير الكافية")
    hs = lab.evaluate(EDGE_SPEC, [S], c.skills, "holdout")
    check(lab.verdict(hs, 1, "holdout")[0] == "rejected" and not hs["real_data"], "بيانات المحاكاة ما تنحسب دليل نهائي")
    fake = dict(re_, wr=70.0, ev=-0.01)
    check(lab.verdict(fake, 1, "search")[0] == "rejected", "نسبة الفوز لحالها مو دليل (EV سالب = رفض)")
    check(E.quality()["ok"] and not lab.Dataset("csv:BAD", "B", "csv", [[1, 1, 1, 1, 1]] * 3000).quality()["ok"], "مراقب جودة البيانات")

    # ---------- 7) تعاون عدة وكلاء: المسار الكامل لين قرار القائد ----------
    c.extra = [E]
    c.reload_datasets()
    sid = c.strat_add({"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}, "test", "creator", name="EDGE")
    c.submit("critique", {"sid": sid}, 5, "test", key="critique:%d" % sid)
    c.run_until_idle(60)
    st = c.strat(sid)
    ev = c.evidence(sid)
    who = {r[0] for r in c.st.rows("SELECT DISTINCT agent FROM tasks WHERE payload LIKE ?", ('%"sid": ' + str(sid) + '%',))}
    check(st["status"] == "forward", "المسار الكامل: ناقد ← تصميم ← اختبار ← إحصاء ← مخاطر ← محجوزة ← إحصاء ← مخاطر ← القائد اعتمدها (%s)" % st["status"])
    check(ev.get("critic") == "pass" and ev.get("search") == "promising" and ev.get("holdout") == "validated" and ev.get("risk_holdout") == "approve",
          "القرار مبني على أدلة محفوظة لكل مرحلة")
    check(len(who) >= 6, "تعاون عدة وكلاء على نفس الاستراتيجية (%d وكلاء)" % len(who))
    check(c.st.one("SELECT 1 FROM experiments WHERE strategy_id=? AND stage='search' AND design LIKE '%preregistered%'", (sid,)), "التجربة مصممة ومسجلة قبل التنفيذ")

    # ---------- 8) التعلّم ----------
    L = c.st.kv_get("learn")
    check(L.get("f:streak", {}).get("pos", 0) >= 1, "التعلّم: النتائج حدّثت أوزان المؤشرات")
    w = c.weighted_feats(random.Random(1))
    check(sum(1 for f in w if f["id"] == "streak") > sum(1 for f in w if f["id"] == "rsi"), "التعلّم يغيّر السلوك: المؤشر الناجح ينختار أكثر")
    check(c.st.one("SELECT 1 FROM knowledge WHERE kind='verified' AND source LIKE 'تجربة%'"), "النتيجة المثبتة صارت معرفة «مثبتة» بدليلها")
    bad = c.strat_add({"tf": 60, "h": 60, "dir": "SELL", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}, "test", "creator", name="ANTI")
    c.submit("critique", {"sid": bad}, 5, "test", key="critique:%d" % bad)
    c.run_until_idle(60)
    check(c.strat(bad)["status"] == "rejected" and c.st.one("SELECT 1 FROM experiments WHERE strategy_id=? AND verdict='rejected'", (bad,)),
          "الاستراتيجية الفاشلة ترفض وتجربتها تنحفظ (ما تنحذف)")

    # ---------- 9) التداول المباشر ----------
    t, o, h, l, cl = E.candles(60)
    hit = None
    for i in range(len(t) - 300, len(t) - 10):
        x = c.skills.compute("streak", (t[:i + 1], o[:i + 1], h[:i + 1], l[:i + 1], cl[:i + 1]))[-1]
        if x is not None and x < -2.5:
            hit = i
            break
    host = FakeHost(edge_bars)
    c.host = host
    host.t = t[hit] + 60 + 1
    c.live["t"] = 0
    out = c.live_step(host.t)
    check(out and out[0]["sid"] == sid and not host.placed, "الاختبار المباشر: إشارة على الأسعار الحية تنسجّل بدون فلوس")
    c.live["t"] = 0
    check(not c.live_step(host.t), "نفس الإشارة ما تتكرر")
    host.t += 200
    c.live["t"] = 0
    c.live_step(host.t)
    check(c.st.val("SELECT result FROM live_signals WHERE strategy_id=? AND mode='paper'", (sid,)) in ("win", "loss", "tie"), "الإشارة تنحسم من السعر الحقيقي بعد المدة")
    for k in range(32):
        c.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, result, mode) VALUES (?,?,?,?,?,?,?)",
                  (1000 + k, sid, "EURUSD_otc", "BUY", 60, "win" if k % 3 else "loss", "paper"))
    c.submit("live_review", {}, 6, "test", key="lr1")
    c.run_until_idle(20)
    check(c.strat(sid)["status"] == "live", "بعد نجاح الاختبار المباشر + المخاطر ← القائد يعتمد التنفيذ")
    host.t = t[hit] + 60 + 1
    c.live["seen"].clear()
    c.live["t"] = 0
    c.live_strats()
    c.live["strats_t"] = 0
    c.live_step(host.t)
    check(len(host.placed) == 1 and host.placed[0][2] == "BUY" and host.placed[0][3] == 60, "تنفيذ فعلي: صفقة الذكاء انرسلت لمنفّذ الحساب")
    check(c.st.one("SELECT 1 FROM live_signals WHERE mode='exec' AND trade_id='T1'"), "صفقة التنفيذ تنسجّل برقمها")
    risk = c.agent("risk")
    check(risk.gate(dict(host.state, ai_hour=10 ** 6, open=10 ** 6), sid) is None and security.LIMITS["ai_max_open"] == 0,
          "بدون حد (الأساس): عدد الصفقات بالساعة والمفتوحة ما يمنع")
    security.set_limit("ai_max_trades_hour", 6)
    security.set_limit("ai_max_open", 1)
    check(risk.gate(dict(host.state, demo=False, connected=False), sid) and risk.gate(dict(host.state, real=True, real_ok=False), sid) and risk.gate(dict(host.state, ai_hour=security.LIMITS["ai_max_trades_hour"]), sid)
          and risk.gate(dict(host.state, pnl=-30), sid) and risk.gate(dict(host.state, open=1), sid) and risk.gate(host.state, sid) is None,
          "فيتو المخاطر (لو حطيت حد): حساب حقيقي / حد الساعة / حد الخسارة / صفقة مفتوحة = منع")
    check(risk.gate(dict(host.state, pnl=-10 ** 6, stop_loss=0), sid) is None, "حد الخسارة اليومي 0 = بدون حد (ما يمنع)")
    security.load_limits({})
    host.state["ai_hour"] = 99
    security.set_limit("ai_max_trades_hour", 6)
    c.live["seen"].clear()
    c.live["t"] = 0
    c.live_step(host.t)
    check(len(host.placed) == 1 and c.st.one("SELECT 1 FROM activity WHERE kind='live_signal'"), "المخاطر منعت الصفقة الثانية (ولا وكيل يتجاوزها)")
    security.load_limits({})
    host.t += 700
    c.live["t"] = 0
    c.live_step(host.t)
    check(c.st.val("SELECT result FROM live_signals WHERE mode='exec' AND trade_id='T1'") == "win", "نتيجة صفقة التنفيذ من المنصة")
    for k in range(25):
        c.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, result, mode) VALUES (?,?,?,?,?,?,?)", (5000 + k, sid, "X", "BUY", 60, "loss", "paper"))
    c.submit("live_review", {}, 6, "test", key="lr2")
    c.run_until_idle(10)
    check(c.strat(sid)["status"] == "suspended", "المخاطر توقف الاستراتيجية لو انهار أداؤها المباشر")

    # ---------- 10) المهارات ----------
    good = "def feature(t, o, h, l, c):\n    x = rsi(c, 7)\n    return [None if v is None else v - 50.0 for v in x]\n"
    okk, rep = c.skills.create("t_rsi7c", "RSI7 centered", "test", good, "test")
    check(okk and c.skills.get("t_rsi7c")["status"] == "approved", "صنع مهارة واختبارها واعتمادها")
    look = "def feature(t, o, h, l, c):\n    return [c[i + 1] - c[i] if i + 1 < len(c) else None for i in range(len(c))]\n"
    okk2, rep2 = c.skills.create("t_cheat", "cheat", "test", look, "test")
    check(not okk2 and rep2["checks"]["causal"] is False and c.skills.get("t_cheat") is None, "مهارة تشوف المستقبل = ترفض")
    for evil in ("import os\ndef feature(t,o,h,l,c):\n    return c", "def feature(t,o,h,l,c):\n    open('x','w')\n    return c",
                 "def feature(t,o,h,l,c):\n    return c.__class__"):
        check(not security.validate_code(evil)[0], "البيئة المعزولة ترفض كود خطر")
    okl, msg = security.run_sandboxed("def feature(t,o,h,l,c):\n    while True:\n        pass\n", [{"t": [1], "o": [1], "h": [1], "l": [1], "c": [1]}], timeout=2)
    check(not okl and "الوقت" in msg, "حد الوقت بالبيئة المعزولة")
    c.submit("skill_request", {"why": "test"}, 5, "test", key="sk1", agent="skill_creator")
    c.run_until_idle(5)
    check(c.st.one("SELECT 1 FROM skills WHERE author='skill_creator'"), "صانع المهارات صنع مهارة من قالب واختبرها")

    # ---------- 11) مصنع الوكلاء ----------
    gap = {"type": "agent", "key": "test:candles", "why": "اختبار", "focus": {"family": "candles"}}
    r = c.factory.handle_need(gap, c.agent("architect"))
    aid = r["agent"]
    check(c.agent(aid).status == "trial" and c.st.one("SELECT 1 FROM agent_versions WHERE agent_id=?", (aid,)), "المصنع: وكيل جديد بمواصفات وإصدار (تحت التجربة)")
    n_strat = c.st.val("SELECT COUNT(*) FROM strategies", (), 0)
    tr_ = c.factory.trial(aid, seed=5)
    check(tr_["status"] in ("active", "rejected") and c.agent(aid).stats.get("trial") and
          c.st.val("SELECT COUNT(*) FROM experiments WHERE sandbox=1 AND stage='agent_trial'", (), 0) == 2 * TRIAL_K and
          c.st.val("SELECT COUNT(*) FROM strategies", (), 0) == n_strat, "تجربة معزولة ومقارنة بخط الأساس (ما تلمس المسار الرسمي)")
    a = c.agent(aid)
    a.status = "active"
    a.save()
    c.reload_agents()
    v = c.factory.update(aid, {"instructions": "تعليمات أدق"}, "تحسين")
    check(v == 2 and c.agent(aid).instructions == "تعليمات أدق", "تحديث الوكيل = إصدار جديد")
    okb, _ = c.factory.rollback(aid)
    check(okb and c.agent(aid).version == 1 and c.agent(aid).instructions != "تعليمات أدق", "الرجوع لإصدار سابق")
    check(c.factory.pause(aid)[0] and c.agent(aid).status == "paused" and not c._candidates("create", aid), "إيقاف وكيل (ما يستلم مهام)")
    check(not c.factory.pause("risk")[0], "وكيل المخاطر ما يتوقف")
    check(c.factory.resume(aid)[0] and c.agent(aid).status == "active", "إعادة تشغيل وكيل")

    # ---------- 12) التطور الذاتي ----------
    rr = c.evo.run(key="risk.max_dd")
    check(rr.get("refused") and c.st.one("SELECT 1 FROM activity WHERE kind='evolution_refused'"), "التطور ممنوع من تعديل الحدود المحمية")
    try:
        security.LIMITS["real_needs_consent"] = False
        check(False, "LIMITS قابلة للتعديل مباشرة!")
    except TypeError:
        check(security.LIMITS["real_needs_consent"] is True, "الحدود ما تتعدل إلا عبر قواعدها")
    check(not security.set_limit("real_needs_consent", False)[0] and not security.set_limit("alpha", 0.2)[0] and
          not security.set_limit("min_trades_validation", 50)[0] and security.set_limit("alpha", 0.02)[0] and
          not security.set_limit("ai_max_open", -1)[0], "قواعد الحدود: موافقة الحقيقي ثابتة، معايير الإثبات تتشدد بس")
    security.load_limits({})
    rr2 = c.evo.run(key="account.AMOUNT")
    check(rr2.get("refused"), "التطور ممنوع من حدود حسابك (المبلغ وحد الخسارة) ومفاتيحه")
    before = json.dumps(c.cfg, sort_keys=True)
    rr = c.evo.run(key="max_conds", value=1, seed=3)
    row = c.st.one("SELECT status FROM config_versions ORDER BY id DESC LIMIT 1")
    check(rr["backup"] and os.path.exists(rr["backup"]) and row[0] in ("accepted", "rolled_back") and
          ((json.dumps(c.cfg, sort_keys=True) != before) == rr["accepted"]), "التطور: نسخة احتياطية ← تجربة ← قبول أو رجوع تلقائي")
    c.set_cfg(dict(DEFAULT_CFG, max_conds=3))
    c.st.kv_set("evo_watch", {"ts": time.time() - 10, "prev": DEFAULT_CFG, "change": "test", "base_rate": 0.5})
    for k in range(30):
        c.st.exec("INSERT INTO strategies (ts, name, spec, spec_hash, status, metrics, live) VALUES (?,?,?,?,?,?,?)",
                  (time.time(), "x", "{}", "evo%d" % k, "rejected", "{}", "{}"))
    check(c.evo.post_check() and c.cfg["max_conds"] == DEFAULT_CFG["max_conds"], "رجوع تلقائي لو الأداء الحقيقي ساء بعد التطوير")

    # ---------- 13) الموارد ----------
    rs = Resources(min_free_mb=10 ** 9)
    check(not rs.admit(heavy=True) and rs.deferred == 1, "حدود الموارد: المهمة الثقيلة تتأجل لو الذاكرة قليلة")
    snap = c.res.snapshot()
    check(snap["ram_total"] and snap["workers"] >= 1, "مراقب الموارد يقرا الذاكرة")
    c.res.min_free_mb = 10 ** 9
    c.st.exec("DELETE FROM tasks")
    c.submit("backtest", {"sid": sid, "eid": 1}, 5, "test", heavy=True)
    check(not c.step() and c.st.val("SELECT status FROM tasks WHERE kind='backtest'") == "queued", "العقل المركزي يأجل الثقيل بدل ما يخنق الجهاز")
    c.res.min_free_mb = 1200
    c.st.exec("DELETE FROM tasks")

    # ---------- 14) تيليجرام ----------
    host2 = FakeHost(edge_bars)
    adm = {"uid": "1", "admin": True, "ai_trade": False}
    pages = ["ai"] + [p for p, _ in tg.PAGES] + ["ai:a:master", "ai:a:" + aid, "ai:st:%d" % sid, "ai:sk:rsi", "ai:sk:t_rsi7c", "ai:kb:verified", "ai:ag:all"]
    allcb = []
    for p in pages:
        text, kb, toast = tg.screen(c, host2, p, dict(adm))
        check(text and len(text) <= 4000 and kb, "تيليجرام: صفحة %s" % p)
        allcb += [b["callback_data"] for row in kb for b in row]
    check(all(len(x.encode()) <= 64 for x in allcb), "كل أزرار تيليجرام ضمن حد 64 بايت")
    text, kb, toast = tg.screen(c, host2, "ai:ap:" + aid, {"uid": "2", "admin": False, "ai_trade": False})
    check(text is None and toast == "للمسؤول بس" and c.agent(aid).status == "active", "أوامر الإدارة للمسؤول بس")
    text, kb, toast = tg.screen(c, host2, "ai:ap:" + aid, dict(adm))
    check(c.agent(aid).status == "paused" and "إيقاف" in toast, "المسؤول يوقف وكيل من تيليجرام")
    tg.screen(c, host2, "ai:lt", dict(adm))
    check(host2.ai_on is True, "تفعيل تنفيذ الذكاء من تيليجرام")
    check("نتائج" in tg.search_reply(c, "streak"), "بحث الذاكرة من تيليجرام")
    text, _, _ = tg.screen(c, host2, "ai", dict(adm))
    check("الوكلاء" in text and "RAM" in text and "آخر تعلّم" in text and "آخر تطور" in text, "اللوحة: العدادات والموارد وآخر تعلّم وتطور")

    # ---------- 14أ) محرك التعلّم v2 ----------
    from .learning import LearningEngine, cusum, crossover, reward
    le = c.learn
    check(isinstance(le, LearningEngine) and reward("promising", -1) == 1 and reward("rejected", 0.1) == 0.3 and reward("rejected", -0.1) == 0,
          "التعلّم v2: مكافأة ناعمة (واعدة 1، موجبة غير كافية 0.3، سالبة 0)")
    c.st.kv_set("bandit", {})
    for _ in range(30):
        le.update(["f:rsi", "fam:oscillator"], 1.0)
        le.update(["f:hour", "fam:time"], 0.0)
    rng_ = random.Random(5)
    pool = [f for f in c.feats() if f["id"] in ("rsi", "hour")]
    wts = le.feat_weights(rng_, pool, 0.1)
    check(sum(1 for f in wts if f["id"] == "rsi") > 2 * sum(1 for f in wts if f["id"] == "hour"), "Thompson: المؤشر اللي ينجح ينختار أكثر بوضوح")
    wf = c.weighted_feats(random.Random(6))
    check(sum(1 for f in wf if f["id"] == "rsi") > sum(1 for f in wf if f["id"] == "hour"), "المبتكر يستخدم محرك التعلّم v2 فعليًا")
    a0 = le.arms()["f:rsi"]
    for _ in range(200):
        le.update(["f:rsi"], 0.0)
    check(le.mean("f:rsi") < 0.3 and a0[0] > le.arms()["f:rsi"][0], "النسيان: لو السوق تغيّر، الأدلة القديمة تضعف ويتكيّف")
    for _ in range(25):
        le.update(["tfh:300:300", "dir:SELL"], 1.0)
        le.update(["tfh:15:15", "dir:BUY"], 0.0)
    picks = [le.pick_tfh(random.Random(k), c.cfg) for k in range(40)]
    check(picks.count((300, 300)) > 25 and sum(le.pick_dir(random.Random(k)) == "SELL" for k in range(40)) > 30, "يختار الإطار/المدة/الاتجاه من الأدلة")
    sp1 = {"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "rsi", "p": {"n": 14}, "op": "<", "th": 30}]}
    sp2 = {"tf": 30, "h": 30, "dir": "SELL", "conds": [{"f": "zscore", "p": {"n": 20}, "op": ">", "th": 2}]}
    ch = crossover(sp1, sp2, random.Random(1))
    check(len(ch["conds"]) == 2 and {x["f"] for x in ch["conds"]} == {"rsi", "zscore"} and (ch["tf"], ch["dir"]) in ((60, "BUY"), (30, "SELL")),
          "التهجين الجيني يدمج شروط أبوين")
    al, at, _ = cusum(["win"] * 20 + ["loss"] * 15, 0.6)
    check(al and at >= 20 and not cusum(["win", "loss", "win"] * 20, 0.6)[0], "CUSUM يكشف التدهور ويتجاهل التذبذب العادي")
    check(c.skills.compute("eff_ratio", c.datasets()[0].candles(60))[-1] is not None if c.datasets() else True, "مؤشرات نظام السوق (ترند/تذبذب)")
    c.st.kv_set("calib", {"n": 4, "shrink": -0.2})
    check(le.projected_ev(0.1) < 0, "المعايرة: EV المتوقع مباشرة = الاختبار × معامل الانكماش")
    c.st.kv_set("calib", None)
    rfl = le.reflect(seed=3)
    check(rfl["lessons"] and rfl["hypotheses"] >= 1 and c.st.one("SELECT 1 FROM hypotheses WHERE origin='تأمل ذاتي'") and
          c.st.one("SELECT 1 FROM knowledge WHERE title LIKE 'درس:%'"), "التأمل: دروس بالذاكرة + فرضيات جديدة من الأدلة (بدون نموذج لغوي)")
    c.st.kv_set("bandit", {})

    # Qwen 3.5 عبر Ollama وهمي: التفضيل، think=false، التنزيل التلقائي، وفرضيات Qwen تتحقق قبل ما تنقبل
    import http.server
    import threading as _th
    from .models import ModelRouter, strip_think
    seen = {"pull": [], "gen": []}
    have = {"models": [{"name": "llama3.2:3b", "size": 2e9}]}

    class OH(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _j(self, o):
            b_ = json.dumps(o).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b_)))
            self.end_headers()
            self.wfile.write(b_)

        def do_GET(self):
            self._j(have)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/pull":
                seen["pull"].append(body["model"])
                if body["model"].startswith("qwen3.5"):
                    have["models"].append({"name": body["model"], "size": 6.6e9})
                return self._j({"status": "success"})
            seen["gen"].append(body)
            ideas = {"ideas": [{"why": "rsi oversold in chop", "tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "rsi", "op": "<", "th": 25}]},
                               {"why": "bad feature", "tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "nope", "op": "<", "th": 1}]},
                               {"why": "bad threshold", "tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "rsi", "op": "<", "th": 999}]}]}
            self._j({"response": "<think>hmm</think>" + json.dumps(ideas)})
    srv_o = http.server.ThreadingHTTPServer(("127.0.0.1", 0), OH)
    _th.Thread(target=srv_o.serve_forever, daemon=True).start()
    rt = ModelRouter(c.st, url="http://127.0.0.1:%d" % srv_o.server_address[1], vram_gb=8)
    pl = rt.auto_pull(block=True)
    check(pl["state"] == "done" and seen["pull"][0] == "qwen3.5:9b" and rt.probe(force=True) and rt.has_preferred(),
          "Ollama بدون Qwen 3.5 ← ينزّل qwen3.5:9b تلقائي (كرت 8GB)")
    check(rt.pick("plan").startswith("qwen3.5"), "Qwen 3.5 هو المختار للمهام")
    old_router = c.router
    c.router = rt
    hy = c.learn.hypotheses_llm(["الأقوى: RSI"], [], random.Random(1))
    c.router = old_router
    check(hy and len(hy) == 1 and hy[0][1]["conds"][0]["f"] == "rsi" and seen["gen"][-1]["think"] is False,
          "فرضيات Qwen: يرفض المؤشر غير الموجود والعتبة برا المجال، والتفكير مطفي (think=false)")
    check(strip_think("<think>x</think>{}") == "{}" and ModelRouter(c.st, url="http://127.0.0.1:9", vram_gb=8).auto_pull()["state"] == "no_ollama",
          "بدون Ollama: يقول بوضوح إنه مو موجود")
    srv_o.shutdown()

    # ---------- 14ب) ضبط الحدود من النتائج الفعلية + تطوير الكود الذاتي ----------
    security.load_limits({})
    for k in range(40):
        c.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, result, mode) VALUES (?,?,?,?,?,?,?)",
                  (time.time(), sid, "X", "BUY", 60, "win" if k % 4 == 0 else "loss", "exec"))
    ra = c.evo.adapt_limits()
    check(ra.get("applied") and security.LIMITS["ai_max_trades_hour"] < 6 and security.LIMITS["alpha"] < 0.05 and c.cfg["limits"],
          "خسارة فعلية واضحة ← يشدّد حدوده بنفسه (أقل صفقات + إثبات أقوى)")
    check(c.evo.adapt_limits().get("skipped"), "ما يعيد الضبط بدون نتائج جديدة")
    okr, _ = c.evo.rollback_last("test")
    check(okr and security.LIMITS["alpha"] == 0.05, "الرجوع عن ضبط الحدود")
    c.st.exec("DELETE FROM live_signals WHERE mode='exec' AND sym='X'")

    from .codevo import CodeEvolution, boot_guard
    proj = os.path.abspath("proj")
    os.makedirs(os.path.join(proj, "zintchi_ai"))
    files = {"pocket_bot.py": "import sys\nfrom zintchi_ai import mod\n\n\ndef run_tests():\n    assert mod.f(2) == 4\n"
                              "    print('كل الاختبارات نجحت ✔')\n\n\nif '--test' in sys.argv:\n    run_tests()\n",
             "zintchi_ai/__init__.py": "", "zintchi_ai/mod.py": "def f(x):\n    return x * 2\n", "zintchi_ai/codevo.py": "# guardian\n",
             "zintchi_ai/tests.py": "# tests\n"}
    for f, t in files.items():
        with open(os.path.join(proj, f), "w", encoding="utf-8") as fh:
            fh.write(t)
    cv = CodeEvolution(c, root=proj, backup_dir=os.path.join(proj, "bk"), timeout=60)

    def src(f):
        return open(os.path.join(proj, f), encoding="utf-8").read()
    check("zintchi_ai/codevo.py" not in cv.targets() and "zintchi_ai/mod.py" in cv.targets(), "الحارس مو من الملفات القابلة للتعديل")
    r1 = cv.apply({"file": "zintchi_ai/mod.py", "old": "return x * 2", "new": "return x + x", "why": "test"}, source="test")
    check(r1["ok"] and "x + x" in src("zintchi_ai/mod.py") and os.path.exists(r1["backup"]) and c.st.kv_get("code_pending")["id"] == r1["id"],
          "تعديل كود نجح بالاختبارات ← نسخة احتياطية + تطبيق + ينتظر إعادة التشغيل")
    r2 = cv.apply({"file": "zintchi_ai/mod.py", "old": "return x + x", "new": "return x * 3", "why": "bad"}, source="test")
    check(not r2["ok"] and "x + x" in src("zintchi_ai/mod.py") and
          c.st.val("SELECT status FROM code_versions WHERE id=?", (r2["id"],)) == "failed_tests", "تعديل يكسر الاختبارات ← ما ينطبق")
    bad = [({"file": "zintchi_ai/mod.py", "old": "return x + x", "new": "return x +"}, "يترجم"),
           ({"file": "zintchi_ai/codevo.py", "old": "# guardian", "new": "# x"}, "الحارس"),
           ({"file": "zintchi_ai/tests.py", "old": "# tests", "new": "# x"}, "الحارس"),
           ({"file": "pocket_bot.py", "old": "assert mod.f(2) == 4", "new": "pass"}, "الاختبار"),
           ({"file": "zintchi_ai/mod.py", "old": "return x + x", "new": "return x + x  # 123456789:" + "A" * 35}, "توكن"),
           ({"file": "../evil.py", "old": "a", "new": "b"}, "مو من المشروع"),
           ({"file": "zintchi_ai/mod.py", "old": "not there", "new": "b"}, "مرة")]
    check(all(bw in (cv.validate(p)[1] or "") for p, bw in bad), "يرفض: كود ما يترجم / الحارس / تعديل الاختبارات / توكن / ملف برا المشروع / نص غير موجود")
    ok_rb, _ = cv.rollback(why="test")
    check(ok_rb and "x * 2" in src("zintchi_ai/mod.py") and not c.st.kv_get("code_pending"), "الرجوع اليدوي عن تعديل الكود")
    os.makedirs(os.path.join(proj, "inbox", "patches"))
    with open(os.path.join(proj, "inbox", "patches", "p1.json"), "w", encoding="utf-8") as fh:
        json.dump({"file": "zintchi_ai/mod.py", "old": "return x * 2", "new": "return 2 * x", "why": "من inbox"}, fh)
    cy = cv.cycle(use_llm=False)
    check(cy["applied"] and cy["applied"][0]["ok"] and "2 * x" in src("zintchi_ai/mod.py") and
          not os.path.exists(os.path.join(proj, "inbox", "patches", "p1.json")), "تعديلات inbox/patches تمر بنفس الطريق")
    check(cv.cycle(use_llm=False)["skipped"], "ما يطبّق تعديل ثاني وفيه واحد ينتظر إعادة التشغيل")
    cv.on_boot()
    check(c.st.kv_get("code_watch") and not c.st.kv_get("code_pending"), "بعد التشغيل: التعديل تحت المراقبة")
    check(boot_guard(proj, os.path.abspath(c.st.path), code=0, uptime=5) is None and
          boot_guard(proj, os.path.abspath(c.st.path), code=1, uptime=999) is None, "الحارس ما يرجّع لو الخروج طبيعي أو الطيحة متأخرة")
    g = boot_guard(proj, os.path.abspath(c.st.path), code=1, uptime=8)
    check(g and "x * 2" in src("zintchi_ai/mod.py") and not c.st.kv_get("code_watch") and
          c.st.val("SELECT status FROM code_versions WHERE id=?", (g["rolled_back"],)) == "auto_rollback", "الحارس: البوت طاح بعد التعديل ← رجوع تلقائي")
    r3 = cv.apply({"file": "zintchi_ai/mod.py", "old": "return x * 2", "new": "return x << 1", "why": "t3"}, source="test")
    cv.on_boot()
    c.st.kv_set("code_watch", {"id": r3["id"], "boot": time.time() - 7200})
    for _ in range(12):
        c.st.log("error", "خطأ تجريبي")
    pc = cv.post_check()
    check(pc and pc.get("auto_rollback") == r3["id"] and "x * 2" in src("zintchi_ai/mod.py"), "زادت الأخطاء بعد التعديل ← رجوع تلقائي")
    c.st.exec("DELETE FROM activity WHERE msg='خطأ تجريبي'")
    p_, why_ = cv.propose_llm(random.Random(1))
    check(p_ is None and "Ollama" in why_, "بدون نموذج لغوي: يقول بوضوح إنه ما يقدر يولّد كود (ما يسوي بديل وهمي)")
    text, _, _ = tg.screen(c, host2, "ai:cd", dict(adm))
    check("تطوير الكود" in text and "الحارس" in text, "صفحة تطوير الكود بتيليجرام")

    # ---------- 15) النسخ الاحتياطي والاسترجاع ----------
    zp = c.backup("test")
    n_k = c.st.val("SELECT COUNT(*) FROM knowledge", (), 0)
    c.mem.add("opinion", "temporary note after backup", source="test")
    c.st.restore(zp)
    check(c.st.val("SELECT COUNT(*) FROM knowledge", (), 0) == n_k, "الاسترجاع من النسخة الاحتياطية")
    import zipfile
    check({"zintchi_ai.db", "knowledge.json", "experiments.json"} <= set(zipfile.ZipFile(zp).namelist()), "النسخة فيها القاعدة + تصدير JSON")

    # ---------- 16) التشغيل بالخلفية، الإيقاف، وإعادة التشغيل ----------
    c.host = None
    c.extra = []
    c.reload_datasets()
    c.start()
    t0 = time.time()
    while time.time() - t0 < 20 and not c.st.one("SELECT 1 FROM tasks WHERE kind='plan' AND status='done'"):
        time.sleep(0.2)
    check(c.st.one("SELECT 1 FROM tasks WHERE kind='plan' AND status='done'"), "النظام شغّال بالخلفية (القائد خطط)")
    c.stop()
    check(not any(th.is_alive() for th in c.threads), "إيقاف النظام")
    c.submit("memory_maint", {}, 1, "test", key="restart-me")
    c.st.exec("UPDATE tasks SET status='running' WHERE key='restart-me'")
    n_agents, n_kn = len(c.agents), c.st.val("SELECT COUNT(*) FROM knowledge", (), 0)
    c.close()
    c2 = Core(host=None, path="ai.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False)
    check(len(c2.agents) == n_agents and c2.agent(aid) is not None and c2.st.val("SELECT COUNT(*) FROM knowledge", (), 0) == n_kn,
          "بعد إعادة التشغيل: الوكلاء والمعرفة باقية")
    check(c2.st.val("SELECT status FROM tasks WHERE key='restart-me'") == "queued", "المهام المقطوعة ترجع للطابور")
    check(c2.strat(sid)["status"] == "suspended" and c2.st.val("SELECT COUNT(*) FROM activity", (), 0) > 50, "الاستراتيجيات وسجل النشاط محفوظة")
    ids = [r[0] for r in c2.st.activity(50)]
    check(ids == sorted(ids, reverse=True) and all(r[1] for r in c2.st.activity(50)), "سجل النشاط: كل حدث برقم ووقت")
    c2.close()


if __name__ == "__main__":
    t = time.time()
    n = run(verbose="-q" not in sys.argv)
    print("✅ اختبارات الذكاء: %d نجحت (%.1fث)" % (n, time.time() - t))
