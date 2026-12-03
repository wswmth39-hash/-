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
    c = Core(host=None, path="ai.db", online=True, llm=False, inbox="inbox", backup_dir="bk", workers=1, fetch=fake_fetch)
    check(len(c.agents) == 16 and all(a.status == "active" for a in c.agents.values()), "16 وكيل أساسي نشط بهويات وأهداف وصلاحيات")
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
    check(len(host.placed) == 1 and host.placed[0][2] == "BUY" and host.placed[0][3] == 60, "تنفيذ فعلي: صفقة الذكاء انرسلت لمنفّذ الحساب (ديمو)")
    check(c.st.one("SELECT 1 FROM live_signals WHERE mode='exec' AND trade_id='T1'"), "صفقة التنفيذ تنسجّل برقمها")
    risk = c.agent("risk")
    check(risk.gate(dict(host.state, demo=False), sid) and risk.gate(dict(host.state, ai_hour=security.LIMITS["ai_max_trades_hour"]), sid)
          and risk.gate(dict(host.state, pnl=-30), sid) and risk.gate(dict(host.state, open=1), sid) and risk.gate(host.state, sid) is None,
          "فيتو المخاطر: حساب حقيقي / حد الساعة / حد الخسارة / صفقة مفتوحة = منع")
    host.state["ai_hour"] = 99
    c.live["seen"].clear()
    c.live["t"] = 0
    c.live_step(host.t)
    check(len(host.placed) == 1 and c.st.one("SELECT 1 FROM activity WHERE kind='live_signal'"), "المخاطر منعت الصفقة الثانية (ولا وكيل يتجاوزها)")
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
        security.LIMITS["demo_only"] = False
        check(False, "LIMITS قابلة للتعديل!")
    except TypeError:
        check(security.LIMITS["demo_only"] is True, "الحدود المحمية ثابتة برمجيًا")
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
    c2 = Core(host=None, path="ai.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1)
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
