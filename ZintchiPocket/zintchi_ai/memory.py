# -*- coding: utf-8 -*-
"""LONG TERM INTELLIGENCE MEMORY — أربع طبقات (كلها دائمة في SQLite):
  • SHORT TERM  (stm)          سياق المهام الحالية — تنتهي صلاحيتها لحالها.
  • LONG TERM   (knowledge)    معرفة مصنّفة: verified / hypothesis / opinion / experimental / unverified — مع المصدر والتاريخ والثقة والإصدار.
  • EXPERIMENT  (experiments)  كل التجارب الناجحة والفاشلة (الفاشلة ما تنحذف).
  • SKILL       (skills)       المهارات وإصداراتها وأداؤها.
البحث الدلالي محلي: متجهات hashing (بدون أي مكتبة)، ولو فيه نموذج Embedding محلي (Ollama) يستخدمه كمان."""
import hashlib
import math
import re
import time

from .store import jd, jl

KINDS = {"verified": "✅ مؤكدة", "experimental": "🧪 نتيجة تجريبية", "hypothesis": "💡 فرضية", "opinion": "💬 رأي", "unverified": "❔ غير متحقق منها",
         "refuted": "❌ مدحوضة"}
DIM = 512
_TOK = re.compile(r"[a-z0-9؀-ۿ]+", re.I)
STOP = set("the a an of and or to in on for with by is are was were be this that from as at it its into than then we our their these those "
           "و في من على عن الى إلى أن ان هذا هذه التي الذي او أو ما لا مع كل".split())


def tokens(text):
    t = [w.lower() for w in _TOK.findall(text or "") if w.lower() not in STOP and len(w) > 1]
    return t + ["%s_%s" % (a, b) for a, b in zip(t, t[1:])]


def hvec(text):
    """متجه دلالي بسيط (hashing trick + log tf) — يكفي لكشف التكرار والاسترجاع."""
    v = [0.0] * DIM
    for w in tokens(text):
        h = int(hashlib.md5(w.encode()).hexdigest()[:8], 16)
        v[h % DIM] += 1.0 if (h >> 9) & 1 else -1.0
    v = [math.copysign(math.log1p(abs(x)), x) for x in v]
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 4) for x in v]


def cos(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / ((math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0)


def text_hash(text):
    return hashlib.sha1(" ".join(sorted(set(tokens(text)))).encode()).hexdigest()


class Memory:
    def __init__(s, store, router=None, dedupe=0.92):
        s.st, s.router, s.dedupe = store, router, dedupe

    # ---------- SHORT TERM ----------
    def stm_put(s, agent, key, value, ttl=3600):
        s.st.exec("INSERT INTO stm (ts, agent, key, value, expires) VALUES (?,?,?,?,?)", (time.time(), agent, key, jd(value), time.time() + ttl))

    def stm_get(s, agent=None, key=None, limit=20):
        q, a = "SELECT ts, agent, key, value FROM stm WHERE expires > ?", [time.time()]
        if agent:
            q += " AND agent=?"
            a.append(agent)
        if key:
            q += " AND key=?"
            a.append(key)
        return [(r[0], r[1], r[2], jl(r[3])) for r in s.st.rows(q + " ORDER BY id DESC LIMIT ?", a + [limit])]

    def stm_gc(s):
        return s.st.exec("DELETE FROM stm WHERE expires < ?", (time.time(),)).rowcount

    # ---------- LONG TERM ----------
    def add(s, kind, title, body="", source="", source_type="", url="", confidence=0.3, tags=(), evidence=None, parent=None, agent=""):
        """يحفظ معرفة جديدة — أو يرجّع الموجودة لو مكررة (نفس المعنى). يرجع (id، جديدة؟)."""
        text = "%s. %s" % (title, body)
        hsh = text_hash(text)
        r = s.st.one("SELECT id FROM knowledge WHERE hash=?", (hsh,))
        if r:
            return r[0], False
        vec = hvec(text)
        for kid, v in s.st.rows("SELECT id, vec FROM knowledge WHERE kind=? ORDER BY id DESC LIMIT 2000", (kind,)):
            if cos(vec, jl(v, [])) >= s.dedupe:
                return kid, False
        ev = s.router.embed(text) if s.router is not None else None
        ver = 1
        if parent:
            ver = (s.st.val("SELECT version FROM knowledge WHERE id=?", (parent,), 0) or 0) + 1
        cur = s.st.exec("INSERT INTO knowledge (ts, kind, title, body, source, source_type, url, confidence, status, version, parent, vec, evec, "
                        "tags, hash, evidence) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (time.time(), kind, title[:300], body[:4000], source[:300], source_type, url[:500], float(confidence), "active", ver,
                         parent, jd(vec), jd(ev) if ev else None, jd(list(tags)), hsh, jd(evidence or [])))
        s.st.log("knowledge", "%s: %s" % (KINDS.get(kind, kind), title[:120]), agent=agent, ref=cur.lastrowid)
        s.autolink(cur.lastrowid, vec, agent)
        return cur.lastrowid, True

    # ---------- ربط المعرفة ----------
    def link(s, a, b, rel, w=1.0, agent=""):
        if a and b and a != b:
            s.st.exec("INSERT OR REPLACE INTO mem_links (a, b, rel, w, ts, agent) VALUES (?,?,?,?,?,?)", (int(a), int(b), rel, float(w), time.time(), agent))

    def autolink(s, kid, vec, agent=""):
        """كل معرفة جديدة تنربط بأقرب 3 معارف بالمعنى (مو مكررة — المكرر ينمنع قبل)."""
        best = []
        for oid, v in s.st.rows("SELECT id, vec FROM knowledge WHERE status='active' AND id!=? ORDER BY id DESC LIMIT 600", (kid,)):
            sc = cos(vec, jl(v, []))
            if 0.45 <= sc < s.dedupe:
                best.append((sc, oid))
        for sc, oid in sorted(best, reverse=True)[:3]:
            s.link(kid, oid, "similar", round(sc, 3), agent)

    def related(s, kid, limit=10):
        rows = s.st.rows("SELECT l.b, l.rel, l.w, k.title, k.kind FROM mem_links l JOIN knowledge k ON k.id=l.b WHERE l.a=? UNION "
                         "SELECT l.a, l.rel, l.w, k.title, k.kind FROM mem_links l JOIN knowledge k ON k.id=l.a WHERE l.b=? ORDER BY 3 DESC LIMIT ?",
                         (kid, kid, limit))
        return [{"id": r[0], "rel": r[1], "w": r[2], "title": r[3], "kind": r[4]} for r in rows]

    def consolidate(s, thr=0.85, limit=300, agent="memory"):
        """دمج الذاكرة: معارف غير مؤكدة/آراء متقاربة جدًا بالمعنى ← نبقي الأعلى ثقة (أو الأحدث) والثانية تتعلّم «مدموجة» مع رابط
        (ما ينمسح شي). يرجع عدد المدموج."""
        rows = s.st.rows("SELECT id, kind, vec, confidence FROM knowledge WHERE status='active' AND kind IN ('unverified','opinion') "
                         "ORDER BY id DESC LIMIT ?", (limit,))
        gone, n = set(), 0
        vs = [(r[0], r[1], jl(r[2], []), r[3] or 0) for r in rows]
        for i, (a, ka, va, ca) in enumerate(vs):
            if a in gone:
                continue
            for b, kb, vb, cb in vs[i + 1:]:
                if b in gone or kb != ka:
                    continue
                if cos(va, vb) >= thr:
                    keep, drop = (a, b) if (ca, a) >= (cb, b) else (b, a)
                    s.st.exec("UPDATE knowledge SET status='merged' WHERE id=?", (drop,))
                    s.link(drop, keep, "merged_into", 1.0, agent)
                    gone.add(drop)
                    n += 1
                    if drop == a:
                        break
        if n:
            s.st.log("memory", "🗂 دمج الذاكرة: %d معرفة متقاربة اندمجت (ما انمسح شي — مربوطة بالأصل)" % n, agent=agent)
        return n

    def revise(s, kid, kind=None, confidence=None, evidence=None, agent=""):
        """إصدار جديد من معرفة (ما يمسح القديمة — يحفظ تاريخها)."""
        r = s.st.one("SELECT kind, title, body, source, source_type, url, confidence, tags, evidence, version FROM knowledge WHERE id=?", (kid,))
        if not r:
            return None
        ev = (jl(r[8], []) or []) + ([evidence] if evidence else [])
        s.st.exec("UPDATE knowledge SET status='superseded' WHERE id=?", (kid,))
        cur = s.st.exec("INSERT INTO knowledge (ts, kind, title, body, source, source_type, url, confidence, status, version, parent, vec, evec, "
                        "tags, hash, evidence) SELECT ?, ?, title, body, source, source_type, url, ?, 'active', version+1, id, vec, evec, tags, "
                        "hash || '.v' || (version+1), ? FROM knowledge WHERE id=?",
                        (time.time(), kind or r[0], confidence if confidence is not None else r[6], jd(ev), kid))
        s.st.log("knowledge", "تحديث معرفة → %s: %s" % (KINDS.get(kind or r[0], kind), r[1][:100]), agent=agent, ref=cur.lastrowid)
        return cur.lastrowid

    def search(s, query, k=5, kinds=None, active=True):
        qv = hvec(query)
        qe = s.router.embed(query) if s.router is not None else None
        q, a = "SELECT id, kind, title, body, source, confidence, vec, evec, ts, version FROM knowledge WHERE 1=1", []
        if active:
            q += " AND status='active'"
        if kinds:
            q += " AND kind IN (%s)" % ",".join("?" * len(kinds))
            a += list(kinds)
        out = []
        for r in s.st.rows(q + " ORDER BY id DESC LIMIT 5000", a):
            sc = cos(qv, jl(r[6], []))
            if qe and r[7]:
                sc = 0.4 * sc + 0.6 * cos(qe, jl(r[7], []))
            out.append((sc, r))
        out.sort(key=lambda z: -z[0])
        return [{"id": r[0], "kind": r[1], "title": r[2], "body": r[3], "source": r[4], "confidence": r[5], "score": round(sc, 3),
                 "ts": r[8], "version": r[9]} for sc, r in out[:k] if sc > 0.05]

    def contradictions(s):
        """معرفة نفسها مرة «مؤكدة/تجريبية» ومرة «مدحوضة» = تعارض يحتاج مراجعة."""
        pos = s.st.rows("SELECT id, title, vec FROM knowledge WHERE status='active' AND kind IN ('verified','experimental')")
        neg = s.st.rows("SELECT id, title, vec FROM knowledge WHERE status='active' AND kind='refuted'")
        out = []
        for a in pos:
            va = jl(a[2], [])
            for b in neg:
                if cos(va, jl(b[2], [])) > 0.9:
                    out.append((a[0], b[0], a[1]))
                    s.link(a[0], b[0], "contradicts", 1.0, "memory")
        return out

    def stats(s):
        r = dict(s.st.rows("SELECT kind, COUNT(*) FROM knowledge WHERE status='active' GROUP BY kind"))
        return {"by_kind": r, "total": sum(r.values()), "links": s.st.val("SELECT COUNT(*) FROM mem_links", (), 0),
                "merged": s.st.val("SELECT COUNT(*) FROM knowledge WHERE status='merged'", (), 0), "versions": s.st.val("SELECT COUNT(*) FROM knowledge", (), 0),
                "experiments": s.st.val("SELECT COUNT(*) FROM experiments", (), 0),
                "failed": s.st.val("SELECT COUNT(*) FROM experiments WHERE verdict IN ('rejected','fail')", (), 0),
                "skills": s.st.val("SELECT COUNT(DISTINCT id) FROM skills WHERE status='approved'", (), 0),
                "stm": s.st.val("SELECT COUNT(*) FROM stm WHERE expires > ?", (time.time(),), 0)}
