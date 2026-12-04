# -*- coding: utf-8 -*-
"""🧪 INDEPENDENT INTELLIGENCE EVALUATION — مقياس الذكاء المستقل (Z-IQ).

المشكلة اللي يحلها: كل مقاييس النظام الثانية (نسبة الأفكار الواعدة، المعايرة…) النظام يحسبها عن نفسه بمعاييره —
فلو «تحسّنت» ما نعرف هل صار يكتشف أفضلية حقيقية أكثر، ولا صار أشطر بالمرور من فلاتره.

الحل: عوالم سوق اصطناعية **نعرف حقيقتها** (القانون المزروع محفوظ هنا بس — النظام ما يشوفه):
  • null     — مشي عشوائي بتقلب متغيّر: ما فيه أفضلية أبدًا ← أي اعتماد هنا = اكتشاف كاذب.
  • simple   — بعد 3 شموع دقيقة حمراء السعر يميل يطلع.
  • regime   — Z-Score منخفض: ارتداد بالتقلب المنخفض، وعكسه (استمرار) بالتقلب العالي ← المتوسط ضعيف، والمشروط قوي.
  • decay    — أفضلية تختفي بآخر البيانات (وبالمستقبل) ← أي اعتماد هنا = إفراط بالتحسين.
النظام يشتغل عليها **بمساره الحقيقي كامل** (المولّد، الناقد، التصميم، الاختبار، الإحصاء، المخاطر، العينة المحجوزة، التعلّم) بقاعدة بيانات
مؤقتة منفصلة وبميزانية ثابتة. بعدين كل استراتيجية اعتمدها تنفحص على **بيانات جديدة من نفس العالم ما شافها أبدًا** (مستقبل العالم):
أفضلية حقيقية = صح، غير ذلك = كاذب.

Z-IQ (0–100) = 40 × قوة الاكتشاف + 25 × (1 − نسبة الاكتشاف الكاذب) + 15 × الكفاءة + 20 × جودة البحث.
جودة البحث = من الأفكار اللي عدّت مرحلة البحث، كم وحدة أفضليتها حقيقية فعلاً (مع تصحيح للعينات الصغيرة) — تقيس هل التعلّم
يوجّه البحث للحقيقي ولا للي يعدّي الفلتر بالصدفة، حتى لو الاعتماد النهائي نادر.
الملف هذا تحت حماية الحارس (التطوير الذاتي ما يقدر يعدّله) — المقياس ما يتعدّل من اللي ينقاس فيه."""
import hashlib
import json
import math
import os
import random
import shutil
import sys
import tempfile
import time

from . import agents as _agents
from . import lab
from . import learning as _learning

BAR = 5
PAYOUT = 0.85
WORLDS = ("null", "simple", "regime", "decay")
WORLD_AR = {"null": "بدون أفضلية", "simple": "أفضلية بسيطة", "regime": "مشروطة بنظام السوق", "decay": "أفضلية تختفي"}
EDGE_WORLDS = ("simple", "regime")          # فيها أفضلية حقيقية بالمستقبل
TP_EV = 0.03                                 # أفضلية حقيقية = EV على البيانات الجديدة فوق هذا (لكل 1$)
TP_MIN_N = 60
REG_HI = 0.15
EDGE = 0.00015        # انحراف الدقيقة المزروع (الضجيج بالدقيقة ≈ 0.00048) ← الأفضلية الحقيقية ≈ +0.06…+0.10 لكل 1$


def world(kind, n, seed, t0=1_700_000_000, part="past", strength=1.0):
    """شموع 5 ثواني [t, o, h, l, c] من قانون العالم. part="future" = مستقبل العالم (نفس القانون، وdecay = الأفضلية خلصت)."""
    r = random.Random(seed)
    p, out = 1.1, []
    vol_hi, reds, drift, cur = False, 0, 0.0, None
    closes = []                       # إغلاقات الدقيقة (للـ Z-Score المزروع)
    base = 0.00008
    for i in range(n):
        if r.random() < 1.0 / 1400:   # نظام التقلب يتبدّل كل ~ساعتين بالمتوسط
            vol_hi = not vol_hi
        if i % 12 == 0:               # إغلاق شمعة الدقيقة ← قرار الأفضلية للدقيقة الجاية
            if cur is not None:
                reds = reds + 1 if cur > p else 0
                closes.append(p)
            cur = p
            drift = 0.0
            on = kind != "null" and not (kind == "decay" and (part == "future" or i > 0.5 * n))
            # القوة بحجم أفضليات الأسواق الحقيقية (نسبة فوز ~56-58% مقابل تعادل 54%) — مو أفضلية ضخمة أي نظام يلقاها
            if on and kind in ("simple", "decay") and reds >= 3:
                drift = EDGE * strength
            elif on and kind == "regime" and len(closes) >= 20:
                w = closes[-20:]
                m = sum(w) / 20.0
                sd = math.sqrt(sum((x - m) ** 2 for x in w) / 20.0) or 1e-12
                if (p - m) / sd < -1.5:
                    drift = (EDGE if not vol_hi else -EDGE * REG_HI) * strength   # الاستمرار بالتقلب العالي يكثّر الإشارات ← حجمه معاير عشان المتوسط ≈ صفر
        k = 2.6 if vol_hi else 1.0
        o = hi = lo = p
        for _ in range(3):
            p *= 1 + r.gauss(drift / 12 * k, base * k)
            hi, lo = max(hi, p), min(lo, p)
        out.append([t0 + BAR * i, o, hi, lo, p])
    return out


class _SeededRandom:
    """نسخة من وحدة random لوكلاء النظام أثناء القياس: كل random.Random() بدون بذرة ياخذ بذرة من تسلسل ثابت ← القياس يتكرر بنفس النتيجة."""

    def __init__(s, seed):
        s._r = random.Random(seed)

    def Random(s, seed=None):
        return random.Random(s._r.getrandbits(64) if seed is None else seed)

    def __getattr__(s, k):
        return getattr(random, k)


def truth(spec, kind, skills, seed, n=150_000):
    """الحكم المستقل: أداء الاستراتيجية على مستقبل العالم (بيانات جديدة ما شافها النظام). يرجع (صح؟، EV، عدد)."""
    ev_all, n_all = 0.0, 0
    for k in range(2):
        ds = lab.Dataset("truth:%s:%d" % (kind, k), "T%d" % k, "csv", world(kind, n, seed + 7919 * (k + 1), part="future"), PAYOUT)
        tr = lab.run_trades(spec, ds, skills, (ds.bars[0][0], ds.t_end))
        n_all += len(tr)
        ev_all += sum(x[2] for x in tr)
    ev = ev_all / n_all if n_all else 0.0
    return (n_all >= TP_MIN_N and ev > TP_EV), round(ev, 4), n_all


def run_world(kind, seed, budget, cfg=None, n_bars=150_000, assets=2, log=None, warm=None):
    """يشغّل مسار النظام الحقيقي على عالم وحدة بميزانية `budget` استراتيجية تنختبر. يرجع النتائج مع الحكم المستقل."""
    from .core import Core
    tmp = tempfile.mkdtemp(prefix="zai_bench_")
    cwd = os.getcwd()
    old_ar, old_lr = _agents.random, _learning.random
    t_start = time.time()
    try:
        os.chdir(tmp)
        _agents.random = _SeededRandom(seed)
        _learning.random = _SeededRandom(seed + 1)
        c = Core(host=None, path="bench.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False)
        if cfg:
            c.set_cfg(dict(c.cfg, **{k: v for k, v in cfg.items() if k != "limits"}))
        c.extra = [lab.Dataset("csv:BW%d" % a, "BW%d" % a, "csv", world(kind, n_bars, seed * 100 + a), PAYOUT) for a in range(assets)]
        c.reload_datasets()
        if warm:                                   # تقييم التعلّم: يبدأ بخبرة من عالم سابق من نفس النوع
            # 5.7: الخبرة = إحصاءات التعلّم + توزيعات Thompson (bandit). قبل كانت تنتقل «learn» بس — والاختيار يقرأ من bandit،
            # فالخبرة كانت تختفي بعد أول فكرة (هذا سبب نتيجة النقل ≈ 0 بـ 5.6، مو بس إن التعلّم تخزين)
            if "bandit" in warm or "learn" in warm:
                c.st.kv_set("learn", warm.get("learn") or {})
                if warm.get("bandit"):
                    c.st.kv_set("bandit", warm["bandit"])
            else:
                c.st.kv_set("learn", warm)
        rounds, tested = 0, 0
        while tested < budget and rounds < budget * 3:
            rounds += 1
            c.submit("create", {"n": 3}, 5, "bench", key="bench_create:%d" % rounds)
            if rounds % 4 == 0:
                c.submit("evolve_strats", {}, 4, "bench", key="bench_evolve:%d" % rounds)
            if rounds % 15 == 0:
                c.submit("reflect", {}, 3, "bench", key="bench_reflect:%d" % rounds, agent="learning")
            c.run_until_idle(800)
            tested = c.st.val("SELECT COUNT(*) FROM experiments WHERE stage='search' AND sandbox=0 AND status='done'", (), 0)
        found = []
        rows = c.st.rows("SELECT s.id, s.spec, e.result FROM experiments e JOIN strategies s ON s.id=e.strategy_id "
                         "WHERE e.stage='holdout' AND e.verdict='validated' AND e.sandbox=0 ORDER BY s.id")
        order = [r[0] for r in c.st.rows("SELECT strategy_id FROM experiments WHERE stage='search' AND sandbox=0 AND status='done' ORDER BY id")]
        for sid, spec, res in rows:
            spec = json.loads(spec)
            ok, ev_true, n_true = truth(spec, kind, c.skills, seed)
            ho = (json.loads(res) if res else {}) or {}
            found.append({"sid": sid, "spec": lab.spec_text(spec, c.names()), "tp": ok, "ev_true": ev_true, "n_true": n_true,
                          "ev_holdout": ho.get("ev"), "rank": (order.index(sid) + 1) if sid in order else tested})
        prom = []
        for sid, spec in c.st.rows("SELECT s.id, s.spec FROM experiments e JOIN strategies s ON s.id=e.strategy_id "
                                   "WHERE e.stage='search' AND e.verdict='promising' AND e.sandbox=0 ORDER BY s.id"):
            prom.append(truth(json.loads(spec), kind, c.skills, seed)[0])
        st = dict(c.st.rows("SELECT status, COUNT(*) FROM strategies GROUP BY status"))
        return {"world": kind, "seed": seed, "tested": tested, "promising": len(prom), "prom_tp": sum(prom),
                "validated": len(found), "tp": sum(1 for f in found if f["tp"]), "fp": sum(1 for f in found if not f["tp"]),
                "first_tp": min([f["rank"] for f in found if f["tp"]] or [None], key=lambda x: x or 1e9), "found": found,
                "statuses": st, "sec": round(time.time() - t_start, 1), "arms": {"learn": c.st.kv_get("learn", {}) or {}, "bandit": c.st.kv_get("bandit", {}) or {}},
                "conditional": c.st.val("SELECT COUNT(*) FROM strategies WHERE origin='conditional'", (), 0)}
    finally:
        _agents.random, _learning.random = old_ar, old_lr
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)


def transfer(pairs=((11, 12),), budget=60, worlds=EDGE_WORLDS, cfg=None, n_bars=150_000, log=None):
    """📈 تقييم التعلّم (هل يتعلّم فعلًا أو بس يخزّن؟): النظام يتعلّم بعالم (بذرة A)، وبعدين يواجه عالم جديد من نفس النوع (بذرة B)
    مرة بخبرته (دافئ) ومرة من الصفر (بارد) — بنفس الميزانية ونفس العالم. لو الخبرة ما تحسّن الاكتشاف بعالم جديد = تخزين مو تعلّم."""
    say = log or (lambda *a: None)
    t0 = time.time()
    rows = []
    for kind in worlds:
        for a, b in pairs:
            arms = run_world(kind, a, budget, cfg, n_bars)["arms"]
            cold = run_world(kind, b, budget, cfg, n_bars)
            hot = run_world(kind, b, budget, cfg, n_bars, warm=arms)
            r = {"world": kind, "learn_seed": a, "test_seed": b}
            for nm, x in (("cold", cold), ("warm", hot)):
                r[nm] = {"prom_tp": x["prom_tp"], "promising": x["promising"], "tp": x["tp"], "fp": x["fp"],
                         "rate": round(x["prom_tp"] / float(max(1, x["tested"])), 4)}
            rows.append(r)
            say("  %s (تعلّم %d ← اختبار %d): بارد %d اكتشاف حقيقي · دافئ %d" % (WORLD_AR[kind], a, b, r["cold"]["prom_tp"], r["warm"]["prom_tp"]))
    gain = [r["warm"]["rate"] - r["cold"]["rate"] for r in rows]
    wins = sum(1 for g in gain if g > 0)
    return {"rows": rows, "gain": round(sum(gain) / len(gain), 4) if gain else 0.0, "wins": wins, "n": len(rows),
            "verdict": "learns" if gain and wins == len(gain) and sum(gain) > 0 else "mixed" if wins else "storage",
            "budget": budget, "code": code_hash(), "ts": time.time(), "sec": round(time.time() - t0, 1)}


def score(results, budget):
    """Z-IQ من نتائج كل العوالم."""
    edge = [r for r in results if r["world"] in EDGE_WORLDS]
    power = sum(1 for r in edge if r["tp"] > 0) / len(edge) if edge else 0.0
    tp = sum(r["tp"] for r in results)
    fp = sum(r["fp"] for r in results)
    fdr = fp / (tp + fp) if tp + fp else 0.0
    eff = [1.0 - min(1.0, (r["first_tp"] or budget) / float(budget)) if r["tp"] else 0.0 for r in edge]
    eff = sum(eff) / len(eff) if eff else 0.0
    gaps = [f["ev_holdout"] - f["ev_true"] for r in results for f in r["found"] if f["ev_holdout"] is not None]
    pt, pn = sum(r.get("prom_tp", 0) for r in results), sum(r["promising"] for r in results)
    sq = pt / (pn + 2.0)                 # جودة البحث (تصحيح للعينات الصغيرة: فكرة وحدة صح ما تعطي 100%)
    return {"ziq": round(40 * power + 25 * (1 - fdr) + 15 * eff + 20 * sq, 1), "power": round(power, 3), "fdr": round(fdr, 3),
            "efficiency": round(eff, 3), "search_quality": round(sq, 3), "prom_tp": pt, "promising": pn,
            "tp": tp, "fp": fp, "null_fp": sum(r["fp"] for r in results if r["world"] == "null"),
            "decay_fp": sum(r["fp"] for r in results if r["world"] == "decay"),
            "calib_gap": round(sum(gaps) / len(gaps), 4) if gaps else None}


def code_hash():
    """بصمة كود نظام الذكاء (عشان كل نتيجة تنربط بالإصدار اللي انقاس)."""
    h = hashlib.sha256()
    d = os.path.dirname(os.path.abspath(__file__))
    for f in sorted(os.listdir(d)):
        if f.endswith(".py") and not f.startswith("tests"):
            with open(os.path.join(d, f), "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()[:12]


def run(seeds=(1,), budget=120, worlds=WORLDS, cfg=None, n_bars=150_000, log=None):
    """القياس الكامل: كل عالم × كل بذرة. يرجع {"score", "worlds", "budget", "seeds", "code", "ts", "sec"}."""
    say = log or (lambda *a: None)
    t0 = time.time()
    res = []
    for sd in seeds:
        for w in worlds:
            r = run_world(w, sd, budget, cfg, n_bars)
            r.pop("arms", None)
            res.append(r)
            say("  %s (بذرة %d): اختبر %d · واعدة %d (حقيقية %d) · اعتمد %d · صح %d · كاذب %d · %.0fث" % (
                WORLD_AR[w], sd, r["tested"], r["promising"], r["prom_tp"], r["validated"], r["tp"], r["fp"], r["sec"]))
    sc = score(res, budget)
    return {"score": sc, "worlds": res, "budget": budget, "seeds": list(seeds), "code": code_hash(), "ts": time.time(), "sec": round(time.time() - t0, 1)}


def record(core, out, label=""):
    """يحفظ النتيجة بسجل القياس للنظام الحقيقي (للإضافة بس) + نشاط."""
    hist = core.st.kv_get("bench_history", []) or []
    sc = out["score"]
    hist.append({"ts": out["ts"], "label": label, "code": out["code"], "budget": out["budget"], "seeds": out["seeds"], "sec": out["sec"],
                 "score": sc, "worlds": [{k: r.get(k) for k in ("world", "seed", "tested", "promising", "prom_tp", "validated", "tp", "fp", "first_tp")}
                                         for r in out["worlds"]]})
    core.st.kv_set("bench_history", hist[-200:])
    core.st.log("bench", "🧪 مقياس الذكاء المستقل: Z-IQ %.1f · قوة الاكتشاف %.0f%% · اكتشافات كاذبة %.0f%% (%d صح، %d كاذب)%s" % (
        sc["ziq"], 100 * sc["power"], 100 * sc["fdr"], sc["tp"], sc["fp"], (" · " + label) if label else ""), agent="evaluator")
    return hist[-1]


def history(core):
    return core.st.kv_get("bench_history", []) or []


def report(out):
    sc = out["score"]
    L = ["🧪 Z-IQ = %.1f / 100   (الكود %s · ميزانية %d استراتيجية لكل عالم · بذور %s · %.0f ثانية)" % (
        sc["ziq"], out["code"], out["budget"], out["seeds"], out["sec"]),
         "  قوة الاكتشاف %.0f%% · الاكتشافات الكاذبة %.0f%% (%d صح / %d كاذب · منها بالعالم العشوائي %d وبالأفضلية المختفية %d) · الكفاءة %.0f%%" % (
             100 * sc["power"], 100 * sc["fdr"], sc["tp"], sc["fp"], sc["null_fp"], sc["decay_fp"], 100 * sc["efficiency"]),
         "  جودة البحث %.0f%% (%d من %d فكرة عدّت البحث أفضليتها حقيقية)" % (100 * sc["search_quality"], sc["prom_tp"], sc["promising"])]
    if sc["calib_gap"] is not None:
        L.append("  المعايرة: EV بالعينة المحجوزة أعلى من الحقيقي بـ %+.3f" % sc["calib_gap"])
    for r in out["worlds"]:
        L.append("  • %s (بذرة %d): اختبر %d · واعدة %d (حقيقية %d) · اعتمد %d · ✅ %d · ❌ %d" % (
            WORLD_AR[r["world"]], r["seed"], r["tested"], r["promising"], r.get("prom_tp", 0), r["validated"], r["tp"], r["fp"]))
        for f in r["found"][:4]:
            L.append("      %s %s — EV محجوزة %s ← حقيقي %+.3f (%d صفقة)" % ("✅" if f["tp"] else "❌", f["spec"][:70], f["ev_holdout"], f["ev_true"], f["n_true"]))
    return "\n".join(L)


def _sub(args, timeout):
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x00004000 | 0x08000000        # BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW
    else:
        kw["preexec_fn"] = lambda: os.nice(10)
    r = subprocess.run([sys.executable, "-m", "zintchi_ai.bench", "--json"] + args, cwd=root, capture_output=True, text=True, timeout=timeout,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"), **kw)
    line = [x for x in (r.stdout or "").splitlines() if x.startswith("{")]
    if r.returncode != 0 or not line:
        raise RuntimeError("المقياس ما كمل: %s" % ((r.stderr or r.stdout or "")[-300:]))
    return json.loads(line[-1])


def run_transfer_subprocess(pairs=((11, 12),), budget=60, cfg=None, timeout=4 * 3600, n_bars=150_000):
    args = ["--transfer", "--pairs", ",".join("%d-%d" % (int(a), int(b)) for a, b in pairs), "--budget", str(int(budget)), "--bars", str(int(n_bars))]
    if cfg:
        args += ["--cfg", json.dumps({k: v for k, v in cfg.items() if k != "limits"})]
    return _sub(args, timeout)


def run_subprocess(seeds=(1,), budget=120, cfg=None, timeout=3 * 3600, n_bars=150_000):
    """القياس بعملية منفصلة (أولوية منخفضة): ما يلمس مجلد البوت ولا وحداته وهو شغّال، ويشتغل على نواة ثانية."""
    args = ["--seeds", ",".join(str(x) for x in seeds), "--budget", str(int(budget)), "--bars", str(int(n_bars))]
    if cfg:
        args += ["--cfg", json.dumps({k: v for k, v in cfg.items() if k != "limits"})]
    return _sub(args, timeout)


if __name__ == "__main__":
    a = sys.argv[1:]
    seeds = tuple(int(x) for x in (a[a.index("--seeds") + 1].split(",") if "--seeds" in a else ["1"]))
    budget = int(a[a.index("--budget") + 1]) if "--budget" in a else 120
    cfg = json.loads(a[a.index("--cfg") + 1]) if "--cfg" in a else None
    nb = int(a[a.index("--bars") + 1]) if "--bars" in a else 150_000
    if "--transfer" in a:
        pr = tuple(tuple(int(y) for y in x.split("-")) for x in (a[a.index("--pairs") + 1].split(",") if "--pairs" in a else ["11-12"]))
        o = transfer(pr, budget, cfg=cfg, n_bars=nb, log=None if "--json" in a else print)
        print(json.dumps(o, default=str) if "--json" in a else o)
    elif "--json" in a:
        print(json.dumps(run(seeds, budget, cfg=cfg, n_bars=nb), default=str))
    else:
        o = run(seeds, budget, cfg=cfg, n_bars=nb, log=print)
        print(report(o))
