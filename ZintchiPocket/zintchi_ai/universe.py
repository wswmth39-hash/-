# -*- coding: utf-8 -*-
"""🌌 ZINTCHI 5.8 — ربط الأنظمة الجديدة بالعقل المركزي (نفس طابور المهام ونفس سجل النشاط ونفس قاعدة البيانات — ما فيه نظام ثاني موازي):

  core.brain (Meta-Brain) · core.mem2 (Memory 2.0) · core.civ (الفرق والأدوار) · core.pm (المشاريع) · core.forge (الأدوات)
  core.science · core.twin · core.sim (السيناريوهات) · core.genome · core.selfplay · core.eng (الهندسة) · core.disc (الأهداف) · core.res2 (الموارد 2.0)

+ AUTONOMOUS DAILY EVOLUTION: دورة 12 خطوة. حالتها محفوظة بقاعدة البيانات (تكمل بعد إعادة التشغيل)، قابلة للإيقاف/الاستئناف،
  وكل استدعاء له ميزانية وقت — اللي ما خلص يكمل بالاستدعاء الجاي (ما تستهلك الجهاز بلا حد).
+ RESOURCE INTELLIGENCE 2.0: VRAM ونماذج Ollama المحمّلة، تفريغ النموذج الخامل لما الذاكرة تضيق، قاطع دائرة للمهام اللي تفشل بتكرار،
  كاش لنتائج تحليل ثقيلة، واختيار «أداة أو نموذج أو تأجيل» حسب قدرة الجهاز الفعلية."""
import json
import os
import random
import time

from .causal import market_rows
from .cognition import MetaBrain, signature
from .discovery import Discovery
from .engineering import Engineering
from .forge import Forge
from .genome import Genome
from .memory2 import Memory2
from .projects import ProjectManager
from .scenarios import WorldSim
from .science import Science
from .selfplay import SelfPlay
from .teams import Civilization
from .twin import Twin

VERSION = "5.8"
TASKS = ("daily_cycle", "project_tick", "selfplay", "science_cycle", "genome", "twin_eval", "discover", "mem2_maint", "bench2", "eng_scan", "role_eval", "skill_factory", "dev_cycle")
STEPS = ["فحص حالة النظام", "مراجعة نتائج العمل السابق", "اكتشاف نقاط الضعف", "تحديد فرص التحسين", "اختيار مهام ذات قيمة", "إنشاء فرق العمل",
         "البحث والتجربة", "تطوير الأدوات والمهارات", "اختبار النتائج", "حفظ المعرفة", "إعداد التقرير", "أهداف الدورة التالية"]


class ResourceIntel:
    def __init__(s, core):
        s.core = core

    def models(s):
        r = s.core.router
        if not r.enabled:
            return {"ollama": False, "loaded": []}
        try:
            d = r._http("/api/ps", timeout=1.5)                 # عبر الموجّه ← نفس حارس «محلي فقط»
            return {"ollama": True, "loaded": [{"name": m.get("name"), "vram_mb": int((m.get("size_vram") or 0) / 1e6)} for m in d.get("models", [])]}
        except Exception:                                    # noqa: BLE001 — Ollama مو شغّال = عادي
            return {"ollama": False, "loaded": []}

    def snapshot(s):
        snap = s.core.res.snapshot()
        snap["models"] = s.models()
        snap["breakers"] = {k[8:]: v for k, v in (s.core.st.kv_get("breakers", {}) or {}).items()}
        return snap

    def unload_idle(s, min_free_vram=1500, idle_s=600):
        """يفرّغ النموذج من كرت الشاشة لو الذاكرة ضاقت وما فيه مهمة لغوية من 10 دقايق."""
        g = s.core.res.snapshot().get("gpu")
        if not g or g["total"] - g["used"] >= min_free_vram:
            return []
        last = s.core.st.val("SELECT MAX(ts) FROM activity WHERE kind IN ('llm','learning','research') AND msg LIKE '%Qwen%'", (), 0) or 0
        if time.time() - last < idle_s:
            return []
        out = []
        for m in s.models()["loaded"]:
            try:
                s.core.router._http("/api/generate", {"model": m["name"], "keep_alive": 0}, timeout=5)   # تفريغ (بدون prompt ← ما ينعد استدعاء)
                out.append(m["name"])
            except Exception:                                # noqa: BLE001
                pass
        if out:
            s.core.st.log("resources", "🧹 فرّغت النموذج الخامل من كرت الشاشة: %s" % "، ".join(out), agent="core")
        return out

    def breakers(s, window_h=6, n=3):
        """قاطع دائرة: نوع مهمة فشل آخر 3 مرات بنفس التوقيع ← نلغي المعلّق منه ساعة (مع السبب) بدل ما يحرق موارد."""
        st = s.core.st
        B = st.kv_get("breakers", {}) or {}
        now = time.time()
        B = {k: v for k, v in B.items() if v["until"] > now}
        for (kind,) in st.rows("SELECT DISTINCT kind FROM tasks WHERE status='failed' AND finished > ?", (now - window_h * 3600,)):
            last = st.rows("SELECT status, err FROM tasks WHERE kind=? AND status IN ('done','failed') ORDER BY id DESC LIMIT ?", (kind, n))
            if len(last) == n and all(r[0] == "failed" for r in last) and len({signature(r[1]) for r in last}) == 1:
                B["breaker:" + kind] = {"until": now + 3600, "sig": signature(last[0][1])[:150]}
        for k, v in B.items():
            kind = k[8:]
            c = st.exec("UPDATE tasks SET status='cancelled', err=? WHERE kind=? AND status='queued'", ("قاطع دائرة: " + v["sig"], kind)).rowcount
            if c:
                st.log("resources", "⛔ قاطع دائرة: ألغيت %d مهمة %s (فشلت %d مرات بنفس الخطأ)" % (c, kind, n), agent="core")
        st.kv_set("breakers", B)
        return B

    def cached(s, key, fn, ttl=3600):
        C = s.core.st.kv_get("cache:" + key)
        if C and time.time() - C["ts"] < ttl:
            return C["v"]
        v = fn()
        s.core.st.kv_set("cache:" + key, {"ts": time.time(), "v": v})
        return v

    def choose(s, need):
        """أداة / نموذج / تأجيل — حسب الموجود فعلًا وقدرة الجهاز."""
        c = s.core
        name = c.forge.match(need)
        if name and c.forge.get(name):
            return {"use": "tool", "name": name, "why": "أداة معتمدة بالمكتبة (أسرع وأدق ومختبرة)"}
        if c.router.enabled and c.router.probe() and c.res.admit(llm=True):
            return {"use": "model", "why": "ما فيه أداة؛ النموذج المحلي متاح والذاكرة تكفي"}
        if name:
            return {"use": "forge", "name": name, "why": "فيه وصفة ← نبني الأداة أول"}
        return {"use": "defer", "why": "ما فيه أداة ولا نموذج متاح ولا وصفة ← حاجة غير ملبّاة"}


class Universe:
    def __init__(s, core, root=None):
        s.core = core
        base = root or os.path.dirname(os.path.abspath(core.st.path))
        core.mem2 = Memory2(core)
        core.brain = MetaBrain(core)
        core.forge = Forge(core)
        core.twin = Twin(core)
        core.eng = Engineering(core, getattr(core.codevo, "root", None))
        core.science = Science(core)
        core.sim = WorldSim(core)
        core.genome = Genome(core)
        core.selfplay = SelfPlay(core)
        core.civ = Civilization(core)
        core.pm = ProjectManager(core, base)
        core.disc = Discovery(core)
        core.res2 = ResourceIntel(core)
        from .reason import Orchestrator
        core.reasoner = Orchestrator(core)                  # منسّق التفكير العميق (12 مرحلة)
        from .skillfactory import SkillFactory
        core.skillf = SkillFactory(core)                    # مصنع المهارات العامة: يكتشف ويبني ويختبر ويقيس بنفسه
        core.skillf.attach(core.reasoner)                   # المهارات المكتسبة متاحة للمنسّق وأداؤها الفعلي مراقَب
        from .devteam import DevTeam
        core.devteam = DevTeam(core)                        # فريق المطوّرين: خطأ متكرر ← اقتراح ← اختبار انحدار مستقل ← مراجعتين ← codevo
        core.reload_agents()

    # ---------------- الجدولة (يستدعيها القائد) ----------------
    def plan(s, due, submit, now, data_ok, smoke):
        c = s.core
        n = 0
        if due("daily_cycle", 86400) and not (c.st.kv_get("daily") or {}).get("running"):
            n += bool(submit("daily_cycle", {}, 2, key="daily_cycle:%d" % (now // 86400), heavy=False))
        if c.st.val("SELECT COUNT(*) FROM projects WHERE status='active'", (), 0) and due("project_tick", 600):
            n += bool(submit("project_tick", {}, 3, key="project_tick:%d" % (now // 600)))
        if due("mem2_maint", 3600):
            n += bool(submit("mem2_maint", {}, 2, key="mem2_maint:%d" % (now // 3600)))
        if due("discover", 6 * 3600):
            n += bool(submit("discover", {}, 2, key="discover:%d" % (now // 21600)))
        # 5.8 (تدقيق الذكاء): الحلقات الدورية ما تشتغل إلا لو بياناتها تغيّرت — قبل كانت تعيد نفس الحساب على نفس البيانات
        if due("role_eval", 3600) and s._changed("role_eval", sum(a.stats.get("done", 0) + a.stats.get("failed", 0) for a in c.agents.values()
                                                                    if a.name.startswith("role_"))):
            n += bool(submit("role_eval", {}, 2, key="role_eval:%d" % (now // 3600)))
        if not smoke and due("selfplay", 12 * 3600):
            n += bool(submit("selfplay", {}, 1, key="selfplay:%d" % (now // 43200), heavy=True))
        if not smoke and due("bench2", 7 * 86400):
            n += bool(submit("bench2", {}, 1, key="bench2:%d" % (now // 604800), heavy=True))
        if data_ok and due("science_cycle", 12 * 3600):
            n += bool(submit("science_cycle", {}, 2, key="science_cycle:%d" % (now // 43200), heavy=True))
        if due("genome", 6 * 3600) and s._changed("genome", c.st.val("SELECT COUNT(*)||':'||COALESCE(MAX(id),0) FROM strategies", (), "")):
            n += bool(submit("genome", {}, 2, key="genome:%d" % (now // 21600)))
        if due("twin_eval", 12 * 3600) and s._changed("twin_eval", c.st.val("SELECT COUNT(*) FROM tasks WHERE started IS NOT NULL", (), 0)):
            n += bool(submit("twin_eval", {}, 2, key="twin_eval:%d" % (now // 43200)))
        go_sf = not smoke and c.router.enabled and due("skill_factory", 900)
        go_dev = not smoke and c.router.enabled and getattr(c, "codevo", None) is not None and due("dev_cycle", 3600)
        if go_sf or go_dev:
            from .priorities import rank, task_priority          # 🎯 الأولوية من الإشارات المقاسة (أخطاء متكررة > فجوات قدرات > ...)
            pri = rank(c)
            c.st.kv_set("priorities", {"ts": now, "items": pri})
            if go_sf:                                             # 🧩 بدون زر: خطوة من مصنع المهارات كل 15 دقيقة
                n += bool(submit("skill_factory", {"budget": 600}, task_priority(pri, "skill_factory"), key="skill_factory:%d" % (now // 900),
                                 heavy=True))
            if go_dev:                                            # 👩‍💻 كل ساعة، بدون زر
                n += bool(submit("dev_cycle", {"budget": 900}, task_priority(pri, "devteam"), key="dev_cycle:%d" % (now // 3600), heavy=True))
        s.core.res2.breakers()
        # 🧑‍🤝‍🧑 أعمال الوكلاء الوظيفيين (agentnet): كل نوع له وكيل يملكه — ما فيه مسار تنفيذ معزول عن الطابور
        for kind, every, pr in (("resource_check", 600, 3),      # مدير الموارد: لقطة + تفريغ النموذج الخامل (كان استدعاء مباشر هنا)
                                ("failure_scan", 3600, 3),       # محلل الإخفاقات: فرز كل فشل بالخطورة والأثر والدليل
                                ("agent_mgmt", 3600, 3),         # مهندس الوكلاء: نقص متخصصين، مهام عالقة، تكرار، ضعف، أداء
                                ("security_scan", 86400, 3),     # مهندس الأمن
                                ("eng_scan", 86400, 2),          # المعماري (كان مُعرّف بس وما ينرسل أبدًا)
                                ("perf_scan", 86400, 2),         # مهندس الأداء
                                ("doc_update", 86400, 1)):       # التوثيق: سجل التغييرات الحقيقية
            if due(kind, every):
                n += bool(submit(kind, {}, pr, key="%s:%d" % (kind, now // every)))
        return n

    def _changed(s, name, sig):
        """True لو توقيع البيانات تغيّر من آخر تشغيل (ويحفظ الجديد). يمنع حلقات تعيد نفس النتيجة."""
        K = s.core.st.kv_get("loop_sigs", {}) or {}
        if K.get(name) == str(sig):
            return False
        K[name] = str(sig)
        s.core.st.kv_set("loop_sigs", K)
        return True

    # ---------------- تنفيذ المهام ----------------
    def run(s, kind, p):
        c = s.core
        if kind == "daily_cycle":
            return s.daily(p.get("budget", 240))
        if kind == "project_tick":
            return c.pm.tick_all(p.get("budget", 120))
        if kind == "mem2_maint":
            return {"archive": c.mem2.archive(), "procedures": c.mem2.consolidate(), "conflicts": len(c.mem2.conflicts(400))}
        if kind == "discover":
            return c.disc.step()
        if kind == "role_eval":
            return c.civ.evaluate_roles()
        if kind == "selfplay":
            kinds = ("simple", "regime", "decay", "null")
            k = p.get("world") or kinds[int(time.time() // 43200) % len(kinds)]
            return c.selfplay.play(k, p.get("seed") or random.randrange(1, 10 ** 5), p.get("budget", 16), p.get("bars", 50_000), p.get("bars", 50_000))
        if kind == "science_cycle":
            return s.market_science()
        if kind == "genome":
            g = c.genome.analyze()
            return {k: g[k] for k in ("n", "base_rate", "oos_gap")}
        if kind == "twin_eval":
            return {"calib": c.twin.calibrate(), "failures": c.twin.failure_scenarios(profile=c.res2.cached("twin_profile", c.twin.profile, 3600))}
        if kind == "bench2":
            from . import bench2
            out = bench2.run_subprocess()
            bench2.record(c, out)
            return out.get("total")
        if kind == "skill_factory":
            t0, out = time.time(), []
            while time.time() - t0 < p.get("budget", 600):
                r = c.skillf.step()
                out.append(r)
                if "idle" in r or "skipped" in r or "error" in r:
                    break
            return {"steps": len(out), "last": out[-1] if out else None}
        if kind == "dev_cycle":
            t0, out = time.time(), []
            while time.time() - t0 < p.get("budget", 900):
                r = c.devteam.step()
                out.append(r)
                if "idle" in r or "skipped" in r or r.get("state") in ("applied", "rejected", "failed"):
                    break
            return {"steps": len(out), "last": out[-1] if out else None}
        if kind == "eng_scan":
            a = c.eng.architecture()
            return {"cycles": a["cycles"], "review_high": sum(1 for v in c.eng.review().values() for f in v if f["severity"] == "high")}
        raise ValueError(kind)

    def market_science(s):
        """بحث علمي على بيانات السوق الحقيقية: هل مؤشر يأثر على العائد التالي بعد التحكم بالتقلب والساعة؟"""
        c = s.core
        ds = next((d for d in c.datasets() if d.quality()["ok"]), None)
        if ds is None:
            return {"skipped": "ما فيه بيانات صالحة"}
        feats = ["zscore", "rsi", "streak", "eff_ratio", "wick_lower"]
        rows = market_rows(ds, c.skills, [f for f in feats if f in {x["id"] for x in c.feats()}], 60, 60, ds.period("all_search"))
        if len(rows) < 400:
            return {"skipped": "صفوف قليلة (%d)" % len(rows)}
        r = c.science.run("هل مؤشر يأثر على عائد الدقيقة التالية في %s؟" % ds.sym, rows, "ret",
                          [f for f in feats if f in rows[0]], ("atr_rank", "hour"))
        return {"n": len(rows), "results": [(x["x"], x["status"]) for x in r["results"]]}

    # ---------------- الدورة اليومية ----------------
    def pause(s, flag=True):
        D = s.core.st.kv_get("daily") or {}
        D["paused"] = bool(flag)
        s.core.st.kv_set("daily", D)
        return D

    def daily(s, budget=240.0):
        c = s.core
        D = c.st.kv_get("daily") or {}
        if D.get("paused"):
            return {"paused": True}
        if not D.get("running"):
            D = {"cycle": D.get("cycle", 0) + 1, "step": 0, "running": True, "started": time.time(), "log": [], "paused": False,
                 "carry": {}}
        t0 = time.time()
        fns = [s._s_health, s._s_review, s._s_weak, s._s_opps, s._s_choose, s._s_teams, s._s_research, s._s_tools, s._s_test, s._s_save,
               s._s_report, s._s_next]
        first = True
        while D["step"] < len(fns) and (first or time.time() - t0 < budget):    # خطوة وحدة على الأقل بكل استدعاء ← تقدّم مضمون
            first = False
            i = D["step"]
            ts = time.time()
            try:
                note = fns[i](D["carry"])
            except Exception as e:                           # noqa: BLE001 — خطوة فاشلة ما توقف الدورة
                note = "فشل: %s: %s" % (type(e).__name__, e)
            D["log"].append({"step": i + 1, "name": STEPS[i], "note": str(note)[:300], "sec": round(time.time() - ts, 2)})
            D["step"] += 1
            c.st.kv_set("daily", D)                          # حفظ بعد كل خطوة ← تكمل بعد إعادة التشغيل
        if D["step"] >= len(fns):
            D["running"] = False
            D["finished"] = time.time()
            hist = c.st.kv_get("daily_reports", []) or []
            hist.append({k: D[k] for k in ("cycle", "started", "finished", "log")})
            c.st.kv_set("daily_reports", hist[-30:])
            c.st.log("daily", "🌅 دورة التطور اليومية #%d خلصت (%d خطوة، %.0fث)" % (D["cycle"], len(fns), D["finished"] - D["started"]), agent="master")
        else:
            c.submit("daily_cycle", {}, 2, "daily", key="daily_cycle:cont:%d:%d" % (D["cycle"], D["step"]))
        c.st.kv_set("daily", D)
        return {"cycle": D["cycle"], "step": D["step"], "running": D["running"]}

    def _s_health(s, C):
        snap = s.core.res2.snapshot()
        th = s.core.brain.task_health(1)
        C["pressure"] = snap.get("pressure")
        return "ذاكرة متاحة %s MB · ضغط: %s · أنواع مهام %d" % (snap.get("ram_free"), snap.get("pressure") or "لا", len(th))

    def _s_review(s, C):
        r = [s.core.disc.check(g["id"]) for g in s.core.disc.list("trial")]
        last = (s.core.st.kv_get("daily_reports", []) or [])[-1:]
        return "أهداف قيد التجربة فُحصت: %d · آخر دورة: %s" % (len(r), "#%d" % last[0]["cycle"] if last else "لا يوجد")

    def _s_weak(s, C):
        f = s.core.brain.failures(7, 3)
        roles = s.core.civ.evaluate_roles()
        C["weak"] = [x["sig"][:60] for x in f[:3]]
        return "أخطاء متكررة %d · أدوار ضعيفة %d" % (len(f), sum(1 for r in roles.values() if r["state"] in ("paused", "developing")))

    def _s_opps(s, C):
        g = s.core.disc.scan()
        C["opps"] = [x["key"] for x in g[:5]]
        return "%d فرصة (أعلاها: %s)" % (len(g), g[0]["title"] if g else "-")

    def _s_choose(s, C):
        return "أهداف جديدة: %d" % s.core.disc.propose(3)

    def _s_teams(s, C):
        out = []
        for g in s.core.disc.list("proposed")[:2]:
            if g["action"] in ("tool", "reconcile", "debug"):
                out.append(s.core.disc.pursue(g["id"]))
        return "نفّذت %d هدف: %s" % (len(out), "؛ ".join("%s" % o["why"][:50] for o in out))

    def _s_research(s, C):
        if C.get("pressure"):
            return "تأجيل التجارب (ضغط على الجهاز)"
        if s.core.smoke:
            return "تشغيل تجريبي ← بدون مباراة ذاتية"
        r = s.core.selfplay.play(random.choice(("simple", "regime")), random.randrange(1, 10 ** 5), 10, 30_000, 30_000)
        return "مباراة ذاتية: الفايز %s (EV حقيقي %+.3f)" % (r["winner"], r["judge"][r["winner"]]["true_ev"])

    def _s_tools(s, C):
        return "إجراءات جديدة من التجارب: %d · مكتبة الأدوات %d" % (s.core.mem2.consolidate(), len(s.core.forge.library()))

    def _s_test(s, C):
        r = s.core.pm.tick_all(60)
        return "مشاريع تقدمت: %d" % len(r)

    def _s_save(s, C):
        a = s.core.mem2.archive()
        return "أرشفة: %s" % a

    def _s_report(s, C):
        acts = s.core.st.rows("SELECT kind, COUNT(*) FROM activity WHERE ts > ? GROUP BY kind ORDER BY 2 DESC LIMIT 8", (time.time() - 86400,))
        C["report"] = dict(acts)
        return "نشاط 24 ساعة: " + " · ".join("%s %d" % a for a in acts)

    def _s_next(s, C):
        s.core.brain.snapshot(VERSION)
        return "أهداف الدورة التالية: %d مقترح" % len(s.core.disc.list("proposed"))

    # ---------------- «وش أنجز تلقائيًا» ----------------
    def achievements(s, seconds):
        st = s.core.st
        since = time.time() - seconds
        q = lambda sql, a=(): st.val(sql, a, 0)           # noqa: E731
        return {"tasks_done": q("SELECT COUNT(*) FROM tasks WHERE status='done' AND finished > ?", (since,)),
                "tasks_failed": q("SELECT COUNT(*) FROM tasks WHERE status='failed' AND finished > ?", (since,)),
                "strategies_tested": q("SELECT COUNT(*) FROM experiments WHERE stage='search' AND status='done' AND ts > ?", (since,)),
                "knowledge": q("SELECT COUNT(*) FROM knowledge WHERE ts > ?", (since,)),
                "tools": q("SELECT COUNT(*) FROM tools WHERE status='approved' AND ts > ?", (since,)),
                "projects_delivered": q("SELECT COUNT(*) FROM projects WHERE status='delivered' AND ts > ?", (since,)),
                "goals_adopted": q("SELECT COUNT(*) FROM goals WHERE status='adopted' AND closed > ?", (since,)),
                "goals_rejected": q("SELECT COUNT(*) FROM goals WHERE status='rejected' AND closed > ?", (since,)),
                "team_steps": q("SELECT COUNT(*) FROM messages WHERE to_ LIKE 'team:%' AND ts > ?", (since,)),
                "objections": q("SELECT COUNT(*) FROM messages WHERE kind='objection' AND ts > ?", (since,)),
                "highlights": [m for (m,) in st.rows("SELECT msg FROM activity WHERE ts > ? AND kind IN ('goal','project','forge','science','selfplay',"
                                                     "'daily','team','bench','matrix','decision') ORDER BY id DESC LIMIT 8", (since,))]}
