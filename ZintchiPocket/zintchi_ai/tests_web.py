# -*- coding: utf-8 -*-
"""اختبارات 5.4 — التعلّم المستمر من الإنترنت (بدون إنترنت فعلي: ردود مصادر مسجّلة بنفس شكلها الحقيقي):
المصادر السبعة · اختيار المصدر وتجنّب الفاشل · دراسة كل وكيل (خبرة/مستوى/معرفة مربوطة) · توليد مهارة من قراءة (مكتبة المؤشرات)
· المهارة الجديدة تطلع لها فرضيات · اكتشاف مواضيع · الجدولة الذاتية بدون أزرار · صفحة تيليجرام.
تشغيل:  python -m zintchi_ai.tests_web"""
import json
import os
import random
import shutil
import tempfile
import time
import urllib.error

from . import security, tg
from .core import Core
from .skills import synth_bars
from .tests import FakeHost, fake_fetch
from .webintel import INDICATOR_LIB, SOURCES, TEAMS, WebIntel, strip_html

DDG = ('<div class="result"><a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fmacd-guide&rut=x">'
       'MACD <b>trading</b> guide</a><a class="result__snippet" href="x">The MACD histogram crossing zero signals momentum.</a></div>'
       '<div class="result"><a rel="nofollow" class="result__a" href="https://example.net/williams">Williams %R explained</a>'
       '<a class="result__snippet" href="y">Williams %R below -80 is oversold; mean reversion follows.</a></div>'
       '<div class="result"><a rel="nofollow" class="result__a" href="https://duckduckgo.com/y.js?ad=1">ad</a></div>')
PAGE = ("<html><head><title>x</title><script>var a=1;</script><style>p{}</style></head><body><h1>MACD guide</h1>"
        "<p>The moving average convergence divergence (MACD) histogram turning positive shows bullish momentum. Traders combine it with "
        "relative strength index oversold readings and Bollinger bands for mean reversion. Overfitting and data snooping are common risks; "
        "always test out of sample. Many traders also watch the Ichimoku tenkan and kijun lines and Fibonacci retracement levels.</p>" + "<p>more text</p>" * 20 +
        "</body></html>")
CANNED = {
    "html.duckduckgo.com": DDG,
    "example.org": PAGE,
    "example.net": "<html><body><p>Williams %R oscillator: readings under -80 mean oversold. A short-lived reversal often follows.</p>" * 5 + "</body></html>",
    "w/api.php": json.dumps({"query": {"search": [{"title": "MACD", "snippet": "<span>Moving average</span> convergence divergence"}]}}),
    "reddit.com": json.dumps({"data": {"children": [{"data": {"title": "Backtested CCI on 1m OTC", "selftext": "I tested the commodity channel index (CCI) on 1 minute "
                                                                 "binary options: below -150 bounce worked 54% of 300 trades, but spread killed it. Overfit warning." * 2,
                                                                 "permalink": "/r/algotrading/x", "subreddit": "algotrading", "created_utc": 1700000000}},
                                                       {"data": {"title": "short", "selftext": "too short", "permalink": "/r/x/y", "subreddit": "x"}}]}}),
    "api.stackexchange.com": json.dumps({"items": [{"title": "Is the <b>Aroon</b> indicator useful?", "body": "<p>The Aroon oscillator measures time since highs "
                                                                                                     "and lows; out of sample it is weak.</p>",
                                                    "question_id": 42, "creation_date": 1700000000}]}),
    "hn.algolia.com": json.dumps({"hits": [{"title": "Keltner channels and volatility breakout", "story_text": "<p>Keltner channel breakout with ATR.</p>",
                                            "url": "https://hn.example/k", "created_at": "2024-02-02T00:00:00Z", "objectID": "1"}]}),
    "api.github.com": json.dumps({"items": [{"full_name": "x/heikin-bot", "description": "Heikin Ashi trend bot with Chande momentum (CMO) filter",
                                             "topics": ["trading", "heikin-ashi"], "html_url": "https://github.com/x/heikin-bot", "pushed_at": "2024-03-03"},
                                            {"full_name": "x/nodesc", "description": None}]}),
}


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_web_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]
    saved = dict(security.LIMITS)

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (5.4): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check)
    finally:
        security.load_limits({k: v for k, v in saved.items()})
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


def _run(check):
    calls, down = [], set()

    def fetch(url, timeout=20):
        calls.append(url)
        for k, v in CANNED.items():
            if k in url:
                if k in down:
                    raise urllib.error.URLError("blocked")
                return v
        return fake_fetch(url, timeout)
    c = Core(host=None, path="web.db", online=True, llm=False, inbox="inbox", backup_dir="bk", workers=1, fetch=fetch, code_evo=False)
    w = c.web
    check(isinstance(w, WebIntel) and set(SOURCES) == {"arxiv", "web", "wiki", "reddit", "stackexchange", "hn", "github"}, "7 مصادر إنترنت مجانية بدون مفاتيح")

    # ---------- 1) كل مصدر يقرأ صح ----------
    d = w.search("web", "macd strategy")
    check(len(d) >= 2 and d[0]["url"] == "https://example.org/macd-guide" and "histogram turning positive" in d[0]["text"] and "var a" not in d[0]["text"]
          and not any("duckduckgo.com" in x["url"] for x in d), "بحث الويب العام: يفك روابط النتائج، يقرأ الصفحة نفسها ويشيل السكربتات والإعلانات")
    check(strip_html("<p>a&amp;b</p><script>x</script>") == "a&b", "تنظيف HTML")
    d = w.search("wiki", "macd")
    check(d and d[0]["type"] == "wiki", "ويكيبيديا: بحث بالموضوع (مو قائمة ثابتة) ثم ملخص الصفحة")
    d = w.search("reddit", "cci")
    check(len(d) == 1 and "commodity channel" in d[0]["text"] and d[0]["source"].startswith("Reddit"), "Reddit: المنشورات الطويلة بس")
    d = w.search("stackexchange", "aroon")
    check(d and "<p>" not in d[0]["text"] and "Aroon" in d[0]["title"], "Stack Exchange (Quant)")
    check(w.search("hn", "keltner")[0]["source"] == "Hacker News", "Hacker News")
    d = w.search("github", "heikin")
    check(len(d) == 1 and "Heikin" in d[0]["text"], "GitHub: المشاريع (بدون وصف ← تنتجاهل)")

    # ---------- 2) اختيار المصدر بالعائد، والفاشل يتجنّب ----------
    for _ in range(3):
        w.note_src("reddit", err="blocked")
    rng = random.Random(1)
    picks = [w.pick_source(rng) for _ in range(200)]
    check("reddit" not in picks and len(set(picks)) >= 4, "مصدر فشل 3 مرات ورا بعض ← يرتاح 6 ساعات (والباقي يتناوب)")
    for _ in range(20):
        w.note_src("stackexchange", 10, 8)
        w.note_src("hn", 10, 0)
    picks = [w.pick_source(random.Random(i)) for i in range(300)]
    check(picks.count("stackexchange") > 3 * picks.count("hn"), "سحب Thompson: المصدر اللي يطلّع معرفة مفيدة ينختار أكثر (%d مقابل %d)" % (
        picks.count("stackexchange"), picks.count("hn")))
    c.st.kv_set("web_src_stats", {})

    # ---------- 3) دراسة الوكيل: خبرة + معرفة + مهارة من القراءة ----------
    critic = c.agent("critic")
    xp0 = critic.stats.get("xp", 0)
    orig_pick = w.pick_source
    w.pick_source = lambda rng: "web"
    try:
        r = w.study("critic", random.Random(3))
    finally:
        w.pick_source = orig_pick
    critic = c.agent("critic")
    check(r["docs"] >= 2 and r["knowledge"] >= 1 and critic.stats["xp"] > xp0 and critic.stats["level"] >= 1 and critic.params.get("knowledge")
          and critic.recall("studied"), "📚 الناقد درس من الويب بنفسه: معرفة جديدة، خبرته زادت (%d xp، مستوى %d)، والمعرفة انربطت فيه" % (
              critic.stats["xp"], critic.stats["level"]))
    check(r["q"] in ("overfitting trading strategies detection", "data snooping bias backtest", "why backtests fail live trading") or "mistakes" in r["q"],
          "الوكيل يدرس من مجاله هو (الناقد ← الإفراط بالتحسين)")
    q = c.st.rows("SELECT payload FROM tasks WHERE kind='skill_request' AND status='queued'")
    libs = {json.loads(p)["lib"] for p, in q if "lib" in json.loads(p)}
    check({"lib_macd_hist", "lib_williams_r"} <= libs, "💡 قرأ عن MACD و Williams %R وما عنده ← طلب يبنيهم كمهارات بنفسه")
    check(r["topics"] and any("fibonacci" in a["q"] or "ichimoku" in a["q"] or "divergence" in a["q"] for a in c.research.agenda()),
          "مصطلحات جديدة تكررت بالمصادر ← دخلت أجندة البحث (%s)" % ", ".join(r["topics"]))
    c.run_until_idle(30)
    built = {r_[0] for r_ in c.st.rows("SELECT id FROM skills WHERE status='approved' AND id LIKE 'lib_%'")}
    check({"lib_macd_hist", "lib_williams_r"} <= built, "🧩 المهارات انبنت ومرت بالفحص والبيئة المعزولة والاختبارات (بدون نموذج لغوي ولا زر)")
    c._feats = None
    les, ideas = c.research.extract({"title": "MACD study", "text": "MACD histogram above zero, Williams %R oversold", "type": "web"}, c.feats())
    check(any(sp["conds"][0]["f"] == "lib_macd_hist" for _, sp in ideas) and any(sp["conds"][0]["f"] == "lib_williams_r" for _, sp in ideas),
          "المهارة الجديدة صارت تطلع لها فرضيات من المصادر الجاية (تعلّم يغيّر السلوك)")

    # ---------- 4) كل مؤشرات المكتبة سليمة ----------
    bars = synth_bars(400)
    bad = []
    for sid, (pat, name, code, outs) in INDICATOR_LIB.items():
        okc, why = security.validate_code(code)
        okr, out = security.run_sandboxed(code, [dict(zip("tohlc", bars)), dict(zip("tohlc", [x[:250] for x in bars]))]) if okc else (False, why)
        causal = okr and not isinstance(out[0], dict) and all((a is None and b is None) or (a is not None and b is not None and abs(a - b) < 1e-9)
                                                                for a, b in zip(out[0][:250], out[1]))
        if not causal:
            bad.append(sid)
    check(not bad and len(INDICATOR_LIB) >= 10, "مكتبة المؤشرات (%d): كلها تمر بالفحص والبيئة المعزولة وما تشوف المستقبل" % len(INDICATOR_LIB))

    # ---------- 5) فشل المصدر ← يتسجل ونقطة ضعف للوكيل ----------
    down.add("reddit.com")
    w.pick_source = lambda rng: "reddit"
    try:
        r2 = w.study("risk", random.Random(4))
    finally:
        w.pick_source = orig_pick
    check(r2.get("err") and c.agent("risk").recall("unreachable") and w.src_stats()["reddit"]["err"] == 1, "مصدر ما رد ← ينسجل للمصدر وللوكيل (بدون انهيار)")
    down.clear()

    # ---------- 6) كل شي من نفسه: الجدولة بدون أزرار ----------
    c.st.kv_set("plan_last", {})
    c.submit("plan", {}, 9, "test", key="plan:web1", agent="master")
    c.run_until_idle(3)
    kinds = {k for k, in c.st.rows("SELECT kind FROM tasks WHERE key LIKE 'agent_study:%' OR key LIKE 'skill_gen:%'")}
    check({"agent_study", "skill_request"} <= kinds, "القائد يجدول بنفسه: دراسة وكيل كل 5 دقايق + مهارة جديدة كل ساعتين (بدون أي زر)")
    n_lib0 = c.st.val("SELECT COUNT(DISTINCT id) FROM skills WHERE id LIKE 'lib_%' AND status='approved'", (), 0)
    c.submit("skill_request", {"why": "توليد دوري (تطوير ذاتي)"}, 3, "test", key="sg:t", agent="skill_creator")
    c.run_until_idle(60)
    n_lib1 = c.st.val("SELECT COUNT(DISTINCT id) FROM skills WHERE id LIKE 'lib_%' AND status='approved'", (), 0)
    check(n_lib1 > n_lib0, "التوليد الدوري يبني مؤشر جديد من المكتبة (%d ← %d)" % (n_lib0, n_lib1))
    for _ in range(4):
        c.submit("agent_study", {}, 3, "test", key="st:%f" % time.time())
        c.run_until_idle(20)
    studied = [a.id for a in c.agent_objs() if a.stats.get("studied")]
    check(len(studied) >= 4, "الدور بين الوكلاء: كل دراسة وكيل مختلف (%d وكلاء درسوا)" % len(studied))
    check(sum(len(v) for v in TEAMS.values()) >= 15, "الوكلاء منظّمين بفرق (قيادة، بحث، ابتكار، تحقق، مخاطر، تشغيل)")

    # ---------- 7) الإنترنت مقفول ← ما يطلب شي ----------
    c.online = False
    n_calls = len(calls)
    r3 = w.study("market")
    check(r3.get("skipped") and len(calls) == n_calls, "بحث الإنترنت مقفول من الإعدادات ← ولا طلب")
    c.online = True

    # ---------- 8) تيليجرام ----------
    host = FakeHost(synth_bars(300))
    text, kb, _ = tg.screen(c, host, "ai:wl", {"uid": "1", "admin": True, "ai_trade": False})
    check("التعلّم المستمر" in text and "المصادر" in text and "مكتبة المؤشرات" in text and "الوكلاء بالفرق" in text, "صفحة 📚 التعلّم المستمر بتيليجرام")
    check(tg.EVO_PAGES[0][0] == "ai:wl", "أول صفحة بمركز التطور")


if __name__ == "__main__":
    import sys
    n = run(verbose="-q" not in sys.argv)
    print("✅ اختبارات 5.4 (التعلّم المستمر من الإنترنت): %d نجحت" % n)
