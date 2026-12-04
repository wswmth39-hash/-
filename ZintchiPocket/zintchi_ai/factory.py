# -*- coding: utf-8 -*-
"""AUTONOMOUS AGENT FACTORY — يكتشف الفجوات ويقرر: وكيل جديد أو مهارة جديدة؟
وكيل جديد ← مواصفات (هوية، هدف، تعليمات، صلاحيات، تركيز) ← تجربة معزولة (تجارب sandbox ما تدخل المسار الرسمي)
← مقارنة مع خط الأساس (المبتكر العام بنفس عدد المحاولات ونفس البيانات) ← يتفعّل بس لو تفوّق. كل تغيير = إصدار جديد، والرجوع ممكن."""
import random
import time

from . import lab, security
from .store import jd, jl

MAX_SPECIALISTS = 8          # الحد الافتراضي لو ما قدرنا نقيس الذاكرة — الفعلي ديناميكي (max_specialists)
TRIAL_K = 6


def max_specialists(ram_free_mb=None, workers=1):
    """عدد المتخصصين حسب الموارد: المتخصص ما يشتغل إلا لما توصله مهمة (ما يشتغلون كلهم بنفس الوقت)، بس كل واحد ياخذ وقت اختبار.
    ~0.75GB متاحة لكل متخصص فوق 2GB احتياط، بين 2 و 16."""
    if ram_free_mb is None:
        return MAX_SPECIALISTS
    return int(max(2, min(16, (ram_free_mb - 2000) // 750 + workers)))


def batch_score(results):
    """تقييم دفعة استراتيجيات على بيانات البحث: متوسط القيمة المتوقعة (المقصوصة) للي عندها عينة معقولة + مكافأة للواعدة."""
    ok = [r for r in results if r["n"] >= security.LIMITS["min_trades_validation"] // 2]
    if not ok:
        return None
    prom = sum(1 for r in results if lab.verdict(r, 1, "search")[0] == "promising")
    return round(sum(max(-0.3, min(0.3, r["ev"])) for r in ok) / len(ok) + 0.05 * prom, 5)


class Factory:
    def __init__(s, core):
        s.core = core

    # ---------- كشف الفجوات ----------
    def detect_gaps(s):
        c = s.core
        L = c.st.kv_get("learn", {}) or {}
        fams = {k[4:]: v for k, v in L.items() if k.startswith("fam:")}
        gaps = []
        total = sum(v["n"] for v in fams.values())
        pos = sum(v["pos"] for v in fams.values())
        specs = c.st.rows("SELECT params, status, updated FROM agents WHERE kind='specialist'")
        have = {jd(jl(p, {}).get("focus")) for p, st, _ in specs if st in ("active", "trial")}
        recent_rej = {jd(jl(p, {}).get("focus")) for p, st, u in specs if st in ("rejected", "retired") and time.time() - (u or 0) < 86400}
        n_active = sum(1 for _, st, _ in specs if st in ("active", "trial"))
        cap = s.cap()
        if total >= 40 and pos == 0:
            gaps.append({"type": "skill", "key": "skill:%d" % (time.time() // 86400),
                         "why": "%d استراتيجية انختبرت وولا وحدة واعدة — المؤشرات الحالية ما تكفي، نحتاج مهارة جديدة" % total})
        if n_active >= cap or total < 20:
            return gaps
        all_fams = {f["meta"].get("family") for f in c.feats()}
        avg = total / max(1, len(all_fams))

        def add(focus, why, key):
            fk = jd(focus)
            if fk not in have and fk not in recent_rej:
                gaps.append({"type": "agent", "key": key, "why": why, "focus": focus})
        for fam in sorted(all_fams):
            v = fams.get(fam, {"n": 0, "pos": 0})
            if v["n"] < 0.3 * avg:
                add({"family": fam}, "عائلة «%s» شبه مو مستكشفة (%d اختبار مقابل متوسط %.0f)" % (fam, v["n"], avg), "explore:" + fam)
            elif v["pos"] >= 2 and v["pos"] / max(1, v["n"]) > 1.5 * pos / max(1, total):
                add({"family": fam}, "عائلة «%s» تطلع واعدة أكثر من غيرها (%d/%d)" % (fam, v["pos"], v["n"]), "exploit:" + fam)
        for k, v in L.items():
            if k.startswith("tfh:") and v["pos"] >= 2:
                _, tf, h = k.split(":")
                add({"tf": int(tf), "h": int(h)}, "إطار %ss ومدة %ss فيها نتائج واعدة (%d)" % (tf, h, v["pos"]), "tfh:%s:%s" % (tf, h))
        return gaps[:3]

    def cap(s):
        from .monitor import ram
        return max_specialists(ram()[1], s.core.res.max_workers)

    def seed_knowledge(s, spec, k=5):
        """تزويد الوكيل الجديد بالمعرفة الموجودة عن مجاله (بدل ما يبدأ من الصفر أو يعيد البحث)."""
        f = spec["params"]["focus"]
        q = ("%s indicator %s" % (f.get("family", ""), " ".join(x["id"] for x in s.core.feats() if x["meta"].get("family") == f.get("family"))[:200])
             if "family" in f else "timeframe %s horizon %s" % (f.get("tf"), f.get("h")))
        return [r["id"] for r in s.core.mem.search(q, k=k)]

    def consolidate(s, by="architect"):
        """دمج/تقاعد: متخصصين بنفس التركيز ← يبقى الأفضل والباقي «merged». متخصص نتيجته أقل من نص المبتكر العام على 10+ مهام ← تقاعد."""
        c = s.core
        out = {"merged": [], "retired": []}
        groups = {}
        for a in c.agent_objs():
            if a.kind == "specialist" and a.status in ("active", "paused"):
                groups.setdefault(jd(a.params.get("focus")), []).append(a)
        for _, ags in groups.items():
            if len(ags) < 2:
                continue
            ags.sort(key=lambda a: (c.agent_quality(a) or 0, a.stats.get("done", 0)), reverse=True)
            for a in ags[1:]:
                s._set(a.id, "merged", "🔗 دمج", "نفس تركيز %s — يبقى الأفضل" % ags[0].name, by)
                out["merged"].append(a.id)
        base = c.agent_quality(c.agent("creator"))
        for a in c.agent_objs():
            if a.kind == "specialist" and a.status == "paused" and a.stats.get("done", 0) >= 10:
                q = c.agent_quality(a)
                if base is not None and q is not None and q < 0.5 * base:
                    s._set(a.id, "retired", "🏁 تقاعد", "أداؤه %.2f أقل من نص المبتكر العام %.2f" % (q, base), by)
                    out["retired"].append(a.id)
        return out

    # ---------- إنشاء وكيل ----------
    def spec_for(s, gap):
        f = gap["focus"]
        nm = "عائلة %s" % f["family"] if "family" in f else "إطار %ds/مدة %ds" % (f["tf"], f["h"])
        return {"name": "SPECIALIST · %s" % nm, "kind": "specialist", "role": "متخصص (%s)" % nm,
                "goal": "يبتكر استراتيجيات مركّزة على %s — %s" % (nm, gap["why"]),
                "instructions": "ابتكر بس ضمن التركيز. نفس قواعد الاختبار والمخاطر على الكل. لو أداؤك أقل من المبتكر العام راح توقف.",
                "perms": ["create_strategy"], "skills": ["technical_analysis", "strategy_optimization"], "params": {"focus": f, "gap": gap["key"]}}

    def create(s, spec, by="architect", status="trial"):
        c = s.core
        aid = "sp_%d_%04d" % (int(time.time()), random.randrange(10000))
        now = time.time()
        c.st.exec("INSERT INTO agents (id, name, kind, role, goal, instructions, perms, skills, params, status, version, parent, created, updated, "
                  "stats, private, core) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (aid, spec["name"], spec["kind"], spec["role"], spec["goal"], spec["instructions"], jd(spec["perms"]), jd(spec["skills"]),
                   jd(spec["params"]), status, 1, by, now, now, jd({}), jd({}), 0))
        c.st.exec("INSERT INTO agent_versions (agent_id, version, ts, spec, note) VALUES (?,?,?,?,?)", (aid, 1, now, jd(spec), "إنشاء"))
        c.st.log("agent_created", "🏭 وكيل جديد (تحت التجربة): %s" % spec["name"], agent=by, ref=aid, data=spec)
        c.reload_agents()
        return aid

    def handle_need(s, gap, by):
        if gap.get("type") == "skill":
            return {"routed": "skill"}
        c = s.core
        n_active = c.st.val("SELECT COUNT(*) FROM agents WHERE kind='specialist' AND status IN ('active','trial')", (), 0)
        cap = s.cap()
        if n_active >= cap:
            return {"refused": "وصلنا حد المتخصصين حسب الموارد الحالية (%d)" % cap}
        spec = s.spec_for(gap)
        spec["params"]["knowledge"] = s.seed_knowledge(spec)
        aid = s.create(spec, by.id if hasattr(by, "id") else by)
        c.submit("factory_trial", {"agent_id": aid}, 4, "architect", key="factory_trial:%s" % aid, agent="architect", heavy=True)
        return {"agent": aid}

    # ---------- التجربة المعزولة ----------
    def trial(s, aid, by=None, seed=None):
        c = s.core
        a = c.agent(aid)
        if a is None or a.status != "trial":
            return {"skipped": True}
        dsets = [d for d in c.datasets() if d.quality()["ok"]]
        if not dsets:
            return s._finish(aid, "rejected", None, None, "ما فيه بيانات صالحة للتجربة — يعاد لاحقًا")
        seed = seed if seed is not None else int(time.time())
        feats = c.feats()
        focus = a.params.get("focus", {})
        rs, rb = random.Random(seed), random.Random(seed)
        fam_feats = c.weighted_feats(rs, focus.get("family"))
        gen_feats = c.weighted_feats(rb, None)
        res_s, res_b = [], []
        for _ in range(TRIAL_K):
            for rng, ff, fo, out in ((rs, fam_feats, focus, res_s), (rb, gen_feats, {}, res_b)):
                spec = lab.random_spec(rng, ff or feats, c.cfg, fo)
                r = lab.evaluate(spec, dsets, c.skills, stage="search")
                out.append(r)
                c.st.exec("INSERT INTO experiments (ts, strategy_id, stage, design, status, result, verdict, notes, agent, sandbox) "
                          "VALUES (?,?,?,?,?,?,?,?,?,1)", (time.time(), 0, "agent_trial", jd({"agent": aid, "spec": spec, "arm": "specialist" if fo else "baseline"}),
                                                           "done", jd({k: r[k] for k in ("n", "ev", "wr", "max_dd")}), lab.verdict(r, 1, "search")[0],
                                                           "تجربة معزولة للوكيل %s" % aid, "architect"))
        ss, sb = batch_score(res_s), batch_score(res_b)
        if ss is None or sb is None:
            return s._finish(aid, "rejected", ss, sb, "بيانات غير كافية للحكم (صفقات قليلة) — يعاد لما تكبر البيانات")
        if ss > sb + 0.01 and ss > 0:
            return s._finish(aid, "active", ss, sb, "تفوّق على خط الأساس بنتيجة موجبة")
        return s._finish(aid, "rejected", ss, sb, "ما تفوّق على المبتكر العام" if ss <= sb + 0.01 else "تفوّق لكن نتيجته سالبة — ما يستاهل الموارد")

    def _finish(s, aid, status, ss, sb, why):
        c = s.core
        a = c.agent(aid)
        a.status = status
        a.stats["trial"] = {"score": ss, "baseline": sb, "why": why, "ts": time.time()}
        a.save()
        c.st.log("agent_" + ("activated" if status == "active" else "rejected"), "%s %s — %s (المتخصص %s مقابل الأساس %s)" % (
            "✅ تفعيل" if status == "active" else "❌ رفض", a.name, why, ss, sb), agent="architect", ref=aid)
        c.reload_agents()
        return {"agent": aid, "status": status, "score": ss, "baseline": sb, "why": why}

    # ---------- إدارة ----------
    def pause(s, aid, why="", by="admin"):
        return s._set(aid, "paused", "⏸ إيقاف", why, by)

    def resume(s, aid, by="admin"):
        return s._set(aid, "active", "▶️ تشغيل", "", by)

    def _set(s, aid, status, label, why, by):
        c = s.core
        a = c.agent(aid)
        if a is None:
            return False, "وكيل غير موجود"
        if a.is_core and a.kind in ("risk", "master") and status == "paused":
            return False, "وكيل %s أساسي للحماية — ما يتوقف" % a.name
        a.status = status
        a.save()
        c.st.log("agent_" + status, "%s %s%s" % (label, a.name, (" — " + why) if why else ""), agent=by, ref=aid)
        c.reload_agents()
        return True, "%s %s" % (label, a.name)

    def update(s, aid, changes, note="", by="architect"):
        """إصدار جديد من الوكيل (تعليمات/تركيز…)، والقديم محفوظ للرجوع."""
        c = s.core
        a = c.agent(aid)
        spec = {k: getattr(a, k) for k in ("name", "kind", "role", "goal", "instructions", "perms", "skills", "params")}
        spec.update(changes)
        v = a.version + 1
        c.st.exec("UPDATE agents SET name=?, role=?, goal=?, instructions=?, perms=?, skills=?, params=?, version=?, updated=? WHERE id=?",
                  (spec["name"], spec["role"], spec["goal"], spec["instructions"], jd(spec["perms"]), jd(spec["skills"]), jd(spec["params"]), v,
                   time.time(), aid))
        c.st.exec("INSERT INTO agent_versions (agent_id, version, ts, spec, note) VALUES (?,?,?,?,?)", (aid, v, time.time(), jd(spec), note))
        c.st.log("agent_version", "🔁 %s ← إصدار %d: %s" % (a.name, v, note), agent=by, ref=aid)
        c.reload_agents()
        return v

    def rollback(s, aid, by="admin"):
        c = s.core
        a = c.agent(aid)
        if a is None:
            return False, "وكيل غير موجود"
        if a.version <= 1:
            if a.is_core:
                return False, "هذا أول إصدار — ما فيه شي نرجع له"
            return s._set(aid, "retired", "↩️ رجوع (إلغاء الوكيل)", "أول إصدار", by)
        r = c.st.one("SELECT spec FROM agent_versions WHERE agent_id=? AND version=?", (aid, a.version - 1))
        spec = jl(r[0], {})
        c.st.exec("UPDATE agents SET name=?, role=?, goal=?, instructions=?, perms=?, skills=?, params=?, version=?, updated=? WHERE id=?",
                  (spec["name"], spec["role"], spec["goal"], spec["instructions"], jd(spec["perms"]), jd(spec["skills"]), jd(spec["params"]),
                   a.version - 1, time.time(), aid))
        c.st.exec("DELETE FROM agent_versions WHERE agent_id=? AND version=?", (aid, a.version))
        c.st.log("agent_rollback", "↩️ %s رجع للإصدار %d" % (a.name, a.version - 1), agent=by, ref=aid)
        c.reload_agents()
        return True, "رجع للإصدار %d" % (a.version - 1)

    def history(s, aid):
        return s.core.st.rows("SELECT version, ts, note FROM agent_versions WHERE agent_id=? ORDER BY version DESC", (aid,))
