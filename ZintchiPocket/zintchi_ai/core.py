# -*- coding: utf-8 -*-
"""ZINTCHI CORE INTELLIGENCE — العقل المركزي:
  • طابور مهام بأولويات + منع التكرار (مفتاح فريد لكل مهمة) + منع التعارض (ما يشتغل وكيلين على نفس الاستراتيجية بنفس الوقت)
  • توزيع المهام على الوكلاء حسب الملاءمة، وعمّال محدودين حسب الموارد (الثقيل واحد بس، ويتأجل لو الذاكرة قليلة)
  • جدولة دورية (القائد يخطط كل 30 ثانية) + استعادة المهام بعد إعادة التشغيل
  • طبقة التداول المباشر: إشارات الاستراتيجيات المعتمدة على الأسعار الحية ← اختبار على الهواء ← تنفيذ (على الحساب المربوط: ديمو أو حقيقي بموافقة صاحبه) بعد فحص المخاطر
الطبقات منفصلة: بيانات (host + lab.Dataset) / تحليل (skills + agents) / استراتيجيات (lab) / مخاطر (Risk + security.LIMITS)
/ تداول مباشر (live_step) / منفّذ (host.place — نفس محرك صفقات البوت)."""
import hashlib
import json
import os
import random
import statistics
import threading
import time
import traceback

from . import lab, security
from .agents import AGENT_CLASSES, CORE_TASKS, DEFS
from . import agentnet                                   # registers the functional role agents (kind "svc")
from .universe import TASKS as V58_TASKS, Universe
from .codevo import CodeEvolution
from .learning import LearningEngine
from .analytics import Analytics
from .debate import Debate
from .world_model import WorldModel
from .diagnostics import Diagnostics
from .webintel import WebIntel
from .evolution import DEFAULT_CFG, Evolution
from .experiments import ExperimentLab
from .factory import Factory
from .memory import Memory
from .models import ModelRouter
from .aimon import AIMonitor
from .monitor import Resources, ram
from .research import Research
from .skills import Skills
from .store import Store, jd, jl

ACTIVE_STRAT = ("forward", "live")
STATUS_AR = {"draft": "مسودة", "critic_rejected": "رفضها الناقد", "critic_ok": "اجتازت الناقد", "insufficient": "بيانات غير كافية",
             "rejected": "مرفوضة", "promising": "واعدة", "risk_vetoed": "فيتو المخاطر", "validated": "مثبتة", "forward": "اختبار مباشر",
             "live": "تنفيذ", "suspended": "موقوفة"}


class Core:
    def __init__(s, host=None, path="zintchi_ai.db", online=True, llm=True, inbox="inbox", backup_dir="ai_backups", workers=None,
                 fetch=None, evo=True, enabled=True, code_evo=True, code_root=None, bench=True):
        s.host = host
        s.smoke = not bench           # المقياس المستقل (عملية ثقيلة منفصلة) — مطفي بالتشغيل التجريبي المعزول
        s.st = Store(path)
        tot, _ = ram()
        s.res = Resources(max_workers=workers or (1 if (tot or 8000) < 12000 else 3 if (tot or 0) >= 14000 and (os.cpu_count() or 2) >= 8 else 2))
        s.router = ModelRouter(s.st, enabled=llm)
        s.aimon = AIMonitor(lambda: s)          # مراقب النماذج (بيانات حقيقية من Ollama + عدّاد الرموز)
        s.mem = Memory(s.st, s.router)
        s.skills = Skills(s.st)
        s.research = Research(s.st, s.mem, s.router, inbox, fetch, online)
        s.factory = Factory(s)
        s.evo = Evolution(s)
        s.backup_dir = backup_dir
        s.online, s.evo_enabled, s.enabled = online, evo, enabled
        s.cfg = s.st.kv_get("cfg") or json.loads(json.dumps(DEFAULT_CFG))
        security.load_limits(s.cfg.get("limits"))
        s.code_evo = code_evo
        s.learn = LearningEngine(s)
        s.xlab = ExperimentLab(s)
        s.debate = Debate(s)
        s.world = WorldModel(s)
        s.analytics = Analytics(s)
        s.diag = Diagnostics(s)
        s.web = WebIntel(s)
        s.codevo = CodeEvolution(s, root=code_root, backup_dir=os.path.join(backup_dir, "code") if code_root is None else None)
        s.lk = threading.RLock()
        s.locks = set()
        s.threads, s.stop_ev = [], threading.Event()
        s._ds, s._ds_t, s.extra = [], 0.0, []
        s._feats, s._feats_t = None, 0.0
        s.live = {"t": 0.0, "strats": [], "strats_t": 0.0, "seen": set(), "cands": {}, "err": ""}
        s.counters = {"dup": 0, "conflicts": 0, "deferred": 0}
        s.clock = time.time                      # قابل للاستبدال بالاختبارات (محاكاة مرور الوقت)
        s.seed_agents()
        agentnet.seed(s)
        s.reload_agents()
        s.u = Universe(s, root=code_root)                 # 🌌 5.8: الأنظمة الجديدة على نفس الطابور والسجل
        n = s.st.exec("UPDATE tasks SET status='queued', started=NULL WHERE status='running'").rowcount
        s.st.log("system", "🧠 ZINTCHI CORE اشتغل — %d وكيل، %d مهمة رجعت للطابور بعد إعادة التشغيل" % (len(s.agents), n))

    # ================= الوكلاء =================
    def seed_agents(s):
        now = time.time()
        for (aid, name, kind, role, goal, ins, perms, skills) in DEFS:
            if not s.st.one("SELECT 1 FROM agents WHERE id=?", (aid,)):
                s.st.exec("INSERT INTO agents (id, name, kind, role, goal, instructions, perms, skills, params, status, version, parent, created, "
                          "updated, stats, private, core) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (aid, name, kind, role, goal, ins, jd(perms), jd(skills), "{}", "active", 1, None, now, now, "{}", "{}", 1))
                s.st.exec("INSERT OR IGNORE INTO agent_versions (agent_id, version, ts, spec, note) VALUES (?,?,?,?,?)",
                          (aid, 1, now, jd({"name": name, "kind": kind, "role": role, "goal": goal, "instructions": ins, "perms": perms,
                                            "skills": skills, "params": {}}), "وكيل أساسي"))

    def reload_agents(s):
        rows = s.st.rows("SELECT id, name, kind, role, goal, instructions, perms, skills, params, status, version, parent, created, updated, "
                         "stats, private, core FROM agents")
        with s.lk:
            s.agents = {r[0]: AGENT_CLASSES.get(r[2], AGENT_CLASSES["creator"])(s, r) for r in rows}

    def agent(s, aid):
        return s.agents.get(aid)

    def agent_objs(s, status=None):
        return [a for a in s.agents.values() if status is None or a.status == status]

    def agent_quality(s, a):
        """جودة نتائج الوكيل (مو بس إنجاز المهام) — حسب نوعه. None = ما يتقاس بعد."""
        if a is None:
            return None
        if a.kind in ("creator", "specialist"):
            r = s.st.one("SELECT COUNT(*), SUM(CASE WHEN status IN ('promising','validated','forward','live') THEN 1 ELSE 0 END) FROM strategies "
                         "WHERE agent=? AND status IN ('promising','validated','forward','live','rejected','risk_vetoed','suspended')", (a.id,))
            return round((r[1] or 0) / r[0], 3) if r and r[0] >= 5 else None
        if a.kind in ("research", "price_action"):
            r = s.st.one("SELECT SUM(CASE WHEN status='supported' THEN 1 ELSE 0 END), SUM(CASE WHEN status IN ('supported','refuted') THEN 1 ELSE 0 END) "
                         "FROM hypotheses WHERE agent=?", (a.id,))
            return round((r[0] or 0) / r[1], 3) if r and r[1] and r[1] >= 5 else None
        if a.kind == "skill_creator":
            r = s.st.one("SELECT SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END), COUNT(*) FROM skills WHERE author=?", (a.id,))
            return round((r[0] or 0) / r[1], 3) if r and r[1] and r[1] >= 3 else None
        if a.kind == "architect":
            r = s.st.one("SELECT SUM(CASE WHEN status='active' THEN 1 ELSE 0 END), COUNT(*) FROM agents WHERE kind='specialist' AND status!='trial'")
            return round((r[0] or 0) / r[1], 3) if r and r[1] and r[1] >= 2 else None
        return None

    # ================= المهام =================
    def submit(s, kind, payload=None, priority=5, origin="", key=None, agent=None, heavy=False, ref=None):
        """يضيف مهمة — المفتاح الفريد يمنع تكرار نفس المهمة (يرجع None لو مكررة)."""
        payload = payload or {}
        key = key or "%s:%s" % (kind, hashlib.sha1(jd(payload).encode()).hexdigest()[:12])
        cur = s.st.exec("INSERT OR IGNORE INTO tasks (key, kind, agent, payload, priority, status, created, origin, heavy) VALUES (?,?,?,?,?,?,?,?,?)",
                        (key, kind, agent, jd(payload), float(priority), "queued", time.time(), origin, 1 if heavy else 0))
        if cur.rowcount == 0:
            s.counters["dup"] += 1
            return None
        return cur.lastrowid

    def _candidates(s, kind, forced=None):
        if forced:
            a = s.agents.get(forced)
            return [a] if a is not None and a.status == "active" and kind in a.handles else []
        return [a for a in s.agents.values() if a.status == "active" and kind in a.handles and a.fit({"kind": kind}) > 0]

    def step(s):
        """ينفّذ أعلى مهمة جاهزة (لو فيه). يرجع True لو نفّذ شي."""
        if not s.enabled:
            return False
        with s.lk:
            rows = s.st.rows("SELECT id, key, kind, agent, payload, priority, heavy FROM tasks WHERE status='queued' ORDER BY priority DESC, id LIMIT 40")
            pick = None
            for tid, key, kind, ag, payload, pr, heavy in rows:
                p = jl(payload, {})
                ref = p.get("sid")
                if ref is not None and ref in s.locks:
                    s.counters["conflicts"] += 1
                    continue                              # منع التعارض: وكيل ثاني شغّال على نفس الاستراتيجية
                cands = s._candidates(kind, ag)            # an active agent that handles the kind always gets it (role agents)
                if not cands:
                    if kind in CORE_TASKS or kind in V58_TASKS:
                        cands = [None]                         # fallback: no active agent for it → the core runs it itself
                    else:
                        continue
                if (heavy or pr <= 2) and not s.res.admit(heavy=bool(heavy), priority=pr):
                    s.counters["deferred"] += 1
                    continue
                if heavy and not s.res.heavy.acquire(blocking=False):
                    continue
                pick = (tid, key, kind, p, heavy, ref, cands)
                break
            if pick is None:
                return False
            tid, key, kind, p, heavy, ref, cands = pick
            if ref is not None:
                s.locks.add(ref)
            a = None if cands == [None] else random.choices(cands, weights=[c.fit({"kind": kind}) for c in cands])[0]
            s.st.exec("UPDATE tasks SET status='running', started=?, agent=? WHERE id=?", (time.time(), a.id if a else "core", tid))
        t0 = time.time()
        task = {"id": tid, "key": key, "kind": kind, "payload": p}
        try:
            if a is not None:
                res = a.run(task)                              # the agent that owns the kind executes it
            elif kind == "diagnose":
                res = s.diag.run()
            elif kind == "evolve_system":
                res = {"params": s.evo.run(), "limits": s.evo.adapt_limits()}
            elif kind == "evolve_code":
                res = s.codevo.cycle()
            elif kind == "agent_study":
                res = s.web.study(p.get("agent"))
            else:
                res = s.u.run(kind, p)
            s.st.exec("UPDATE tasks SET status='done', finished=?, result=? WHERE id=?", (time.time(), jd(res)[:4000], tid))
            ok = agentnet.outcome(res)                         # ok=False in the result → a failure in the agent's record; skips not counted
            if a and ok is not None:
                a.record(ok, int(1000 * (time.time() - t0)))
        except Exception as e:
            err = "%s: %s" % (type(e).__name__, e)
            s.st.exec("UPDATE tasks SET status='failed', finished=?, err=? WHERE id=?", (time.time(), (err + "\n" + traceback.format_exc()[-1500:]), tid))
            s.st.log("error", "❗ مهمة %s فشلت عند %s: %s" % (kind, a.name if a else "core", err[:200]), agent=a.id if a else "core", ref=tid)
            if a:
                a.record(False, int(1000 * (time.time() - t0)))
        finally:
            with s.lk:
                s.locks.discard(ref)
            if heavy:
                s.res.heavy.release()
        return True

    def run_until_idle(s, max_steps=500):
        """للاختبارات والتشغيل اليدوي: ينفّذ المهام لين الطابور يفضى."""
        n = 0
        while n < max_steps and s.step():
            n += 1
        return n

    # ================= التشغيل =================
    def start(s):
        if s.threads:
            return
        s.stop_ev.clear()
        s.codevo.on_boot()
        for i in range(s.res.max_workers):
            th = threading.Thread(target=s._worker, args=(i,), name="ai-worker-%d" % i, daemon=True)
            th.start()
            s.threads.append(th)
        th = threading.Thread(target=s._scheduler, name="ai-scheduler", daemon=True)
        th.start()
        s.threads.append(th)
        s.st.log("system", "▶️ العمّال اشتغلوا (%d عامل، ثقيل واحد بنفس الوقت)" % s.res.max_workers)

    def stop(s, timeout=10):
        s.stop_ev.set()
        for th in s.threads:
            th.join(timeout)
        s.threads = []
        s.st.log("system", "⏹ النظام توقف")

    def close(s):
        s.stop()
        s.st.close()

    def _worker(s, idx=0):
        while not s.stop_ev.is_set():
            if idx >= s.res.target_workers():          # تحت الضغط: العمّال الزيادة يرتاحون (ما نطيّح الجهاز)
                s.stop_ev.wait(5)
                continue
            try:
                did = s.step()
            except Exception:
                traceback.print_exc()
                did = False
            s.stop_ev.wait(0.3 if did else 1.5)

    def _scheduler(s):
        while not s.stop_ev.is_set():
            try:
                if s.enabled:
                    s.submit("plan", {}, 9, "scheduler", key="plan:%d" % (s.clock() // 30), agent="master")
            except Exception:
                traceback.print_exc()
            s.stop_ev.wait(30)

    # ================= البيانات =================
    def reload_datasets(s):
        out = list(s.extra)
        if s.host is not None:
            try:
                for key, sym, src, bars, pay in s.host.datasets():
                    if len(bars) >= 200:
                        out.append(lab.Dataset(key, sym, src, bars, pay))
            except Exception as e:
                s.st.log("data", "تعذّر قراءة البيانات من البوت: %s" % e)
        s._ds, s._ds_t = out, time.time()
        return out

    def datasets(s, live_first=False, all_=False):
        if time.time() - s._ds_t > 1800 or (not s._ds and time.time() - s._ds_t > 120):
            s.reload_datasets()
        ds = list(s._ds)
        if live_first:
            ds.sort(key=lambda d: (d.src not in ("live", "po"), not d.real))
        return ds

    def data_status(s):
        ds = s.datasets()
        ok = [d for d in ds if d.quality()["ok"]]
        if ok:
            return {"ok": True, "why": "", "n": len(ok), "real": sum(1 for d in ok if d.real)}
        return {"ok": False, "why": "ما فيه بيانات كافية (يحتاج 3 ساعات متصلة على الأقل لكل سوق)" if ds else "ما فيه بيانات", "n": 0, "real": 0}

    # ================= المهارات =================
    def feats(s):
        if s._feats is None or time.time() - s._feats_t > 60:
            s._feats, s._feats_t = [f for f in s.skills.features() if f], time.time()
        return s._feats

    def names(s):
        return {f["id"]: f["name"] for f in s.feats()}

    def weighted_feats(s, rng, family=None, cfg=None):
        """التعلّم يغيّر السلوك فعليًا: المؤشرات اللي طلعت واعدة أكثر تنختار أكثر — مع نسبة استكشاف (explore)."""
        cfg = cfg or s.cfg
        L = s.st.kv_get("learn", {}) or {}
        ex = float(cfg.get("explore", 0.3))
        pool = [f for f in s.feats() if family is None or f["meta"].get("family") == family] or s.feats()
        if s.learn.arms():                   # محرك التعلّم v2: سحب Thompson من توزيعات الأدلة (مع النسيان)
            return s.learn.feat_weights(rng, pool, ex)
        out = []
        for f in pool:
            d = L.get("f:" + f["id"])
            p = (d["pos"] + 1.0) / (d["n"] + 2.0) if d else 0.5
            if d and d.get("crit", 0) > 5 and d["n"] == 0:
                p *= 0.7
            w = ex + (1 - ex) * 2 * p
            out += [f] * max(1, int(round(w * 4)))
        return out

    def calibrate_skill(s, sid):
        """بعد اعتماد مهارة مولّدة: عتبات من توزيعها على بيانات حقيقية (فترة التعدين)، وقياس فائدتها (ارتباطها بحركة السعر التالية)."""
        ds = next((d for d in s.datasets() if d.quality()["ok"]), None)
        if ds is None:
            return None
        t, o, h, l, c = ds.candles(60)
        v = s.skills.compute(sid, (t, o, h, l, c))
        lo, hi = ds.period("fold0")
        xs, ys = [], []
        for i in range(len(t) - 1):
            if lo <= t[i] < hi and v[i] is not None and c[i] > 0:
                xs.append(v[i])
                ys.append(1.0 if c[i + 1] > c[i] else -1.0 if c[i + 1] < c[i] else 0.0)
        if len(xs) < 50:
            return None
        q = sorted(xs)
        thr = (q[int(0.05 * len(q))], q[int(0.95 * len(q)) - 1])
        try:
            corr = statistics.correlation(xs, ys)
        except (statistics.StatisticsError, AttributeError):
            corr = 0.0
        useful = abs(corr) > 2 / len(xs) ** 0.5
        sk = s.skills.get(sid)
        meta = dict(sk["meta"], thr=[round(thr[0], 6), round(thr[1], 6)], corr=round(corr, 4))
        s.st.exec("UPDATE skills SET usage=? WHERE id=? AND version=?", (jd(meta), sid, sk["version"]))
        s.skills.record_use(sid, useful)
        s._feats = None
        return {"corr": round(corr, 4), "useful": useful, "thr": thr}

    # ================= الاستراتيجيات والتجارب =================
    def strat_add(s, spec, origin, agent, parent=None, hyp=None, name=None):
        sh = lab.spec_hash(spec)
        cur = s.st.exec("INSERT OR IGNORE INTO strategies (ts, name, spec, spec_hash, parent, origin, agent, status, generation, hypothesis_id, metrics, "
                        "live, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (time.time(), name or "", jd(spec), sh, parent, origin, agent, "draft",
                         (s.st.val("SELECT generation FROM strategies WHERE id=?", (parent,), 0) or 0) + 1 if parent else 0, hyp, "{}", "{}", ""))
        if cur.rowcount == 0:
            s.counters["dup"] += 1
            return None
        sid = cur.lastrowid
        if not name:
            s.st.exec("UPDATE strategies SET name=? WHERE id=?", ("S%d · %s" % (sid, lab.spec_text(spec, s.names())[:70]), sid))
        return sid

    def strat(s, sid):
        r = s.st.one("SELECT id, ts, name, spec, parent, origin, agent, status, generation, hypothesis_id, metrics, live, notes FROM strategies WHERE id=?",
                     (sid,))
        if not r:
            return None
        return {"id": r[0], "ts": r[1], "name": r[2], "spec": jl(r[3]), "parent": r[4], "origin": r[5], "agent": r[6], "status": r[7],
                "generation": r[8], "hypothesis_id": r[9], "metrics": jl(r[10], {}), "live": jl(r[11], {}), "notes": r[12]}

    def strat_set(s, sid, **kw):
        for k, v in kw.items():
            s.st.exec("UPDATE strategies SET %s=? WHERE id=?" % k, (jd(v) if isinstance(v, (dict, list)) else v, sid))
        if "status" in kw:
            s.live["strats_t"] = 0

    def exp_add(s, sid, stage, design, agent, sandbox=0):
        return s.st.exec("INSERT INTO experiments (ts, strategy_id, stage, design, status, agent, sandbox) VALUES (?,?,?,?,?,?,?)",
                         (time.time(), sid, stage, jd(design), "designed", agent, sandbox)).lastrowid

    def exp(s, eid):
        r = s.st.one("SELECT id, ts, strategy_id, stage, design, status, result, verdict, notes, agent, sandbox FROM experiments WHERE id=?", (eid,))
        return {"id": r[0], "ts": r[1], "sid": r[2], "stage": r[3], "design": jl(r[4], {}), "status": r[5], "result": jl(r[6], {}), "verdict": r[7],
                "notes": r[8], "agent": r[9], "sandbox": r[10]} if r else None

    def exp_done(s, eid, result, verdict, notes=""):
        s.st.exec("UPDATE experiments SET result=?, verdict=?, notes=?, status='done' WHERE id=?", (jd(result), verdict, notes, eid))

    def evidence(s, sid):
        ev = {}
        for stage, verdict in s.st.rows("SELECT stage, verdict FROM experiments WHERE strategy_id=? AND sandbox=0 AND status='done' ORDER BY id", (sid,)):
            ev[stage] = verdict
        return ev

    @staticmethod
    def spec_sig(spec):
        """بصمة الفكرة بدون العتبات: نفس المؤشرات والاتجاهات والإطار والمدة = نفس الفكرة تقريبًا."""
        return (spec.get("tf"), spec.get("h"), spec.get("dir"), tuple(sorted((c["f"], c["op"]) for c in spec.get("conds", []))))

    def hyp_add(s, text, spec, origin, kid, agent, topic=None):
        """فرضية جديدة — مع كشف الجِدّة: لو نفس الفكرة (أو قريبة: نفس المؤشرات والاتجاه) موجودة من مصدر ثاني ← «تأكيد متعدد المصادر»
        يرفع أولويتها بدل ما نكرر. يرجع True لو جديدة."""
        sig = s.spec_sig(spec)
        for hid, sp, org, kk in s.st.rows("SELECT id, spec, origin, knowledge_id FROM hypotheses WHERE status IN ('new','testing','parked') "
                                          "ORDER BY id DESC LIMIT 800"):
            if s.spec_sig(jl(sp, {})) == sig:
                if origin.split(":")[0][:40] != (org or "").split(":")[0][:40]:
                    s.st.exec("UPDATE hypotheses SET sources=COALESCE(sources,1)+1 WHERE id=?", (hid,))
                    if kid and kk:
                        s.mem.link(kid, kk, "corroborates", 1.0, agent)
                    s.st.log("hypothesis", "🔁 تأكيد من مصدر ثاني للفرضية #%d (%s) — أولويتها ارتفعت" % (hid, origin[:60]), agent=agent, ref=hid)
                s.counters["dup"] += 1
                return False
        cur = s.st.exec("INSERT OR IGNORE INTO hypotheses (ts, text, origin, knowledge_id, spec, spec_hash, status, agent, sources, topic) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?)", (time.time(), text[:400], origin[:200], kid, jd(spec), lab.spec_hash(spec), "new", agent, 1, topic))
        if cur.rowcount:
            s.st.log("hypothesis", "💡 فرضية جديدة: %s" % text[:150], agent=agent, ref=cur.lastrowid)
            return True
        s.counters["dup"] += 1
        return False

    def change_limit(s, key, value, by, why=""):
        """تغيير حد — من أي جهة (المسؤول/التطور/التشخيص). كل محاولة تنسجل (حتى المرفوضة) بسجل للإضافة بس مع الجهة اللي طلبت."""
        old = security.LIMITS.get(key)
        v, bad = security.check_limit(key, value)
        status = "refused" if bad else "applied" if v != old else "same"
        s.st.exec("INSERT INTO limit_changes (ts, key, old, new, by, why, status) VALUES (?,?,?,?,?,?,?)",
                  (time.time(), key, jd(old), jd(value if bad else v), str(by)[:80], (why or bad or "")[:300], status))
        if bad:
            s.st.log("limits", "🔒 رفض تغيير الحد %s ← %s (طلب %s): %s" % (key, value, by, bad), agent=str(by)[:40])
            return False, bad
        if status == "applied":
            cfg = json.loads(json.dumps(s.cfg))
            lim = dict(cfg.get("limits") or {})
            lim[key] = v
            cfg["limits"] = lim
            s.set_cfg(cfg)
            s.st.log("limits", "📏 الحد %s: %s ← %s (طلب: %s) %s" % (key, old, v, by, why), agent=str(by)[:40])
        return True, v

    def similar_failures(s, spec):
        fs = sorted(set(c["f"] for c in spec["conds"]))
        n = 0
        for sp, in s.st.rows("SELECT spec FROM strategies WHERE status IN ('rejected','critic_rejected','risk_vetoed') ORDER BY id DESC LIMIT 400"):
            o = jl(sp)
            if o["tf"] == spec["tf"] and o["h"] == spec["h"] and o["dir"] == spec["dir"] and sorted(set(c["f"] for c in o["conds"])) == fs:
                n += 1
        return n

    def regime_dispersion(s, spec):
        r = s.st.one("SELECT e.result FROM experiments e JOIN strategies st ON st.id=e.strategy_id WHERE st.spec_hash=? AND e.stage='search' "
                     "AND e.sandbox=0 ORDER BY e.id DESC LIMIT 1", (lab.spec_hash(spec),))
        return (jl(r[0], {}) or {}).get("fold_cv") if r else None

    def set_cfg(s, cfg):
        s.cfg = cfg
        s.st.kv_set("cfg", cfg)
        security.load_limits(cfg.get("limits"))

    def backup(s, tag="manual"):
        zp = s.st.backup(s.backup_dir)
        s.st.kv_set("last_backup", time.time())
        zs = sorted(f for f in os.listdir(s.backup_dir) if f.startswith("zintchi_ai_backup_"))
        for f in zs[:-12]:
            try:
                os.remove(os.path.join(s.backup_dir, f))
            except OSError:
                pass
        return zp

    # ================= التداول المباشر =================
    def forward_stats(s, sid, mode="paper"):
        rows = s.st.rows("SELECT result FROM live_signals WHERE strategy_id=? AND mode=? AND result IN ('win','loss','tie') ORDER BY id", (sid, mode))
        pay = s.host.payout_ref() if s.host is not None else lab.DEFAULT_PAYOUT
        tr = [(0, r[0], pay if r[0] == "win" else -1.0 if r[0] == "loss" else 0.0) for r in rows]
        st = lab.stats(tr, pay)
        ho = (s.strat(sid) or {}).get("metrics", {}).get("holdout", {})
        p_h = (ho.get("wr") or 50) / 100.0
        nd = st["w"] + st["l"]
        if nd:
            z = (st["w"] - nd * p_h) / max(1e-9, (nd * p_h * (1 - p_h)) ** 0.5)
            st["p_worse"] = round(statistics.NormalDist().cdf(z), 4)
        else:
            st["p_worse"] = 1.0
        return st

    def live_strats(s):
        if time.time() - s.live["strats_t"] > 30:
            s.live["strats"] = [s.strat(r[0]) for r in s.st.rows("SELECT id FROM strategies WHERE status IN ('forward','live')")]
            s.live["strats_t"] = time.time()
        return s.live["strats"]

    def live_step(s, now=None):
        """يتنادى من حلقة البوت: (1) يكشف إشارات الاستراتيجيات المعتمدة على الأسعار الحية (2) يسجلها كاختبار على الهواء
        (3) لو الاستراتيجية «تنفيذ» والحساب مفعّل له تداول الذكاء ← فحص المخاطر ← صفقة حقيقية على الحساب المربوط (4) يحسم النتائج."""
        h = s.host
        if h is None or not s.enabled:
            return []
        now = now or h.now()
        if now - s.live["t"] < 2:
            return []
        s.live["t"] = now
        out = []
        try:
            strats = s.live_strats()
            if strats:
                cache = {}
                for sym in h.live_symbols():
                    for st in strats:
                        tf = st["spec"]["tf"]
                        if (sym, tf) not in cache:
                            bars = h.live_bars(sym)
                            cache[(sym, tf)] = lab.aggregate(bars, tf) if len(bars) > 50 else None
                        cd = cache[(sym, tf)]
                        if not cd:
                            continue
                        tc = lab.live_signal(st["spec"], cd, s.skills, now)
                        if not tc or (st["id"], sym, tc) in s.live["seen"]:
                            continue
                        s.live["seen"].add((st["id"], sym, tc))
                        out.append(s._signal(st, sym, tc, now))
            s._settle(now)
            if len(s.live["seen"]) > 5000:
                s.live["seen"] = set(sorted(s.live["seen"], key=lambda x: x[2])[-2000:])
            s.live["err"] = ""
        except Exception as e:
            s.live["err"] = "%s: %s" % (type(e).__name__, e)
            s.st.log("error", "طبقة التداول المباشر: %s" % s.live["err"], agent="core")
        return out

    def _signal(s, st, sym, tc, now):
        h = s.host
        sp = st["spec"]
        rid = s.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, p0, p1, result, mode, uid, trade_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (tc, st["id"], sym, sp["dir"], sp["h"], None, None, None, "paper", "", "")).lastrowid
        try:
            dbt = s.debate.run(st, sym, signal_id=rid, now=now)       # نقاش الوكلاء على كل إشارة (حتى الورقية — عشان يتعلّم دقة كل دور)
        except Exception as e:
            dbt = {"take": False, "id": None, "p": None, "be": None, "confidence": 0, "reasons": ["النقاش فشل: %s" % e], "veto": []}
            s.st.log("error", "نقاش الوكلاء فشل: %s" % e, agent="debate")
        s.st.log("live_signal", "📡 إشارة «%s» على %s: %s لمدة %ds · 🗣 النقاش: %s (احتمال %s، ثقة %.2f)" % (
            st["name"][:60], sym, "شراء" if sp["dir"] == "BUY" else "بيع", sp["h"], "ادخل" if dbt["take"] else "لا",
            "%.1f%%" % (100 * dbt["p"]) if dbt.get("p") is not None else "—", dbt.get("confidence") or 0), agent="core", ref=st["id"])
        done = []
        if st["status"] == "live" and not dbt["take"]:
            why = "النقاش رفض: " + "؛ ".join(dbt["reasons"][:2])
            s.st.log("live_trade", "🗣⛔ ما نفّذت إشارة «%s»: %s" % (st["name"][:60], why), agent="debate", ref=st["id"])
            return {"sid": st["id"], "sym": sym, "tc": tc, "exec": [("*", "blocked", why)], "debate": dbt.get("id")}
        if st["status"] == "live":
            risk = s.agent("risk")
            for acc in h.ai_accounts():
                why = risk.gate(h.acc_state(acc), st["id"])
                if why:
                    done.append((h.acc_id(acc), "blocked", why))
                    continue
                ok, tid, msg = h.place(acc, sym, sp["dir"], sp["h"], "🧠 %s" % st["name"][:80])
                s.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, p0, p1, result, mode, uid, trade_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (tc, st["id"], sym, sp["dir"], sp["h"], None, None, None if ok else "rejected", "exec", h.acc_id(acc), tid or ""))
                s.st.log("live_trade", "%s صفقة الذكاء على %s (%s): %s" % ("💹" if ok else "⚠️", sym, h.acc_id(acc), msg), agent="risk", ref=st["id"])
                done.append((h.acc_id(acc), "placed" if ok else "rejected", msg))
        return {"sid": st["id"], "sym": sym, "tc": tc, "exec": done, "debate": dbt.get("id")}

    def _settle(s, now):
        h = s.host
        for rid, ts, sym, d, hh, p0, mode, tid in s.st.rows("SELECT id, ts, sym, dir, h, p0, mode, trade_id FROM live_signals WHERE result IS NULL "
                                                            "AND ts < ? LIMIT 200", (now - 6,)):
            if mode == "exec" and tid:
                r = h.trade_result(tid)
                if r:
                    s.st.exec("UPDATE live_signals SET result=? WHERE id=?", (r, rid))
                    continue
                if now < ts + hh + 600:
                    continue
            if p0 is None:
                p0 = h.price_at(sym, ts + 5)
                if p0 is not None:
                    s.st.exec("UPDATE live_signals SET p0=? WHERE id=?", (p0, rid))
            if now < ts + 5 + hh + 2:
                continue
            p1 = h.price_at(sym, ts + 5 + hh)
            if p0 is None or p1 is None:
                if now > ts + hh + 180:
                    s.st.exec("UPDATE live_signals SET result='nodata' WHERE id=?", (rid,))
                continue
            res = "tie" if p1 == p0 else "win" if (p1 > p0) == (d == "BUY") else "loss"
            s.st.exec("UPDATE live_signals SET p1=?, result=? WHERE id=?", (p1, res, rid))
            if mode == "paper":
                s.debate.settle(rid, res)          # دقة كل دور بالنقاش على النتيجة الفعلية

    # ================= العرض =================
    def dashboard(s):
        q = lambda sql, a=(): s.st.val(sql, a, 0) or 0   # noqa: E731
        ag = s.agent_objs()
        strat = dict(s.st.rows("SELECT status, COUNT(*) FROM strategies GROUP BY status"))
        last = lambda kind: s.st.val("SELECT MAX(finished) FROM tasks WHERE kind=? AND status='done'", (kind,))   # noqa: E731
        evo = s.st.one("SELECT ts, change, status FROM config_versions ORDER BY id DESC LIMIT 1")
        return {"enabled": s.enabled, "online": s.online, "agents": len(ag), "active": sum(1 for a in ag if a.status == "active"),
                "paused": sum(1 for a in ag if a.status == "paused"), "trial": sum(1 for a in ag if a.status == "trial"),
                "specialists": sum(1 for a in ag if a.kind == "specialist" and a.status == "active"),
                "queued": q("SELECT COUNT(*) FROM tasks WHERE status='queued'"), "running": q("SELECT COUNT(*) FROM tasks WHERE status='running'"),
                "done_24h": q("SELECT COUNT(*) FROM tasks WHERE status='done' AND finished>?", (time.time() - 86400,)),
                "failed_24h": q("SELECT COUNT(*) FROM tasks WHERE status='failed' AND finished>?", (time.time() - 86400,)),
                "knowledge": s.mem.stats(), "skills": s.skills.stats(), "strategies": strat, "n_strat": sum(strat.values()),
                "hypotheses": q("SELECT COUNT(*) FROM hypotheses"), "experiments": q("SELECT COUNT(*) FROM experiments WHERE sandbox=0"),
                "live_paper": q("SELECT COUNT(*) FROM live_signals WHERE mode='paper'"), "live_exec": q("SELECT COUNT(*) FROM live_signals WHERE mode='exec'"),
                "res": s.res.snapshot(), "model": s.router.status(), "data": s.data_status(), "counters": dict(s.counters),
                "last_learn": last("learn"), "last_research": last("research"), "last_evolution": evo, "live_err": s.live["err"]}
