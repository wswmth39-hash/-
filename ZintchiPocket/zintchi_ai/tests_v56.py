# -*- coding: utf-8 -*-
"""اختبارات ZintchiBot 5.6: نموذج العالم، الاكتشاف المشروط، عائلة الاختبارات المتعددة، مصفوفة التطور، تقييم التعلّم،
منظومة المهارات، الجدولة المتعلّمة، تيليجرام، والاستمرار بعد إعادة التشغيل.
تشغيل:  python -m zintchi_ai.tests_v56"""
import os
import shutil
import tempfile
import time

from . import bench, codevo, lab, tg, world_model as W
from .core import Core
from .skills import synth_bars
from .tests import FakeHost

Z_ALL = {"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "zscore", "p": {"n": 20}, "op": "<", "th": -1.5}]}
STREAK = {"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}
ZDUP = ("def feature(t, o, h, l, c):\n    m = sma(c, 20)\n    sd = stdev(c, 20)\n"
        "    return [None if m[i] is None or not sd[i] else (c[i] - m[i]) / sd[i] for i in range(len(c))]\n")


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_v56_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (5.6): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


def _core(path="v56.db"):
    return Core(host=None, path=path, online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False)


def _run(check):
    c = _core()
    sk = c.skills
    reg = [lab.Dataset("csv:R%d" % k, "R%d" % k, "csv", bench.world("regime", 150_000, 40 + k), 0.85) for k in range(2)]

    # ---------- 1) الاكتشاف المشروط ----------
    res = lab.evaluate(Z_ALL, reg, sk, stage="search")
    cx = {(x["cond"]["f"], x["cond"]["op"]): x for x in res["contexts"]}
    check(len(res["contexts"]) == len(lab.CTX) and all(x["n"] > 0 for x in res["contexts"]),
          "المختبر يقسّم صفقات كل استراتيجية حسب سياق السوق (%d سياقات)" % len(res["contexts"]))
    check(cx[("atr_rank", "<")]["ev"] > res["ev"] and cx[("atr_rank", "<")]["ev"] > cx[("atr_rank", ">")]["ev"],
          "بعالم نظام السوق: الاستراتيجية الخاسرة إجمالًا (EV %+.3f) أفضل بالتقلب المنخفض (%+.3f) منها بالعالي (%+.3f)" % (
              res["ev"], cx[("atr_rank", "<")]["ev"], cx[("atr_rank", ">")]["ev"]))
    fake = {"ev": -0.04, "contexts": [{"cond": {"f": "atr_rank", "p": {"n": 100}, "op": "<", "th": 0.4}, "n": 300, "ev": 0.08, "fold_pos": 1.0},
                                      {"cond": {"f": "eff_ratio", "p": {"n": 20}, "op": ">", "th": 0.5}, "n": 40, "ev": 0.3, "fold_pos": 1.0}]}
    # ---------- 5.7) ضبط التكرار من فترة التعدين بس ----------
    rare = {"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "zscore", "p": {"n": 20}, "op": "<", "th": -2.9}]}
    sp, inf = lab.fit_frequency(rare, reg, sk, 120, {f["id"]: f for f in c.feats()})
    check(inf and inf["after"] > inf["before"] and sp["conds"][0]["th"] > -2.9 and rare["conds"][0]["th"] == -2.9,
          "فكرة نادرة (Z<-2.9: %d صفقة متوقعة) ← عتبتها ترتخي من fold0 (%.2f: %d صفقة) — الأصل ما يتغيّر" % (
              inf["before"], sp["conds"][0]["th"], inf["after"]))
    sp2, inf2 = lab.fit_frequency(Z_ALL, reg, sk, 120)
    check(inf2 is None and sp2 is Z_ALL, "فكرة صفقاتها كافية ما تنلمس")
    n_hold = sum(len(lab.run_trades(sp, d, sk, d.period("holdout"))) for d in reg)
    check(all(ch["rate"] < 0.5 for ch in inf["changes"]) and n_hold > 0, "الضبط ما يرخي شرط فوق 50% مرور، وما يلمس البحث أو العينة المحجوزة")
    child, best = lab.conditional_child(Z_ALL, fake)
    check(child and child["conds"][-1]["f"] == "atr_rank" and len(child["conds"]) == 2 and best["n"] == 300,
          "الابن المشروط ياخذ السياق الرابح بعينة كافية (ويتجاهل السياق بعينة صغيرة حتى لو رقمه أعلى)")
    check(lab.conditional_child(Z_ALL, dict(fake, contexts=[dict(fake["contexts"][0], fold_pos=0.67)]))[0] is None
          and lab.conditional_child(Z_ALL, dict(fake, ev=0.05))[0] is None,
          "ما فيه ابن لو السياق مو ثابت عبر الفترات أو ما يتفوق بوضوح على الكل")
    sid = c.strat_add(Z_ALL, "generated", "creator")
    stat = c.agent("stats")
    cid = stat.conditional(c, c.strat(sid), fake)
    kid = c.strat(cid)
    check(kid["origin"] == "conditional" and kid["parent"] == sid and c.st.one("SELECT 1 FROM tasks WHERE kind='critique' AND key=?", ("critique:%d" % cid,))
          and c.st.one("SELECT 1 FROM activity WHERE kind='discovery'"),
          "الإحصائي يحوّل السياق الرابح لفرضية جديدة تمر بكل الاختبارات من البداية (الناقد أولًا)")
    check(stat.conditional(c, kid, fake) is None or lab.conditional_child(kid["spec"], fake)[0] is None,
          "ما فيه تكرار: نفس شرط السياق ما ينضاف مرتين")

    # ---------- 2) عائلة الاختبارات المتعددة ----------
    wa = {"csv:A": [100, 200]}
    check(lab.family_size(wa, [{"csv:A": [150, 250]}, {"csv:A": [300, 400]}, {"csv:B": [100, 200]}, None]) == 3,
          "تصحيح الاختبارات المتعددة يحسب بس الاختبارات على نفس البيانات (+ القديمة بدون نوافذ احتياطًا)")
    check(lab.family_size(wa, [wa] * 9) == 10, "البيانات نفسها ← نفس Bonferroni الصارم (10 اختبارات)")
    ho = lab.evaluate(STREAK, reg[:1], sk, stage="holdout")
    check(ho["windows"]["csv:R0"] == list(reg[0].period("holdout")), "كل اختبار يحفظ نافذة البيانات اللي استخدمها")

    # ---------- 3) نموذج العالم ----------
    m = W.evaluate_datasets(reg)
    check(m and m["n_test"] >= 100 and m["brier_model"] < m["brier_persist"] and m["brier_model"] < m["brier_clim"] and m["skill"] > 0,
          "نموذج العالم يتوقع حالة السوق على بيانات ما شافها أفضل من خطّي الأساس (Brier %.3f مقابل %.3f/%.3f)" % (
              m["brier_model"], m["brier_persist"], m["brier_clim"]))
    check(W.evaluate_datasets(reg) == m, "نموذج العالم حتمي (نفس البيانات = نفس النتيجة)")
    nul = [lab.Dataset("csv:N", "N", "csv", bench.world("null", 150_000, 7), 0.85)]
    mn = W.evaluate_datasets(nul)
    check(mn["vol_mae_ratio"] is not None and set(mn["now"]["N"]) >= {"state", "next", "stay"}, "توقع التقلب + الحالة الحالية والأرجح بعدها لكل أصل")
    for i, (dec, out) in enumerate([("take", "win")] * 15 + [("take", "loss")] * 10 + [("skip", "win")] * 8 + [("skip", "loss")] * 17):
        c.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, result, mode) VALUES (?,?,?,?,?,?,?)", (i, sid, "R0", "BUY", 60, out, "paper"))
        rid = c.st.val("SELECT MAX(id) FROM live_signals")
        c.st.exec("INSERT INTO debates (ts, strategy_id, sym, dir, signal_id, rounds, opinions, p_final, breakeven, decision, outcome) VALUES "
                  "(?,?,?,?,?,?,?,?,?,?,?)", (i, sid, "R0", "BUY", rid, 1, '[{"role":"final","regime":"%s"}]' % ("trend" if i % 2 else "range"),
                                              0.55, 0.54, dec, out))
    g = W.gate_value(c.st, 0.85)
    check(g["take"]["n"] == 25 and g["skip"]["n"] == 25 and g["take"]["ev"] > g["skip"]["ev"] and g["verdict"] == "adds",
          "محاكاة مضادة: الصفقات اللي رفضها النقاش كانت أسوأ (EV %+.2f مقابل %+.2f) ← النقاش يضيف قيمة" % (g["skip"]["ev"], g["take"]["ev"]))
    rr = W.regime_restriction(c.st, 0.85)
    check(rr and rr[0]["n"] == 50 and rr[0]["best"] and rr[0]["best"][0] in ("trend", "range"), "ماذا لو الاستراتيجية اشتغلت بس بأفضل حالة سوق؟")
    sim = [lab.Dataset("csv:S", "S", "csv", bench.world("simple", 150_000, 3), 0.85)]
    stz = W.stress(STREAK, sim, sk)
    check(len(stz["scenarios"]) == 9 and stz["robust"] and stz["scenarios"][2]["ev"] < stz["scenarios"][0]["ev"],
          "سيناريوهات الضغط (تأخير الدخول × عائد أقل): الأفضلية الحقيقية تصمد")
    c.extra = reg
    c.reload_datasets()
    c.strat_set(sid, status="validated")
    out = c.world.update()
    check(c.world.latest()["n_test"] == out["n_test"] and "stress" in c.strat(sid)["metrics"] and c.st.one("SELECT 1 FROM activity WHERE kind='world_model'"),
          "تحديث نموذج العالم ينحفظ (+ ضغط الاستراتيجيات المعتمدة + سجل)")

    # ---------- 4) مصفوفة التطور ----------
    from .matrix import Matrix
    base_cfg = dict(c.cfg)

    def runner(scores):
        it = iter(scores)
        return lambda seeds, budget, cfg, n_bars=None: {"score": next(it)}
    S = lambda z, fp=0, nfp=0: {"ziq": z, "fp": fp, "null_fp": nfp, "tp": 3, "power": 0.5, "fdr": 0.0}
    e1 = Matrix(c, runner([S(60), S(61), S(70, fp=1), S(66)])).run(seed=5, budget=10, k=2)
    check(e1["adopted"] and e1["adopted"]["change"] == e1["variants"][2]["change"] and c.cfg != base_cfg and not e1["variants"][1]["eligible"],
          "المصفوفة تتبنّى الأفضل اللي عدّى الشروط — والأعلى رقمًا بكاذب زيادة ما يتبنّى")
    r = Matrix(c).rollback(by="test")
    check(r["ok"] and c.cfg == base_cfg and c.st.kv_get("matrix_history")[-1]["adopted"]["rolled_back"], "الرجوع عن آخر تبنّي يرجّع الإعداد ويبقى بالسجل")
    e2 = Matrix(c, runner([S(60), S(61), S(61.5), S(59)])).run(seed=6, budget=10, k=2)
    check(e2["adopted"] is None and c.cfg == base_cfg and len(Matrix(c).history()) == 2, "تحسّن أقل من الهامش = ضوضاء ← الحالية تبقى")
    check(all(v["change"] for v in e2["variants"]) and len({v["change"] for v in e2["variants"]}) == len(e2["variants"]),
          "كل نسخة مرشّحة تغيّر شي واحد مختلف")
    got = c.agent("evaluator").matrix({"seed": 9, "_runner": runner([S(50), S(50), S(50), S(50)])})
    check(got["adopted"] is None and len(got["variants"]) >= 2, "المقيّم يشغّل المصفوفة كمهمة")

    # ---------- 5) تقييم التعلّم ----------
    t0 = time.time()
    tr = bench.transfer(((21, 22),), budget=4, worlds=("simple",), n_bars=40_000)
    check(tr["n"] == 1 and set(tr["rows"][0]) >= {"cold", "warm"} and tr["verdict"] in ("learns", "mixed", "storage"),
          "تقييم التعلّم الحقيقي يشتغل على المسار الكامل: بارد مقابل دافئ بنفس العالم (%.0fث)" % (time.time() - t0))
    w = bench.run_world("simple", 21, 3, n_bars=30_000, assets=1, warm={"bandit": {"f:streak": [9.0, 1.0]}, "learn": {}})
    check(w["arms"]["bandit"].get("f:streak", [0])[0] > 5, "الخبرة السابقة تنتقل فعلًا للعالم الجديد (توزيعات Thompson)")
    le = c.agent("evaluator").learn_eval({"_runner": lambda pairs, budget, cfg: dict(tr, ts=time.time())})
    check(le["verdict"] == tr["verdict"] and c.st.kv_get("learn_eval") and c.st.one("SELECT 1 FROM activity WHERE kind='learn_eval'"),
          "نتيجة تقييم التعلّم تنحفظ بسجل دائم")

    # ---------- 6) منظومة المهارات ----------
    red = sk.redundancy(synth_bars(3000))
    check(any({p["a"], p["b"]} == {"bb_pos", "zscore"} and p["r"] > 0.99 for p in red), "كشف المهارات المكررة: بولينجر و Z-Score نفس المعلومة")
    okc, _ = sk.create("zdup", "Z مكرر", "نسخة من Z-Score", ZDUP, "test", meta={"thr": (-3, 3), "family": "meanrev"})
    check(okc, "مهارة مولّدة جديدة تعدّت الفحص والبيئة المعزولة")
    pr = sk.prune(synth_bars(3000))
    check("zdup" in pr["merged"] and sk.get("zdup") is None and c.st.val("SELECT status FROM skills WHERE id='zdup'") == "merged"
          and sk.get("zscore") is not None, "المهارة المولّدة المكررة تندمج (ما تنحذف) والأساسية تبقى")
    sk.create("zdup2", "Z معدّل", "", ZDUP.replace("20", "30"), "test", meta={"thr": (-3, 3), "family": "meanrev"})
    c.st.exec("UPDATE skills SET perf=? WHERE id='zdup2'", ('{"n": 40, "useful": 0}',))
    pr2 = sk.prune(synth_bars(3000))
    check("zdup2" in pr2["retired"] or "zdup2" in pr2["merged"], "المهارة المستخدمة كثير بدون فائدة تتقاعد")

    # ---------- 7) الجدولة المتعلّمة + المهام الجديدة ----------
    now = time.time()
    for i in range(40):
        for org, prom in (("generated", i < 4), ("hypothesis", i < 12), ("mutation", False)):
            x = c.strat_add({"tf": 60, "h": 60 + i, "dir": "BUY", "conds": [{"f": "rsi", "p": {}, "op": "<", "th": 20 + i * 0.01 + {"generated": 0, "hypothesis": 0.003, "mutation": 0.006}[org]}]},
                            org, "creator")
            c.st.exec("INSERT INTO experiments (ts, strategy_id, stage, design, agent, status, verdict, sandbox) VALUES (?,?,?,?,?,?,?,?)",
                      (now, x, "search", "{}", "t", "done", "promising" if prom else "rejected", 0))
    Y = c.agent("master").yields()
    check(Y["research"] < 1.0 < Y["evolve"] and 0.5 <= Y["research"] and Y["evolve"] <= 2.0,
          "الجدولة تتعلّم: البحث المنتج يتكرر أكثر (×%s) والتطوير غير المنتج أقل (×%s)" % (Y["research"], Y["evolve"]))
    c.smoke = False
    c.st.kv_set("plan_last", {k: now - 10 ** 7 for k in ("world_model", "matrix", "learn_eval", "skill_maint", "bench")})
    c.st.exec("DELETE FROM tasks")
    c.submit("plan", {}, 9, "test", key="plan:v56")
    c.step()
    kinds = {r[0]: (r[1], r[2]) for r in c.st.rows("SELECT kind, agent, heavy FROM tasks WHERE status='queued'")}
    check(all(k in kinds for k in ("world_model", "matrix", "learn_eval", "skill_maint")) and kinds["matrix"] == ("evaluator", 1)
          and kinds["world_model"] == ("market", 1), "القائد يجدول الأنظمة الجديدة بنفسه (الثقيلة لما الجهاز فاضي)")
    check((c.st.kv_get("sched") or {}).get("ts"), "عائد المصادر ينحسب وينحفظ للعرض")

    # ---------- 8) تيليجرام ----------
    host = FakeHost(synth_bars(300))
    for page, need in (("ai:wm", "نموذج العالم"), ("ai:mx", "مصفوفة التطور"), ("ai:now", "الجدولة المتعلّمة"), ("ai:ec", "نموذج العالم")):
        text, kb, _ = tg.screen(c, host, page, {"uid": "1", "admin": True, "ai_trade": False})
        check(need in text + str(kb) and kb, "صفحة تيليجرام %s تعرض «%s»" % (page, need))
    text, _, toast = tg.screen(c, host, "ai:wr", {"uid": "1", "admin": True, "ai_trade": False})
    check("نموذج العالم" in toast and c.st.one("SELECT 1 FROM tasks WHERE key LIKE 'world_model:admin:%'"), "زر «شغّله الحين» يطلب مهمة")
    _, _, t2 = tg.screen(c, host, "ai:mxr", {"uid": "2", "admin": False, "ai_trade": False})
    check(t2 == "للمسؤول بس", "أزرار التطوير للمسؤول بس")

    # ---------- 9) الحارس + الاستمرار بعد إعادة التشغيل ----------
    check({"zintchi_ai/matrix.py", "zintchi_ai/tests_v56.py", "zintchi_ai/bench.py"} <= codevo.GUARDIAN,
          "آلية التحقق (المقياس + المصفوفة + الاختبارات) تحت الحارس — التطوير الذاتي ما يقدر يعدّل اللي يحكم عليه")
    _, why = codevo.CodeEvolution(c, root=os.getcwd()).validate({"file": "zintchi_ai/matrix.py", "old": "MARGIN = 2.0", "new": "MARGIN = 0.0"})
    check(why and "الحارس" in why, "التطوير الذاتي يحاول يخفف هامش المصفوفة ← مرفوض")
    q = c.st.val("SELECT COUNT(*) FROM tasks WHERE status='queued'")
    wm = c.world.latest()["n_test"]
    c.close()
    c2 = _core()
    check(c2.st.val("SELECT COUNT(*) FROM tasks WHERE status='queued'") == q and c2.world.latest()["n_test"] == wm
          and len(c2.st.kv_get("matrix_history")) == 3 and c2.st.kv_get("learn_eval"),
          "بعد إعادة التشغيل: المهام بالطابور ونموذج العالم والمصفوفة وتقييم التعلّم كلها باقية")
    c2.close()


if __name__ == "__main__":
    import sys
    t = time.time()
    n = run(verbose="-q" not in sys.argv)
    print("✅ اختبارات ZintchiBot 5.6: %d نجحت (%.0fث)" % (n, time.time() - t))
