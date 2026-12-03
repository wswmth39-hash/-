# -*- coding: utf-8 -*-
"""AUTONOMOUS LEARNING ENGINE — البحث من مصادر مجانية وقانونية فقط:
  • arXiv (أوراق علمية مفتوحة — API رسمي مجاني)
  • Wikipedia (ملخصات المفاهيم — REST API مجاني)
  • مجلد inbox: ملفات .txt/.md تحطها أنت (كتب، ملاحظات، مقالات حفظتها)
كل معلومة تنحفظ مع مصدرها وتاريخها ودرجة ثقة، وتبدأ «غير مؤكدة». الأفكار القابلة للاختبار تتحول لفرضيات بلغة الاستراتيجيات
(مو لنتائج) — والمختبر هو اللي يحكم. ما فيه سكربنغ لمواقع تمنعه، ولا محتوى مدفوع."""
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = "ZintchiResearch/5.0 (research bot; local use)"
RELIABILITY = {"arxiv": 0.55, "wikipedia": 0.45, "inbox": 0.5, "llm": 0.3, "internal": 0.6}
QUERIES = ["short-term price predictability foreign exchange", "mean reversion intraday returns", "momentum high frequency returns",
           "technical analysis trading rules profitability", "candlestick patterns predictive power", "relative strength index trading rule",
           "bollinger bands mean reversion", "volatility clustering intraday", "time of day effects intraday returns",
           "binary options returns", "data snooping technical trading rules", "market microstructure short horizon return reversal"]
WIKI = ["Technical_analysis", "Mean_reversion_(finance)", "Momentum_(finance)", "Relative_strength_index", "Bollinger_Bands",
        "Candlestick_pattern", "Stochastic_oscillator", "Volatility_clustering", "Data_dredging", "Kelly_criterion",
        "Efficient-market_hypothesis", "Walk_forward_optimization", "Multiple_comparisons_problem", "Average_true_range"]

# كلمات ← أفكار قابلة للاختبار (مؤشر، اتجاه، شرط). كل فكرة فرضية بس — ما نعتبرها صحيحة حتى تنجح بالمختبر.
IDEA_MAP = [
    (r"oversold|overbought|relative strength index|\brsi\b", [("rsi", "<", 25, "BUY", "RSI تشبع بيع ← ارتداد صاعد"), ("rsi", ">", 75, "SELL", "RSI تشبع شراء ← ارتداد نازل")]),
    (r"mean.?revers|reversal|revert", [("zscore", "<", -2.0, "BUY", "انحراف قوي تحت المتوسط ← ارتداد"), ("zscore", ">", 2.0, "SELL", "انحراف قوي فوق المتوسط ← ارتداد")]),
    (r"momentum|trend.?follow|continuation", [("roc", ">", 1.5, "BUY", "زخم صاعد قوي ← استمرار"), ("roc", "<", -1.5, "SELL", "زخم نازل قوي ← استمرار")]),
    (r"bollinger", [("bb_pos", "<", -1.0, "BUY", "تحت نطاق بولينجر ← ارتداد"), ("bb_pos", ">", 1.0, "SELL", "فوق نطاق بولينجر ← ارتداد")]),
    (r"stochastic", [("stoch", "<", 15, "BUY", "ستوكاستك منخفض ← ارتداد"), ("stoch", ">", 85, "SELL", "ستوكاستك مرتفع ← ارتداد")]),
    (r"moving average|crossover|\bema\b|\bsma\b", [("ema_cross", ">", 0.5, "BUY", "المتوسط السريع فوق البطيء ← صعود"), ("ema_cross", "<", -0.5, "SELL", "المتوسط السريع تحت البطيء ← نزول")]),
    (r"engulf", [("engulf", ">", 0.5, "BUY", "ابتلاع شرائي ← صعود"), ("engulf", "<", -0.5, "SELL", "ابتلاع بيعي ← نزول")]),
    (r"hammer|pin.?bar|shadow|wick", [("wick_lower", ">", 0.6, "BUY", "ذيل سفلي طويل (رفض للنزول) ← صعود"), ("wick_upper", ">", 0.6, "SELL", "ذيل علوي طويل ← نزول")]),
    (r"breakout|channel|donchian|support|resistance", [("range_pos", ">", 0.95, "BUY", "كسر أعلى المدى ← استمرار"), ("range_pos", "<", 0.05, "SELL", "كسر أدنى المدى ← استمرار")]),
    (r"volatility (cluster|regime)|garch|atr", [("atr_rank", ">", 0.8, "BUY", "تقلب عالي (نختبر الاتجاهين)"), ("atr_rank", "<", 0.2, "SELL", "تقلب منخفض (نختبر الاتجاهين)")]),
    (r"time.of.day|intraday seasonal|session|opening", [("hour", ">", 12, "BUY", "أثر توقيت الجلسة (نختبر)")]),
    (r"consecutive|run(s)? of|streak", [("streak", "<", -4, "BUY", "سلسلة شموع حمراء طويلة ← ارتداد"), ("streak", ">", 4, "SELL", "سلسلة شموع خضراء طويلة ← ارتداد")]),
]
LESSON_MAP = [  # دروس منهجية (مو استراتيجيات) — تنحفظ كرأي/منهج من المصدر
    (r"data.?snoop|multiple (comparison|testing)|overfit|p-?hacking", "خطر الإفراط في التحسين: الاختبارات الكثيرة تطلع نتائج بالصدفة — لازم تصحيح وعينة محجوزة"),
    (r"transaction cost|spread|slippage", "التكاليف (السبريد/العائد الناقص) ممكن تمسح أي أفضلية صغيرة"),
    (r"efficient.market|random walk", "فرضية كفاءة السوق: الأفضلية بالمدى القصير نادرة وصغيرة لو موجودة"),
    (r"out.of.sample|walk.forward", "الحكم يكون على بيانات ما انشافت أثناء التصميم"),
]


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


class Research:
    def __init__(s, store, memory, router=None, inbox="inbox", fetch=None, online=True):
        s.st, s.mem, s.router, s.inbox = store, memory, router, inbox
        s.fetch = fetch or http_get
        s.online = online
        s.last_err = ""

    # ---------- المصادر ----------
    def arxiv(s, query, n=8):
        url = "http://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": "all:%s" % query, "start": 0, "max_results": n,
                                                                             "sortBy": "relevance"})
        root = ET.fromstring(s.fetch(url))
        ns = {"a": "http://www.w3.org/2005/Atom"}
        out = []
        for e in root.findall("a:entry", ns):
            out.append({"title": " ".join((e.findtext("a:title", "", ns) or "").split()), "text": " ".join((e.findtext("a:summary", "", ns) or "").split()),
                        "url": (e.findtext("a:id", "", ns) or "").strip(), "date": (e.findtext("a:published", "", ns) or "")[:10], "type": "arxiv",
                        "source": "arXiv"})
        return out

    def wikipedia(s, title):
        d = json.loads(s.fetch("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title)))
        return [{"title": d.get("title", title), "text": d.get("extract", ""), "url": (d.get("content_urls") or {}).get("desktop", {}).get("page", ""),
                 "date": (d.get("timestamp") or "")[:10], "type": "wikipedia", "source": "Wikipedia"}]

    def inbox_docs(s):
        out = []
        if not os.path.isdir(s.inbox):
            os.makedirs(s.inbox, exist_ok=True)
            return out
        for fn in sorted(os.listdir(s.inbox)):
            p = os.path.join(s.inbox, fn)
            if not fn.lower().endswith((".txt", ".md")) or not os.path.isfile(p):
                continue
            key = "file://%s@%d" % (fn, int(os.path.getmtime(p)))
            if s.st.one("SELECT 1 FROM sources WHERE url=?", (key,)):
                continue
            with open(p, encoding="utf-8", errors="replace") as f:
                txt = f.read(200000)
            for i in range(0, max(1, len(txt)), 3000):        # نقسّم الملف لمقاطع
                out.append({"title": "%s (جزء %d)" % (fn, i // 3000 + 1), "text": txt[i:i + 3000], "url": key, "date": time.strftime("%Y-%m-%d"),
                            "type": "inbox", "source": "ملفك: " + fn})
        return out

    # ---------- الفهم: نص ← معرفة + فرضيات ----------
    def extract(s, doc, feats):
        """يرجع (دروس، أفكار): الأفكار = [(نص، spec)] بشروط على مهارات موجودة فعلاً."""
        text = ("%s. %s" % (doc["title"], doc["text"])).lower()
        ideas, lessons = [], []
        fids = {f["id"] for f in feats}
        for pat, outs in IDEA_MAP:
            if re.search(pat, text):
                for fid, op, th, dr, why in outs:
                    if fid in fids:
                        ideas.append((why, {"tf": 60, "h": 60, "dir": dr, "conds": [{"f": fid, "p": {}, "op": op, "th": th}]}))
        for pat, lesson in LESSON_MAP:
            if re.search(pat, text):
                lessons.append(lesson)
        if s.router is not None and doc["text"]:
            got = s.router.generate("extract", (
                "From this text, extract testable short-term trading rules. Use ONLY these indicator ids: %s. Return JSON "
                '{"rules":[{"claim":"...","f":"id","op":"<"or">","th":number,"dir":"BUY"or"SELL"}]}. If none, return {"rules":[]}.\n\nTEXT:\n%s'
            ) % (", ".join(sorted(fids)), doc["text"][:2500]))
            for r in (got or {}).get("rules", [])[:4] if isinstance(got, dict) else []:
                try:
                    if r["f"] in fids and r["op"] in "<>" and r["dir"] in ("BUY", "SELL"):
                        ideas.append(("(نموذج لغوي) " + str(r.get("claim", ""))[:200],
                                      {"tf": 60, "h": 60, "dir": r["dir"], "conds": [{"f": r["f"], "p": {}, "op": r["op"], "th": float(r["th"])}]}))
                except (KeyError, TypeError, ValueError):
                    continue
        return lessons, ideas

    def ingest(s, docs, feats, agent="research", hyp_cb=None):
        """يحفظ المصادر والمعرفة (غير مؤكدة) ويحوّل الأفكار لفرضيات. يرجع ملخص."""
        n_k = n_h = 0
        for d in docs:
            rel = RELIABILITY.get(d["type"], 0.4)
            lessons, ideas = s.extract(d, feats)
            kid, new = s.mem.add("unverified", d["title"], d["text"][:1500], source=d["source"], source_type=d["type"], url=d["url"],
                                 confidence=rel * 0.6, tags=[d["type"], d.get("date", "")], agent=agent)
            n_k += new
            for ls in lessons:
                _, nw = s.mem.add("opinion", ls, "مستخرج من: %s" % d["title"], source=d["source"], source_type=d["type"], url=d["url"],
                                  confidence=rel * 0.7, tags=["methodology"], agent=agent)
                n_k += nw
            for why, spec in ideas:
                if hyp_cb and hyp_cb(why, spec, d, kid):
                    n_h += 1
            s.st.exec("INSERT OR REPLACE INTO sources (url, title, type, reliability, fetched, n_ideas) VALUES (?,?,?,?,?,?)",
                      (d["url"], d["title"][:200], d["type"], rel, time.time(), len(ideas)))
        return {"docs": len(docs), "knowledge": n_k, "hypotheses": n_h}

    def cycle(s, feats, hyp_cb, agent="research"):
        """دورة بحث وحدة: الملفات المحلية دائمًا + مصدر إنترنت واحد بالدور (لو مسموح)."""
        docs = s.inbox_docs()
        src_note = "inbox"
        if s.online:
            i = int(s.st.kv_get("research_i", 0) or 0)
            s.st.kv_set("research_i", i + 1)
            try:
                if i % 3 == 2:
                    docs += s.wikipedia(WIKI[(i // 3) % len(WIKI)])
                    src_note = "Wikipedia"
                else:
                    docs += s.arxiv(QUERIES[i % len(QUERIES)])
                    src_note = "arXiv: " + QUERIES[i % len(QUERIES)]
                s.last_err = ""
            except Exception as e:
                s.last_err = "%s: %s" % (type(e).__name__, str(e)[:120])
                s.st.log("research_error", "المصدر ما رد (%s) — نكمل بالملفات المحلية" % s.last_err, agent=agent)
        r = s.ingest(docs, feats, agent, hyp_cb)
        r["source"] = src_note
        r["err"] = s.last_err
        return r

    def sources(s, limit=20):
        return s.st.rows("SELECT url, title, type, reliability, fetched, n_ideas FROM sources ORDER BY fetched DESC LIMIT ?", (limit,))
