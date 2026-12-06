# -*- coding: utf-8 -*-
"""الوكلاء — كل وكيل له هوية وهدف وتعليمات وصلاحيات ومهارات وذاكرة خاصة وسجل خبرة وأداء.
الوكيل ما يشتغل إلا لما توصله مهمة من العقل المركزي (ما يشتغلون كلهم بنفس الوقت). كل وكيل يقدر:
  • يطلب مساعدة وكيل ثاني (مهمة جديدة + رسالة)    • يقترح مهارة جديدة    • يقترح وكيل جديد
القرارات مبنية على الأدلة (نتائج التجارب المحفوظة) مو على التصويت."""
import random
import time

from . import lab, security
from .learning import crossover
from .skills import SKILL_TEMPLATES, SANDBOX_EXPR, synth_bars, template_code
from .webintel import INDICATOR_LIB
from .store import jd, jl

# id، الاسم، النوع، الدور، الهدف، التعليمات، الصلاحيات، المهارات
DEFS = [
    ("master", "MASTER AGENT", "master", "القائد", "يخطط ويوزّع العمل ويتخذ القرار النهائي بناءً على الأدلة",
     "خطط حسب حالة النظام والموارد. لا تعتمد استراتيجية بدون: اجتياز الناقد + اختبار البحث + العينة المحجوزة + موافقة المخاطر. الفيتو نهائي.",
     ["plan", "decide", "assign"], ["performance_monitoring", "scientific_validation"]),
    ("research", "RESEARCH AGENT", "research", "الباحث", "يجمع المعرفة من مصادر مجانية وقانونية ويوثّق كل مصدر",
     "سجّل المصدر والتاريخ والثقة. كل معلومة جديدة «غير مؤكدة» لين يثبتها المختبر. لا تستخدم مصادر مدفوعة أو تمنع الجمع الآلي.",
     ["web_read", "inbox_read", "write_knowledge"], ["research"]),
    ("market", "MARKET ANALYST AGENT", "market", "محلل السوق", "يحدد حالة السوق الحالية (اتجاه/تذبذب/تقلب) لكل سوق",
     "استخدم البيانات الحقيقية الأحدث. فرّق بين المباشر والتاريخي.", ["read_data"], ["trend_detection", "volatility_analysis", "market_regime"]),
    ("price_action", "PRICE ACTION AGENT", "price_action", "خبير حركة السعر", "يكتشف سلوكيات سعر متكررة كفرضيات",
     "ادرس فترة التعدين (fold0) بس — عشان اختبار الفرضيات بعدين يكون نزيه.", ["read_data", "write_hypothesis"],
     ["price_action", "pattern_recognition", "candlestick_analysis"]),
    ("creator", "STRATEGY CREATOR AGENT", "creator", "مبتكر الاستراتيجيات", "يبتكر استراتيجيات قابلة للاختبار ويطوّر الواعدة",
     "استفد من دروس التعلّم (أوزان المؤشرات). عند تطوير استراتيجية غيّر متغيّرًا واحدًا بس.", ["create_strategy"],
     ["technical_analysis", "strategy_optimization"]),
    ("critic", "STRATEGY CRITIC AGENT", "critic", "الناقد", "يفحص الاستراتيجيات قبل الاختبار ويرفض الضعيفة منطقيًا",
     "ارفض: الشروط المتناقضة أو المكررة، العتبات خارج المجال، المدة غير المنطقية، والتكرار لاستراتيجيات فشلت.", ["review"],
     ["scientific_validation"]),
    ("backtest", "BACKTESTING AGENT", "backtest", "مختبر التاريخ", "يختبر بدون تسرّب مستقبل وبدون انتقاء",
     "دخول بعد تأخير بسعر حقيقي، خروج بالمدة بالضبط، عائد المنصة، صفقات غير متداخلة، مجموعة ضابطة عشوائية.", ["read_data", "run_backtest"],
     ["backtesting", "probability_analysis"]),
    ("stats", "STATISTICAL AGENT", "stats", "الإحصائي", "يحكم بالأرقام: EV، فترات الثقة، حجم العينة، الثبات، التراجع",
     "نسبة الفوز لحالها مو دليل. صحّح للاختبارات المتعددة. لو العينة صغيرة قل «بيانات غير كافية».", ["judge"],
     ["statistical_analysis", "probability_analysis"]),
    ("risk", "RISK MANAGEMENT AGENT", "risk", "مدير المخاطر", "يحمي الحساب — قراره (الفيتو) ما يتجاوزه أي وكيل",
     "طبّق حدود security.LIMITS وموافقة الحساب الحقيقي. أوقف أي استراتيجية ينهار أداؤها المباشر.", ["veto", "suspend"], ["risk_management"]),
    ("learning", "LEARNING AGENT", "learning", "المتعلّم", "يحوّل نتائج التجارب لدروس تغيّر سلوك النظام",
     "حدّث أوزان المؤشرات والعائلات والأطر من النتائج. حدّث ثقة المعرفة. لا تحذف التجارب الفاشلة.", ["write_knowledge", "update_weights"],
     ["trading_journal", "statistical_analysis"]),
    ("skill_creator", "SKILL CREATOR AGENT", "skill_creator", "صانع المهارات", "يبني مهارات (مؤشرات) جديدة ويختبرها",
     "كل مهارة تمر بالفحص الثابت + البيئة المعزولة + اختبارات (الطول، القيم، الحتمية، عدم رؤية المستقبل). ما تنعتمد بدون نجاح.",
     ["create_skill"], ["python_analysis"]),
    ("architect", "AGENT ARCHITECT", "architect", "مهندس الوكلاء", "يصمم وكلاء متخصصين عند وجود فجوة ويجربهم بعزل",
     "قرر: وكيل أو مهارة؟ اكتب المواصفات، جرّب بعزل على بيانات البحث، قارن بخط الأساس، فعّل بس لو تفوّق.", ["create_agent"],
     ["scientific_validation"]),
    ("memory", "MEMORY AGENT", "memory", "أمين الذاكرة", "ينظّم الذاكرة: تنظيف المؤقت، كشف التعارض، النسخ الاحتياطي",
     "لا تحذف تجارب فاشلة. احفظ الإصدارات. اعمل نسخة احتياطية دورية.", ["memory_admin", "backup"], ["data_cleaning"]),
    ("evaluator", "PERFORMANCE EVALUATOR AGENT", "evaluator", "مقيّم الأداء", "يقيس أداء كل وكيل ويكشف الفجوات",
     "قيّم بالأرقام (إنجاز، أخطاء، فائدة النتائج). اقترح وكيل أو مهارة لما تلقى فجوة حقيقية.", ["evaluate"], ["performance_monitoring"]),
    ("data_quality", "DATA QUALITY AGENT", "data_quality", "مراقب البيانات", "يفحص جودة البيانات ويمنع البيانات الناقصة أو المزيفة",
     "افحص الحجم والفجوات والتكرار والقفزات. علّم بيانات المحاكاة إنها غير حقيقية.", ["read_data"], ["data_cleaning"]),
    ("designer", "EXPERIMENT DESIGN AGENT", "designer", "مصمم التجارب", "يصمم تجارب عادلة ومسجلة مسبقًا",
     "سجّل التصميم قبل التنفيذ (الفترات، المقاييس، المجموعة الضابطة، المتغيّر المختبر). متغيّر واحد كل مرة.", ["design"],
     ["scientific_validation"]),
]


class Agent:
    handles = ()
    heavy = ()

    def __init__(s, core, row):
        s.core = core
        (s.id, s.name, s.kind, s.role, s.goal, s.instructions, perms, skills, params, s.status, s.version, s.parent, s.created,
         s.updated, stats, private, s.is_core) = row
        s.perms, s.skills, s.params = jl(perms, []), jl(skills, []), jl(params, {})
        s.stats, s.private = jl(stats, {}), jl(private, {})

    # ---------- الذاكرة الخاصة ----------
    def remember(s, key, value, keep=30):
        lst = s.private.setdefault(key, [])
        lst.append([round(time.time()), value])
        del lst[:-keep]
        s.save()

    def recall(s, key, n=10):
        return s.private.get(key, [])[-n:]

    def save(s):
        s.core.st.exec("UPDATE agents SET private=?, stats=?, params=?, status=?, updated=? WHERE id=?",
                       (jd(s.private), jd(s.stats), jd(s.params), s.status, time.time(), s.id))

    # ---------- التواصل ----------
    def say(s, to, kind, content, ref=""):
        s.core.st.exec("INSERT INTO messages (ts, frm, to_, kind, ref, content) VALUES (?,?,?,?,?,?)",
                       (time.time(), s.id, to, kind, str(ref), content if isinstance(content, str) else jd(content)))

    def ask(s, kind, payload, to, why, priority=5, key=None):
        """طلب مساعدة: مهمة لوكيل ثاني + رسالة توضح السبب."""
        tid = s.core.submit(kind, payload, priority, origin=s.id, key=key, agent=to)
        if tid:
            s.say(to, "help", why, ref=tid)
            s.core.st.log("help", "%s طلب مساعدة %s: %s" % (s.name, to, why), agent=s.id, ref=tid)
        return tid

    def propose_skill(s, why, payload=None):
        return s.ask("skill_request", dict(payload or {}, why=why), "skill_creator", "اقتراح مهارة: " + why, 4,
                     key="skill_request:%s:%d" % (s.id, time.time() // 3600))

    def propose_agent(s, gap):
        return s.ask("agent_need", gap, "architect", "اقتراح وكيل: " + gap.get("why", ""), 4, key="agent_need:" + gap["key"])

    # ---------- الأداء ----------
    def record(s, ok, ms, quality=None):
        st = s.stats
        st["done"] = st.get("done", 0) + (1 if ok else 0)
        st["failed"] = st.get("failed", 0) + (0 if ok else 1)
        st["ms"] = round(0.8 * st.get("ms", ms) + 0.2 * ms, 1)
        st["last"] = time.time()
        if quality is not None:
            st["q_n"] = st.get("q_n", 0) + 1
            st["q_sum"] = round(st.get("q_sum", 0.0) + float(quality), 4)
        s.save()

    def fit(s, task):
        """مدى ملاءمة الوكيل للمهمة (المتخصصون يرفعونها لمهام مجالهم)."""
        return 1.0

    def run(s, task):
        raise NotImplementedError

    def view(s):
        return {"id": s.id, "name": s.name, "kind": s.kind, "role": s.role, "goal": s.goal, "instructions": s.instructions, "perms": s.perms,
                "skills": s.skills, "params": s.params, "status": s.status, "version": s.version, "stats": s.stats, "core": bool(s.is_core),
                "parent": s.parent, "created": s.created}


# ================= الوكلاء الأساسيون =================
class Master(Agent):
    handles = ("plan", "decide")

    def run(s, task):
        return s.plan(task) if task["kind"] == "plan" else s.decide(task["payload"])

    def yields(s, days=14, min_n=30):
        """🧠 Meta-Intelligence (5.6): أي مصدر أفكار يستاهل وقت المعالج؟ نسبة الأفكار اللي عدّت البحث لكل مصدر (آخر أسبوعين)
        ← معامل لفاصل جدولته (0.5×–2×): المصدر المنتج يتكرر أكثر، والضعيف أقل. بدون عينة كافية = 1× (ما نغيّر على صدفة)."""
        c = s.core
        rows = c.st.rows("SELECT st.origin, COUNT(*), SUM(CASE WHEN e.verdict='promising' THEN 1 ELSE 0 END) FROM experiments e "
                         "JOIN strategies st ON st.id=e.strategy_id WHERE e.stage='search' AND e.sandbox=0 AND e.status='done' AND e.ts > ? "
                         "GROUP BY st.origin", (c.clock() - days * 86400,))
        by = {o: (n or 0, p or 0) for o, n, p in rows}
        g = by.get("generated", (0, 0))
        out = {"by_origin": by}
        for key, origins in (("research", ("hypothesis",)), ("evolve", ("mutation", "crossover", "conditional"))):
            n = sum(by.get(o, (0, 0))[0] for o in origins)
            p = sum(by.get(o, (0, 0))[1] for o in origins)
            if n >= min_n and g[0] >= min_n:
                ratio = ((p + 1.0) / (n + 2.0)) / ((g[1] + 1.0) / (g[0] + 2.0))
                out[key] = round(min(2.0, max(0.5, 1.0 / ratio)), 2)
            else:
                out[key] = 1.0
        return out

    def plan(s, task):
        """خطة الدورة: حسب حالة الطابور والبيانات والموارد والوقت من آخر كل نشاط + عائد كل مصدر أفكار (يتعلّم الجدولة)."""
        c = s.core
        now = c.clock()
        Y = c.st.kv_get("sched") or {}
        if now - Y.get("ts", 0) > 3600:                   # يعيد حساب العائد كل ساعة
            Y = dict(s.yields(), ts=now)
            c.st.kv_set("sched", Y)
        done = []
        dsq = c.data_status()
        backlog = c.st.val("SELECT COUNT(*) FROM tasks WHERE status='queued' AND kind IN ('create','critique','design','backtest','stats')", (), 0)
        last = c.st.kv_get("plan_last", {}) or {}

        def due(k, every):
            if k not in last and k in ("evolution", "pa_mine", "code_evolution", "bench", "matrix", "learn_eval", "world_model", "skill_maint",
                                       "daily_cycle", "selfplay", "bench2", "science_cycle", "discover", "genome", "twin_eval"):
                last[k] = now - every / 2          # أول تطوير/تعدين بعد ما يتجمّع شوية تعلّم
            if now - last.get(k, 0) >= every:
                last[k] = now
                return True
            return False
        if due("data_check", 1800):
            done.append(c.submit("data_check", {}, 7, s.id, key="data_check:%d" % (now // 1800)))
        if due("research", (900 if c.online else 600) * Y.get("research", 1.0)):
            done.append(c.submit("research", {}, 3, s.id, key="research:%d" % (now // 600)))
        if c.online and due("agent_study", 300):        # 📚 كل 5 دقايق وكيل يدرس من الإنترنت (بالدور) — بدون أي زر
            done.append(c.submit("agent_study", {}, 3, s.id, key="agent_study:%d" % (now // 300)))
        if due("skill_gen", 7200):                      # 🧩 توليد مهارة جديدة كل ساعتين من نفسه
            done.append(c.submit("skill_request", {"why": "توليد دوري (تطوير ذاتي)"}, 3, s.id, key="skill_gen:%d" % (now // 7200), agent="skill_creator"))
        if dsq["ok"] and due("market_scan", 600):
            done.append(c.submit("market_scan", {}, 4, s.id, key="market_scan:%d" % (now // 600)))
        if dsq["ok"] and due("pa_mine", 7200):
            done.append(c.submit("pa_mine", {}, 3, s.id, key="pa_mine:%d" % (now // 7200)))
        if dsq["ok"] and backlog < c.res.max_workers * 2:
            hyp = c.st.val("SELECT COUNT(*) FROM hypotheses WHERE status='new'", (), 0)
            done.append(c.submit("create", {"n": 3, "from_hyp": bool(hyp)}, 5, s.id, key="create:%d" % (now // 30)))
        if dsq["ok"] and due("evolve", 1200 * Y.get("evolve", 1.0)) and c.st.val("SELECT COUNT(*) FROM strategies WHERE status IN ('promising','validated','forward','live')", (), 0):
            done.append(c.submit("evolve_strats", {}, 4, s.id, key="evolve:%d" % (now // 1200)))
        if dsq["ok"] and due("reflect", 7200):
            done.append(c.submit("reflect", {}, 3, s.id, key="reflect:%d" % (now // 7200), agent="learning"))
        if dsq["ok"] and due("world_model", 6 * 3600):    # 🌍 نموذج العالم: يتعلّم ديناميكيات السوق وينقاس مقابل خط أساس
            done.append(c.submit("world_model", {}, 3, s.id, key="world_model:%d" % (now // 21600), agent="market", heavy=True))
        if due("perf_eval", 900):
            done.append(c.submit("perf_eval", {}, 3, s.id, key="perf_eval:%d" % (now // 900)))
        if due("skill_maint", 86400):                    # 🧩 مرة باليوم: كشف المهارات المكررة وعديمة الفائدة
            done.append(c.submit("skill_maint", {}, 2, s.id, key="skill_maint:%d" % (now // 86400), agent="skill_creator"))
        if due("memory_maint", 1800):
            done.append(c.submit("memory_maint", {}, 2, s.id, key="memory_maint:%d" % (now // 1800)))
        if due("live_review", 600):
            done.append(c.submit("live_review", {}, 6, s.id, key="live_review:%d" % (now // 600)))
        if dsq["ok"] and c.evo_enabled and due("evolution", 3 * 3600):
            done.append(c.submit("evolve_system", {}, 2, s.id, key="evolve_system:%d" % (now // 10800), heavy=True))
        if c.evo_enabled and c.code_evo and due("code_evolution", 6 * 3600):
            done.append(c.submit("evolve_code", {}, 1, s.id, key="evolve_code:%d" % (now // 21600), heavy=True))
        if due("diagnose", 3600):
            done.append(c.submit("diagnose", {}, 3, s.id, key="diagnose:%d" % (now // 3600), heavy=True))
        if not c.smoke and due("bench", 86400):           # 🧪 مقياس الذكاء المستقل مرة باليوم (أول مرة بعد 12 ساعة) — لما الجهاز فاضي
            done.append(c.submit("bench", {}, 1, s.id, key="bench:%d" % (now // 86400), agent="evaluator", heavy=True))
        if not c.smoke and due("matrix", 3 * 86400):      # 🧬 مصفوفة التطور كل 3 أيام (نسخ مرشّحة يحكم عليها المقياس المستقل)
            done.append(c.submit("matrix", {}, 1, s.id, key="matrix:%d" % (now // 259200), agent="evaluator", heavy=True))
        if not c.smoke and due("learn_eval", 7 * 86400):  # 📈 تقييم التعلّم الحقيقي مرة بالأسبوع
            done.append(c.submit("learn_eval", {}, 1, s.id, key="learn_eval:%d" % (now // 604800), agent="evaluator", heavy=True))
        if due("risk_audit", 1800):
            done.append(c.submit("risk_audit", {}, 6, s.id, key="risk_audit:%d" % (now // 1800)))
        if getattr(c, "u", None) is not None:            # 🌌 5.8: الدورة اليومية، المشاريع، الأهداف، الذاكرة 2.0، المباريات الذاتية…
            done += [True] * c.u.plan(due, lambda kind, payload, pr, key, heavy=False: c.submit(kind, payload, pr, s.id, key=key, heavy=heavy),
                                      now, dsq["ok"], c.smoke)
        if not dsq["ok"]:
            s.remember("blocked", dsq["why"])
        c.st.kv_set("plan_last", last)
        return {"submitted": len([d for d in done if d]), "data": dsq["why"] or "ok", "backlog": backlog}

    def decide(s, p):
        """القرار النهائي — بالأدلة: كل مرحلة لازم يكون لها تجربة محفوظة بحكم ناجح، وأي فيتو من المخاطر = رفض."""
        c = s.core
        sid = p["sid"]
        st = c.strat(sid)
        ev = c.evidence(sid)
        need = {"critic": "pass", "search": "promising", "risk_search": "approve", "holdout": "validated", "risk_holdout": "approve"}
        if p.get("stage") == "live":
            need["forward"] = "pass"
            need["risk_live"] = "approve"
        missing = [k for k, v in need.items() if ev.get(k) != v]
        veto = [k for k, v in ev.items() if v == "veto"]
        if veto or missing:
            why = "فيتو المخاطر" if veto else "أدلة ناقصة: " + "، ".join(missing)
            s.say("risk" if veto else "stats", "decision", "رفض %s: %s" % (st["name"], why), sid)
            if p.get("stage") != "live":
                c.strat_set(sid, status="rejected", notes=why)
            c.st.log("decision", "❌ القائد رفض «%s»: %s" % (st["name"], why), agent=s.id, ref=sid, data=ev)
            return {"approved": False, "why": why, "evidence": ev}
        new = "live" if p.get("stage") == "live" else "forward"
        cal = c.learn.calib()
        hev = ((st.get("metrics") or {}).get("holdout") or {}).get("ev")
        if new == "forward" and cal["n"] >= 3 and hev is not None and c.learn.projected_ev(hev) <= 0:
            why = "المعايرة الذاتية: EV المتوقع مباشرة = %.3f (الاختبار %.3f × %.2f) — ما يستاهل" % (c.learn.projected_ev(hev), hev, cal["shrink"])
            c.st.log("decision", "⏸ القائد ما نقل «%s» للمباشر: %s" % (st["name"], why), agent=s.id, ref=sid)
            return {"approved": False, "why": why, "evidence": ev}
        c.strat_set(sid, status=new)
        c.st.log("decision", "✅ القائد اعتمد «%s» ← %s" % (st["name"], "تنفيذ على الحسابات المفعّلة (ديمو/حقيقي حسب الحساب)" if new == "live" else "اختبار مباشر على الهواء (بدون فلوس)"),
                 agent=s.id, ref=sid, data=ev)
        return {"approved": True, "status": new, "evidence": ev}


class Research(Agent):
    handles = ("research",)

    def run(s, task):
        c = s.core
        r = c.research.cycle(c.feats(), lambda why, spec, d, kid: c.hyp_add(why, spec, "%s: %s" % (d["source"], d["title"][:80]), kid, s.id,
                                                                            topic="inbox" if d["type"] == "inbox" else c.research.cur_topic), s.id)
        s.remember("cycles", r)
        if r["err"] and not r["docs"]:
            s.remember("unreachable", r["err"])
        return r


class Market(Agent):
    handles = ("market_scan", "world_model")
    heavy = ("world_model",)

    def run(s, task):
        c = s.core
        if task["kind"] == "world_model":
            m = c.world.update()
            s.remember("world", {k: m.get(k) for k in ("skill", "brier_model", "brier_persist", "n_test", "vol_mae_ratio")})
            return {k: m.get(k) for k in ("skill", "n_test", "sec")}
        out = []
        for ds in c.datasets(live_first=True)[:8]:
            m = lab.market_scan(ds)
            if m:
                out.append(m)
                c.mem.stm_put(s.id, "regime:" + ds.sym, m, ttl=1800)
        if out:
            s.remember("scans", [(m["sym"], m["trend"], m["efficiency"]) for m in out])
            hv = [m["sym"] for m in out if m.get("vol_change") and m["vol_change"] > 1.8]
            if hv:
                s.say("risk", "alert", "تقلب ارتفع بقوة في: %s" % ", ".join(hv))
        return {"markets": len(out), "regimes": [(m["sym"], m["trend"]) for m in out]}


class PriceAction(Agent):
    handles = ("pa_mine",)
    heavy = ("pa_mine",)

    def run(s, task):
        c = s.core
        n = 0
        found = []
        rng = random.Random(int(time.time()) // 7200)
        for ds in [d for d in c.datasets() if d.quality()["ok"]][:3]:
            tf, h = rng.choice([(60, 60), (60, 120), (30, 60), (15, 30), (300, 300)])
            for score, spec, info in lab.mine_patterns(ds, c.skills, c.feats(), tf, h, top=3):
                if score < 2.0:
                    continue
                why = "نمط على %s: بعد «%s» السعر %s في %.0f%% من %d حالة (فترة التعدين)" % (
                    ds.sym, info["feature"], "طلع" if spec["dir"] == "BUY" else "نزل", info["wr"], info["n"])
                if c.hyp_add(why, spec, "price_action:" + ds.sym, None, s.id):
                    n += 1
                    found.append(why)
        s.remember("patterns", found[:5])
        return {"hypotheses": n}


class Creator(Agent):
    handles = ("create", "evolve_strats")

    def fit(s, task):
        return 1.0

    def focus(s):
        return {}

    def run(s, task):
        return s.create(task["payload"]) if task["kind"] == "create" else s.evolve()

    def create(s, p):
        c = s.core
        rng = random.Random()
        feats = c.weighted_feats(rng, s.focus().get("family"))
        focus = dict(s.focus())
        made = []
        if p.get("from_hyp"):
            for hid, text, spec in c.st.rows("SELECT id, text, spec FROM hypotheses WHERE status='new' ORDER BY COALESCE(sources,1) DESC, id LIMIT 3"):
                spec = jl(spec)
                sid = c.strat_add(spec, "hypothesis", s.id, hyp=hid, name="فرضية #%d" % hid)
                c.st.exec("UPDATE hypotheses SET status=? WHERE id=?", ("testing" if sid else "duplicate", hid))
                if sid:
                    made.append(sid)
        ex = float(c.cfg.get("explore", 0.3))
        for _ in range(int(p.get("n", 3))):
            fx = dict(focus)
            if c.learn.arms() and rng.random() > ex:          # استغلال: الإطار/المدة/الاتجاه من سحب Thompson
                if not fx.get("tf"):
                    fx["tf"], fx["h"] = c.learn.pick_tfh(rng, c.cfg)
                fx.setdefault("dir", c.learn.pick_dir(rng))
            spec = lab.random_spec(rng, feats, c.cfg, fx)
            sid = c.strat_add(spec, "generated", s.id)
            if sid:
                made.append(sid)
        for sid in made:
            c.submit("critique", {"sid": sid}, 5, s.id, key="critique:%d" % sid, ref=sid)
        s.remember("made", made)
        return {"strategies": made}

    def evolve(s):
        """يطوّر الواعدة: طفرة (متغيّر واحد بس ويسجّل وش تغيّر) + تهجين بين واعدتين (يدمج شروطهم)."""
        c = s.core
        rng = random.Random()
        rows = c.st.rows("SELECT id FROM strategies WHERE status IN ('promising','validated','forward','live') ORDER BY RANDOM() LIMIT 3")
        made = []
        if len(rows) >= 2:
            pa, pb = c.strat(rows[0][0]), c.strat(rows[1][0])
            child = crossover(pa["spec"], pb["spec"], rng, int(c.cfg.get("max_conds", 2)) + 1)
            sid = c.strat_add(child, "crossover", s.id, parent=pa["id"], name="تهجين #%d × #%d" % (pa["id"], pb["id"]))
            if sid:
                made.append(sid)
                c.submit("critique", {"sid": sid}, 5, s.id, key="critique:%d" % sid, ref=sid)
        for (pid,) in rows:
            par = c.strat(pid)
            spec, what = lab.mutate(par["spec"], rng, c.feats())
            sid = c.strat_add(spec, "mutation", s.id, parent=pid, name="%s ← %s" % (par["name"][:40], what))
            if sid:
                made.append(sid)
                c.submit("critique", {"sid": sid}, 5, s.id, key="critique:%d" % sid, ref=sid)
        return {"mutations": made}


class Specialist(Creator):
    """وكيل متخصص يصنعه المصنع: نفس قدرات المبتكر لكن مركّز على مجال (عائلة مؤشرات / إطار ومدة)."""

    def focus(s):
        return s.params.get("focus", {})

    def fit(s, task):
        return 1.5 if task["kind"] == "create" else 0.0


class Critic(Agent):
    handles = ("critique",)

    def run(s, task):
        c = s.core
        sid = task["payload"]["sid"]
        st = c.strat(sid)
        spec = st["spec"]
        problems = []
        feats = {f["id"]: f for f in c.feats()}
        seen = {}
        for cd in spec["conds"]:
            f = feats.get(cd["f"])
            if f is None:
                problems.append("مؤشر غير معتمد: %s" % cd["f"])
                continue
            lo, hi = f["meta"].get("thr") or (-1e9, 1e9)
            if not lo <= cd["th"] <= hi:
                problems.append("عتبة %s خارج المجال المعقول" % f["name"])
            if (cd["op"] == "<" and cd["th"] <= lo) or (cd["op"] == ">" and cd["th"] >= hi):
                problems.append("شرط %s شبه مستحيل" % f["name"])
            key = (cd["f"], tuple(sorted((cd.get("p") or {}).items())))
            if key in seen:
                a = seen[key]
                if a["op"] != cd["op"] and ((a["op"] == ">" and a["th"] >= cd["th"]) or (a["op"] == "<" and a["th"] <= cd["th"])):
                    problems.append("شرطين متناقضين على %s" % f["name"])
                else:
                    problems.append("شرط مكرر على %s" % f["name"])
            seen[key] = cd
        if spec["h"] < spec["tf"] // 4:
            problems.append("مدة الصفقة أقصر بكثير من إطار الشمعة")
        if spec["h"] > spec["tf"] * 20:
            problems.append("مدة الصفقة أطول بكثير من إطار الشمعة")
        sim = c.similar_failures(spec)
        if sim >= 3:
            problems.append("تشبه %d استراتيجيات فشلت قبل" % sim)
        floor = c.cfg.get("critic_floor")          # قاعدة تبنّاها التشخيص الذاتي بعد تجربة (تنحذف تلقائيًا لو الرجوع)
        if floor:
            Lr = c.st.kv_get("learn", {}) or {}
            rs = [Lr.get("f:" + cd["f"]) for cd in spec["conds"]]
            if rs and all(r and r["n"] >= 8 and r["pos"] / r["n"] < floor for r in rs):
                problems.append("كل مؤشراتها نسبة نجاحها تحت %.0f%% من تاريخ الاختبارات" % (100 * floor))
        ok = not problems
        eid = c.exp_add(sid, "critic", {"checks": ["thresholds", "contradictions", "duplicates", "horizon", "similar_failures"]}, s.id)
        c.exp_done(eid, {"problems": problems}, "pass" if ok else "fail", "؛ ".join(problems))
        if ok:
            c.strat_set(sid, status="critic_ok")
            c.submit("design", {"sid": sid, "stage": "search"}, 5, s.id, key="design:%d:search" % sid, ref=sid)
        else:
            c.strat_set(sid, status="critic_rejected", notes="؛ ".join(problems))
            s.say(st["agent"], "feedback", "رفضت «%s»: %s" % (st["name"], "؛ ".join(problems)), sid)
            c.submit("learn", {"sid": sid, "eid": eid}, 3, s.id, key="learn:%d:critic" % sid, ref=sid)
        return {"ok": ok, "problems": problems}


class Designer(Agent):
    handles = ("design",)

    def run(s, task):
        c = s.core
        p = task["payload"]
        sid, stage = p["sid"], p["stage"]
        st = c.strat(sid)
        dsets = [d for d in c.datasets() if d.quality()["ok"]]
        design = {"stage": stage, "periods": ["fold1", "fold2", "fold3"] if stage == "search" else ["holdout"],
                  "datasets": [d.key for d in dsets], "metrics": ["ev", "wilson", "max_dd", "fold_stability", "p_value", "control"],
                  "control": "دخول عشوائي بنفس العدد ونفس الفترات", "entry_delay_s": 5, "overlap": False,
                  "variable": st.get("notes") if st["origin"] == "mutation" else "استراتيجية جديدة",
                  "min_trades": security.LIMITS["min_trades_validation" if stage == "search" else "min_trades_holdout"],
                  "preregistered": time.time()}
        if not dsets:
            s.ask("data_check", {}, "data_quality", "ما فيه بيانات صالحة للتجربة", 7, key="data_check:%d" % (time.time() // 600))
            return {"waiting": "no data"}
        if stage == "holdout" and c.st.one("SELECT 1 FROM experiments WHERE strategy_id=? AND stage='holdout' AND sandbox=0", (sid,)):
            return {"skipped": "العينة المحجوزة انفتحت لهالاستراتيجية قبل — ما تنعاد"}
        if stage == "search" and c.cfg.get("freq_fit", False):   # 5.7: انقاس ← Z-IQ 71.0 مقابل 80.5 بدونه (يخفف الأفضلية المشروطة) ← مطفي افتراضيًا
            spec, info = lab.fit_frequency(st["spec"], dsets, c.skills, design["min_trades"], {f["id"]: f for f in c.feats()})
            if info:
                c.strat_set(sid, spec=spec)
                design["freq_fit"] = info
                design["variable"] = "%s · عتبات معدّلة من fold0 للتكرار (%d ← %d صفقة متوقعة)" % (design["variable"], info["before"], info["after"])
        eid = c.exp_add(sid, stage, design, s.id)
        c.submit("backtest", {"sid": sid, "eid": eid}, 6 if stage == "holdout" else 5, s.id, key="backtest:%d:%s" % (sid, stage), heavy=True, ref=sid)
        return {"eid": eid, "design": design}


class Backtester(Agent):
    handles = ("backtest",)
    heavy = ("backtest",)

    def run(s, task):
        c = s.core
        p = task["payload"]
        sid, eid = p["sid"], p["eid"]
        e = c.exp(eid)
        st = c.strat(sid)
        dsets = [d for d in c.datasets() if d.key in e["design"]["datasets"]]
        if not dsets:
            c.exp_done(eid, {}, "insufficient_data", "البيانات المصممة لها التجربة اختفت")
            return {"skipped": True}
        res = lab.evaluate(st["spec"], dsets, c.skills, stage=e["stage"])
        c.st.exec("UPDATE experiments SET result=?, status='measured' WHERE id=?", (jd(res), eid))
        if res["n"] < res.get("n_needed", 0) // 4:
            s.say("data_quality", "note", "صفقات قليلة (%d) لـ «%s» — نحتاج بيانات أكثر" % (res["n"], st["name"]), sid)
        c.submit("stats", {"sid": sid, "eid": eid}, 6, s.id, key="stats:%d:%s" % (sid, e["stage"]), ref=sid)
        return {"n": res["n"], "ev": res["ev"], "wr": res["wr"]}


class Statistician(Agent):
    handles = ("stats",)

    def run(s, task):
        c = s.core
        p = task["payload"]
        sid, eid = p["sid"], p["eid"]
        e = c.exp(eid)
        res = e["result"]
        past = [(jl(r, {}) or {}).get("windows") for r, in c.st.rows(
            "SELECT result FROM experiments WHERE stage='holdout' AND sandbox=0 AND status IN ('measured','done') AND id != ? ORDER BY id DESC LIMIT 5000", (eid,))]
        n_tests = lab.family_size(res.get("windows"), past) if e["stage"] == "holdout" else 1
        v, why = lab.verdict(res, n_tests, e["stage"])
        c.exp_done(eid, res, v, why)
        st = c.strat(sid)
        upd = {"metrics": dict(st["metrics"], **{e["stage"]: {k: res.get(k) for k in ("n", "wr", "ev", "wilson_lo", "wilson_hi", "max_dd", "p_value", "fold_pos", "fold_cv", "breakeven", "regimes", "real_data")}})}
        if e["stage"] == "search":
            upd["status"] = {"promising": "promising", "insufficient_data": "insufficient", "rejected": "rejected"}[v]
            if v == "promising":
                c.submit("risk_review", {"sid": sid, "stage": "search"}, 6, s.id, key="risk:%d:search" % sid, ref=sid)
        else:
            upd["status"] = {"validated": "validated", "insufficient_data": "promising", "rejected": "rejected"}[v]
            if v == "validated":
                c.submit("risk_review", {"sid": sid, "stage": "holdout"}, 7, s.id, key="risk:%d:holdout" % sid, ref=sid)
        if v == "insufficient_data":
            s.remember("insufficient", sid)
        c.strat_set(sid, **upd)
        if e["stage"] == "search" and v == "rejected" and st["origin"] != "conditional" and c.cfg.get("conditional", True):
            s.conditional(c, st, res)
        c.submit("learn", {"sid": sid, "eid": eid}, 3, s.id, key="learn:%d:%s" % (sid, e["stage"]), ref=sid)
        c.st.log("verdict", "%s «%s» [%s]: %s" % ({"promising": "🟡", "validated": "🟢", "rejected": "🔴"}.get(v, "⚪"), st["name"], e["stage"], why),
                 agent=s.id, ref=sid)
        return {"verdict": v, "why": why}


    def conditional(s, c, st, res):
        """🧭 الاكتشاف المشروط: الاستراتيجية انرفضت إجمالًا، بس صفقاتها بسياق معيّن (تقلب منخفض/عالي، ترند/تذبذب) رابحة وثابتة
        ← فرضية جديدة: نفس الاستراتيجية + شرط السياق. تمر بكل الاختبارات من البداية (ما تنعتبر نتيجة)."""
        child, cx = lab.conditional_child(st["spec"], res)
        if not child:
            return None
        cd = cx["cond"]
        nm = "%s | %s %s %s" % (st["name"][:50], c.names().get(cd["f"], cd["f"]), cd["op"], cd["th"])
        cid = c.strat_add(child, "conditional", s.id, parent=st["id"], name="🧭 " + nm)
        if cid:
            c.submit("critique", {"sid": cid}, 5, s.id, key="critique:%d" % cid, ref=cid)
            c.st.log("discovery", "🧭 اكتشاف مشروط: «%s» خاسرة إجمالًا (EV %.3f) لكن رابحة بسياق %s %s %s (EV %.3f، n=%d) ← فرضية جديدة #%d" % (
                st["name"][:50], res["ev"], cd["f"], cd["op"], cd["th"], cx["ev"], cx["n"], cid), agent=s.id, ref=cid, data=cx)
        return cid


class Risk(Agent):
    handles = ("risk_review", "live_review", "risk_audit")

    def run(s, task):
        if task["kind"] == "risk_audit":
            return s.audit()
        return s.review(task["payload"]) if task["kind"] == "risk_review" else s.live_review()

    def audit(s, now=None):
        """ذكاء المخاطر المستقل: خسائر متتالية ← إيقاف مؤقت لتنفيذ الذكاء · قرارات «ادخل» بأدلة ضعيفة ← تنبيه · جودة البيانات."""
        c = s.core
        now = now or time.time()
        L = security.LIMITS
        out = {"paused": False, "flags": [], "data": None}
        k = int(L["ai_max_consec_losses"])
        rec = [] if k <= 0 else [r[0] for r in c.st.rows("SELECT result FROM live_signals WHERE mode='exec' AND result IN ('win','loss') ORDER BY id DESC LIMIT ?", (k,))]
        pause = c.st.kv_get("risk_pause") or {}
        if k > 0 and len(rec) == k and all(r == "loss" for r in rec) and pause.get("until", 0) < now and pause.get("after_n") != c.st.val(
                "SELECT COUNT(*) FROM live_signals WHERE mode='exec' AND result IN ('win','loss')", (), 0):
            n_all = c.st.val("SELECT COUNT(*) FROM live_signals WHERE mode='exec' AND result IN ('win','loss')", (), 0)
            c.st.kv_set("risk_pause", {"until": now + 3600, "why": "%d خسائر متتالية لصفقات الذكاء" % k, "ts": now, "after_n": n_all})
            c.st.log("veto", "🛑 ذكاء المخاطر: %d خسائر متتالية — أوقفت تنفيذ الذكاء ساعة (الاختبار الورقي يكمل)" % k, agent=s.id)
            out["paused"] = True
        for did, sid, ops, p, be in c.st.rows("SELECT id, strategy_id, opinions, p_final, breakeven FROM debates WHERE decision='take' AND ts>? "
                                              "ORDER BY id DESC LIMIT 50", (now - 86400,)):
            fin = [o for o in jl(ops, []) if o.get("role") == "final"]
            ana = [o for o in jl(ops, []) if o.get("role") == "analyst"]
            n_ev = max([e.get("n", 0) for o in ana for e in o.get("evidence", [])] or [0])
            if (fin and fin[0].get("q", 0) < 0.5) or n_ev < L["min_trades_holdout"]:
                out["flags"].append({"debate": did, "sid": sid, "why": "قرار «ادخل» بأدلة ضعيفة (جودة %.2f، أكبر عينة %d)" % (
                    fin[0].get("q", 0) if fin else 0, n_ev)})
        if out["flags"]:
            c.st.kv_set("risk_flags", out["flags"][:20])
            c.st.log("risk", "⚠️ ذكاء المخاطر: %d قرار بأدلة ضعيفة آخر 24 ساعة" % len(out["flags"]), agent=s.id)
        dq = c.data_status()
        out["data"] = dq
        if dq.get("ok") and not dq.get("real"):
            s.say("master", "warning", "كل البيانات محاكاة — أي قرار تداول ما له دليل حقيقي")
        c.st.kv_set("risk_audit", {"ts": now, "flags": len(out["flags"]), "paused": out["paused"], "data_real": dq.get("real")})
        return out

    def review(s, p):
        c = s.core
        sid, stage = p["sid"], p["stage"]
        st = c.strat(sid)
        m = st["metrics"].get(stage if stage != "live" else "holdout", {})
        reasons = []
        L = security.LIMITS
        if m.get("max_dd", 0) > L["max_drawdown_units"] * (0.6 if stage == "holdout" else 1):
            reasons.append("تراجع %.1f وحدة" % m["max_dd"])
        if m.get("ev", 0) < 0.01:
            reasons.append("القيمة المتوقعة ضعيفة جدًا بعد العائد")
        reg = c.regime_dispersion(st["spec"])
        if reg is not None and reg > 3.0:
            reasons.append("نتائجها متذبذبة بقوة بين الأسواق")
        verdict = "veto" if reasons else "approve"
        eid = c.exp_add(sid, "risk_" + stage, {"limits": dict(L)}, s.id)
        c.exp_done(eid, {"reasons": reasons}, verdict, "؛ ".join(reasons))
        if verdict == "veto":
            c.strat_set(sid, status="risk_vetoed", notes="؛ ".join(reasons))
            c.st.log("veto", "🛑 فيتو المخاطر على «%s»: %s" % (st["name"], "؛ ".join(reasons)), agent=s.id, ref=sid)
        elif stage == "search":
            c.submit("design", {"sid": sid, "stage": "holdout"}, 6, s.id, key="design:%d:holdout" % sid, ref=sid)
        else:
            c.submit("decide", {"sid": sid, "stage": "live" if stage == "live" else "forward"}, 8, s.id, key="decide:%d:%s" % (sid, stage), ref=sid)
        return {"verdict": verdict, "reasons": reasons}

    def live_review(s):
        """مراجعة الاختبار المباشر: الاستراتيجيات اللي على الهواء — ترقية لتنفيذ لو أكدت، أو إيقاف لو انهارت."""
        c = s.core
        out = {"promoted": [], "suspended": []}
        for sid, status in c.st.rows("SELECT id, status FROM strategies WHERE status IN ('forward','live')"):
            fw = c.forward_stats(sid)
            st = c.strat(sid)
            if fw["n"] < 10:
                continue
            ho = st["metrics"].get("holdout", {})
            alarm, at, S = c.learn.drift(sid)         # كشف التدهور بدري (CUSUM)
            if alarm and fw["ev"] < 0:
                c.strat_set(sid, status="suspended", notes="كشف تدهور (CUSUM=%.1f عند الصفقة %d): السوق تغيّر عليها" % (S, at + 1))
                c.st.log("veto", "📉 كشف تدهور مبكر «%s»: نسبة الفوز نزلت بوضوح عن الاختبار (CUSUM %.1f بعد %d صفقة) — وقفت وراح للبحث" % (
                    st["name"], S, at + 1), agent=s.id, ref=sid)
                c.submit("research", {"why": "تدهور استراتيجية #%d" % sid}, 5, s.id, key="research:drift:%d" % sid)
                out["suspended"].append(sid)
                continue
            collapsing = fw["n"] >= 20 and fw["ev"] < 0 and fw["p_worse"] < 0.05
            if collapsing or (status == "live" and fw["ev"] < -0.15 and fw["n"] >= 15):
                c.strat_set(sid, status="suspended", notes="الأداء المباشر انهار: EV=%.3f على %d صفقة" % (fw["ev"], fw["n"]))
                c.st.log("veto", "🛑 المخاطر أوقفت «%s»: الأداء المباشر EV=%.3f (n=%d) أسوأ بوضوح من الاختبار (%.1f%%)" % (
                    st["name"], fw["ev"], fw["n"], ho.get("wr") or 0), agent=s.id, ref=sid)
                out["suspended"].append(sid)
            elif status == "forward" and fw["n"] >= security.LIMITS["min_forward_trades"]:
                ok = fw["ev"] > 0 and fw["p_worse"] >= 0.05
                eid = c.exp_add(sid, "forward", {"min": security.LIMITS["min_forward_trades"]}, s.id)
                c.exp_done(eid, fw, "pass" if ok else "fail", "مباشر: %d صفقة، فوز %.1f%%، EV=%.3f" % (fw["n"], fw["wr"] or 0, fw["ev"]))
                if ok:
                    c.st.exec("INSERT INTO experiments (ts, strategy_id, stage, design, status, result, verdict, notes, agent) VALUES (?,?,?,?,?,?,?,?,?)",
                              (time.time(), sid, "risk_live", "{}", "done", "{}", "approve", "حدود التنفيذ محمية", s.id))
                    c.submit("decide", {"sid": sid, "stage": "live"}, 8, s.id, key="decide:%d:live" % sid, ref=sid)
                    out["promoted"].append(sid)
                else:
                    c.strat_set(sid, status="rejected", notes="فشلت بالاختبار المباشر")
        return out

    def gate(s, acc_state, sid):
        """فحص لحظي قبل أي صفقة حقيقية (متزامن): يرجع سبب المنع أو None. الحدود من LIMITS المحمية."""
        L = security.LIMITS
        if not acc_state.get("connected", acc_state.get("demo", False)):
            return "الحساب مو متصل بالمنصة"
        if L["real_needs_consent"] and acc_state.get("real") and not acc_state.get("real_ok"):
            return "الحساب حقيقي وصاحبه ما وافق على التداول بالحقيقي"
        if L["ai_max_trades_hour"] > 0 and acc_state.get("ai_hour", 0) >= L["ai_max_trades_hour"]:
            return "وصل حد صفقات الذكاء بالساعة"
        if L["ai_max_open"] > 0 and acc_state.get("open", 0) >= L["ai_max_open"]:
            return "فيه صفقة مفتوحة"
        if (acc_state.get("stop_loss", 50) or 0) > 0 and acc_state.get("pnl", 0) <= -L["ai_daily_loss_frac"] * acc_state.get("stop_loss", 50):
            return "خسارة اليوم وصلت حد الذكاء"
        pause = s.core.st.kv_get("risk_pause") or {}
        if pause.get("until", 0) > time.time():
            return "توقف مؤقت من ذكاء المخاطر: %s" % pause.get("why", "")
        st = s.core.strat(sid)
        if not st or st["status"] != "live":
            return "الاستراتيجية مو معتمدة للتنفيذ"
        return None


class Learner(Agent):
    handles = ("learn", "reflect")

    def run(s, task):
        c = s.core
        if task["kind"] == "reflect":
            return c.learn.reflect()
        p = task["payload"]
        sid = p["sid"]
        st = c.strat(sid)
        e = c.exp(p["eid"]) if p.get("eid") else None
        v = e["verdict"] if e else st["status"]
        res = (e or {}).get("result") or {}
        L = c.st.kv_get("learn", {}) or {}
        tested = v in ("promising", "rejected", "validated")
        feats = {f["id"]: f for f in c.feats()}
        for cd in st["spec"]["conds"]:
            fam = (feats.get(cd["f"]) or {"meta": {}})["meta"].get("family", "?")
            for k in ("f:" + cd["f"], "fam:" + fam):
                d = L.setdefault(k, {"n": 0, "pos": 0, "ev": 0.0, "crit": 0})
                if v == "fail":
                    d["crit"] += 1
                elif tested:
                    d["n"] += 1
                    d["pos"] += 1 if v in ("promising", "validated") else 0
                    d["ev"] = round(d["ev"] + (res.get("ev") or 0), 4)
        tfh = "tfh:%d:%d" % (st["spec"]["tf"], st["spec"]["h"])
        if tested:          # محرك التعلّم v2 (Thompson): مكافأة ناعمة لكل ذراع شارك بالفكرة
            c.learn.learn(st["spec"], v, res.get("ev"), [(feats.get(cd["f"]) or {"meta": {}})["meta"].get("family", "?") for cd in st["spec"]["conds"]],
                          (e or {}).get("stage", "search"))
        if tested:
            d = L.setdefault(tfh, {"n": 0, "pos": 0, "ev": 0.0, "crit": 0})
            d["n"] += 1
            d["pos"] += 1 if v in ("promising", "validated") else 0
            d["ev"] = round(d["ev"] + (res.get("ev") or 0), 4)
        c.st.kv_set("learn", L)
        # المعرفة: نتيجة التجربة نفسها = معرفة تجريبية (مع الدليل)، والفرضية من مصدر تتحدّث ثقتها
        if tested and res.get("n", 0) >= security.LIMITS["min_trades_holdout"]:
            kind = "verified" if v == "validated" else "experimental" if v == "promising" else "refuted"
            c.mem.add(kind, "%s: %s" % ({"verified": "مثبتة", "experimental": "واعدة", "refuted": "ما فيها أفضلية"}[kind], lab.spec_text(st["spec"], c.names())),
                      "%s — %d صفقة، فوز %s%%، EV=%.3f، فترة ثقة [%s–%s]%%، بيانات: %s" % (
                          e["stage"], res["n"], res.get("wr"), res["ev"], res.get("wilson_lo"), res.get("wilson_hi"),
                          "حقيقية" if res.get("real_data") else "محاكاة/مختلطة"),
                      source="تجربة #%d" % e["id"], source_type="experiment", confidence=0.8 if kind == "verified" else 0.5,
                      tags=["strategy:%d" % sid, e["stage"]], evidence=[{"experiment": e["id"]}], agent=s.id)
        if st.get("hypothesis_id") and tested:
            h = c.st.one("SELECT knowledge_id FROM hypotheses WHERE id=?", (st["hypothesis_id"],))
            c.st.exec("UPDATE hypotheses SET status=? WHERE id=?", ("supported" if v in ("promising", "validated") else "refuted", st["hypothesis_id"]))
            if h and h[0]:
                c.mem.revise(h[0], kind="experimental" if v in ("promising", "validated") else "unverified",
                             confidence=0.5 if v in ("promising", "validated") else 0.15,
                             evidence={"experiment": e["id"] if e else None, "verdict": v}, agent=s.id)
        s.remember("lessons", [sid, v])
        return {"verdict": v, "updated": True}


class SkillCreator(Agent):
    handles = ("skill_request", "skill_maint")
    heavy = ("skill_request",)

    def run(s, task):
        c = s.core
        if task["kind"] == "skill_maint":                 # 🧩 صيانة المنظومة: دمج المكرر وتقاعد عديم الفائدة
            ds = next(iter(d for d in c.datasets() if d.quality()["ok"]), None)
            bars = ds.candles(60) if ds else synth_bars(3000)
            r = c.skills.prune(bars, by=s.id)
            s.remember("maint", r)
            return r
        why = task["payload"].get("why", "")
        rng = random.Random()
        existing = {r[0] for r in c.st.rows("SELECT DISTINCT id FROM skills")}
        lib = task["payload"].get("lib")
        if not lib and "توليد دوري" in why:            # الدوري: أول شي مؤشر معروف من المكتبة لو فيه واحد ما انبنى
            lib = next((k for k in INDICATOR_LIB if k not in existing), None)
        if lib in INDICATOR_LIB and lib not in existing:
            pat, title, code, ideas = INDICATOR_LIB[lib]
            passed, rep = c.skills.create(lib, title, "مهارة من مكتبة المؤشرات — %s" % why, code, s.id, source="library", confidence=0.4,
                                          meta={"params": {}, "space": {}, "thr": (-1, 1), "family": "library", "why": why})
            if passed:
                useful = c.calibrate_skill(lib)
                s.remember("created", [lib, useful])
                return {"created": lib, "useful": useful, "source": "library"}
            s.remember("failed", [lib, rep])
            return {"created": None, "failed": lib, "report": rep}
        cands = [(t, b, n) for t in SKILL_TEMPLATES for b in SANDBOX_EXPR for n in (3, 5, 10, 20)
                 if "gen_%s_%s_%d" % (t, b, n) not in existing]
        code = None
        if not cands:
            return {"created": None, "why": "كل القوالب مستخدمة"}
        tpl, base, n = rng.choice(cands)
        sid = "gen_%s_%s_%d" % (tpl, base, n)
        title, code = template_code(tpl, base, n)
        source = "template"
        # 5.8 (تشخيص): كانت رمية عملة (50%) تقرر استخدام النموذج. الحين: Thompson بين المصدرين حسب «مهارة نجحت ومفيدة» فعلًا.
        use_llm = c.router is not None and c.router.enabled and hasattr(c, "brain") and c.brain.choose("skill_source", ["template", "llm"], rng) == "llm"
        if use_llm:
            got = c.router.generate("code", (
                "Write a Python function `def feature(t, o, h, l, c):` returning a list (same length as c) of floats or None, computing a "
                "causal technical indicator (index i may only use data up to i). Allowed helpers: ema(x,n), sma(x,n), stdev(x,n), rsi(x,n), lag(x,n), "
                "math.*. No imports, no attributes except math. Idea: %s. Output only code.") % (why or title), want_json=False)
            if isinstance(got, str) and "def feature" in got:
                code = got.strip().strip("`").replace("python\n", "", 1)
                sid, title, source = "llm_%d" % int(time.time()), "مؤشر من نموذج لغوي: %s" % (why or title)[:60], "llm"
            elif hasattr(c, "brain"):
                c.brain.reward("skill_source", "llm", False)          # النموذج ما عطى كود صالح ← فشل يُحسب عليه (مو على القالب)
        passed, rep = c.skills.create(sid, title, "مهارة مولّدة (%s) — %s" % (source, why), code, s.id, source=source,
                                      meta={"params": {}, "space": {}, "thr": (-1, 1), "family": "generated", "why": why})
        if passed:
            useful = c.calibrate_skill(sid)
            if hasattr(c, "brain"):
                c.brain.reward("skill_source", source, bool(useful))
            s.remember("created", [sid, useful])
            return {"created": sid, "useful": useful}
        if hasattr(c, "brain"):
            c.brain.reward("skill_source", source, False)
        s.remember("failed", [sid, rep.get("checks") if isinstance(rep, dict) else rep])
        return {"created": None, "failed": sid, "report": rep}


class Architect(Agent):
    handles = ("agent_need", "factory_trial", "agent_mgmt")
    heavy = ("factory_trial",)

    def run(s, task):
        if task["kind"] == "agent_mgmt":                 # إدارة الوكلاء: نقص متخصصين، مهام عالقة، تكرار، ضعف، تقاعد آمن، أداء
            from .agentmgr import AgentManager
            return AgentManager(s.core, by=s.id).cycle()
        f = s.core.factory
        if task["kind"] == "agent_need":
            return f.handle_need(task["payload"], s)
        return f.trial(task["payload"]["agent_id"], s)


class MemoryKeeper(Agent):
    handles = ("memory_maint",)

    def run(s, task):
        c = s.core
        gc = c.mem.stm_gc()
        merged = c.mem.consolidate(agent=s.id)
        trimmed = c.st.trim_activity(60)
        conf = c.mem.contradictions()
        for a, b, title in conf[:5]:
            c.mem.revise(a, kind="unverified", confidence=0.2, evidence={"contradicted_by": b}, agent=s.id)
            c.st.log("conflict", "تعارض بالمعرفة: «%s» — نزّلت ثقتها لين تنحسم" % title[:80], agent=s.id, ref=a)
        last_b = c.st.kv_get("last_backup", 0) or 0
        bk = None
        if time.time() - last_b > 86400:
            bk = c.backup("auto")
        stale = c.st.exec("UPDATE tasks SET status='failed', err='انتهى وقتها' WHERE status='running' AND started < ?", (time.time() - 3600,)).rowcount
        c.st.exec("DELETE FROM tasks WHERE status IN ('done','failed','dup') AND finished < ? AND kind IN ('plan','market_scan','create')",
                  (time.time() - 7 * 86400,))
        return {"stm_gc": gc, "merged": merged, "activity_trimmed": trimmed, "conflicts": len(conf), "backup": bk, "stale_tasks": stale}


class Evaluator(Agent):
    handles = ("perf_eval", "bench", "matrix", "learn_eval")
    heavy = ("bench", "matrix", "learn_eval")

    def run(s, task):
        c = s.core
        if task["kind"] == "bench":
            return s.bench(task["payload"] or {})
        if task["kind"] == "matrix":
            return s.matrix(task["payload"] or {})
        if task["kind"] == "learn_eval":
            return s.learn_eval(task["payload"] or {})
        ratings = {}
        for a in c.agent_objs():
            st = a.stats
            tot = st.get("done", 0) + st.get("failed", 0)
            rel = st.get("done", 0) / tot if tot else None
            q = c.agent_quality(a)
            r = None if rel is None else round(100 * (0.4 * rel + 0.6 * (q if q is not None else rel)), 1)
            a.stats["rating"] = r
            a.stats["quality"] = q
            a.save()
            ratings[a.id] = r
            if a.kind == "specialist" and a.status == "active" and q is not None and st.get("done", 0) >= 10:
                base = c.agent_quality(c.agent("creator"))
                if base is not None and q < base * 0.5:
                    c.factory.pause(a.id, "أداؤه أقل من نص المبتكر العام (%.2f مقابل %.2f)" % (q, base), by=s.id)
        cons = c.factory.consolidate(s.id)
        gaps = c.factory.detect_gaps()
        for g in gaps:
            if g["type"] == "skill":
                s.propose_skill(g["why"])
            else:
                s.propose_agent(g)
        return {"ratings": ratings, "gaps": [g["why"] for g in gaps], "consolidated": cons}

    def bench(s, p):
        """🧪 مقياس الذكاء المستقل: نفس خوارزميات النظام الحالية وإعداداته، على عوالم نعرف حقيقتها، بعملية منفصلة.
        البذرة تتغيّر كل يوم (عشان النظام ما «يحفظ» عالم واحد)."""
        from . import bench
        c = s.core
        seed = int(p.get("seed") or (c.clock() // 86400) % 997 + 1)
        runner = p.get("_runner") or bench.run_subprocess
        out = runner(seeds=(seed,), budget=int(p.get("budget", 120)), cfg=c.cfg)
        rec = bench.record(c, out, p.get("label", "يومي"))
        s.remember("bench", rec["score"])
        return {"ziq": rec["score"]["ziq"], "seed": seed}

    def matrix(s, p):
        """🧬 مصفوفة التطور: الحالية ضد نسخ مرشّحة على المقياس المستقل (نفس البذرة)."""
        from .matrix import Matrix
        c = s.core
        seed = int(p.get("seed") or (c.clock() // 86400) % 991 + 3)
        e = Matrix(c, runner=p.get("_runner")).run(seed=seed, budget=int(p.get("budget", 80)), k=int(p.get("k", 2)))
        s.remember("matrix", {"adopted": (e.get("adopted") or {}).get("change"), "base": e["base"]["score"]["ziq"]})
        return {"adopted": (e.get("adopted") or {}).get("change"), "base": e["base"]["score"]["ziq"],
                "variants": [(v["change"], v["score"]["ziq"]) for v in e["variants"]]}

    def learn_eval(s, p):
        """📈 تقييم التعلّم: هل خبرة عالم سابق تحسّن الاكتشاف بعالم جديد؟ (دافئ مقابل بارد) — بعملية منفصلة."""
        from . import bench
        c = s.core
        d = int(c.clock() // 86400) % 400
        pairs = p.get("pairs") or [[1000 + 2 * d, 1001 + 2 * d]]
        runner = p.get("_runner") or bench.run_transfer_subprocess
        out = runner(pairs=pairs, budget=int(p.get("budget", 60)), cfg=c.cfg)
        hist = c.st.kv_get("learn_eval", []) or []
        hist.append(out)
        c.st.kv_set("learn_eval", hist[-50:])
        c.st.log("learn_eval", "📈 تقييم التعلّم: الخبرة السابقة %s معدّل الاكتشاف الحقيقي بعالم جديد بـ %+.1f%% (%d من %d) — %s" % (
            "رفعت" if out["gain"] > 0 else "ما رفعت", 100 * out["gain"], out["wins"], out["n"],
            {"learns": "تعلّم فعلي", "mixed": "مختلط", "storage": "تخزين بدون تعلّم"}[out["verdict"]]), agent=s.id)
        s.remember("learn_eval", {"gain": out["gain"], "verdict": out["verdict"]})
        return {"gain": out["gain"], "verdict": out["verdict"]}


class DataQuality(Agent):
    handles = ("data_check",)

    def run(s, task):
        c = s.core
        c.reload_datasets()
        rep = []
        for ds in c.datasets(all_=True):
            q = ds.quality()
            rep.append(dict(q, key=ds.key))
            if not q["ok"]:
                c.st.log("data", "⚠️ بيانات %s غير صالحة للاختبار: %s" % (ds.key, q["why"]), agent=s.id)
        if not any(r["ok"] for r in rep):
            c.st.log("data", "ما فيه بيانات كافية للمختبر. شغّل البوت متصل بالمنصة (يبني أرشيف) أو حمّل تاريخ (زر التعلّم من التاريخ).", agent=s.id)
        if rep and not any(r["ok"] and r["real"] for r in rep):
            s.say("master", "warning", "كل البيانات المتاحة محاكاة — النتائج ما تنحسب دليل على السوق الحقيقي")
        s.remember("reports", [(r["key"], r["ok"], r.get("hours")) for r in rep])
        return {"datasets": rep}


class RoleAgent(Agent):
    """دور بالفرق المؤقتة (5.8) — ينفّذ خطوات الفريق عبر teams.Civilization، وما ياخذ مهام من الطابور العام."""
    handles = ()

    def fit(s, task):
        return 0.0


AGENT_CLASSES = {"role": RoleAgent, "master": Master, "research": Research, "market": Market, "price_action": PriceAction, "creator": Creator, "critic": Critic,
                 "backtest": Backtester, "stats": Statistician, "risk": Risk, "learning": Learner, "skill_creator": SkillCreator,
                 "architect": Architect, "memory": MemoryKeeper, "evaluator": Evaluator, "data_quality": DataQuality, "designer": Designer,
                 "specialist": Specialist}

# المهام اللي ما لها وكيل (ينفّذها العقل المركزي نفسه)
CORE_TASKS = ("evolve_system", "evolve_code", "diagnose", "agent_study")

