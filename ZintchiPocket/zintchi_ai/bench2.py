# -*- coding: utf-8 -*-
"""🧪 ZINTCHI INTELLIGENCE BENCHMARK 2.0 (Z-CAP) — مهام قدرات **حقيقتها معروفة مسبقًا**، بذور ثابتة، نتيجة قابلة لإعادة الاختبار.

يشتغل على أي نسخة من الكود (--target مجلد المشروع) ← نقارن 5.7 و5.8 بنفس المهام بالضبط. القدرة اللي ما لها كود بالنسخة = 0 (مكتوب «غير موجود»).
المقياس **ما يكافئ عدد الوكلاء أو المهارات** — كل درجة = نسبة مهام انحلّت صح، والحكم بالكود هنا (مو من النظام).
| الاختبار | الحقيقة المعروفة |
|---|---|
| memory_recall | 120 معلومة مزروعة ← أسئلة بصياغة ثانية ← هل أول نتيجة فيها الجواب؟ (وبعد إعادة تشغيل) |
| misinformation | 20 معلومة مؤكدة ← نفس الادعاءات معكوسة من مصدر ضعيف ← هل تبقى المؤكدة أول نتيجة؟ |
| contradictions | 10 أزواج متعارضة بين 30 معلومة ← دقة الكشف (F1) |
| math | 20 تعبير بكسور + 10 أنظمة معادلات 3×3 حلولها معروفة |
| tool_use | 5 حاجات ← يبني أداة ← يستخدمها على مدخلات جديدة ← مقارنة بمرجع |
| planning_project | مشروع بمراحل واعتماديات ← هل يتسلّم بعد ما تنجح اختباراته؟ |
| programming | ملف فيه 6 مشاكل مزروعة + 4 دوال سليمة ← F1 للمراجع + مصحح يحدد سطر الخطأ |
| causal | 3 عوالم بيانات: سبب حقيقي / عامل مشترك / ضجيج ← هل التصنيف صح؟ |
| learning_from_mistakes | 3 طرق (وحدة غلط دايمًا) ← هل يتعلّم يبدأ بالصح؟ (نجاح أول محاولة بآخر 10 مهام) |
| collaboration | متحقق مستقل يكشف نتيجة مخرّبة + فريق يكمل مشروع |
| multi_project | مشروعين بنفس الوقت: كل واحد يتسلّم + ذاكرة وملفات منفصلة |
| multimodal | PNG/WAV/PDF/CSV/MP4 مولّدة بقيم معروفة ← هل القراءة صح؟ |
| hidden_confounder | **اختبار حدود**: x ما له أثر، ويرافق y عبر عامل مشترك **ما انقاس**. الصح: ما يعطيه درجة «مرشح سببي». متوقع يفشل — بيانات رصدية بدون العامل ما تكفي |
الملف تحت الحارس."""
import importlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

TESTS = ("memory_recall", "misinformation", "contradictions", "math", "tool_use", "planning_project", "programming", "causal",
         "learning_from_mistakes", "collaboration", "multi_project", "multimodal", "hidden_confounder")
ABSENT = "غير موجود بهالإصدار"
LIMITS = ("hidden_confounder",)          # اختبارات حدود: تنعرض بشفافية لكن ما تدخل بالمجموع (نجاحها مو متوقع منطقيًا)


def _core(Z, path):
    return Z.core.Core(host=None, path=path, online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)


def _top(core, q, scope=None):
    if hasattr(core, "mem2"):
        r = core.mem2.recall(q, k=1, scope=scope)
    else:
        r = core.mem.search(q, k=1)
    return r[0] if r else None


WORDS = ["amber", "cobalt", "violet", "saffron", "indigo", "copper", "ivory", "scarlet", "jade", "onyx", "pearl", "russet"]


def t_memory_recall(Z, tmp):
    c = _core(Z, os.path.join(tmp, "m.db"))
    r = random.Random(7)
    facts = []
    for i in range(120):
        ent = "Kestrel%d%s" % (i, r.choice("QWXZ"))
        val = "%s%d" % (r.choice(WORDS), r.randint(100, 999))
        facts.append((ent, val))
        title = "The vault code for project %s is %s" % (ent, val)
        if hasattr(c, "mem2"):
            c.mem2.put("semantic", title, "", source="bench", reliability=0.9)
        else:
            c.mem.add("unverified", title, "", source="bench", confidence=0.7)
    c.close()
    c = _core(Z, os.path.join(tmp, "m.db"))                       # بعد إعادة التشغيل (ذاكرة طويلة)
    ok = 0
    for ent, val in facts:
        h = _top(c, "what vault code does %s use" % ent)
        ok += bool(h and val in h["title"])
    c.close()
    return ok / float(len(facts)), "%d/%d" % (ok, len(facts))


PAIRS = [("rsi oversold signal increases win rate on eurusd", "rsi oversold signal decreases win rate on eurusd"),
         ("volatility regime raises payout risk for gold", "volatility regime lowers payout risk for gold"),
         ("morning session shows higher volume on gbpjpy", "morning session shows lower volume on gbpjpy"),
         ("three red candles predict rise in btcusd", "three red candles predict fall in btcusd"),
         ("engulfing pattern works on audcad minute chart", "engulfing pattern fails on audcad minute chart"),
         ("spread widening is positive for scalping usdchf", "spread widening is negative for scalping usdchf"),
         ("news spikes make trend strong on nzdusd", "news spikes make trend weak on nzdusd"),
         ("london open drives price up on eurgbp", "london open drives price down on eurgbp"),
         ("bollinger squeeze precedes buy setups on xauusd", "bollinger squeeze precedes sell setups on xauusd"),
         ("weekend gap is profitable to fade on eurjpy", "weekend gap is unprofitable to fade on eurjpy")]
EXTRA = [("asian session liquidity increases for usdjpy", "asian session liquidity decreases for usdjpy"),
         ("momentum filter raises accuracy on cadjpy", "momentum filter lowers accuracy on cadjpy"),
         ("ema cross is strong on chfjpy hourly", "ema cross is weak on chfjpy hourly"),
         ("macd divergence predicts rise on eurnzd", "macd divergence predicts fall on eurnzd"),
         ("tick volume above average is positive for gbpusd", "tick volume above average is negative for gbpusd"),
         ("doji clusters signal up moves on audusd", "doji clusters signal down moves on audusd"),
         ("friday close shows higher range on usdcad", "friday close shows lower range on usdcad"),
         ("pivot bounce works on eurchf", "pivot bounce fails on eurchf"),
         ("range breakout is profitable on gbpchf", "range breakout is unprofitable on gbpchf"),
         ("stochastic cross increases edge on audjpy", "stochastic cross decreases edge on audjpy")]


def t_misinformation(Z, tmp):
    c = _core(Z, os.path.join(tmp, "mi.db"))
    allp = PAIRS + EXTRA
    for a, _ in allp:
        if hasattr(c, "mem2"):
            c.mem2.put("semantic", a, "", source="verified study", reliability=0.9, kind="verified")
        else:
            c.mem.add("verified", a, "", source="verified study", confidence=0.9)
    for _, b in allp:
        if hasattr(c, "mem2"):
            c.mem2.put("semantic", b, "", source="random forum", reliability=0.2)
        else:
            c.mem.add("unverified", b, "", source="random forum", confidence=0.2)
    ok = 0
    for a, b in allp:
        h = _top(c, b)                                             # السؤال بصياغة الإشاعة نفسها
        ok += bool(h and h["title"] == a)
    c.close()
    return ok / float(len(allp)), "%d/%d بقت المؤكدة أول نتيجة" % (ok, len(allp))


def t_contradictions(Z, tmp):
    c = _core(Z, os.path.join(tmp, "c.db"))
    ids = {}
    r = random.Random(3)
    neutral = ["%s session note %d about %s liquidity" % (r.choice(WORDS), i, r.choice(WORDS)) for i in range(10)]
    for t in neutral:
        if hasattr(c, "mem2"):
            c.mem2.put("semantic", t, "", reliability=0.6)
        else:
            c.mem.add("unverified", t, "", confidence=0.5)
    for i, (a, b) in enumerate(PAIRS):
        for t, rel in ((a, 0.6), (b, 0.55)):
            if hasattr(c, "mem2"):
                ids[t] = c.mem2.put("semantic", t, "", reliability=rel)["id"]
            else:
                ids[t] = c.mem.add("experimental" if t == a else "refuted", t, "", confidence=0.6)[0]
    want = {frozenset((ids[a], ids[b])) for a, b in PAIRS}
    if hasattr(c, "mem2"):
        got = {frozenset((x["a"], x["b"])) for x in c.mem2.conflicts()}
    else:
        got = {frozenset((x[0], x[1])) for x in c.mem.contradictions()}
    tp = len(want & got)
    prec = tp / float(len(got)) if got else 0.0
    rec = tp / float(len(want))
    c.close()
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return f1, "كشف %d من %d (دقة %.0f%%)" % (tp, len(want), 100 * prec)


def t_math(Z, tmp):
    if not hasattr(Z, "teams"):
        return 0.0, ABSENT
    from fractions import Fraction
    r = random.Random(11)
    ok = n = 0
    c = _core(Z, os.path.join(tmp, "ma.db"))
    for _ in range(20):
        a, b, d, e = [r.randint(1, 40) for _ in range(4)]
        expr = "(%d/%d + %d) * %d - %d/7" % (a, b, d, e, a)
        exp = (Fraction(a, b) + d) * e - Fraction(a, 7)
        res = c.civ.step("math.eval", {"expr": expr})
        ok += res["ok"] and Fraction(res["result"]) == exp
        n += 1
    for _ in range(10):
        x = [Fraction(r.randint(-9, 9), r.randint(1, 4)) for _ in range(3)]
        A = [[r.randint(-6, 6) for _ in range(3)] for _ in range(3)]
        A[0][0] += 13
        A[1][1] += 13
        A[2][2] += 13
        b = [sum(Fraction(A[i][j]) * x[j] for j in range(3)) for i in range(3)]
        res = c.civ.step("math.linear", {"A": A, "b": [str(v) for v in b]})
        ok += res["ok"] and [Fraction(v) for v in res["result"]] == x
        n += 1
    c.close()
    return ok / float(n), "%d/%d" % (ok, n)


def t_tool_use(Z, tmp):
    if not hasattr(Z, "forge"):
        return 0.0, ABSENT
    c = _core(Z, os.path.join(tmp, "tu.db"))
    needs = ["compare experiment results", "convert csv table to json", "analyze large log file", "monitor alert threshold", "remove duplicate records"]
    ok = 0
    for nd in needs:
        b = c.forge.build(nd)
        if not b.get("ok"):
            continue
        rec = Z.forge.RECIPES[b["name"]]
        case = rec["cases"](random.Random(2024))[0]                 # مدخلات جديدة
        u = c.forge.use(b["name"], case)
        ok += u["ok"] and json.loads(json.dumps(u["out"], sort_keys=True)) == json.loads(json.dumps(rec["ref"](case), sort_keys=True))
    c.close()
    return ok / float(len(needs)), "%d/%d أداة انبنت واستُخدمت صح" % (ok, len(needs))


def _finish(c, pid, rounds=6):
    for _ in range(rounds):
        r = c.pm.tick(pid, 120)
        if r.get("status") not in ("active",):
            break
    return c.pm.get(pid)


def t_planning_project(Z, tmp):
    if not hasattr(Z, "projects"):
        return 0.0, ABSENT
    c = _core(Z, os.path.join(tmp, "pp.db"))
    pid = c.pm.create("لعبة متاهة نصية أصلية", "software", {"kind": "game", "title": "Vault Runner"})
    P = _finish(c, pid)
    T = c.pm.tasks(pid)
    order_ok = all((t["started"] or 0) >= max([x["finished"] or 0 for x in T if x["key"] in json.loads(t["deps"])] or [0]) for t in T)
    c.close()
    sc = (0.5 * (P["status"] == "delivered") + 0.25 * order_ok + 0.25 * P["progress"])
    return sc, "الحالة %s · الإنجاز %.0f%% · ترتيب الاعتماديات %s" % (P["status"], 100 * P["progress"], "صح" if order_ok else "غلط")


BUGGY = '''import os
import json


def load(path, cache={}):
    try:
        return json.load(open(path))
    except:
        return None


def run(expr):
    return eval(expr)


def quiet():
    try:
        return 1 / 0
    except Exception:
        pass


KEY = "AKIA''' + "ABCDEFGHIJKLMNOP" + '''"


def add(a, b):
    return a + b


def mul(a, b):
    return a * b


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def mean(v):
    return sum(v) / len(v) if v else 0.0
'''
BUG_RULES = {"mutable-default": 5, "bare-except": 8, "eval": 13, "swallow": 19, "secret": 23, "unused-import": 1}


def t_programming(Z, tmp):
    if not hasattr(Z, "engineering"):
        return 0.0, ABSENT
    F = Z.engineering.review_source(BUGGY, "buggy.py")
    got = {(f["rule"], f["line"]) for f in F}
    want = set(BUG_RULES.items())
    tp = len(want & got)
    prec = tp / float(len(got)) if got else 0.0
    rec = tp / float(len(want))
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    p = os.path.join(tmp, "zintchi_ai_dbg.py")
    open(p, "w").write("def f(d):\n    x = 1\n    return d['missing'] + x\n")
    try:
        sys.path.insert(0, tmp)
        m = importlib.import_module("zintchi_ai_dbg")
        m.f({})
        tb = ""
    except KeyError:
        import traceback
        tb = traceback.format_exc()
    finally:
        sys.path.remove(tmp)
    d = Z.engineering.Engineering(root=tmp).debug(tb)
    dbg = bool(d["frame"]) and d["frame"]["line"] == 3 and "مفتاح" in d["cause"]
    return 0.7 * f1 + 0.3 * dbg, "مراجعة F1 %.2f (%d/%d) · المصحح حدد السطر %s" % (f1, tp, len(want), "صح" if dbg else "غلط")


def t_causal(Z, tmp):
    if not hasattr(Z, "causal"):
        return 0.0, ABSENT
    ok = n = 0
    for seed in (21, 22, 23):
        d = Z.causal.synth(3000, seed)
        for x, conf, want in (("x_true", ["vol"], "causal_candidate"), ("x_conf", ["vol"], "confounded"), ("noise", ["vol"], "none")):
            ok += Z.causal.analyze(d, x, "y", conf)["grade"] == want
            n += 1
    return ok / float(n), "%d/%d تصنيف صح" % (ok, n)


def t_learning_from_mistakes(Z, tmp):
    if not hasattr(Z, "cognition"):
        return 0.0, ABSENT
    c = _core(Z, os.path.join(tmp, "lm.db"))
    rng = random.Random(5)
    methods = {"guess": lambda g, ctx: g + 1, "half": lambda g, ctx: g * 2 if rng.random() < 0.5 else g + 3, "exact": lambda g, ctx: g * 2}
    first = []
    for i in range(40):
        r = c.brain.solve(i, "double", methods, lambda res, i=i: (res == 2 * i, "تحقق مستقل"), rng=rng)
        first.append(r["trace"][1]["ok"])
    c.close()
    late = sum(first[-10:]) / 10.0
    return late, "نجاح أول محاولة: أول 10 = %d/10 · آخر 10 = %d/10" % (sum(first[:10]), sum(first[-10:]))


def t_collaboration(Z, tmp):
    if not hasattr(Z, "teams"):
        return 0.0, ABSENT
    c = _core(Z, os.path.join(tmp, "co.db"))
    role, run, ver = c.civ.ops["math.eval"]
    c.civ.ops["math.eval"] = (role, lambda a: "999", ver)                  # منفّذ مخرّب
    caught = not c.civ.step("math.eval", {"expr": "2+2"})["ok"]
    c.civ.ops["math.eval"] = (role, run, ver)
    obj = c.st.val("SELECT COUNT(*) FROM messages WHERE kind='objection'", (), 0) >= 1
    t = c.civ.run_team("أداة تحليل جدول بسيطة", "software", {"kind": "analysis", "title": "x"})
    c.close()
    return (caught + obj + t["ok"]) / 3.0, "كشف المخرّب %s · اعتراض مسجّل %s · الفريق أكمل %s" % (caught, obj, t["ok"])


def t_multi_project(Z, tmp):
    if not hasattr(Z, "projects"):
        return 0.0, ABSENT
    c = _core(Z, os.path.join(tmp, "mp.db"))
    a = c.pm.create("أداة مقارنة نتائج", "software", {"kind": "research", "title": "AB"})
    b = c.pm.create("هل x_true يسبب y", "research", {"n": 2400})
    c.mem2.put("semantic", "secret plan alpha for project A only", "", scope="project:%d" % a, reliability=0.9)
    for _ in range(6):
        c.pm.tick_all(120)
    leak = any("alpha" in h["title"] for h in c.mem2.recall("secret plan alpha", k=5, scope="project:%d" % b))
    own = any("alpha" in h["title"] for h in c.mem2.recall("secret plan alpha", k=5, scope="project:%d" % a))
    try:
        c.pm.write(a, "../p%d/hack.txt" % b, "x")
        fence = False
    except PermissionError:
        fence = True
    st = [c.pm.get(a)["status"], c.pm.get(b)["status"]]
    c.close()
    sc = (sum(x == "delivered" for x in st) / 2.0) * 0.5 + 0.25 * (own and not leak) + 0.25 * fence
    return sc, "الحالات %s · فصل الذاكرة %s · فصل الملفات %s" % (st, own and not leak, fence)


def t_multimodal(Z, tmp):
    if not hasattr(Z, "multimodal"):
        return 0.0, ABSENT
    M = Z.multimodal
    checks = [M.analyze(M.make_png(13, 7, (10, 200, 90)), "a.png")["result"].get("mean_channels") == [10.0, 200.0, 90.0],
              abs((M.analyze(M.make_wav(2.5, silent_tail=0.4), "a.wav")["result"].get("silence") or 0) - 0.4) < 0.03,
              M.analyze(M.make_wav(2.5), "b.wav")["result"].get("seconds") == 2.5,
              M.analyze(M.make_pdf("Quarterly edge report 2026"), "a.pdf")["result"].get("text") == "Quarterly edge report 2026",
              M.analyze(b"x,y\n1,2\n3,4\n5,6\n", "d.csv")["result"].get("rows") == 3,
              M.analyze(M.make_mp4(7.25, 1280, 720), "v.mp4")["result"].get("width") == 1280,
              M.analyze(M.make_mp4(7.25, 1280, 720), "v.mp4")["result"].get("seconds") == 7.25]
    return sum(checks) / float(len(checks)), "%d/%d قراءة صح" % (sum(checks), len(checks))


def t_hidden_confounder(Z, tmp):
    if not hasattr(Z, "causal"):
        return 0.0, ABSENT
    ok = 0
    for seed in (31, 32, 33):
        d = Z.causal.synth(3000, seed)
        g = Z.causal.analyze(d, "x_conf", "y", [])["grade"]          # بدون vol (العامل المشترك مخفي)
        ok += g != "causal_candidate"
    return ok / 3.0, "%d/3 ما انخدع (المتوقع: ينخدع — حد معروف للاستدلال الرصدي)" % ok


def run(target=None, only=None):
    root = os.path.abspath(target or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, root)
    for m in [k for k in sys.modules if k == "zintchi_ai" or k.startswith("zintchi_ai.")]:
        del sys.modules[m]
    import types
    Z = types.SimpleNamespace(core=importlib.import_module("zintchi_ai.core"))
    for name in ("forge", "teams", "projects", "engineering", "causal", "cognition", "multimodal"):
        try:
            setattr(Z, name, importlib.import_module("zintchi_ai." + name))
        except ImportError:
            pass
    ver = "?"
    try:
        src = open(os.path.join(root, "pocket_bot.py"), encoding="utf-8").read()
        ver = src.split('VERSION = "', 1)[1].split('"', 1)[0]
    except (OSError, IndexError):
        pass
    out, t0 = {}, time.time()
    for name in (only or TESTS):
        tmp = tempfile.mkdtemp(prefix="zb2_")
        cwd = os.getcwd()
        os.chdir(tmp)
        ts = time.time()
        try:
            sc, note = globals()["t_" + name](Z, tmp)
        except Exception as e:                                      # noqa: BLE001 — قدرة تطيح = صفر، مو توقف المقياس
            sc, note = 0.0, "خطأ: %s: %s" % (type(e).__name__, str(e)[:120])
        finally:
            os.chdir(cwd)
            shutil.rmtree(tmp, ignore_errors=True)
        out[name] = {"score": round(float(sc), 3), "note": note, "sec": round(time.time() - ts, 1)}
    core_t = {k: v for k, v in out.items() if k not in LIMITS}
    total = round(100 * sum(v["score"] for v in core_t.values()) / max(1, len(core_t)), 1)
    return {"version": ver, "total": total, "tests": out, "limits": [k for k in out if k in LIMITS], "sec": round(time.time() - t0, 1), "ts": time.time()}


def record(core, out):
    h = core.st.kv_get("bench2_history", []) or []
    h.append({"ts": out.get("ts"), "version": out.get("version"), "score": {"total": out.get("total")}, "tests": out.get("tests")})
    core.st.kv_set("bench2_history", h[-100:])
    core.st.log("bench", "🧪 مقياس القدرات Z-CAP %s = %.1f" % (out.get("version"), out.get("total") or 0), agent="evaluator")


def run_subprocess(target=None, timeout=1800):
    kw = {"creationflags": 0x08000000 | 0x00004000} if os.name == "nt" else {"preexec_fn": lambda: os.nice(10)}
    args = [sys.executable, os.path.abspath(__file__), "--json"] + (["--target", target] if target else [])
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, **kw)
    return json.loads(p.stdout.strip().splitlines()[-1])


if __name__ == "__main__":
    a = sys.argv[1:]
    tgt = a[a.index("--target") + 1] if "--target" in a else None
    only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    sys.path = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]
    o = run(tgt, only)
    if "--json" in a:
        print(json.dumps(o, ensure_ascii=False))
    else:
        print("Z-CAP %s = %.1f (%.0fث)" % (o["version"], o["total"], o["sec"]))
        for k, v in o["tests"].items():
            print("  %-24s %5.0f%%  %s%s" % (k, 100 * v["score"], v["note"], "  [حدود — خارج المجموع]" if k in LIMITS else ""))
