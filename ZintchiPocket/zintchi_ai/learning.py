# -*- coding: utf-8 -*-
"""LEARNING ENGINE v2 — محرك التعلّم الذاتي المتقدم. كل جزء يغيّر سلوك النظام فعليًا (مو بس إحصائيات للعرض):

1) THOMPSON SAMPLING مع النسيان: لكل مؤشر/عائلة/إطار+مدة/اتجاه توزيع Beta لاحتمال إنه يطلع فكرة واعدة.
   المبتكر يسحب من التوزيعات (مو المتوسط) ← يستغل اللي ينجح ويستكشف اللي ما انعرف بشكل متوازن رياضيًا.
   النسيان (decay) يخلي الأدلة القديمة تضعف تدريجيًا ← يتكيّف لو السوق تغيّر.
2) المعايرة الذاتية: يقيس كم الاختبار التاريخي «يبالغ» مقارنة بالأداء المباشر الحقيقي (معامل الانكماش)،
   ويستخدمه: الاستراتيجية ما تنتقل للاختبار المباشر إلا لو EV المتوقع بعد الانكماش موجب.
3) كشف تغيّر السوق (CUSUM): يراقب نتائج كل استراتيجية على الهواء ويكشف التدهور بدري (قبل ما تتجمع الخسائر).
4) التهجين الجيني: يدمج شروط استراتيجيتين واعدتين بفكرة جديدة (بالإضافة للطفرة بمتغيّر واحد).
5) التأمل والدروس: كل ساعتين يلخّص وش تعلّم (الأقوى، الأضعف، المعايرة، منحنى التعلّم) ويحفظه بالذاكرة،
   ويولّد فرضيات جديدة من الأدلة — بـ Qwen 3.5 لو موجود، وإلا بقواعد (أقوى شرط + أقوى إطار + أقوى اتجاه).
6) منحنى التعلّم: نسبة الأفكار الواعدة يوم بيوم — عشان تشوف بعينك هل النظام يتحسّن فعلاً."""
import json
import random
import time

from . import lab

DECAY = 0.99           # كل تحديث يضعّف الأدلة القديمة لنفس الذراع (نصف عمر ≈ 70 تحديث) — أفضل نتيجة بالمحاكاة لما السوق يتغيّر
TOP_BONUS = (60, 12, 4)   # أعلى 3 سحبات Thompson تاخذ وزن إضافي (المحاكاة: ضعف نسبة الأفكار الناجحة مقارنة بالطريقة القديمة)
PRIOR = (1.0, 3.0)     # الأساس الواقعي: أغلب الأفكار تفشل (~25%) — المجهول يتجرّب بس ما يغلب اللي أثبت نفسه


REWARD_MODE = "search"      # الأساس (5.4). "survival" = المكافأة من الصمود (المرحلة 2) — يتفعّل بس لو فاز بمقياس الذكاء المستقل


def reward(verdict, ev, stage="search", mode=None):
    """المكافأة اللي يتعلّم منها سحب Thompson.
    search (5.4): واعدة/مثبتة = 1، موجبة بس مو كافية = 0.3، سالبة = 0 — بأي مرحلة.
    survival: مرحلة البحث فيها أكثر إفراط تحسين، فعدّيها = إشارة ضعيفة (0.35). الحكم الحقيقي من العينة المحجوزة
    (بيانات ما شافها البحث): مثبتة = 1، أفضلية واضحة بس العينة ما كفت = 0.6، موجبة بسيطة = 0.3، سالبة = 0 (عدّت البحث وطاحت = إفراط تحسين)."""
    mode = mode or REWARD_MODE
    ev = ev or 0
    if mode == "survival":
        if stage == "holdout":
            return 1.0 if verdict == "validated" else 0.6 if ev > 0.02 else 0.3 if ev > 0 else 0.0
        return 0.35 if verdict in ("promising", "validated") else 0.1 if ev > 0 else 0.0
    if verdict in ("promising", "validated"):
        return 1.0
    return 0.3 if ev > 0 else 0.0


def cusum(results, p_ref, k=0.05, h=4.0):
    """CUSUM لتدهور نسبة الفوز: S = max(0, S + (p_ref - فوز) - k). يرجع (إنذار؟، عند أي صفقة، S)."""
    S = 0.0
    for i, r in enumerate(results):
        if r not in ("win", "loss"):
            continue
        x = 1.0 if r == "win" else 0.0
        S = max(0.0, S + (p_ref - x) - k)
        if S > h:
            return True, i, round(S, 2)
    return False, None, round(S, 2)


def crossover(a, b, rng, max_conds=3):
    """طفل من أبوين: الإطار والمدة والاتجاه من واحد، والشروط خليط من الاثنين (بدون تكرار نفس المؤشر)."""
    base = a if rng.random() < 0.5 else b
    other = b if base is a else a
    conds, seen = [], set()
    pool = [rng.choice(base["conds"]), rng.choice(other["conds"])] + base["conds"] + other["conds"]
    for cd in pool:
        if cd["f"] not in seen and len(conds) < max_conds:
            conds.append(json.loads(json.dumps(cd)))
            seen.add(cd["f"])
        if len(conds) >= 2:
            break
    return {"tf": base["tf"], "h": base["h"], "dir": base["dir"], "conds": conds}


class LearningEngine:
    def __init__(s, core):
        s.core = core
        s.st = core.st

    # ================= 1) Thompson sampling =================
    def arms(s):
        return s.st.kv_get("bandit", {}) or {}

    def update(s, keys, r):
        A = s.arms()
        for k in keys:
            a, b = A.get(k, PRIOR)
            A[k] = [round(PRIOR[0] + DECAY * (a - PRIOR[0]) + r, 4), round(PRIOR[1] + DECAY * (b - PRIOR[1]) + (1 - r), 4)]
        s.st.kv_set("bandit", A)

    def mean(s, key, A=None):
        a, b = (A or s.arms()).get(key, PRIOR)
        return a / (a + b)

    def sample(s, key, rng, A=None):
        a, b = (A or s.arms()).get(key, PRIOR)
        return rng.betavariate(max(a, 0.01), max(b, 0.01))

    def feat_weights(s, rng, pool, explore):
        """Thompson: سحب لكل مؤشر (مؤشره × عائلته) ← أعلى 3 سحبات تاخذ أغلب الوزن، والباقي وزن استكشاف.
        يرجع قائمة مكررة حسب الوزن (نفس شكل weighted_feats)."""
        A = s.arms()
        th = {f["id"]: 0.65 * s.sample("f:" + f["id"], rng, A) + 0.35 * s.sample("fam:" + f["meta"].get("family", "?"), rng, A) for f in pool}
        rank = sorted(pool, key=lambda f: -th[f["id"]])
        base = max(1, int(round(explore * 4)))
        scale = (1 - explore) / 0.7
        bonus = {f["id"]: int(round(b * scale)) for f, b in zip(rank, TOP_BONUS)}
        out = []
        for f in pool:
            out += [f] * (base + bonus.get(f["id"], 0))
        return out

    def pick_tfh(s, rng, cfg):
        """يختار الإطار والمدة بسحب Thompson (مضروب بأوزان التطور للإطار)."""
        A = s.arms()
        tfw = cfg.get("tf_weights") or {}
        best, bv = None, -1.0
        for tf in lab.TFS:
            for h in [x for x in lab.HS if x >= tf // 2] or lab.HS:
                v = s.sample("tfh:%d:%d" % (tf, h), rng, A) * float(tfw.get(str(tf), 1.0)) ** 0.5
                if v > bv:
                    best, bv = (tf, h), v
        return best

    def pick_dir(s, rng):
        A = s.arms()
        return "BUY" if s.sample("dir:BUY", rng, A) >= s.sample("dir:SELL", rng, A) else "SELL"

    def learn(s, spec, verdict, ev, families, stage="search"):
        """من نتيجة تجربة وحدة: يحدّث كل الأذرع المشاركة فيها."""
        r = reward(verdict, ev, stage, s.core.cfg.get("reward_mode"))
        keys = ["f:" + cd["f"] for cd in spec["conds"]] + ["fam:" + f for f in sorted(set(families))]
        keys += ["tfh:%d:%d" % (spec["tf"], spec["h"]), "dir:" + spec["dir"]]
        s.update(keys, r)
        return r

    def top(s, prefix, n=5, min_n=3, worst=False):
        A = s.arms()
        base = PRIOR[0] + PRIOR[1]
        rows = [(k[len(prefix):], a / (a + b), a + b - base) for k, (a, b) in A.items() if k.startswith(prefix) and a + b - base >= min_n]
        rows.sort(key=lambda z: z[1], reverse=not worst)
        return rows[:n]

    # ================= 2) المعايرة الذاتية =================
    def calibrate(s, min_fw=20):
        """معامل الانكماش = مجموع EV المباشر ÷ مجموع EV الاختبار المحجوز، مع prior (=1 بوزن 3) عشان ما يتطرف بعينة صغيرة."""
        c = s.core
        pairs = []
        for (sid,) in c.st.rows("SELECT id FROM strategies WHERE status IN ('forward','live','suspended','rejected')"):
            st = c.strat(sid)
            ho = (st.get("metrics") or {}).get("holdout") or {}
            if not ho.get("ev") or ho["ev"] <= 0:
                continue
            fw = c.forward_stats(sid)
            if fw["n"] >= min_fw:
                pairs.append((ho["ev"], fw["ev"]))
        k = len(pairs)
        if k:
            sh, sf = sum(p[0] for p in pairs), sum(p[1] for p in pairs)
            prior = 3 * (sh / k)                       # prior: المباشر = التاريخي (معامل 1.0) بوزن 3 استراتيجيات
            shrink = (sf + prior) / (sh + prior)
        else:
            shrink = 1.0
        out = {"n": k, "shrink": round(max(-1.0, min(1.5, shrink)), 3), "ts": time.time()}
        s.st.kv_set("calib", out)
        return out

    def calib(s):
        return s.st.kv_get("calib") or {"n": 0, "shrink": 1.0}

    def projected_ev(s, ev):
        return (ev or 0) * s.calib()["shrink"]

    # ================= 3) كشف التدهور =================
    def drift(s, sid):
        c = s.core
        rows = [r[0] for r in c.st.rows("SELECT result FROM live_signals WHERE strategy_id=? AND result IN ('win','loss') ORDER BY id", (sid,))]
        ho = ((c.strat(sid) or {}).get("metrics") or {}).get("holdout") or {}
        p_ref = (ho.get("wr") or 55) / 100.0
        return cusum(rows, p_ref)

    # ================= 5) التأمل والدروس =================
    def curve(s, days=14):
        c = s.core
        now = time.time()
        out = []
        for d in range(days - 1, -1, -1):
            t0, t1 = now - (d + 1) * 86400, now - d * 86400
            r = c.st.one("SELECT COUNT(*), SUM(CASE WHEN status IN ('promising','validated','forward','live') THEN 1 ELSE 0 END) FROM strategies "
                         "WHERE ts BETWEEN ? AND ? AND status NOT IN ('draft','critic_ok','critic_rejected','duplicate')", (t0, t1))
            if r and r[0]:
                out.append({"day": time.strftime("%m-%d", time.localtime(t1)), "n": r[0], "yield": round((r[1] or 0) / r[0], 3)})
        return out

    def reflect(s, seed=None):
        """يلخّص الدروس ويولّد فرضيات جديدة من الأدلة."""
        c = s.core
        rng = random.Random(seed)
        names = c.names()
        best_f, worst_f = s.top("f:"), s.top("f:", worst=True)
        best_tfh, best_dir = s.top("tfh:", 3), s.top("dir:", 2, min_n=1)
        cal = s.calibrate()
        cv = s.curve()
        L = []
        if best_f:
            L.append("الأقوى: " + "، ".join("%s (%.0f%% على %.0f)" % (names.get(f, f), 100 * m, n) for f, m, n in best_f[:3]))
        if worst_f:
            L.append("الأضعف: " + "، ".join("%s (%.0f%%)" % (names.get(f, f), 100 * m) for f, m, n in worst_f[:3]))
        if best_tfh:
            L.append("أفضل إطار/مدة: " + "، ".join("%s (%.0f%%)" % (k.replace(":", "ث/") + "ث", 100 * m) for k, m, n in best_tfh))
        if cal["n"]:
            L.append("المعايرة: المباشر يعطي %.0f%% من EV الاختبار (على %d استراتيجية)" % (100 * cal["shrink"], cal["n"]))
        if len(cv) >= 2:
            L.append("منحنى التعلّم: %.1f%% ← %.1f%% واعدة" % (100 * cv[0]["yield"], 100 * cv[-1]["yield"]))
        kid = None
        if L:
            kid, _ = c.mem.add("experimental", "درس: " + L[0][:150], " · ".join(L), source="تأمل ذاتي", source_type="experiment",
                            confidence=0.5, tags=["lesson"], agent="learning")
        hyps = s.hypotheses_llm(L, best_f, rng) or s.hypotheses_rules(best_f, best_tfh, best_dir, rng)
        made = 0
        for text, spec in hyps[:3]:
            made += bool(c.hyp_add(text, spec, "تأمل ذاتي", kid, "learning"))
        c.st.log("learning", "🪞 تأمل ذاتي: %s · %d فرضية جديدة" % (L[0] if L else "لسا ما فيه أدلة كافية", made), agent="learning")
        return {"lessons": L, "hypotheses": made, "calib": cal}

    def hypotheses_rules(s, best_f, best_tfh, best_dir, rng):
        """بدون نموذج لغوي: أقوى مؤشرين بأفضل إطار واتجاه (عتبة من مجال المؤشر — الاختبار يحكم بعدين)."""
        feats = {f["id"]: f for f in s.core.feats()}
        cand = [f for f, m, n in best_f if f in feats]
        if not cand:
            return []
        out = []
        tfh = [tuple(map(int, k.split(":"))) for k, m, n in best_tfh] or [(60, 60)]
        dr = best_dir[0][0] if best_dir else s.pick_dir(rng)
        for i in range(min(3, len(cand))):
            fs = [cand[i]] + ([cand[(i + 1) % len(cand)]] if len(cand) > 1 and rng.random() < 0.6 else [])
            conds = [lab.random_cond(rng, [feats[f] for f in fs[j:j + 1]]) for j in range(len(fs))]
            tf, h = tfh[i % len(tfh)]
            spec = {"tf": tf, "h": h, "dir": dr, "conds": conds}
            out.append(("من الدروس: %s" % lab.spec_text(spec, s.core.names()), spec))
        return out

    def hypotheses_llm(s, lessons, best_f, rng):
        """Qwen 3.5 يقرأ الدروس ويقترح فرضيات بصيغة النظام — كل اقتراح يتحقق منه قبل ما ينقبل (مؤشر موجود، عتبة بمجالها)."""
        router = s.core.router
        if not lessons or not router.enabled or not router.probe():
            return None
        feats = {f["id"]: f for f in s.core.feats()}
        cat = "; ".join("%s (%s, threshold range %s)" % (fid, f["meta"].get("family"), f["meta"].get("thr")) for fid, f in list(feats.items())[:40])
        prompt = ("Lessons from backtests of binary-option strategies:\n%s\n\nAvailable features: %s\nTimeframes(s): %s. Horizons(s): %s.\n"
                  "Propose 3 NEW testable strategies as JSON {\"ideas\": [{\"why\": str, \"tf\": int, \"h\": int, \"dir\": \"BUY\"|\"SELL\", "
                  "\"conds\": [{\"f\": feature_id, \"op\": \"<\"|\">\", \"th\": number}]}]} with 1-2 conds each."
                  % ("\n".join(lessons), cat, lab.TFS, lab.HS))
        res = router.generate("plan", prompt, want_json=True, timeout=240)
        out = []
        for idea in (res or {}).get("ideas", []) if isinstance(res, dict) else []:
            try:
                conds = []
                for cd in idea["conds"][:3]:
                    f = feats[cd["f"]]
                    lo, hi = f["meta"].get("thr") or (-1e9, 1e9)
                    if cd["op"] not in ("<", ">") or not lo <= float(cd["th"]) <= hi:
                        raise ValueError
                    conds.append({"f": cd["f"], "p": dict(f["meta"].get("params") or {}), "op": cd["op"], "th": float(cd["th"])})
                if int(idea["tf"]) not in lab.TFS or int(idea["h"]) not in lab.HS or idea["dir"] not in ("BUY", "SELL") or not conds:
                    raise ValueError
                spec = {"tf": int(idea["tf"]), "h": int(idea["h"]), "dir": idea["dir"], "conds": conds}
                out.append(("Qwen: %s" % str(idea.get("why", ""))[:200], spec))
            except (KeyError, ValueError, TypeError):
                continue
        return out or None

    def snapshot(s):
        return {"best": s.top("f:"), "worst": s.top("f:", worst=True), "tfh": s.top("tfh:", 3), "dir": s.top("dir:", 2, min_n=1),
                "calib": s.calib(), "curve": s.curve(7), "arms": len(s.arms())}
