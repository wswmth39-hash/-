# -*- coding: utf-8 -*-
"""اختبارات ZINTCHI INTELLIGENCE LAB (5.5): مقياس الذكاء المستقل + المكافأة من الصمود.
تشغيل:  python -m zintchi_ai.tests_lab"""
import os
import random
import shutil
import tempfile
import time

from . import bench, codevo, learning, tg
from .core import Core
from .tests import FakeHost
from .skills import synth_bars

STREAK = {"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}
Z_ALL = {"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "zscore", "p": {"n": 20}, "op": "<", "th": -1.5}]}
Z_LOW = {"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "zscore", "p": {"n": 20}, "op": "<", "th": -1.5},
                                                    {"f": "atr_rank", "p": {"n": 100}, "op": "<", "th": 0.4}]}


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_lab_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (المختبر): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


def _run(check):
    c = Core(host=None, path="lab.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False)
    sk = c.skills
    # ---------- 1) العوالم: الحقيقة المزروعة صحيحة ----------
    w = bench.world("null", 3000, 1)
    check(len(w) == 3000 and all(b[2] >= max(b[1], b[4]) - 1e-12 and b[3] <= min(b[1], b[4]) + 1e-12 for b in w) and w[1][0] - w[0][0] == 5,
          "العوالم: شموع 5 ثواني سليمة (أعلى/أدنى صحيحين)")
    check(bench.world("simple", 2000, 4) == bench.world("simple", 2000, 4), "العالم نفسه بنفس البذرة (القياس يتكرر)")
    n_ok, ev_n, _ = bench.truth(STREAK, "null", sk, 3, 80_000)
    s_ok, ev_s, n_s = bench.truth(STREAK, "simple", sk, 3, 80_000)
    check(not n_ok and ev_n < 0 and s_ok and ev_s > bench.TP_EV, "الحكم المستقل: نفس الاستراتيجية خاسرة بالعالم العشوائي (%+.3f) ورابحة بالمزروع (%+.3f)" % (
        ev_n, ev_s))
    _, ev_all, _ = bench.truth(Z_ALL, "regime", sk, 3, 80_000)
    r_ok, ev_low, _ = bench.truth(Z_LOW, "regime", sk, 3, 80_000)
    check(ev_all < 0 < ev_low, "عالم نظام السوق: بدون شرط النظام خاسرة (%+.3f)، ومع شرط التقلب المنخفض رابحة (%+.3f)" % (ev_all, ev_low))
    d_ok, ev_d, _ = bench.truth(STREAK, "decay", sk, 3, 80_000)
    check(not d_ok and ev_d < 0, "الأفضلية المختفية: بمستقبل العالم ما لها وجود (أي اعتماد = كاذب)")

    # ---------- 2) الحساب ----------
    fake = [{"world": "null", "tp": 0, "fp": 1, "first_tp": None, "promising": 2, "prom_tp": 0, "found": [{"ev_holdout": 0.1, "ev_true": -0.07}]},
            {"world": "simple", "tp": 2, "fp": 0, "first_tp": 30, "promising": 6, "prom_tp": 5, "found": [{"ev_holdout": 0.12, "ev_true": 0.1}]},
            {"world": "regime", "tp": 0, "fp": 0, "first_tp": None, "promising": 2, "prom_tp": 1, "found": []},
            {"world": "decay", "tp": 0, "fp": 0, "first_tp": None, "promising": 0, "prom_tp": 0, "found": []}]
    sc = bench.score(fake, 120)
    check(sc["power"] == 0.5 and abs(sc["fdr"] - 1 / 3) < 1e-3 and sc["null_fp"] == 1 and abs(sc["search_quality"] - 6 / 12) < 1e-3
          and abs(sc["ziq"] - round(40 * 0.5 + 25 * (2 / 3) + 15 * (0.75 / 2) + 20 * 0.5, 1)) < 0.11, "Z-IQ: قوة، اكتشاف كاذب، كفاءة، جودة بحث")
    check(bench.score([dict(f, tp=0, fp=0, prom_tp=0, promising=0, found=[]) for f in fake], 120)["ziq"] == 25.0,
          "نظام ما يكتشف شي ياخذ 25 بس (ما يكسب بالسكوت)")

    # ---------- 3) تشغيل حقيقي مصغّر (مسار النظام كامل بقاعدة منفصلة) ----------
    t0 = time.time()
    r1 = bench.run_world("null", 2, 6, n_bars=40_000, assets=1)
    r2 = bench.run_world("null", 2, 6, n_bars=40_000, assets=1)
    check(r1["tested"] >= 6 and r1["fp"] == 0 and r1["validated"] == 0, "المسار الحقيقي اشتغل على عالم عشوائي: %d فكرة، ولا اعتماد كاذب" % r1["tested"])
    check((r1["tested"], r1["promising"], r1["statuses"]) == (r2["tested"], r2["promising"], r2["statuses"]),
          "القياس يتكرر بنفس النتيجة بنفس البذرة (مقارنة عادلة بين نسختين) — %.0fث" % (time.time() - t0))
    check(os.path.exists("lab.db") and not any(f.endswith(".db") and f != "lab.db" for f in os.listdir(".")), "القياس ما يكتب بمجلد النظام")

    # ---------- 4) التسجيل، والجدولة الذاتية، وتيليجرام ----------
    out = {"score": bench.score(fake, 120), "worlds": [dict(f, seed=1, tested=120, validated=f["tp"] + f["fp"]) for f in fake], "budget": 120,
           "seeds": [1], "code": bench.code_hash(), "ts": time.time(), "sec": 300.0}
    got = c.agent("evaluator").bench({"seed": 7, "_runner": lambda seeds, budget, cfg: dict(out, seeds=list(seeds))})
    check(got["seed"] == 7 and bench.history(c)[-1]["score"]["ziq"] == out["score"]["ziq"] and
          c.st.one("SELECT 1 FROM activity WHERE kind='bench'"), "المقيّم يسجّل القياس بسجل دائم (للإضافة بس)")
    sub = bench.run_subprocess(seeds=(5,), budget=3, cfg={"explore": 0.3, "reward_mode": "survival"}, timeout=600, n_bars=30_000)
    check(sub["score"]["ziq"] >= 0 and len(sub["worlds"]) == 4 and sub["code"] == bench.code_hash(),
          "القياس بعملية منفصلة (ما يلمس البوت وهو شغّال) يرجع نتيجة كاملة")
    c.st.kv_set("plan_last", {})
    c.submit("plan", {}, 9, "test", key="plan:lab1")
    c.run_until_idle(5)
    check(not c.st.one("SELECT 1 FROM tasks WHERE kind='bench'"), "أول قياس ما يصير فورًا (بعد 12 ساعة تشغيل)")
    last = c.st.kv_get("plan_last") or {}
    last["bench"] = c.clock() - 90000
    c.st.kv_set("plan_last", last)
    c.submit("plan", {}, 9, "test", key="plan:lab2")
    c.step()
    row = c.st.one("SELECT heavy, agent FROM tasks WHERE kind='bench'")
    check(row and row[0] == 1 and row[1] == "evaluator", "القائد يجدول القياس بنفسه مرة باليوم (مهمة ثقيلة — لما الجهاز فاضي)")
    c.st.exec("DELETE FROM tasks WHERE kind='bench'")
    text, _, _ = tg.screen(c, FakeHost(synth_bars(300)), "ai:iq", {"uid": "1", "admin": True, "ai_trade": False})
    check("Z-IQ" in text and "جودة البحث" in text and "مشروطة بنظام السوق" in text, "صفحة 🧪 مقياس الذكاء بتيليجرام")
    check("zintchi_ai/bench.py" in codevo.GUARDIAN, "المقياس تحت حماية الحارس (التطوير الذاتي ما يعدّله)")

    # ---------- 5) المرحلة 2: المكافأة من الصمود ----------
    R = learning.reward
    check(R("promising", 0.1) == 1.0 and R("rejected", 0.01) == 0.3 and R("validated", 0.1, "holdout") == 1.0, "وضع 5.4 كما هو")
    check(R("promising", 0.1, "search", "survival") == 0.35 and R("validated", 0.1, "holdout", "survival") == 1.0
          and R("rejected", 0.05, "holdout", "survival") == 0.6 and R("rejected", -0.02, "holdout", "survival") == 0.0,
          "الصمود: عدّي البحث = إشارة ضعيفة، والحكم من العينة المحجوزة (اللي عدّى البحث وطاح = صفر)")
    c.set_cfg(dict(c.cfg, reward_mode="survival"))
    A0 = dict(c.learn.arms())
    c.learn.learn(STREAK, "promising", 0.2, ["candles"], "search")
    a, b = c.learn.arms()["f:streak"]
    pa, pb = A0.get("f:streak", learning.PRIOR)
    check(abs((a - learning.PRIOR[0] - learning.DECAY * (pa - learning.PRIOR[0])) - 0.35) < 1e-3, "التعلّم يستخدم وضع المكافأة من الإعدادات")
    rng = random.Random(1)
    check(isinstance(c.learn.pick_dir(rng), str), "سحب Thompson يكمل شغله")


if __name__ == "__main__":
    import sys
    t = time.time()
    n = run(verbose="-q" not in sys.argv)
    print("✅ اختبارات ZINTCHI INTELLIGENCE LAB: %d نجحت (%.0fث)" % (n, time.time() - t))
