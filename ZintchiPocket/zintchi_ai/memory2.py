# -*- coding: utf-8 -*-
"""🧠 ZINTCHI MEMORY 2.0 — ذاكرة متعددة الطبقات فوق نفس جدول المعرفة (ما يضيع شي من ذاكرة 5.7).

الطبقات: episodic (تجارب النظام) · semantic (معلومات) · procedural (طرق تنفيذ مجرّبة) · strategic (خطط) · experimental (نتائج تجارب)
         · social (خبرات التعاون بين الوكلاء) · failure (أخطاء وحلولها).
النطاق: shared (مشتركة) · agent:<id> (خاصة بوكيل) · project:<id> (خاصة بمشروع — ما يشوفها مشروع ثاني).

سياسات مكتوبة (تنطبق بالكود، مو وصف):
  • بوابة التلوّث: مصدر موثوقيته < 0.3 ← «حجر» (ما يطلع بالاسترجاع العادي).
    معلومة تعارض معرفة مؤكدة/تجريبية ومصدرها أضعف ← حجر + رابط «يتعارض»، والمؤكدة ما تتغيّر.
  • التعارض: نفس الادعاء بإشارة معاكسة (يرتفع/ينخفض، يزيد/يقل، نفي…) — مو بس تشابه كلمات.
  • الأرشفة (ما فيه حذف): غير متحقق منها أو رأي، ما انستخدمت، وعمرها > 30 يوم ← archived. الحجر > 60 يوم ← archived.
  • الدمج: حلقة (مشكلة، طريقة) نجحت ≥3 مرات بنسبة ≥70% ← إجراء (procedural) «للمشكلة X استخدم Y» مع الدليل."""
import math
import re
import time

from .memory import cos, hvec, text_hash, tokens
from .store import jd, jl

LAYERS = {"episodic": "🎞 تجارب النظام", "semantic": "📘 معلومات", "procedural": "🛠 طرق تنفيذ", "strategic": "♟ خطط واستراتيجيات",
          "experimental": "🧪 نتائج تجارب", "social": "🤝 خبرات تعاون", "failure": "🩹 أخطاء وحلولها"}
POLICY = {"quarantine_below": 0.3, "archive_unused_days": 30, "archive_quarantine_days": 60, "proc_min_n": 3, "proc_min_rate": 0.7}
MIGRATIONS = ("ALTER TABLE knowledge ADD COLUMN layer TEXT", "ALTER TABLE knowledge ADD COLUMN scope TEXT",
              "ALTER TABLE knowledge ADD COLUMN uses INTEGER DEFAULT 0", "ALTER TABLE knowledge ADD COLUMN last_used REAL",
              "ALTER TABLE knowledge ADD COLUMN reliability REAL")

# أزواج متضادة: الكلمة ← (المفتاح الموحّد، الإشارة)
_ANT = [("increase", "decrease"), ("increases", "decreases"), ("up", "down"), ("rise", "fall"), ("rises", "falls"), ("higher", "lower"),
        ("more", "less"), ("true", "false"), ("buy", "sell"), ("bullish", "bearish"), ("positive", "negative"), ("win", "lose"),
        ("wins", "loses"), ("profitable", "unprofitable"), ("works", "fails"), ("above", "below"), ("strong", "weak"),
        ("يرتفع", "ينخفض"), ("يزيد", "يقل"), ("صعود", "هبوط"), ("ارتفاع", "انخفاض"), ("أعلى", "أقل"), ("رابحة", "خاسرة"),
        ("يربح", "يخسر"), ("صحيح", "خطأ"), ("شراء", "بيع"), ("ينجح", "يفشل"), ("قوي", "ضعيف"), ("موجب", "سالب")]
ANT = {}
for _a, _b in _ANT:
    ANT[_a], ANT[_b] = (_a, 1), (_a, -1)
NEG = {"not", "no", "never", "doesn't", "don't", "isn't", "aren't", "cannot", "without", "لا", "ليس", "ليست", "ما", "مو", "لم", "لن", "غير", "بدون"}
_W = re.compile(r"[a-z0-9'؀-ۿ]+", re.I)


def claim(text):
    """الادعاء الموحّد: (مجموعة الكلمات بعد توحيد المتضادات، الإشارة ±1)."""
    sign, words = 1, set()
    for w in _W.findall((text or "").lower()):
        if w in NEG:
            sign = -sign
        elif w in ANT:
            k, sg = ANT[w]
            words.add(k)
            sign *= sg
        elif len(w) > 1:
            words.add(w)
    return words, sign


def contradicts(a, b, min_j=0.6):
    """تعارض = نفس الادعاء تقريبًا (تشابه ≥ 0.6) بإشارة معاكسة."""
    wa, sa = claim(a)
    wb, sb = claim(b)
    if not wa or not wb:
        return False
    j = len(wa & wb) / float(len(wa | wb))
    return j >= min_j and sa != sb


class Memory2:
    def __init__(s, core):
        s.core = core
        s.st = core.st
        s.mem = core.mem
        for m in MIGRATIONS:
            try:
                s.st.exec(m)
            except Exception:
                pass

    # ---------- الكتابة (مع بوابة التلوّث) ----------
    def put(s, layer, title, body="", source="system", reliability=0.8, scope="shared", kind=None, confidence=None, tags=(), agent="memory"):
        """يرجع {"id", "status": active|quarantine|duplicate, "why"}."""
        assert layer in LAYERS, layer
        kind = kind or {"experimental": "experimental", "failure": "experimental", "episodic": "experimental"}.get(layer, "unverified")
        conf = confidence if confidence is not None else round(0.2 + 0.6 * reliability, 2)
        text = "%s. %s" % (title, body)
        status, why = "active", ""
        if reliability < POLICY["quarantine_below"]:
            status, why = "quarantine", "مصدر ضعيف (موثوقية %.2f)" % reliability
        conflict = None
        for kid, kt, kb, kk, kr in s.st.rows("SELECT id, title, body, kind, COALESCE(reliability, confidence) FROM knowledge WHERE status='active' "
                                             "AND kind IN ('verified','experimental') AND (scope IS NULL OR scope IN ('shared', ?)) "
                                             "ORDER BY id DESC LIMIT 3000", (scope,)):
            if contradicts(text, "%s. %s" % (kt, kb)):
                conflict = (kid, kk, kr or 0)
                break
        if conflict and status == "active" and reliability <= (conflict[2] or 0):
            status, why = "quarantine", "يتعارض مع معرفة %s #%d مصدرها أقوى — ما تغيّرت" % (conflict[1], conflict[0])
        kid, new = s.mem.add(kind, title, body, source=source, source_type=layer, confidence=conf, tags=list(tags) + ["layer:" + layer], agent=agent)
        if not new:
            return {"id": kid, "status": "duplicate", "why": "موجودة من قبل"}
        s.st.exec("UPDATE knowledge SET layer=?, scope=?, reliability=?, status=? WHERE id=?", (layer, scope, float(reliability), status, kid))
        if conflict:
            s.mem.link(kid, conflict[0], "contradicts", 1.0, agent)
        if status == "quarantine":
            s.st.log("memory", "🧯 حجر معلومة: %s — %s" % (title[:80], why), agent=agent, ref=kid)
        return {"id": kid, "status": status, "why": why, "conflict": conflict[0] if conflict else None}

    # ---------- الاسترجاع حسب السياق ----------
    def recall(s, query, k=5, layer=None, scope=None, agent=None, include_quarantine=False):
        """الوكيل يشوف: المشترك + الخاص فيه (+ المشروع لو محدد). الترتيب: تشابه × (0.6 + 0.4 ثقة) + حداثة بسيطة."""
        scopes = ["shared"] + (["agent:" + agent] if agent else []) + ([scope] if scope and scope != "shared" else [])
        q = ("SELECT id, kind, title, body, source, confidence, vec, ts, layer, scope, status FROM knowledge WHERE status IN (%s) "
             "AND (scope IS NULL OR scope IN (%s))" % ("'active','quarantine'" if include_quarantine else "'active'", ",".join("?" * len(scopes))))
        # معرفة انثبت إنها غلط أو قديمة ما تنحقن لأي وكيل: درس انرفض باختباره، أو مهارة تقاعدت/انستبدلت
        q += " AND (tags IS NULL OR (tags NOT LIKE '%\"lesson:rejected\"%' AND tags NOT LIKE '%\"outdated\"%'))"
        a = list(scopes)
        if layer:
            q += " AND layer=?"
            a.append(layer)
        qv = hvec(query)
        qt = set(tokens(query))
        now = time.time()
        rows = s.st.rows(q + " ORDER BY id DESC LIMIT 5000", a)
        docs = [(r, s._toks(r[0], r[2], r[3])) for r in rows]
        N = float(len(docs)) or 1.0
        df = {}
        for _, dt in docs:
            for w in qt & dt:
                df[w] = df.get(w, 0) + 1
        idf = {w: math.log(1 + (N - n + 0.5) / (n + 0.5)) for w, n in df.items()}
        qmax = sum(math.log(1 + (N + 0.5) / 0.5) for _ in qt) or 1.0
        out = []
        for r, dt in docs:
            sim = cos(qv, jl(r[6], []))
            lex = sum(idf.get(w, 0.0) for w in qt & dt) / qmax          # BM25 مبسّط: الكلمة النادرة (اسم/رقم) تثقل أكثر
            rel = 0.4 * sim + 0.6 * lex
            if rel <= 0.03:
                continue
            sc = rel * (0.6 + 0.4 * (r[5] or 0)) + 0.02 / (1 + (now - (r[7] or now)) / 86400.0)
            out.append((sc, r))
        out.sort(key=lambda z: -z[0])
        res = []
        for sc, r in out[:k]:
            s.st.exec("UPDATE knowledge SET uses=COALESCE(uses,0)+1, last_used=? WHERE id=?", (now, r[0]))
            res.append({"id": r[0], "kind": r[1], "title": r[2], "body": r[3], "source": r[4], "confidence": r[5], "score": round(sc, 3),
                        "layer": r[8] or "semantic", "scope": r[9] or "shared", "status": r[10]})
        return res

    def _toks(s, kid, title, body):
        C = s.__dict__.setdefault("_tc", {})
        if kid not in C:
            if len(C) > 20000:
                C.clear()
            C[kid] = set(tokens("%s. %s" % (title, body)))
        return C[kid]

    # ---------- التجارب والفشل والتعاون ----------
    def episode(s, agent, problem, method, ok, why="", scope="shared", data=None):
        """الحلقة حدث (مو ادعاء) ← تنحفظ كل مرة بدون دمج «المكرر»، عشان التكرار نفسه دليل يُحسب."""
        lay = "episodic" if ok else "failure"
        n = (s.st.val("SELECT COUNT(*) FROM knowledge WHERE source='episode' AND tags LIKE ? AND tags LIKE ?",
                      ('%%"problem:%s"%%' % problem, '%%"method:%s"%%' % method), 0) or 0) + 1
        t = "%s: %s بطريقة %s (حلقة %d)" % ("نجاح" if ok else "فشل", problem, method, n)
        body = "%s · %s · %s" % (why, jd(data or {})[:600], time.strftime("%Y-%m-%d %H:%M"))
        tags = ["layer:" + lay, "problem:" + problem, "method:" + method, "ok:%d" % bool(ok)]
        return s.st.exec("INSERT INTO knowledge (ts, kind, title, body, source, source_type, confidence, status, version, vec, tags, hash, evidence, "
                         "layer, scope, reliability, uses) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (time.time(), "experimental", t[:300], body[:4000], "episode", lay, 0.7, "active", 1, jd(hvec(t)), jd(tags),
                          text_hash(t + body + str(time.time())), "[]", lay, scope, 0.9, 0)).lastrowid

    def social(s, a, b, task, ok, note=""):
        return s.put("social", "تعاون %s + %s على %s: %s" % (a, b, task, "ناجح" if ok else "فاشل"), note, source="team", reliability=0.9, agent=a)

    # ---------- الدمج: التجارب ← إجراءات ----------
    def consolidate(s):
        rows = s.st.rows("SELECT tags FROM knowledge WHERE layer IN ('episodic','failure') AND source='episode'")
        agg = {}
        for (tg,) in rows:
            t = {x.split(":", 1)[0]: x.split(":", 1)[1] for x in jl(tg, []) if ":" in x}
            if "problem" in t and "method" in t:
                k = (t["problem"], t["method"])
                n, ok = agg.get(k, (0, 0))
                agg[k] = (n + 1, ok + (t.get("ok") == "1"))
        made = 0
        for (prob, meth), (n, ok) in agg.items():
            if n >= POLICY["proc_min_n"] and ok / float(n) >= POLICY["proc_min_rate"]:
                r = s.put("procedural", "للمشكلة «%s» استخدم «%s»" % (prob, meth), "نجحت %d من %d مرة (دليل من الحلقات المحفوظة)" % (ok, n),
                          source="consolidation", reliability=0.85, kind="experimental", tags=["problem:" + prob, "method:" + meth])
                made += r["status"] == "active"
        return made

    # ---------- التعارضات + الأرشفة + التاريخ ----------
    def conflicts(s, limit=1500):
        rows = s.st.rows("SELECT id, title, body, COALESCE(reliability, confidence) FROM knowledge WHERE status='active' ORDER BY id DESC LIMIT ?", (limit,))
        out = []
        for i, a in enumerate(rows):
            ta = "%s. %s" % (a[1], a[2])
            va = hvec(ta)
            for b in rows[i + 1:]:
                tb = "%s. %s" % (b[1], b[2])
                if cos(va, hvec(tb)) > 0.3 and contradicts(ta, tb):
                    out.append({"a": a[0], "b": b[0], "title": a[1][:80], "stronger": a[0] if (a[3] or 0) >= (b[3] or 0) else b[0]})
                    s.mem.link(a[0], b[0], "contradicts", 1.0, "memory")
        return out

    def archive(s, now=None):
        now = now or time.time()
        a = s.st.exec("UPDATE knowledge SET status='archived' WHERE status='active' AND kind IN ('unverified','opinion') AND COALESCE(uses,0)=0 "
                      "AND ts < ?", (now - POLICY["archive_unused_days"] * 86400,)).rowcount
        b = s.st.exec("UPDATE knowledge SET status='archived' WHERE status='quarantine' AND ts < ?", (now - POLICY["archive_quarantine_days"] * 86400,)).rowcount
        if a or b:
            s.st.log("memory", "🗄 أرشفة (بدون حذف): %d غير مستخدمة · %d من الحجر" % (a, b), agent="memory")
        return {"unused": a, "quarantine": b}

    def history(s, kid):
        """تاريخ تطور معرفة: كل إصداراتها من الأقدم."""
        chain, cur = [], kid
        while cur:
            r = s.st.one("SELECT id, ts, kind, confidence, status, version, parent FROM knowledge WHERE id=?", (cur,))
            if not r:
                break
            chain.append({"id": r[0], "ts": r[1], "kind": r[2], "confidence": r[3], "status": r[4], "version": r[5]})
            cur = r[6]
        return list(reversed(chain))

    def stats(s):
        by = dict(s.st.rows("SELECT COALESCE(layer,'semantic'), COUNT(*) FROM knowledge WHERE status='active' GROUP BY 1"))
        st = dict(s.st.rows("SELECT status, COUNT(*) FROM knowledge GROUP BY status"))
        return {"layers": by, "status": st, "scopes": s.st.val("SELECT COUNT(DISTINCT scope) FROM knowledge", (), 0)}
