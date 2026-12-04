# -*- coding: utf-8 -*-
"""WEB INTELLIGENCE — تعلّم ذاتي مستمر من الإنترنت كامل، بدون ما تضغط أي زر.
  • مصادر مجانية بدون مفاتيح: arXiv، ويكيبيديا (بحث)، بحث الويب العام (DuckDuckGo)، Reddit، Stack Exchange (Quant)،
    Hacker News، GitHub. المصدر يتختار بسحب Thompson من «كم معرفة/فرضية طلعت منه» — والمصدر اللي يفشل يتجنّب لحاله.
  • دراسة مستمرة لكل وكيل (agent_study): كل وكيل عنده مجال (الناقد ← الإفراط بالتحسين، المخاطر ← التراجع…)، يدرس موضوع منه،
    ويرجع لنقاط ضعفه هو (أخطاءه الأخيرة). كل دراسة تزيد خبرته (XP) ومستواه، والمعرفة تنربط فيه.
  • توليد مهارات من نفسه: لما يقرأ عن مؤشر ما عنده (MACD، Williams %R، CCI، Keltner، Aroon، Ichimoku…) يبنيه كمهارة
    من مكتبة كود جاهزة ومحكمة، ويمر بنفس الفحص والبيئة المعزولة والاختبارات (ما ينعتمد بدون نجاح). وبعدها البحث يطلع فرضيات بالمؤشر الجديد.
  • اكتشاف مواضيع جديدة: المصطلحات اللي تتكرر بالمصادر وما انبحثت تدخل أجندة البحث.
كل معلومة تبدأ «غير مؤكدة» — والمختبر هو اللي يحكم. ما فيه محتوى مدفوع ولا تسجيل دخول لأي موقع."""
import html
import json
import math
import random
import re
import time
import urllib.parse

# ---------- المجال اللي يدرسه كل وكيل ----------
AGENT_DOMAINS = {
    "master": ["ensemble decision making trading signals", "meta learning trading strategy selection"],
    "research": ["new technical indicators short term trading", "binary options strategy research", "intraday forex patterns study"],
    "market": ["market regime detection intraday", "volatility regime classification", "trend versus range detection"],
    "price_action": ["price action trading patterns statistics", "support resistance bounce probability", "candlestick reversal patterns accuracy"],
    "creator": ["profitable short term trading rules", "combining indicators trading strategy", "mean reversion versus momentum short horizon"],
    "critic": ["overfitting trading strategies detection", "data snooping bias backtest", "why backtests fail live trading"],
    "backtest": ["backtesting pitfalls look ahead bias", "walk forward analysis", "realistic backtest transaction costs"],
    "stats": ["statistical significance trading strategy", "multiple hypothesis testing finance", "bootstrap confidence interval returns"],
    "risk": ["drawdown control position sizing", "kelly criterion binary outcomes", "risk of ruin trading"],
    "learning": ["online learning trading adaptation", "concept drift financial time series", "reinforcement learning trading lessons"],
    "skill_creator": ["technical indicator formula", "custom indicator design", "oscillator construction trading"],
    "architect": ["multi agent trading system design", "specialist models ensemble trading"],
    "memory": ["knowledge management research notes", "contradictory evidence trading research"],
    "evaluator": ["evaluating trading model performance", "forecast evaluation brier score"],
    "data_quality": ["financial data quality outliers", "tick data cleaning gaps"],
    "designer": ["experiment design trading research", "preregistration out of sample testing"],
    "specialist": ["short term trading edge", "intraday pattern research"],
}
# الفرق (تنظيم الوكلاء)
TEAMS = {
    "🧭 القيادة": ["master"],
    "🔬 البحث والسوق": ["research", "market", "price_action"],
    "🧪 الابتكار": ["creator", "designer", "skill_creator", "specialist"],
    "⚖️ التحقق": ["critic", "backtest", "stats"],
    "🛡 المخاطر": ["risk"],
    "⚙️ التشغيل والتعلّم": ["learning", "memory", "evaluator", "data_quality", "architect"],
}
SOURCES = ("arxiv", "web", "wiki", "reddit", "stackexchange", "hn", "github")
SRC_AR = {"arxiv": "arXiv", "web": "بحث الويب", "wiki": "ويكيبيديا", "reddit": "Reddit", "stackexchange": "Stack Exchange",
          "hn": "Hacker News", "github": "GitHub"}
SRC_REL = {"web": 0.35, "wiki": 0.45, "reddit": 0.25, "stackexchange": 0.4, "hn": 0.3, "github": 0.35}

# ---------- مكتبة مؤشرات يبنيها بنفسه لما يقرأ عنها (كود محكم يمر بالبيئة المعزولة) ----------
_HH = "    hh = [max(h[max(0, i-{n}+1):i+1]) for i in range(len(c))]\n    ll = [min(l[max(0, i-{n}+1):i+1]) for i in range(len(c))]\n"
INDICATOR_LIB = {
    "lib_macd_hist": (r"\bmacd\b", "MACD (الهستوجرام)", "def feature(t, o, h, l, c):\n"
                      "    f = ema(list(c), 12)\n    s = ema(list(c), 26)\n"
                      "    m = [f[i] - s[i] for i in range(len(c))]\n    g = ema(m, 9)\n"
                      "    return [None if i < 35 or c[i] == 0 else (m[i] - g[i]) / c[i] * 10000.0 for i in range(len(c))]\n",
                      [(">", 0.0, "BUY", "MACD فوق خط الإشارة ← زخم صاعد"), ("<", 0.0, "SELL", "MACD تحت خط الإشارة ← زخم نازل")]),
    "lib_williams_r": (r"williams\s*%?\s*r\b|williams percent", "Williams %R", "def feature(t, o, h, l, c):\n" + _HH.format(n=14) +
                       "    return [None if i < 13 or hh[i] == ll[i] else -100.0 * (hh[i] - c[i]) / (hh[i] - ll[i]) for i in range(len(c))]\n",
                       [("<", -85.0, "BUY", "Williams %R تشبع بيع ← ارتداد"), (">", -15.0, "SELL", "Williams %R تشبع شراء ← ارتداد")]),
    "lib_cci": (r"commodity channel|\bcci\b", "CCI", "def feature(t, o, h, l, c):\n"
                "    tp = [(h[i] + l[i] + c[i]) / 3.0 for i in range(len(c))]\n    m = sma(tp, 20)\n    out = [None] * len(c)\n"
                "    for i in range(len(c)):\n        if m[i] is None:\n            continue\n"
                "        md = sum(abs(x - m[i]) for x in tp[i-19:i+1]) / 20.0\n        out[i] = None if md == 0 else (tp[i] - m[i]) / (0.015 * md)\n"
                "    return out\n",
                [("<", -150.0, "BUY", "CCI منخفض جدًا ← ارتداد"), (">", 150.0, "SELL", "CCI مرتفع جدًا ← ارتداد")]),
    "lib_keltner_pos": (r"keltner", "موقع السعر بقناة Keltner", "def feature(t, o, h, l, c):\n"
                        "    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1])) for i in range(1, len(c))]\n"
                        "    a = sma(tr, 20)\n    e = ema(list(c), 20)\n"
                        "    return [None if a[i] is None or a[i] == 0 else (c[i] - e[i]) / (2.0 * a[i]) for i in range(len(c))]\n",
                        [("<", -1.0, "BUY", "تحت قناة Keltner ← ارتداد"), (">", 1.0, "SELL", "فوق قناة Keltner ← ارتداد")]),
    "lib_aroon_osc": (r"\baroon\b", "Aroon Oscillator", "def feature(t, o, h, l, c):\n    out = [None] * len(c)\n    for i in range(25, len(c)):\n"
                      "        ih = 0\n        il = 0\n        for k in range(26):\n"
                      "            if h[i-25+k] >= h[i-25+ih]:\n                ih = k\n            if l[i-25+k] <= l[i-25+il]:\n                il = k\n"
                      "        out[i] = 100.0 * (ih - il) / 25.0\n    return out\n",
                      [(">", 70.0, "BUY", "Aroon صاعد قوي ← استمرار"), ("<", -70.0, "SELL", "Aroon نازل قوي ← استمرار")]),
    "lib_ichimoku_tk": (r"ichimoku|tenkan|kijun", "Ichimoku (تنكن - كيجن)", "def feature(t, o, h, l, c):\n    out = [None] * len(c)\n"
                        "    for i in range(25, len(c)):\n        if c[i] == 0:\n            continue\n"
                        "        tk = (max(h[i-8:i+1]) + min(l[i-8:i+1])) / 2.0\n        kj = (max(h[i-25:i+1]) + min(l[i-25:i+1])) / 2.0\n"
                        "        out[i] = (tk - kj) / c[i] * 10000.0\n    return out\n",
                        [(">", 0.0, "BUY", "تنكن فوق كيجن ← صعود"), ("<", 0.0, "SELL", "تنكن تحت كيجن ← نزول")]),
    "lib_cmo": (r"chande momentum|\bcmo\b", "Chande Momentum (CMO)", "def feature(t, o, h, l, c):\n    out = [None] * len(c)\n"
                "    for i in range(14, len(c)):\n"
                "        d = [c[j] - c[j-1] for j in range(i-13, i+1)]\n        u = sum(x for x in d if x > 0)\n        w = -sum(x for x in d if x < 0)\n"
                "        out[i] = None if u + w == 0 else 100.0 * (u - w) / (u + w)\n    return out\n",
                [("<", -50.0, "BUY", "CMO تشبع بيع ← ارتداد"), (">", 50.0, "SELL", "CMO تشبع شراء ← ارتداد")]),
    "lib_heikin_trend": (r"heikin.?ashi", "اتجاه Heikin Ashi", "def feature(t, o, h, l, c):\n    out = [None] * len(c)\n    ho = o[0]\n    hc = c[0]\n    run = 0.0\n"
                         "    for i in range(len(c)):\n        nc = (o[i] + h[i] + l[i] + c[i]) / 4.0\n        no = (ho + hc) / 2.0 if i > 0 else o[0]\n"
                         "        ho = no\n        hc = nc\n        d = 1.0 if nc > no else -1.0 if nc < no else 0.0\n"
                         "        run = run + d if (run >= 0 and d > 0) or (run <= 0 and d < 0) else d\n"
                         "        out[i] = None if i < 3 else run\n    return out\n",
                         [("<", -4.0, "BUY", "سلسلة شموع هايكن آشي حمراء طويلة ← ارتداد"), (">", 4.0, "SELL", "سلسلة هايكن آشي خضراء طويلة ← ارتداد")]),
    "lib_donchian_width": (r"donchian|squeeze|channel width", "عرض قناة Donchian", "def feature(t, o, h, l, c):\n" + _HH.format(n=20) +
                           "    return [None if i < 19 or c[i] == 0 else (hh[i] - ll[i]) / c[i] * 10000.0 for i in range(len(c))]\n",
                           [("<", 20.0, "BUY", "قناة ضيقة (انضغاط) ← اختراق محتمل (نختبر)")]),
    "lib_accel": (r"accelerat|rate of change of momentum|second derivative", "تسارع الزخم", "def feature(t, o, h, l, c):\n"
                  "    r = [None if i < 5 or c[i-5] == 0 else (c[i] - c[i-5]) / c[i-5] * 10000.0 for i in range(len(c))]\n"
                  "    return [None if i < 10 or r[i] is None or r[i-5] is None else r[i] - r[i-5] for i in range(len(c))]\n",
                  [(">", 0.0, "BUY", "الزخم يتسارع صعود ← استمرار"), ("<", 0.0, "SELL", "الزخم يتسارع نزول ← استمرار")]),
}
# مصطلحات تداول تنضاف لأجندة البحث لما تتكرر بالمصادر وما انبحثت
TERM_LEX = [r"order flow", r"liquidity (?:grab|sweep|pool)", r"fair value gap", r"break of structure", r"market structure", r"supply (?:and|&) demand zone",
            r"fibonacci retracement", r"pivot points?", r"divergence", r"three white soldiers", r"morning star", r"inside bar", r"opening range",
            r"session overlap", r"news spike", r"martingale", r"mean reversion", r"momentum ignition", r"volatility breakout", r"range expansion",
            r"double (?:top|bottom)", r"head and shoulders", r"trendline break", r"moving average ribbon", r"parabolic sar", r"stochastic rsi",
            r"bollinger squeeze", r"heikin ashi", r"renko", r"ichimoku", r"keltner", r"aroon", r"williams %r", r"\bcci\b", r"\bmacd\b"]


def strip_html(t):
    t = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", t or "")
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


class WebIntel:
    def __init__(s, core):
        s.c = core
        s.st = core.st

    @property
    def fetch(s):
        return s.c.research.fetch

    # ---------- المصادر ----------
    def src_web(s, q, n=3):
        """بحث ويب عام (DuckDuckGo HTML — بدون مفتاح) ← يقرأ أول صفحات النتائج."""
        page = s.fetch("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q}))
        out = []
        for m in re.finditer(r'(?s)<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>(.*?)(?=<a[^>]+class="result__a"|$)', page):
            href, title, rest = m.group(1), strip_html(m.group(2)), m.group(3)
            if "uddg=" in href:
                href = urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.urlsplit(href).query).get("uddg", [href])[0])
            if not href.startswith("http") or re.search(r"\.(pdf|zip|exe)$", href, re.I) or "duckduckgo.com" in href:
                continue
            sn = re.search(r'(?s)class="result__snippet"[^>]*>(.*?)</a>', rest)
            out.append({"title": title, "url": href, "snip": strip_html(sn.group(1)) if sn else ""})
            if len(out) >= 8:
                break
        docs = []
        for r in out[:n]:
            txt = r["snip"]
            try:
                body = strip_html(s.fetch(r["url"]))[:6000]
                if len(body) > 200:
                    txt = body
            except Exception:
                pass
            docs.append({"title": r["title"][:200], "text": txt, "url": r["url"], "date": time.strftime("%Y-%m-%d"), "type": "web", "source": "الويب"})
        for r in out[n:6]:
            if r["snip"]:
                docs.append({"title": r["title"][:200], "text": r["snip"], "url": r["url"], "date": time.strftime("%Y-%m-%d"), "type": "web",
                             "source": "الويب (مقتطف)"})
        return docs

    def src_wiki(s, q):
        d = json.loads(s.fetch("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": 3})))
        docs = []
        for r in ((d.get("query") or {}).get("search") or [])[:2]:
            try:
                docs += s.c.research.wikipedia(r["title"].replace(" ", "_"))
            except Exception:
                docs.append({"title": r["title"], "text": strip_html(r.get("snippet", "")), "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(r["title"]),
                             "date": "", "type": "wikipedia", "source": "Wikipedia"})
        for x in docs:
            x["type"] = "wiki"
        return docs

    def src_reddit(s, q):
        d = json.loads(s.fetch("https://www.reddit.com/search.json?" + urllib.parse.urlencode({"q": q, "limit": 8, "sort": "relevance"})))
        out = []
        for ch in ((d.get("data") or {}).get("children") or [])[:8]:
            p = ch.get("data") or {}
            txt = (p.get("selftext") or "")[:3000]
            if len(txt) < 80:
                continue
            out.append({"title": p.get("title", "")[:200], "text": txt, "url": "https://www.reddit.com" + p.get("permalink", ""),
                        "date": time.strftime("%Y-%m-%d", time.gmtime(p.get("created_utc", 0) or 0)), "type": "reddit", "source": "Reddit r/" + p.get("subreddit", "")})
        return out

    def src_stackexchange(s, q):
        d = json.loads(s.fetch("https://api.stackexchange.com/2.3/search/excerpts?" + urllib.parse.urlencode(
            {"order": "desc", "sort": "relevance", "q": q, "site": "quant", "pagesize": 8})))
        return [{"title": strip_html(it.get("title", ""))[:200], "text": strip_html(it.get("body") or it.get("excerpt") or "")[:3000],
                 "url": "https://quant.stackexchange.com/q/%s" % it.get("question_id", ""), "date": time.strftime("%Y-%m-%d", time.gmtime(it.get("creation_date", 0) or 0)),
                 "type": "stackexchange", "source": "Quant Stack Exchange"} for it in (d.get("items") or [])[:8]]

    def src_hn(s, q):
        d = json.loads(s.fetch("https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({"query": q, "tags": "story", "hitsPerPage": 8})))
        out = []
        for h_ in (d.get("hits") or [])[:8]:
            txt = strip_html(h_.get("story_text") or "") or h_.get("title", "")
            out.append({"title": (h_.get("title") or "")[:200], "text": txt[:3000], "url": h_.get("url") or "https://news.ycombinator.com/item?id=%s" % h_.get("objectID"),
                        "date": (h_.get("created_at") or "")[:10], "type": "hn", "source": "Hacker News"})
        return out

    def src_github(s, q):
        d = json.loads(s.fetch("https://api.github.com/search/repositories?" + urllib.parse.urlencode({"q": q, "sort": "stars", "per_page": 8})))
        return [{"title": it.get("full_name", "")[:200], "text": (it.get("description") or "")[:1500] + " · topics: " + ", ".join(it.get("topics") or []),
                 "url": it.get("html_url", ""), "date": (it.get("pushed_at") or "")[:10], "type": "github", "source": "GitHub"}
                for it in (d.get("items") or [])[:8] if it.get("description")]

    def search(s, src, q):
        if src == "arxiv":
            return s.c.research.arxiv(q, 6)
        return getattr(s, "src_" + src)(q)

    # ---------- اختيار المصدر (Thompson) ----------
    def src_stats(s):
        return s.st.kv_get("web_src_stats") or {}

    def pick_source(s, rng):
        st = s.src_stats()
        best, bv = None, -1.0
        for src in SOURCES:
            d = st.get(src) or {}
            docs, useful, err = d.get("docs", 0), d.get("useful", 0), d.get("err", 0)
            if err >= 3 and time.time() - d.get("err_t", 0) < 6 * 3600:      # فشل 3 مرات ورا بعض ← يرتاح 6 ساعات
                continue
            v = rng.betavariate(1 + useful, 1 + max(0, docs - useful) // 3)
            if v > bv:
                best, bv = src, v
        return best or "arxiv"

    def note_src(s, src, docs=0, useful=0, err=None):
        st = s.src_stats()
        d = st.setdefault(src, {})
        if err:
            d["err"], d["err_t"], d["last_err"] = d.get("err", 0) + 1, time.time(), str(err)[:120]
        else:
            d["err"] = 0
            d["docs"] = d.get("docs", 0) + docs
            d["useful"] = d.get("useful", 0) + useful
        d["n"] = d.get("n", 0) + 1
        s.st.kv_set("web_src_stats", st)

    # ---------- توليد مهارات واكتشاف مواضيع من النصوص ----------
    def discover(s, docs, agent):
        text = " ".join(("%s %s" % (d["title"], d["text"])).lower() for d in docs)
        made = []
        existing = {r[0] for r in s.st.rows("SELECT DISTINCT id FROM skills")}
        for sid, (pat, name, code, ideas) in INDICATOR_LIB.items():
            if sid not in existing and re.search(pat, text, re.I):
                tid = s.c.submit("skill_request", {"lib": sid, "why": "قرأ عن %s بالمصادر" % name}, 5, agent, key="skill_lib:" + sid,
                                 agent="skill_creator")
                if tid:
                    made.append(sid)
                    s.st.log("discovery", "💡 %s قرأ عن «%s» وما عنده ← طلب يبنيها كمهارة" % (agent, name), agent=agent)
        topics = []
        for pat in TERM_LEX:
            m = re.search(pat, text, re.I)
            if m:
                term = m.group(0).lower()
                q = "%s short term trading statistics" % term
                if s._novel(q):
                    s.c.research.agenda_push(q, "مصطلح تكرر بالمصادر: %s" % term)
                    topics.append(term)
            if len(topics) >= 2:
                break
        return made, topics

    def _novel(s, q):
        seen = s.st.kv_get("query_seen") or {}
        ag = [a["q"] for a in s.c.research.agenda()]
        return q not in seen and q not in ag

    # ---------- الدراسة المستمرة لكل وكيل ----------
    def next_agent(s):
        """الدور: كل الوكلاء النشطين بالتسلسل (والأقل خبرة يجي قبل)."""
        ags = [a for a in s.c.agent_objs() if a.status == "active"]
        if not ags:
            return None
        last = s.st.kv_get("study_last") or {}
        return min(ags, key=lambda a: (last.get(a.id, 0), a.stats.get("xp", 0)))

    def study_query(s, a, rng):
        base = list(AGENT_DOMAINS.get(a.kind) or AGENT_DOMAINS["specialist"])
        focus = (a.params or {}).get("focus")
        if focus:
            base.insert(0, "%s short term trading" % str(focus).replace("_", " "))
        weak = [x[1] for x in a.recall("failed", 5)] + [x[1] for x in a.recall("unreachable", 3)]
        if weak and rng.random() < 0.3:
            return "%s %s" % (base[0], "common mistakes"), "نقطة ضعف: %s" % str(weak[-1])[:60]
        seen = (s.st.kv_get("study_seen") or {}).get(a.id, {})
        q = min(base, key=lambda x: seen.get(x, 0))
        return q, "مجال الوكيل"

    def study(s, agent_id=None, rng=None):
        rng = rng or random.Random()
        a = s.c.agent(agent_id) if agent_id else s.next_agent()
        if a is None:
            return {"skipped": "ما فيه وكيل"}
        last = s.st.kv_get("study_last") or {}
        last[a.id] = time.time()
        s.st.kv_set("study_last", last)
        q, why = s.study_query(a, rng)
        src = s.pick_source(rng)
        s.st.kv_set("study_now", {"agent": a.id, "name": a.name, "q": q, "src": src, "why": why, "ts": time.time()})
        if not s.c.online:
            return {"agent": a.id, "skipped": "بحث الإنترنت مطفي"}
        try:
            docs = s.search(src, q)
        except Exception as e:
            s.note_src(src, err="%s: %s" % (type(e).__name__, e))
            a.remember("unreachable", "%s: %s" % (src, str(e)[:80]))
            s.st.log("research_error", "📚 %s ما قدر يقرأ من %s (%s) — يجرب مصدر ثاني المرة الجاية" % (a.name, SRC_AR.get(src, src), str(e)[:80]),
                     agent=a.id)
            return {"agent": a.id, "src": src, "q": q, "err": str(e)[:120]}
        for d in docs:
            d.setdefault("type", src)
        r = s.c.research.ingest(docs, s.c.feats(), a.id, lambda why_, spec, d, kid: s.c.hyp_add(
            why_, spec, "%s: %s" % (d["source"], d["title"][:80]), kid, a.id, topic="study:" + a.kind))
        made, topics = s.discover(docs, a.id)
        useful = r["knowledge"] + 3 * r["hypotheses"] + 3 * len(made)
        s.note_src(src, len(docs), min(len(docs), r["knowledge"] // 2 + r["hypotheses"] + len(made)))
        seen = s.st.kv_get("study_seen") or {}
        seen.setdefault(a.id, {})[q] = time.time()
        s.st.kv_set("study_seen", seen)
        qs = s.st.kv_get("query_seen") or {}
        qs[q] = time.time()
        s.st.kv_set("query_seen", qs)
        xp = a.stats.get("xp", 0) + len(docs) + 2 * r["knowledge"] + 5 * r["hypotheses"] + 8 * len(made)
        a.stats["xp"] = xp
        a.stats["level"] = 1 + int(math.sqrt(xp / 25.0))
        a.stats["studied"] = a.stats.get("studied", 0) + 1
        urls = [d["url"] for d in docs if d.get("url")][:20]
        kn = [k for k, in s.st.rows("SELECT id FROM knowledge WHERE url IN (%s) ORDER BY id DESC" % ",".join("?" * len(urls)), urls)] if urls else []
        a.params["knowledge"] = (kn + [k for k in (a.params.get("knowledge") or []) if k not in kn])[:40]
        a.remember("studied", [q, src, len(docs), r["knowledge"], r["hypotheses"], made])
        s.st.log("study", "📚 %s درس «%s» من %s: %d مصدر · %d معرفة · %d فرضية%s%s · مستواه %d" % (
            a.name, q, SRC_AR.get(src, src), len(docs), r["knowledge"], r["hypotheses"],
            (" · مهارات جديدة: " + ", ".join(made)) if made else "", (" · مواضيع جديدة: " + ", ".join(topics)) if topics else "",
            a.stats["level"]), agent=a.id)
        return {"agent": a.id, "q": q, "src": src, "why": why, "docs": len(docs), "knowledge": r["knowledge"], "hypotheses": r["hypotheses"],
                "skills": made, "topics": topics, "xp": xp, "level": a.stats["level"], "useful": useful}

    # ---------- للعرض ----------
    def view(s):
        st = s.src_stats()
        ags = sorted(s.c.agent_objs(), key=lambda a: -a.stats.get("xp", 0))
        return {"now": s.st.kv_get("study_now"), "sources": {k: st.get(k, {}) for k in SOURCES},
                "agents": [(a.id, a.name, a.stats.get("level", 1), a.stats.get("xp", 0), a.stats.get("studied", 0)) for a in ags],
                "lib": {sid: v[1] for sid, v in INDICATOR_LIB.items()},
                "built": [r[0] for r in s.st.rows("SELECT DISTINCT id FROM skills WHERE id LIKE 'lib_%' AND status='approved'")]}
