# -*- coding: utf-8 -*-
"""INTELLIGENCE EVOLUTION ENGINE — التشخيص الذاتي وتطوير «طريقة التفكير» (مو بس الإعدادات):
كل ساعة يقيس جودة تفكير النظام نفسه بأرقام من نتائجه الحقيقية:
  • تساهل الناقد: كم فكرة نجحت عند الناقد وماتت بالاختبار؟
  • الإفراط بالتحسين: فرق EV بين البحث والعينة المحجوزة (البحث «يكذب» قد إيش؟)
  • المعايرة: كم الاختبار التاريخي يبالغ مقابل الأداء المباشر؟
  • دقة النقاش: Brier لقرارات المقيّم النهائي مقابل النتيجة الفعلية (0.25 = عملة)
  • فشل الوكلاء: نسبة المهام الفاشلة لكل وكيل وأكثر خطأ متكرر
  • عائد البحث: كم فرضية من كل موضوع/مصدر صمدت بالاختبار
  • الاعتماد على استراتيجية وحدة، وجودة البيانات (حقيقية ولا محاكاة)، ومنحنى التعلّم
كل نقطة ضعف ← سبب ← دورة تطوير كاملة مسجلة: مشكلة ← بحث ← تحليل ← فرضية ← تجربة ← اختبار ← تقييم ← تطوير (إعداد/مهارة/كود)
← تحقق (يقيس من جديد على بيانات *بعد* التغيير) ← حفظ المعرفة ← إعادة تقييم. اللي يسوء يرجع تلقائيًا. والسجل للإضافة بس."""
import json
import random
import statistics
import time

from . import lab, security
from .store import jd, jl

COOLDOWN = 6 * 3600        # أقل وقت بين محاولتين على نفس المشكلة
STAGES = ("problem", "research", "analysis", "hypothesis", "experiment", "test", "evaluate", "develop", "verify", "knowledge", "reevaluate")
STAGE_AR = {"problem": "المشكلة", "research": "البحث", "analysis": "التحليل", "hypothesis": "الفرضية", "experiment": "التجربة", "test": "الاختبار",
            "evaluate": "التقييم", "develop": "التطوير", "verify": "التحقق", "knowledge": "حفظ المعرفة", "reevaluate": "إعادة التقييم"}
METRIC_AR = {"critic_leniency": "تساهل الناقد", "overfit_gap": "الإفراط بالتحسين", "calibration": "المعايرة (تاريخي ← مباشر)",
             "debate_brier": "دقة نقاش الوكلاء", "agent_failures": "فشل الوكلاء", "research_yield": "عائد البحث",
             "concentration": "الاعتماد على استراتيجية وحدة", "real_data": "البيانات الحقيقية", "learning_trend": "منحنى التعلّم"}
TESTED = "('promising','validated','forward','live','rejected','risk_vetoed','suspended')"
GOOD = ('promising', 'validated', 'forward', 'live')


class Diagnostics:
    def __init__(s, core):
        s.core = core
        s.st = core.st

    # ================= المقاييس (كلها تقبل since: عشان التحقق يقيس بس اللي صار بعد التغيير) =================
    def m_critic_leniency(s, since=0):
        rows = s.st.rows("SELECT st.status FROM strategies st JOIN experiments e ON e.strategy_id=st.id AND e.stage='critic' AND e.verdict='pass' "
                         "AND e.sandbox=0 WHERE st.status IN %s AND st.ts>?" % TESTED, (since,))
        n = len(rows)
        dead = sum(1 for (x,) in rows if x not in GOOD)
        v = dead / n if n else None
        return {"value": v, "n": n, "threshold": 0.9, "weak": n >= 30 and v is not None and v > 0.9, "better": "lower",
                "detail": "%d من %d فكرة اجتازت الناقد وماتت بالاختبار" % (dead, n),
                "cause": "الناقد يفحص المنطق بس (عتبات/تناقض) — ما يستفيد من تاريخ نجاح المؤشرات"}

    def m_overfit_gap(s, since=0):
        gaps = []
        for (sid,) in s.st.rows("SELECT id FROM strategies WHERE ts>? AND metrics LIKE '%holdout%'", (since,)):
            m = (s.core.strat(sid) or {}).get("metrics") or {}
            se, ho = m.get("search") or {}, m.get("holdout") or {}
            if se.get("ev") is not None and ho.get("ev") is not None and (ho.get("n") or 0) >= 20:
                gaps.append(se["ev"] - ho["ev"])
        v = statistics.mean(gaps) if gaps else None
        return {"value": v, "n": len(gaps), "threshold": 0.05, "weak": len(gaps) >= 5 and v > 0.05, "better": "lower",
                "detail": "متوسط (EV البحث − EV المحجوزة) = %s على %d استراتيجية" % ("%.4f" % v if v is not None else "—", len(gaps)),
                "cause": "البحث يختار أفضل الصدف من فترات البحث — كل ما زادت الشروط زاد التفصيل على الماضي"}

    def m_calibration(s, since=0):
        cal = s.core.learn.calib()
        v = cal.get("shrink")
        return {"value": v, "n": cal.get("n", 0), "threshold": 0.5, "weak": cal.get("n", 0) >= 3 and v is not None and v < 0.5, "better": "higher",
                "detail": "الأداء المباشر = %.2f× من الاختبار التاريخي (%d استراتيجية)" % (v or 0, cal.get("n", 0)),
                "cause": "الاختبار التاريخي يبالغ بالأفضلية — العينة المحجوزة ما تكفي لحالها"}

    def m_debate_brier(s, since=0):
        rows = [d for d in s.core.debate.settled() if s.st.val("SELECT ts FROM debates WHERE id=?", (d["id"],), 0) > since]
        if not rows:
            return {"value": None, "n": 0, "threshold": 0.25, "weak": False, "better": "lower", "detail": "ما فيه نقاشات محسومة", "cause": ""}
        b = s.core.debate.brier_with(rows, s.core.debate.weights())
        base = sum((d["be"] - d["y"]) ** 2 for d in rows) / len(rows)       # المرجع: «التعادل دايمًا»
        return {"value": round(b, 4), "n": len(rows), "threshold": round(base, 4), "weak": len(rows) >= 30 and b > base, "better": "lower",
                "detail": "Brier المقيّم النهائي %.4f مقابل %.4f لتوقع «التعادل دايمًا» (n=%d)" % (b, base, len(rows)),
                "cause": "أوزان الأدوار ثابتة — بعض الأدوار أدق من غيرها ولازم صوتها يكون أعلى"}

    def m_agent_failures(s, since=0):
        since = max(since, time.time() - 3 * 86400)
        worst = None
        for ag, n, f in s.st.rows("SELECT agent, COUNT(*), SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) FROM tasks WHERE status IN ('done','failed') "
                                  "AND finished>? GROUP BY agent", (since,)):
            if n >= 8 and (worst is None or f / n > worst[1]):
                worst = (ag, f / n, n)
        if not worst:
            return {"value": 0.0, "n": 0, "threshold": 0.25, "weak": False, "better": "lower", "detail": "ما فيه فشل ملحوظ", "cause": ""}
        err = s.st.one("SELECT err, kind FROM tasks WHERE agent=? AND status='failed' AND finished>? ORDER BY id DESC LIMIT 1", (worst[0], since))
        first = (err[0] or "").split("\n")[0][:160] if err else ""
        return {"value": round(worst[1], 3), "n": worst[2], "threshold": 0.25, "weak": worst[1] > 0.25, "better": "lower", "agent": worst[0],
                "err": err[0] if err else "", "detail": "الوكيل %s فشل في %.0f%% من %d مهمة" % (worst[0], 100 * worst[1], worst[2]),
                "cause": "خطأ متكرر: %s" % first if first else "مهام تفشل"}

    def m_research_yield(s, since=0):
        y = s.core.research.topic_yield()
        tested = sum(v["tested"] for v in y.values())
        sup = sum(v["supported"] for v in y.values())
        dead = [k for k, v in y.items() if v["tested"] >= 6 and v["supported"] == 0]
        v = sup / tested if tested else None
        return {"value": v, "n": tested, "threshold": 0.05, "weak": tested >= 20 and (v or 0) < 0.05, "better": "higher", "dead_topics": dead,
                "detail": "%d من %d فرضية من البحث صمدت%s" % (sup, tested, (" · مواضيع بدون أي نجاح: " + "، ".join(dead[:4])) if dead else ""),
                "cause": "مواضيع البحث الحالية ما تطلع أفكار تصمد — نحتاج مواضيع/مصادر ثانية"}

    def m_concentration(s, since=0):
        c = s.core.analytics.concentration()
        v = c["top_share"]
        return {"value": v, "n": c["n"], "threshold": 0.7, "weak": c["n"] >= 20 and v is not None and v > 0.7, "better": "lower", "top": c["top"],
                "detail": "أكبر استراتيجية = %s من %d صفقة تنفيذ (%d استراتيجية)" % ("%.0f%%" % (100 * v) if v is not None else "—", c["n"], c["strategies"]),
                "cause": "استراتيجية وحدة شايلة أغلب التداول — لو تدهورت ينهار كل شي"}

    def m_real_data(s, since=0):
        d = s.core.data_status()
        return {"value": d.get("real", 0), "n": d.get("n", 0), "threshold": 1, "weak": d.get("n", 0) > 0 and d.get("real", 0) == 0, "better": "higher",
                "detail": "%d مجموعة صالحة، منها %d حقيقية" % (d.get("n", 0), d.get("real", 0)),
                "cause": "كل البيانات محاكاة — ولا نتيجة تنحسب دليل. الحل الوحيد: اتصال بالمنصة (يبني أرشيف حقيقي)"}

    def m_learning_trend(s, since=0):
        cur = s.core.learn.curve(14)
        pts = [p for p in cur if p.get("n", 0) >= 10]
        if len(pts) < 4:
            return {"value": None, "n": len(pts), "threshold": 0, "weak": False, "better": "higher", "detail": "أيام قليلة للحكم", "cause": ""}
        h = len(pts) // 2
        a = 100 * statistics.mean(p["yield"] for p in pts[:h])
        b = 100 * statistics.mean(p["yield"] for p in pts[h:])
        return {"value": round(b - a, 2), "n": len(pts), "threshold": 0, "weak": b < a * 0.6 and a > 0, "better": "higher",
                "detail": "نسبة الواعدة: %.1f%% (النص الأول) ← %.1f%% (الأخير)" % (a, b), "cause": "التعلّم وقف يحسّن — يمكن السوق تغيّر أو المؤشرات استُنفدت"}

    METRICS = ("critic_leniency", "overfit_gap", "calibration", "debate_brier", "agent_failures", "research_yield", "concentration", "real_data",
               "learning_trend")

    def measure(s, name, since=0):
        return getattr(s, "m_" + name)(since)

    # ================= دورات التطوير =================
    def cycle_open(s, key):
        r = s.st.one("SELECT id FROM dev_cycles WHERE key=? AND status IN ('open','applied','waiting') ORDER BY id DESC LIMIT 1", (key,))
        return r[0] if r else None

    def cycle_new(s, key, problem, metric, value):
        cid = s.st.exec("INSERT INTO dev_cycles (ts, key, problem, metric, value0, stages, status, updated) VALUES (?,?,?,?,?,?,?,?)",
                        (time.time(), key, problem[:400], metric, value, "[]", "open", time.time())).lastrowid
        s.stage(cid, "problem", problem)
        return cid

    def stage(s, cid, name, detail, status=None):
        st = jl(s.st.val("SELECT stages FROM dev_cycles WHERE id=?", (cid,), "[]"), [])
        st.append({"s": name, "t": round(time.time(), 1), "d": str(detail)[:300]})
        s.st.exec("UPDATE dev_cycles SET stages=?, updated=?%s WHERE id=?" % (", status=?" if status else ""),
                  (jd(st), time.time()) + ((status,) if status else ()) + (cid,))

    def cycle(s, cid):
        r = s.st.one("SELECT id, ts, key, problem, metric, value0, stages, status, updated FROM dev_cycles WHERE id=?", (cid,))
        if not r:
            return None
        return dict(zip(("id", "ts", "key", "problem", "metric", "value0", "stages", "status", "updated"), r[:6] + (jl(r[6], []),) + r[7:]))

    def cycles(s, limit=10):
        return [s.cycle(r[0]) for r in s.st.rows("SELECT id FROM dev_cycles ORDER BY updated DESC LIMIT ?", (limit,))]

    # ================= الإجراءات (كل وحدة تغيّر سلوك فعلي) =================
    def _cfg_change(s, key, value, eid, why):
        c = s.core
        prev = json.loads(json.dumps(c.cfg))
        cfg = json.loads(json.dumps(c.cfg))
        cfg[key] = value
        c.st.exec("INSERT INTO config_versions (ts, config, change, score_old, score_new, status, note) VALUES (?,?,?,?,?,?,?)",
                  (time.time(), jd(cfg), "تشخيص: %s %s→%s" % (key, prev.get(key), value), None, None, "accepted", why[:200]))
        c.set_cfg(cfg)
        c.xlab.applied(eid, {"cfg": {key: value}, "revert_cfg": prev}, revert=lambda: c.set_cfg(prev))
        return prev

    def act_overfit(s, cid, m, seed):
        """فرضية: شروط أقل = تفصيل أقل على الماضي. التجربة: نفس البذور ونفس البيانات، أفضل اختيار بفترات البحث ← نقيس EV على fold0
        (فترة ما شافها الاختيار) — يعني نقيس الإفراط مباشرة مو نخمّنه."""
        c = s.core
        dsets = [d for d in c.datasets() if d.quality()["ok"]]
        if not dsets:
            return None
        mc = int(c.cfg.get("max_conds", 2))
        key, new = ("max_conds", mc - 1) if mc > 1 else ("explore", round(min(0.6, float(c.cfg.get("explore", 0.3)) + 0.1), 3))

        def arm(cfg):
            def f(sd, _ctx):
                rng = random.Random(sd)
                feats = c.weighted_feats(rng, None, cfg)
                res = []
                for i in range(6):
                    sp = lab.random_spec(rng, feats, cfg)
                    r = lab.evaluate(sp, dsets, c.skills, stage="search", rng_seed=sd + i)
                    if r["n"] >= 20:
                        res.append((r["ev"], sp))
                if not res:
                    return None
                res.sort(key=lambda z: -z[0])
                oos = [lab.evaluate(sp, dsets, c.skills, stage="mine", rng_seed=sd)["ev"] for _, sp in res[:2]]
                return statistics.mean(oos)
            return f
        cand = json.loads(json.dumps(c.cfg))
        cand[key] = new
        s.stage(cid, "hypothesis", "تغيير %s من %s إلى %s يقلل الإفراط ويرفع EV خارج فترة الاختيار" % (key, c.cfg.get(key), new))
        r = c.xlab.run(METRIC_AR["overfit_gap"], "%s=%s يرفع EV خارج العينة" % (key, new),
                       "أفضل 2 من 6 أفكار بفترات البحث ← EV على fold0 (ما شافها الاختيار)، 3 بذور، نفس البيانات للذراعين",
                       "oos_ev_of_selected", arm(json.loads(json.dumps(c.cfg))), arm(cand), seeds=(seed, seed + 1, seed + 2), better="higher",
                       min_gain=0.0, data=",".join(d.key for d in dsets)[:200], cycle_id=cid)
        return r, lambda eid: s._cfg_change(key, new, eid, "تشخيص الإفراط بالتحسين")

    def act_critic(s, cid, m, seed):
        """فرضية: الناقد لو رفض الأفكار اللي كل مؤشراتها فشلت كثير قبل، يوفّر اختبارات بدون ما يخسر أفكار ناجحة.
        التجربة على التاريخ الحقيقي المسجل *بدون تسريب*: نتعلّم نسب النجاح من الجزء الأقدم ونطبّق القاعدة على الأحدث."""
        c = s.core
        rows = [(jl(sp, {}), st_) for sp, st_ in c.st.rows("SELECT spec, status FROM strategies WHERE status IN %s ORDER BY id" % TESTED)]
        if len(rows) < 40:
            return None
        floor = 0.12

        def score(rule_on):
            def f(sd, _ctx):
                cut = int(len(rows) * (0.5 + 0.1 * (sd % 3)))
                train, test = rows[:cut], rows[cut:]
                rate = {}
                for sp, st_ in train:
                    for cd in sp.get("conds", []):
                        a = rate.setdefault(cd["f"], [0, 0])
                        a[1] += 1
                        a[0] += st_ in GOOD
                dead_cut = good_lost = 0
                n_dead = sum(1 for _, x in test if x not in GOOD) or 1
                n_good = sum(1 for _, x in test if x in GOOD) or 1
                for sp, st_ in test:
                    fs = [rate.get(cd["f"]) for cd in sp.get("conds", [])]
                    rej = rule_on and fs and all(r and r[1] >= 8 and r[0] / r[1] < floor for r in fs)
                    if rej:
                        if st_ in GOOD:
                            good_lost += 1
                        else:
                            dead_cut += 1
                return dead_cut / n_dead - 2.0 * good_lost / n_good
            return f
        s.stage(cid, "hypothesis", "قاعدة ناقد جديدة: ارفض لو كل مؤشرات الفكرة نسبة نجاحها < %.0f%% (على 8+ اختبارات)" % (100 * floor))
        r = c.xlab.run(METRIC_AR["critic_leniency"], "قاعدة «تاريخ المؤشرات» تقلل الأفكار الميتة بدون خسارة ناجحة",
                       "تقسيم زمني: نسب النجاح من الأقدم ← تطبيق على الأحدث (3 نقاط تقسيم). النتيجة = (ميتة انرفضت) − 2×(ناجحة ضاعت)",
                       "critic_precision", score(False), score(True), seeds=(0, 1, 2), better="higher", min_gain=0.02,
                       data="%d استراتيجية مختبرة" % len(rows), cycle_id=cid)
        return r, lambda eid: s._cfg_change("critic_floor", floor, eid, "تشخيص تساهل الناقد")

    def act_debate(s, cid, m, seed):
        c = s.core
        rows = c.debate.settled()
        if len(rows) < 30:
            return None
        cur = c.debate.weights()

        def arm(fit):
            def f(sd, _ctx):
                cut = int(len(rows) * (0.5 + 0.1 * (sd % 3)))
                train, test = rows[:cut], rows[cut:]
                W = dict(cur, **c.debate.fit_weights(train)) if fit else cur
                return c.debate.brier_with(test, W)
            return f
        s.stage(cid, "hypothesis", "أوزان الأدوار من دقتها الفعلية (Brier) تحسّن القرار النهائي")
        r = c.xlab.run(METRIC_AR["debate_brier"], "أوزان متعلّمة أدق من الثابتة", "تعلّم الأوزان من الأقدم ← Brier على الأحدث (3 تقسيمات)",
                       "debate_brier", arm(False), arm(True), seeds=(0, 1, 2), better="lower", min_gain=0.0005,
                       data="%d نقاش محسوم" % len(rows), cycle_id=cid)
        newW = dict(cur, **c.debate.fit_weights(rows))

        def apply(eid):
            c.st.kv_set("debate_weights", newW)
            c.xlab.applied(eid, {"debate_weights": newW, "prev": cur}, revert=lambda: c.st.kv_set("debate_weights", cur))
        return r, apply

    def act_calibration(s, cid, m, seed):
        """التشديد مسموح دايمًا (معايير الإثبات تتشدد بس) — فهذا قرار بقاعدة مسجّلة، مو تجربة."""
        c = s.core
        L = security.LIMITS
        new = min(1000, L["min_trades_holdout"] + 20)
        ok, why = c.change_limit("min_trades_holdout", new, by="diagnostics", why="المعايرة %.2f < 0.5: التاريخي يبالغ" % (m["value"] or 0))
        eid = c.xlab.record_rule(METRIC_AR["calibration"], "عينة محجوزة أكبر = أدلة أقوى قبل المباشر",
                                 "تشديد min_trades_holdout %s→%s" % (L["min_trades_holdout"], new), "adopt" if ok else "refused", why, cid)
        s.stage(cid, "develop", "حد: min_trades_holdout → %s (%s)" % (new, "انطبق" if ok else why))
        return eid

    def act_agent(s, cid, m):
        """خطأ متكرر بوكيل ← هدف لتطوير الكود (يصلّح الخطأ الحقيقي) + لو متخصص: إيقاف مؤقت."""
        c = s.core
        goals = c.st.kv_get("codevo_goals") or []
        goals = [g for g in goals if g.get("agent") != m["agent"]][-4:]
        goals.append({"agent": m["agent"], "err": (m.get("err") or "")[-1500:], "ts": time.time(), "cycle": cid, "why": m["detail"]})
        c.st.kv_set("codevo_goals", goals)
        a = c.agent(m["agent"])
        if a is not None and a.kind == "specialist" and a.status == "active":
            c.factory.pause(a.id, m["detail"], by="diagnostics")
        s.stage(cid, "develop", "طلب تطوير كود: إصلاح «%s» (يشتغل بدورة تطوير الكود الجاية)" % m["cause"][:120])
        return goals[-1]

    # ================= الدورة الرئيسية =================
    def run(s, seed=None, force=None):
        c = s.core
        now = time.time()
        rng = random.Random(seed)
        last = c.st.kv_get("diag_last") or {}
        out = {"measured": {}, "weak": [], "actions": [], "verified": []}
        for name in s.METRICS:
            m = s.measure(name)
            out["measured"][name] = {k: m[k] for k in ("value", "n", "weak")}
            c.st.exec("INSERT INTO diagnostics (ts, metric, value, threshold, n, weak, cause, detail) VALUES (?,?,?,?,?,?,?,?)",
                      (now, name, m["value"], m["threshold"], m["n"], 1 if m["weak"] else 0, m["cause"], m["detail"]))
            cid = s.cycle_open(name)
            if cid:
                v = s.verify(cid, name, m)
                if v:
                    out["verified"].append(v)
                    continue
            blocked = s.st.one("SELECT id FROM dev_cycles WHERE key=? AND status='blocked' ORDER BY id DESC LIMIT 1", (name,))
            if blocked and not m["weak"]:
                s.stage(blocked[0], "reevaluate", "المشكلة انحلّت: %s" % m["detail"], status="resolved")
            if not (m["weak"] or force == name):
                continue
            out["weak"].append(name)
            if blocked and force != name:
                continue                       # ما له حل آلي — ينتظرك (ما نفتح دورة جديدة كل شوي)
            if now - last.get(name, 0) < COOLDOWN and force != name:
                continue
            last[name] = now
            cid = cid or s.cycle_new(name, "%s: %s" % (METRIC_AR.get(name, name), m["detail"]), name, m["value"])
            out["actions"].append(s.act(cid, name, m, rng.randrange(10 ** 6)))
        c.st.kv_set("diag_last", last)
        return out

    def act(s, cid, name, m, seed):
        c = s.core
        s.stage(cid, "analysis", "السبب: %s" % m["cause"])
        topic = {"overfit_gap": "data snooping overfitting technical trading rules", "critic_leniency": "false discoveries technical indicators",
                 "calibration": "backtest overfitting probability out of sample", "research_yield": None, "concentration": "strategy diversification",
                 "learning_trend": "regime change short term predictability", "debate_brier": "forecast combination calibration"}.get(name)
        if name == "research_yield":
            topic = c.research.agenda_novel()
        if topic:
            c.research.agenda_push(topic, "دورة تطوير #%d (%s)" % (cid, METRIC_AR.get(name, name)))
            s.stage(cid, "research", "انضاف لأجندة البحث: «%s»" % topic)
        fn = {"overfit_gap": s.act_overfit, "critic_leniency": s.act_critic, "debate_brier": s.act_debate}.get(name)
        if fn:
            got = fn(cid, m, seed)
            if not got:
                s.stage(cid, "experiment", "ما فيه بيانات كافية للتجربة — ننتظر", status="open")
                return {"metric": name, "cycle": cid, "experiment": None}
            r, apply = got
            s.stage(cid, "experiment", "تجربة تحسين #%d: الأساس %s ← المرشّح %s" % (r["id"], _f(r["baseline"]), _f(r["result"])))
            s.stage(cid, "test", "%d بذور، فاز المرشّح بـ %d" % (r["n"], r["wins"]))
            s.stage(cid, "evaluate", "القرار: %s — %s" % (r["decision"], r["note"]))
            if r["decision"] == "adopt":
                apply(r["id"])
                s.stage(cid, "develop", "انطبق التحسين (تجربة #%d) — بانتظار التحقق على بيانات جديدة" % r["id"], status="applied")
                c.st.kv_set("diag_applied:%d" % cid, {"eid": r["id"], "ts": time.time(), "value0": m["value"]})
            else:
                s._knowledge(cid, name, "تحسين ما نفع: %s" % r["note"], "refuted", r["id"])
                s.stage(cid, "reevaluate", "المرشّح ما تفوّق — الإعداد الحالي يبقى، والمشكلة تنعاد بعد %d ساعات" % (COOLDOWN // 3600), status="open")
            return {"metric": name, "cycle": cid, "experiment": r["id"], "decision": r["decision"]}
        if name == "calibration":
            eid = s.act_calibration(cid, m, seed)
            c.st.kv_set("diag_applied:%d" % cid, {"eid": eid, "ts": time.time(), "value0": m["value"]})
            s.stage(cid, "develop", "تشديد مسجّل (#%d)" % eid, status="applied")
            return {"metric": name, "cycle": cid, "rule": eid}
        if name == "agent_failures":
            s.act_agent(cid, m)
            c.st.kv_set("diag_applied:%d" % cid, {"eid": None, "ts": time.time(), "value0": m["value"]})
            s.stage(cid, "develop", "بانتظار تطوير الكود", status="waiting")
            return {"metric": name, "cycle": cid, "code_goal": True}
        if name == "concentration":
            c.submit("create", {"n": 4, "from_hyp": False}, 6, "diagnostics", key="create:diversify:%d" % (time.time() // 3600))
            c.submit("evolve_strats", {}, 5, "diagnostics", key="evolve:diversify:%d" % (time.time() // 3600))
            s.stage(cid, "develop", "طلبت أفكار جديدة + تطوير الواعدة عشان يتوزع التداول", status="waiting")
            c.st.kv_set("diag_applied:%d" % cid, {"eid": None, "ts": time.time(), "value0": m["value"]})
            return {"metric": name, "cycle": cid}
        if name == "learning_trend":
            c.submit("perf_eval", {}, 6, "diagnostics", key="perf_eval:diag:%d" % (time.time() // 3600))
            s.stage(cid, "develop", "طلبت تقييم أداء + كشف فجوات (مهارة/وكيل جديد)", status="waiting")
            c.st.kv_set("diag_applied:%d" % cid, {"eid": None, "ts": time.time(), "value0": m["value"]})
            return {"metric": name, "cycle": cid}
        s.stage(cid, "reevaluate", "ما فيه إجراء آلي ممكن: %s" % m["cause"], status="blocked")
        return {"metric": name, "cycle": cid}

    def verify(s, cid, name, m_now):
        """بعد التطبيق: نقيس *بس على اللي صار بعد التغيير*. تحسّن ← مقبول + معرفة. ساء ← رجوع. ما تغيّر بعد ← ننتظر."""
        a = s.st.kv_get("diag_applied:%d" % cid)
        if not a:
            return None
        m = s.measure(name, since=a["ts"])
        need = {"overfit_gap": 5, "critic_leniency": 20, "debate_brier": 20, "calibration": 3, "agent_failures": 8, "concentration": 20,
                "learning_trend": 4}.get(name, 5)
        if m["value"] is None or m["n"] < need:
            if time.time() - a["ts"] > 14 * 86400:
                s.stage(cid, "verify", "ما تجمعت بيانات كافية خلال 14 يوم — يبقى التغيير والدورة تنقفل بدون حكم", status="inconclusive")
                s.st.kv_set("diag_applied:%d" % cid, None)
                return {"cycle": cid, "inconclusive": True}
            return None
        v0 = a.get("value0")
        sign = 1 if m["better"] == "higher" else -1
        delta = None if v0 is None else (m["value"] - v0) * sign
        s.stage(cid, "verify", "بعد التغيير: %s (n=%d) مقابل قبل %s" % (_f(m["value"]), m["n"], _f(v0)))
        s.st.kv_set("diag_applied:%d" % cid, None)
        if delta is not None and delta < -abs(v0 or 0) * 0.2 - 1e-9 and a.get("eid"):
            s.core.xlab.rollback(a["eid"], "القياس بعد التغيير أسوأ (%s ← %s)" % (_f(v0), _f(m["value"])))
            s._knowledge(cid, name, "تحسين انعكس بعد التطبيق: %s ساء من %s إلى %s" % (METRIC_AR.get(name), _f(v0), _f(m["value"])), "refuted", a["eid"])
            s.stage(cid, "reevaluate", "↩️ رجوع تلقائي — التحسين ساء الأداء الحقيقي", status="rolled_back")
            return {"cycle": cid, "rolled_back": a["eid"]}
        ok = not m["weak"] or (delta is not None and delta > 0)
        s._knowledge(cid, name, "%s: %s ← %s بعد التطوير" % (METRIC_AR.get(name), _f(v0), _f(m["value"])), "experimental" if ok else "unverified", a.get("eid"))
        s.stage(cid, "reevaluate", "✅ تحسّن ومعتمد" if ok else "ما تحسّن كفاية — الدورة تكمل بمحاولة ثانية", status="resolved" if ok else "open")
        return {"cycle": cid, "resolved": ok, "value": m["value"]}

    def _knowledge(s, cid, name, text, kind, eid):
        kid, _ = s.core.mem.add(kind, "درس تطوير ذاتي (%s)" % METRIC_AR.get(name, name), text, source="دورة تطوير #%d" % cid,
                                source_type="experiment", confidence=0.5, tags=["self_dev", name], evidence=[{"improvement": eid, "cycle": cid}],
                                agent="diagnostics")
        s.stage(cid, "knowledge", "انحفظ بالذاكرة (#%s)" % kid)
        return kid

    def latest(s):
        out = {}
        for name in s.METRICS:
            r = s.st.one("SELECT ts, value, threshold, n, weak, cause, detail FROM diagnostics WHERE metric=? ORDER BY id DESC LIMIT 1", (name,))
            if r:
                out[name] = dict(zip(("ts", "value", "threshold", "n", "weak", "cause", "detail"), r))
        return out


def _f(v):
    return "—" if v is None else "%.4f" % v if isinstance(v, float) else str(v)
