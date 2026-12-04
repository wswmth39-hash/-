# -*- coding: utf-8 -*-
"""🧭 ZINTCHI OPEN-ENDED DISCOVERY + AUTONOMOUS GOAL GENERATOR — النظام يدوّر بنفسه على اللي ما يعرفه أو ما يقدر يسويه:

مصادر الفجوات (كلها **مقاسة**، مو تخمين):
  • مقياس القدرات (bench2): أي قدرة تحت 70% · مقياس Z-IQ: قوة الاكتشاف < 100% أو المبالغة بالعينة المحجوزة > 0.03
  • العقل الأعلى: أخطاء مهام متكررة (≥3 بنفس التوقيع)
  • مصنع الأدوات: حاجات ما انلبّت
  • الذاكرة: تعارضات · الوكلاء: أدوار موقوفة/تحت التطوير
  • الوسائط: ملفات بمجلد inbox نوعها غير مدعوم · التوأم: خطأ معايرته كبير
كل فجوة ← هدف فيه: القيمة (حجم الفجوة × وزنها)، الإمكانية، التكلفة، و**اختبار قبول** ← ترتيب (قيمة × إمكانية ÷ تكلفة)
← تنفيذ (مشروع أو مهمة) ← **يعتمد بس لو اختبار القبول نجح**، وإلا ينرفض بسبب مكتوب."""
import os
import time

from .store import jd, jl

SCHEMA = """CREATE TABLE IF NOT EXISTS goals (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, key TEXT, title TEXT, why TEXT, source TEXT,
    metric TEXT, value0 REAL, target REAL, action TEXT, spec TEXT, value REAL, feasible REAL, cost REAL, priority REAL, status TEXT,
    project_id INTEGER, result TEXT, closed REAL)"""
OPEN = ("proposed", "trial")


class Discovery:
    def __init__(s, core):
        s.core = core
        s.st = core.st
        s.st.exec(SCHEMA)

    # ---------- اكتشاف الفجوات ----------
    def scan(s):
        c = s.core
        G = []
        b2 = (c.st.kv_get("bench2_history", []) or [])[-1:]
        if b2:
            for name, t in (b2[0].get("tests") or {}).items():
                if t.get("score", 1) < 0.7:
                    G.append({"key": "cap:" + name, "title": "رفع قدرة «%s»" % name, "why": "مقياس القدرات: %.0f%%" % (100 * t["score"]), "source": "bench2",
                              "metric": "bench2:" + name, "value0": t["score"], "target": 0.7, "action": "remeasure", "spec": {"test": name},
                              "value": 0.7 - t["score"], "feasible": 0.4, "cost": 600})
        bh = (c.st.kv_get("bench_history", []) or [])[-1:]
        if bh:
            sc = bh[0].get("score") or {}
            if sc.get("power", 1) < 1:
                G.append({"key": "ziq:power", "title": "اكتشاف الأفضلية المشروطة بكل العوالم", "why": "قوة الاكتشاف %.0f%%" % (100 * sc["power"]),
                          "source": "bench", "metric": "ziq:power", "value0": sc["power"], "target": 1.0, "action": "task", "spec": {"kind": "matrix"},
                          "value": 1 - sc["power"], "feasible": 0.3, "cost": 2400})
            if (sc.get("calib_gap") or 0) > 0.03:
                G.append({"key": "ziq:calib", "title": "تقليل مبالغة EV بالعينة المحجوزة", "why": "المبالغة %+.3f" % sc["calib_gap"], "source": "bench",
                          "metric": "ziq:calib_gap", "value0": sc["calib_gap"], "target": 0.03, "action": "remeasure", "spec": {},
                          "value": min(1.0, sc["calib_gap"] * 10), "feasible": 0.3, "cost": 1200})
        for f in c.brain.failures(7, 3)[:5]:
            G.append({"key": "fail:%s:%s" % (f["kind"], f["sig"][:60]), "title": "إصلاح خطأ متكرر بمهمة %s" % f["kind"], "why": "%d مرة: %s — %s" % (
                f["n"], f["sig"][:80], f["cause"]), "source": "meta_brain", "metric": "fail_count", "value0": f["n"], "target": 0,
                      "action": "debug", "spec": {"kind": f["kind"], "sig": f["sig"]}, "value": min(1.0, f["n"] / 10.0), "feasible": 0.6, "cost": 60})
        for n in c.forge.needs("unmet")[:5]:
            G.append({"key": "need:%d" % n["id"], "title": "أداة لحاجة: %s" % n["text"][:60], "why": n["why"] or "حاجة غير ملبّاة", "source": "forge",
                      "metric": "tool", "value0": 0, "target": 1, "action": "tool", "spec": {"need": n["text"]}, "value": 0.5, "feasible": 0.2, "cost": 120})
        nconf = len(c.mem2.conflicts(400))
        if nconf:
            G.append({"key": "mem:conflicts", "title": "حل تعارضات الذاكرة", "why": "%d تعارض" % nconf, "source": "memory", "metric": "conflicts",
                      "value0": nconf, "target": 0, "action": "reconcile", "spec": {}, "value": min(1.0, nconf / 5.0), "feasible": 0.9, "cost": 30})
        for rid, r in c.civ.evaluate_roles().items():
            if r["state"] in ("paused", "developing"):
                G.append({"key": "role:" + rid, "title": "تطوير الدور %s" % rid, "why": "نجاح متحقق %s على %d" % (r["rate"], r["n"]), "source": "agents",
                          "metric": "role_rate", "value0": r["rate"] or 0, "target": 0.5, "action": "remeasure", "spec": {"role": rid},
                          "value": 0.5, "feasible": 0.5, "cost": 300})
        inbox = getattr(c.research, "inbox", "inbox")
        if os.path.isdir(inbox):
            from . import multimodal
            for f in sorted(os.listdir(inbox))[:200]:
                p = os.path.join(inbox, f)
                if os.path.isfile(p) and os.path.getsize(p) < 50_000_000:
                    kind = multimodal.detect(open(p, "rb").read(4096), f)
                    if kind == "binary":
                        G.append({"key": "mm:" + os.path.splitext(f)[1].lower(), "title": "دعم نوع ملف %s" % os.path.splitext(f)[1], "why": "ملف بمجلد inbox ما نقدر نقراه",
                                  "source": "multimodal", "metric": "support", "value0": 0, "target": 1, "action": "report", "spec": {"file": f},
                                  "value": 0.3, "feasible": 0.1, "cost": 600})
        tc = c.st.kv_get("twin_calib") or {}
        if tc.get("ok") and tc.get("rel_error", 0) > 0.5:
            G.append({"key": "twin:calib", "title": "تحسين دقة التوأم الرقمي", "why": "خطأ نسبي %.0f%%" % (100 * tc["rel_error"]), "source": "twin",
                      "metric": "twin_error", "value0": tc["rel_error"], "target": 0.5, "action": "remeasure", "spec": {}, "value": 0.3, "feasible": 0.5, "cost": 30})
        for g in G:
            g["priority"] = round(g["value"] * g["feasible"] / (1 + g["cost"] / 600.0), 4)
        return sorted(G, key=lambda g: -g["priority"])

    def propose(s, max_new=5):
        new = 0
        for g in s.scan():
            if new >= max_new:
                break
            if s.st.one("SELECT 1 FROM goals WHERE key=? AND status IN ('proposed','trial')", (g["key"],)):
                continue
            s.st.exec("INSERT INTO goals (ts, key, title, why, source, metric, value0, target, action, spec, value, feasible, cost, priority, status) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (time.time(), g["key"], g["title"], g["why"], g["source"], g["metric"], g["value0"],
                                                                 g["target"], g["action"], jd(g["spec"]), g["value"], g["feasible"], g["cost"], g["priority"],
                                                                 "proposed"))
            new += 1
        if new:
            s.st.log("goal", "🧭 مولّد الأهداف: %d هدف جديد من فجوات مقاسة" % new, agent="meta_brain")
        return new

    # ---------- التنفيذ + اختبار القبول ----------
    def pursue(s, gid):
        g = s.get(gid)
        c = s.core
        sp = g["spec"]
        res = {}
        if g["action"] == "tool":
            res = c.forge.build(sp["need"], author="goal")
        elif g["action"] == "reconcile":
            res = s._reconcile()
        elif g["action"] == "debug":
            err = c.st.val("SELECT err FROM tasks WHERE kind=? AND status='failed' ORDER BY id DESC LIMIT 1", (sp["kind"],))
            res = c.eng.debug(err or "")
            c.mem2.put("failure", "تشخيص خطأ متكرر بـ %s" % sp["kind"], "%s · %s · %s" % (res.get("cause"), res.get("frame"), sp["sig"][:120]),
                       source="debugger", reliability=0.8)
        elif g["action"] == "task":
            res = {"task": c.submit(sp["kind"], {}, 2, "goal", key="goal:%d:%s" % (gid, sp["kind"]), agent="evaluator", heavy=True)}
        s.st.exec("UPDATE goals SET status='trial', result=? WHERE id=?", (jd(res)[:3000], gid))
        return s.check(gid, res)

    def check(s, gid, res=None):
        g = s.get(gid)
        c = s.core
        ok, why = None, "ينتظر قياس لاحق"
        if g["action"] == "tool":
            ok = bool((res or {}).get("ok"))
            why = "أداة انبنت وعدّت اختباراتها" if ok else "ما انبنت: %s" % (res or {}).get("why", "")
        elif g["action"] == "reconcile":
            n = len(c.mem2.conflicts(400))
            ok, why = n < g["value0"], "التعارضات %d ← %d" % (g["value0"], n)
        elif g["action"] == "debug":
            ok = bool((res or {}).get("frame"))
            why = "المكان والسبب تحدّدوا (الإصلاح نفسه يمر بمسار التطوير الذاتي)" if ok else "ما قدر يحدد المكان"
        elif g["action"] in ("remeasure", "task") and time.time() - g["ts"] > 3 * 86400:
            ok, why = False, "انتهت مهلة القياس بدون تحسّن مثبت"
        if ok is not None:
            s.st.exec("UPDATE goals SET status=?, result=?, closed=? WHERE id=?", ("adopted" if ok else "rejected", jd({"why": why, "res": res})[:3000],
                                                                                time.time(), gid))
            s.st.log("goal", "%s هدف «%s»: %s" % ("✅ اعتُمد" if ok else "❌ انرفض", g["title"][:60], why), agent="meta_brain")
        return {"id": gid, "ok": ok, "why": why}

    def _reconcile(s):
        """التعارض: الأقوى مصدرًا يبقى، والأضعف ثقته تنزل ويتعلّم «متنازع عليه» (ما ينحذف)."""
        n = 0
        for cf in s.core.mem2.conflicts(400):
            weak = cf["b"] if cf["stronger"] == cf["a"] else cf["a"]
            s.st.exec("UPDATE knowledge SET status='disputed', confidence=MIN(COALESCE(confidence,0.3), 0.2) WHERE id=?", (weak,))
            n += 1
        return {"disputed": n}

    def get(s, gid):
        r = s.st.one("SELECT id, ts, key, title, why, source, metric, value0, target, action, spec, priority, status, result FROM goals WHERE id=?", (gid,))
        return dict(zip(("id", "ts", "key", "title", "why", "source", "metric", "value0", "target", "action", "spec", "priority", "status", "result"),
                        r[:10] + (jl(r[10], {}),) + r[11:])) if r else None

    def list(s, status=None, limit=30):
        q = "SELECT id FROM goals" + (" WHERE status=?" if status else "") + " ORDER BY priority DESC, id DESC LIMIT ?"
        return [s.get(r[0]) for r in s.st.rows(q, ((status,) if status else ()) + (limit,))]

    def step(s, n=2):
        """دورة: اقترح ← نفّذ أعلى الأهداف المقترحة ← افحص المعلّقة."""
        s.propose()
        out = []
        for g in s.list("proposed")[:n]:
            if g["action"] in ("tool", "reconcile", "debug", "task"):
                out.append(s.pursue(g["id"]))
        for g in s.list("trial"):
            out.append(s.check(g["id"]))
        return out
