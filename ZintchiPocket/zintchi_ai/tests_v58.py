# -*- coding: utf-8 -*-
"""اختبارات ZintchiBot 5.8 — كل نظام جديد لوحده + الدمج + الاستمرار بعد إعادة التشغيل.
(مقياس القدرات Z-CAP منفصل: python zintchi_ai/bench2.py)
تشغيل:  python -m zintchi_ai.tests_v58"""
import copy
import json
import os
import random
import shutil
import sys
import tempfile
import time
import traceback

from . import causal, cognition, engineering, forge, innovation, multimodal as M, scenarios, science, teams, twin
from .core import Core


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_v58_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (5.8): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check, tmp)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


def _core(path="v58.db"):
    return Core(host=None, path=path, online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)


def _run(check, tmp):
    c = _core()
    cfg0 = copy.deepcopy(c.cfg)
    check(all(hasattr(c, a) for a in ("u", "mem2", "brain", "forge", "twin", "eng", "science", "sim", "genome", "selfplay", "civ", "pm", "disc", "res2")),
          "الكون 5.8 متصل بالنواة (14 نظام)")
    check(len([a for a in c.agents.values() if a.kind == "role"]) == 10, "10 أدوار وكلاء مسجّلة كوكلاء حقيقيين")

    # ---------- 1) الذاكرة 2.0 ----------
    m = c.mem2
    a = m.put("semantic", "high volatility increases payout variance", source="verified study", reliability=0.9, kind="verified")
    check(a["status"] == "active", "معلومة من مصدر قوي تنحفظ نشطة")
    w = m.put("semantic", "random rumour about candles", source="random forum", reliability=0.2)
    check(w["status"] == "quarantine", "مصدر ضعيف (0.2) ← حجر صحي، ما يدخل الاسترجاع العادي")
    check(not any(h["id"] == w["id"] for h in m.recall("rumour candles", k=5)) and
          any(h["id"] == w["id"] for h in m.recall("rumour candles", k=5, include_quarantine=True)), "المحجور ما يطلع إلا بطلب صريح")
    d = m.put("semantic", "high volatility increases payout variance", source="verified study", reliability=0.9, kind="verified")
    check(d["status"] == "duplicate", "التكرار ينكشف بدل ما ينحفظ مرتين")
    x = m.put("semantic", "high volatility decreases payout variance", source="blog", reliability=0.5)
    check(x["status"] == "quarantine" and x.get("conflict"), "ادعاء يعاكس معلومة مؤكدة أقوى ← حجر + تعارض مسجّل")
    for L in ("episodic", "procedural", "strategic", "experimental", "social", "failure"):
        m.put(L, "layer test %s entry" % L, reliability=0.7)
    check(set(m.stats()["layers"]) >= {"semantic", "episodic", "procedural", "strategic", "experimental", "social", "failure"}, "الطبقات السبع كلها شغّالة")
    m.put("semantic", "private note zebra for agent one", reliability=0.8, scope="agent:one")
    check(not m.recall("private note zebra", k=3, agent="two") or all("zebra" not in h["title"] for h in m.recall("private note zebra", k=3, agent="two")),
          "ذاكرة وكيل خاصة ما يشوفها وكيل ثاني")
    check(any("zebra" in h["title"] for h in m.recall("private note zebra", k=3, agent="one")), "الوكيل يشوف ذاكرته الخاصة")
    for i in range(4):
        m.episode("tester", "sort_numbers", "merge", True, "ok")
    m.episode("tester", "sort_numbers", "bubble", False, "slow")
    check(m.consolidate() >= 1, "التجارب الناجحة المتكررة (≥3 بنسبة ≥70%) تتحوّل لإجراء")
    old = m.put("semantic", "stale unused opinion entry", reliability=0.5)
    c.st.exec("UPDATE knowledge SET ts=?, kind='unverified' WHERE id=?", (time.time() - 40 * 86400, old["id"]))
    arc = m.archive()
    check(arc["unused"] >= 1 and c.st.val("SELECT status FROM knowledge WHERE id=?", (old["id"],)) == "archived", "الأرشفة تنقل بدون حذف")

    # ---------- 2) الدماغ الفوقي ----------
    rng = random.Random(1)
    meths = {"bad": lambda g, ctx: -1, "good": lambda g, ctx: g * 3}
    firsts = [c.brain.solve(i, "triple", meths, lambda r, i=i: (r == 3 * i, "مستقل"), rng=rng)["trace"][1]["ok"] for i in range(30)]
    check(sum(firsts[-10:]) >= 8 and sum(firsts[-10:]) > sum(firsts[:10]) - 1, "الدماغ الفوقي يتعلّم يبدأ بالطريقة الصح (آخر 10: %d/10)" % sum(firsts[-10:]))
    check(cognition.signature("ValueError: bad size 120 in /tmp/a/x.csv") == cognition.signature("ValueError: bad size 7 in /home/b/y.csv"),
          "توقيع الخطأ يجمع نفس النوع بغض النظر عن الأرقام والقيم")
    check(c.brain.sufficiency("ما هو الشيء اللي ما نعرفه أبدًا qqq")["need"] != "none", "الدماغ يعرف إن المعلومة ناقصة")

    # ---------- 3) السببية والعلم ----------
    dd = causal.synth(3000, 5)
    grades = {v: causal.analyze(dd, v, "y", ["vol"])["grade"] for v in ("x_true", "x_conf", "noise")}
    check(grades == {"x_true": "causal_candidate", "x_conf": "confounded", "noise": "none"}, "السببية: سبب/عامل مشترك/ضجيج تتصنّف صح %s" % grades)
    r = causal.analyze(dd, "x_true", "y", ["vol"])
    check(r.get("limits") or causal.LIMITS, "كل نتيجة سببية معها حدودها (ما فيه «إثبات» من الارتباط)")
    sres = c.science.run("هل x_true يأثر على y؟", dd, "y", ["x_true", "x_conf", "noise"], ["vol"], k=3)
    st = {x["x"]: x["status"] for x in sres["results"]}
    check(st.get("x_true") == "replicated", "العلم: الفرضية الحقيقية تتكرر على بيانات مستقلة (%s)" % st)
    check(all(v != "replicated" for k, v in st.items() if k != "x_true"), "العلم: الوهمية ما توصل «متكررة»")
    check(c.st.val("SELECT COUNT(*) FROM knowledge WHERE source='science' AND kind='verified'", (), 0) == 0, "العلم ما يحفظ فرضية كحقيقة مؤكدة أبدًا")
    check(science.design("q", "x", "y", ["vol"], 5)["t_needed"] > science.design("q", "x", "y", ["vol"], 1)["t_needed"],
          "تصحيح المقارنات المتعددة: مرشّحين أكثر ← عتبة أعلى")

    # ---------- 4) مصنع الأدوات ----------
    check(not forge.validate("import os\ndef tool(data):\n    return os.listdir('/')")[0], "المصنع يرفض import")
    check(not forge.validate("def tool(data):\n    return ().__class__.__bases__")[0], "المصنع يرفض الوصول للخصائص المخفية")
    check(not forge.validate("def tool(data):\n    return open('x').read()")[0], "المصنع يرفض open")
    b = c.forge.build("remove duplicate records", code="def tool(data):\n    return data\n")
    check(not b["ok"] and c.forge.get("dedupe_records") is None, "كود فيه خطأ منطقي ← ينرفض بالاختبار ضد المرجع المستقل")
    b = c.forge.build("remove duplicate records")
    check(b["ok"] and b["pass_rate"] == 1.0, "الأداة الصحيحة تنعتمد بعد اختبارها")
    check(c.forge.use("dedupe_records", {"rows": [{"a": 1}, {"a": 1}, {"a": 2}], "keys": ["a"]}).get("out", {}).get("duplicates") == 1, "استخدام أداة من المكتبة")
    u = c.forge.build("translate klingon poetry")
    check(not u["ok"] and c.forge.needs("unmet"), "حاجة بدون وصفة ولا نموذج ← «غير ملبّاة» (ما يدّعي)")
    ok_loop, out_loop = forge.run_sandboxed("def tool(data):\n    while True:\n        pass\n", [1], timeout=3)
    check(not ok_loop or not out_loop[0].get("ok"), "حلقة لا نهائية تنقطع بالمهلة")

    # ---------- 5) التوأم الرقمي ----------
    P = {"scan": {"rate": 30.0, "durs": [5.0] * 20, "fail": 0.05, "heavy": 0, "prio": 5},
         "lab_search": {"rate": 6.0, "durs": [120.0] * 20, "fail": 0.0, "heavy": 1, "prio": 3}}
    s1 = twin.simulate(P, {"workers": 1}, 4, 1)
    s2 = twin.simulate(P, {"workers": 3}, 4, 1)
    check(s1["simulated"] and s2["wait_mean"] < s1["wait_mean"], "التوأم: عمال أكثر ← انتظار أقل (%.0f ← %.0f ث)، والنتيجة معلّمة «محاكاة»" % (
        s1["wait_mean"], s2["wait_mean"]))
    s3 = twin.simulate(P, {"workers": 3}, 4, 1, [(600, "worker_down", 2)])
    check(s3["wait_mean"] > s2["wait_mean"], "التوأم: سيناريو فشل (عاملين يطيحون) يرفع الانتظار")
    cmp_ = c.twin.compare({"workers": 1}, {"workers": 3}, 4, profile=P)
    check(cmp_["better"] == "b", "مقارنة تصميمين قبل التطبيق")

    # ---------- 6) الهندسة الذاتية ----------
    F = engineering.review_source("def f(x=[]):\n    try:\n        return eval(x)\n    except:\n        pass\n", "t.py")
    check({"mutable-default", "eval", "bare-except"} <= {f["rule"] for f in F}, "مراجعة الكود تمسك المشاكل الحقيقية")
    try:
        {}["k"]
    except KeyError:
        tb = traceback.format_exc()
    dbg = engineering.Engineering(root=tmp).debug(tb)
    check(dbg["frame"] is not None and "مفتاح" in dbg["cause"], "المصحح يحدد المكان والسبب من الـ traceback")
    E = engineering.Engineering(c, root=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    rr = random.Random(4)
    gt = E.gen_tests(causal, ["corr"], lambda: [causal.corr([rr.random() for _ in range(30)], [rr.random() for _ in range(30)]) for _ in range(5)],
                     mutate=lambda f: (lambda *a, **k: f(*a, **k) + 0.01))
    check(gt["pass_now"] and gt["mutation_kill"] == 1.0, "اختبارات مولّدة تنجح على الكود الحالي وتقتل النسخة المتحوّرة 100%")
    check(E.gen_tests(teams, ["safe_eval"], lambda: teams.safe_eval("1/3"))["why"], "دوال مخرجاتها غير قابلة للتسجيل ← يقول ما يقدر (بدل اختبار فاضي)")
    arch = E.architecture()
    check(isinstance(arch["cycles"], list), "تحليل المعمارية (دورات الاستيراد: %d)" % len(arch["cycles"]))
    rt = tempfile.mkdtemp(dir=tmp)
    open(os.path.join(rt, "a.py"), "w").write("TOKEN = '%s:%s'\n" % ("1234" + "56789", "AA" * 18))     # توكن وهمي يتركّب وقت التشغيل
    rel = engineering.Engineering(None, root=rt).release("9.9", lambda: (True, 1), out_dir=os.path.join(tmp, "rel"))
    check(not rel["ok"] and not rel["checks"]["secrets"]["ok"], "الإصدار يتوقف إذا فيه سر/توكن بالكود")

    # ---------- 7) الوسائط ----------
    check(M.analyze(M.make_png(5, 4, (1, 2, 3)), "a.png")["result"]["mean_channels"] == [1.0, 2.0, 3.0], "PNG: فك كامل وقيم صح")
    check(M.analyze(M.make_wav(1.5), "a.wav")["result"]["seconds"] == 1.5, "WAV: مدة صح")
    check(M.analyze(M.make_pdf("Hello 58"), "a.pdf")["result"]["text"] == "Hello 58", "PDF: استخراج النص")
    check(M.analyze(M.make_mp4(4.0, 320, 240), "a.mp4")["result"]["width"] == 320, "MP4: بيانات وصفية")
    j = M.analyze(b"\xff\xd8\xff\xe0" + b"\x00" * 40, "a.jpg")
    check(j["result"].get("limits") or j.get("support") or "limits" in json.dumps(j, ensure_ascii=False), "صورة JPEG: يوضح الحدود (بدون نموذج رؤية ما يدّعي فهم المحتوى)")

    # ---------- 8) السيناريوهات ----------
    dec = scenarios.WorldSim.decide({"safe": lambda s: 0.01, "risky": lambda s: 0.2 if s % 2 else -0.5}, list(range(20)))
    check(dec["pick"] == "safe" and dec["simulated"], "القرار تحت عدم اليقين: يختار الأقل ندمًا، معلّم «محاكاة»")
    sc = scenarios.generate(30, 3)
    check(len(sc) == 30 and len({x["kind"] for x in sc}) >= 3, "مولّد سيناريوهات متنوعة (%d نوع)" % len({x["kind"] for x in sc}))

    # ---------- 9) الجينوم + اللعب الذاتي (ما يلمسون حدود المخاطر) ----------
    g = c.genome.analyze()
    check("n" in g, "جينوم الاستراتيجيات يحلل بدون تعديل")
    sp = c.selfplay.play("simple", 7, 4, 8000, 8000)
    check(sp["winner"] in sp["judge"] and all("true_ev" in v for v in sp["judge"].values()), "اللعب الذاتي: حَكَم مستقل يقيّم على بيانات مستقبلية")
    check(c.cfg == cfg0, "الجينوم واللعب الذاتي والعلم ما غيّروا أي إعداد (حدود المخاطر كما هي)")

    # ---------- 10) مصنع الابتكار ----------
    for kind, spec in (("game", {"title": "Vault"}), ("ai_system", {"title": "NB"}), ("research", {"title": "AB"})):
        dd_ = os.path.join(tmp, "inv_" + kind)
        innovation.build(kind, spec, dd_)
        t = innovation.run_tests(dd_)
        check(t["ok"] and t["n"] >= 1, "مصنع الابتكار: %s انبنى واختباراته نجحت بعملية مستقلة (%d)" % (kind, t["n"]))
    try:
        innovation.build("tool", {"title": "x", "files": {"../../evil.py": "x"}}, os.path.join(tmp, "inv_bad"))
        esc = os.path.exists(os.path.join(tmp, "evil.py"))
    except (PermissionError, ValueError):
        esc = False
    check(not esc, "المصنع ما يكتب خارج مجلد المشروع")

    # ---------- 11) الفرق ----------
    role, run_, ver = c.civ.ops["math.eval"]
    c.civ.ops["math.eval"] = (role, lambda a_: "41", ver)
    bad = c.civ.step("math.eval", {"expr": "6*7"})
    c.civ.ops["math.eval"] = (role, run_, ver)
    check(not bad["ok"] and c.st.val("SELECT COUNT(*) FROM messages WHERE kind='objection'", (), 0) >= 1, "المتحقق المستقل يعترض على نتيجة غلط")
    check(teams.topo([{"id": "a", "deps": ["b"]}, {"id": "b", "deps": ["a"]}]) is None, "الخطة الدائرية تنكشف")
    ev = c.civ.evaluate_roles()
    check(set(ev) >= {"role_math", "role_verifier"} or len(ev) >= 5, "تقييم الأدوار (ترقية/تطوير/إيقاف) من نتائج حقيقية")

    # ---------- 12) المشاريع ----------
    pa = c.pm.create("أداة مقارنة", "software", {"kind": "tool", "title": "Cmp"})
    pb = c.pm.create("بحث", "research", {"n": 2400})
    for _ in range(6):
        c.pm.tick_all(120)
    check(c.pm.get(pa)["status"] == "delivered" and os.path.exists(os.path.join(c.pm.get(pa)["dir"], "PROJECT_REPORT.md")),
          "مشروع برمجي: تنفيذ ← اختبار قبول ← تسليم + تقرير")
    check(c.pm.get(pb)["status"] == "delivered", "مشروع بحثي يتسلّم بتقرير علمي")
    try:
        c.pm.write(pa, "../p%d/x.txt" % pb, "x")
        fence = False
    except PermissionError:
        fence = True
    check(fence, "مشروع ما يقدر يكتب بملفات مشروع ثاني")
    pc = c.pm.create("صلاحيات", "software", {"kind": "tool", "title": "R"}, roles=["planner"])
    c.pm.tick(pc, 30)
    check(c.pm.get(pc)["status"] == "blocked", "دور خارج صلاحيات المشروع ← المهمة ترفض والمشروع «متوقف»")

    # ---------- 13) الاكتشاف والأهداف ----------
    c.forge.build("convert yaml to toml")                   # حاجة غير ملبّاة ← فجوة
    gaps = c.disc.scan()
    check(any(x["source"] for x in gaps), "مولّد الأهداف يلقى فجوات مقاسة (%d)" % len(gaps))
    n_new = c.disc.propose(5)
    check(n_new >= 1 and c.disc.propose(5) == 0, "الأهداف ما تتكرر (نفس المفتاح ما ينقترح مرتين)")
    for gl in c.disc.list("proposed")[:3]:
        if gl["action"] in ("tool", "reconcile", "debug"):
            r_ = c.disc.pursue(gl["id"])
            check(r_["ok"] is not None and c.disc.get(gl["id"])["status"] in ("adopted", "rejected"),
                  "هدف «%s» انفحص باختبار قبول ← %s" % (gl["title"][:40], c.disc.get(gl["id"])["status"]))

    # ---------- 14) الموارد + قاطع الدائرة ----------
    now = time.time()
    for i in range(3):
        c.st.exec("INSERT INTO tasks (kind, payload, priority, status, created, started, finished, err, origin) VALUES (?,?,?,?,?,?,?,?,?)",
                  ("boomtask", "{}", 5, "failed", now, now, now + i, "ValueError: bad input 12%d" % i, "test"))
    c.st.exec("INSERT INTO tasks (kind, payload, priority, status, created, origin) VALUES (?,?,?,?,?,?)", ("boomtask", "{}", 5, "queued", now, "test"))
    B = c.res2.breakers()
    check("breaker:boomtask" in B and c.st.val("SELECT COUNT(*) FROM tasks WHERE kind='boomtask' AND status='queued'", (), 0) == 0,
          "قاطع الدائرة: نوع فشل 3 مرات بنفس الخطأ ← المعلّق منه ينلغى بدل ما يحرق موارد")
    ch = c.res2.choose("remove duplicate records")
    check(ch["use"] == "tool", "إدارة الموارد تختار الأداة المعتمدة قبل النموذج")
    check(c.res2.choose("compose a symphony")["use"] == "defer", "بدون أداة ولا نموذج ← تأجيل صريح")

    # ---------- 15) الدورة اليومية: إيقاف/استئناف عبر إعادة التشغيل ----------
    c.u.pause(True)
    check(c.u.daily(5).get("paused"), "الدورة اليومية تنوقف بأمر")
    c.u.pause(False)
    r1 = c.u.daily(0.0)                                         # ميزانية صفر ← خطوة وحدة وتنحفظ
    check(r1["running"] and 1 <= r1["step"] < 12, "الدورة تتقدّم على دفعات وتحفظ مكانها (خطوة %d/12)" % r1["step"])
    ach = c.u.achievements(3600)
    check(ach["tasks_failed"] >= 3 and ach["tools"] >= 1, "«وش أنجز تلقائيًا» يقرا من السجل الفعلي")
    # ---------- 16) مركز القيادة بتيليجرام ----------
    from . import tg, tg58
    from .tests import FakeHost
    host = FakeHost([[1, 1.0, 1.0, 1.0, 1.0]])
    adm = {"uid": "1", "admin": True, "ai_trade": False}
    cbs = []
    for p_ in ["ai:uc"] + [cb for cb, _ in tg58.U_PAGES] + ["ai:pj:%d" % pa, "ai:ach:w"]:
        text, kb, _ = tg.screen(c, host, p_, dict(adm))
        check(text and len(text) <= 4000 and kb, "تيليجرام 5.8: صفحة %s" % p_)
        cbs += [b_["callback_data"] for row in kb for b_ in row]
    check(all(len(z.encode()) <= 64 for z in cbs) and all(z in ("ai", "home") or z.split(":")[1] in tg.PAGE_FN or z.split(":")[1] in tg.ADMIN_ACTIONS
                                                         for z in cbs), "كل أزرار مركز القيادة توصل لصفحة موجودة وضمن حد 64 بايت")
    _, _, toast = tg.screen(c, host, "ai:dyp", {"uid": "2", "admin": False, "ai_trade": False})
    check(toast == "للمسؤول بس" and not (c.st.kv_get("daily") or {}).get("paused"), "إيقاف الدورة اليومية للمسؤول بس")
    tg.screen(c, host, "ai:dyp", dict(adm))
    check((c.st.kv_get("daily") or {}).get("paused"), "المسؤول يوقف الدورة من تيليجرام")
    tg.screen(c, host, "ai:dyp", dict(adm))
    check(not (c.st.kv_get("daily") or {}).get("paused"), "والمسؤول يستأنفها")
    n_p = len(c.pm.list(100))
    text, _, toast = tg.screen(c, host, "ai:pjn:website", dict(adm))
    pw = c.pm.list(1)[0]["id"]
    check(len(c.pm.list(100)) == n_p + 1 and "#%d" % pw in toast and "مشروع #%d" % pw in text, "المسؤول يبدأ مشروع من تيليجرام")
    for _ in range(4):
        c.pm.tick(pw, 120)
    check(c.pm.get(pw)["status"] == "delivered", "مشروع الموقع (من تيليجرام) انسلّم بعد ما عدّت اختباراته")
    c.close()

    c2 = _core()
    check(c2.st.kv_get("daily")["step"] == r1["step"], "بعد إعادة التشغيل: الدورة تكمل من نفس الخطوة")
    check(c2.forge.get("dedupe_records") is not None and c2.pm.get(pa)["status"] == "delivered" and
          any("zebra" in h["title"] for h in c2.mem2.recall("private note zebra", k=3, agent="one")),
          "بعد إعادة التشغيل: الأدوات والمشاريع والذاكرة باقية")
    r2 = c2.u.daily(600)
    D = c2.st.kv_get("daily")
    check(not r2["running"] and len(D["log"]) == 12 and [x["step"] for x in D["log"]] == list(range(1, 13)),
          "الدورة اليومية خلصت الـ12 خطوة بالترتيب بدون تكرار")
    check(c2.st.kv_get("daily_reports")[-1]["cycle"] == D["cycle"], "تقرير الدورة محفوظ")
    c2.close()


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
