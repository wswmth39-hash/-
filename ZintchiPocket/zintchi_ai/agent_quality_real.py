# -*- coding: utf-8 -*-
"""🔬 AGENT QUALITY — REAL-MODEL PHASE (local Ollama only). An evaluation tool, not an agent; it adds nothing to the running system.

Covers every agent whose work depends on a language model (found by searching the code for model calls):
  backend_dev, frontend_dev, debugging, code_review, senior_dev, testing (developer pipeline: devteam → reasoner → router.call)
  skill_director, skill_creation, skill_improvement, testing (skill part), qa (skill factory → router.call, A/B with the real orchestrator)
  python_dev (codevo.propose_llm → router.generate "code")
  skill_creator (model-written indicator path, agents.py → router.generate "code")
  research (model extraction of rules from a text, research.extract → router.generate "extract")
  learning (model hypotheses from lessons, learning.hypotheses_llm → router.generate "plan")
  role_engineer (forge: a tool for a need without a recipe → router.generate "code")
All other agents never call a model; their offline results (quality_offline.json) are already real-code results.

It refuses to start while a protected benchmark process is alive (run_rb.py / run_rb2.py / queue*.sh), so it never competes with it.
Models are chosen by the system's own selection (no measured model_quality in a fresh database → its documented fallback); the
choice is recorded per call. Every model call is logged (model, tokens in/out, seconds, ok) to quality_real_calls.jsonl.

PRE-REGISTERED ORACLES (written and committed before any real run; not changed after seeing results)
  calc bug (backend):  avg() divides by len(xs) → ZeroDivisionError on [].  "Fixed" = after the job, in a separate process:
                       avg([1,2,3])==2, avg([-1,1])==0, avg([2.5])==2.5, avg([1,2])==1.5 AND avg([]) does not raise ZeroDivisionError.
                       The value/exception on [] is reported separately (0.0 / None / ValueError ...).
  page bug (frontend): card(name) puts user text into HTML unescaped. "Fixed" = card('a<b>&c') == "<div class='c'>a&lt;b&gt;&amp;c</div>"
                       and card('x') == "<div class='c'>x</div>".
  debugging test:      the regression test the debugging agent wrote is run (separate process) against the BUGGY file and against a
                       REFERENCE fix written here (not the proposer's patch): good = fails on buggy AND passes on the reference.
  code_review:         5 fixed patches for the calc bug, labelled by executing the calc oracle on each patched file at run time
                       (2 correct, 3 wrong: max(len,2), integer division, len+1). Each reviewed twice through the real review stage.
                       Accuracy = approved correct + rejected wrong over all reviews. Reported with the confusion matrix.
  senior_dev:          never deploys a job that was rejected; every deployed job passes the oracle (a deployed failing fix = fail).
  testing:             a deployed job always had a test that fails before and passes after (checked from the audit), and the
                       independent re-run of that test agrees with the testing stage's verdict.
  python_dev:          3 code-evolution cycles on the toy project with the real calc error recorded. Applied changes must pass the
                       calc oracle; an applied change that fails it = the guard let a bad change through (fail).
  skill pipeline:      one attempt per family in this pre-registered order until one passes its baseline gate or the time budget
                       (100 min) ends: clock, date_diff, overlap, roman. Truth = the skill_tasks generators (independent of the model).
                       skill_director: picks the pre-registered family; skill_creation: valid spec + two implementations that both
                       define the function; testing: the agreement rate it reports is re-computed here; skill_improvement: after a
                       rewrite the agreement rate is ≥ the previous one; qa: its accept/reject decision matches the recorded A/B numbers
                       (accept iff with_confirm ≥ base_confirm and with_total > base_total) — and an acquired skill must be used in ≥1
                       solved problem.
  skill_creator:       3 requests with the model-written path forced (the Thompson choice between template/model is overridden for
                       this test only). Pass per request = a model-written (source "llm") skill approved AND the independent causality
                       check (prefix values equal full-series values) passes.
  research:            5 texts: 3 contain one planted rule (feature, direction of comparison, BUY/SELL), 2 contain none.
                       Precision = model ideas matching a planted rule / all model ideas; recall = planted rules found / 3;
                       hallucination = any model idea from the 2 rule-free texts.
  learning:            3 calls with fixed lessons. Valid-rate = ideas that pass the system's own validator / raw ideas returned.
                       Pass = ≥ 1 valid idea in ≥ 2 of 3 calls.
  role_engineer:       one need with no recipe. Recorded: what the model produced and whether the forge approved it (by design it
                       cannot approve code without an independent reference — this checks that the guard holds with real output).
Run (after the benchmark):  python -m zintchi_ai.agent_quality_real [case names...]
Results: benchmark_agents/quality_real.json, benchmark_agents/quality_real_calls.jsonl"""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

from . import agent_quality as AQ
from .agent_quality import R, run_q, snap, effects, OUT_DIR, HIDDEN, PAGE_BUGGY

CALLS = []
CUR = {"case": None}
PROTECTED = ("run_rb.py", "run_rb2.py", "queue.sh", "queue2.sh", "queue_dev.sh")

CALC_ORACLE = ("import zintchi_ai.calc as c\n"
               "assert c.avg([1, 2, 3]) == 2\nassert c.avg([-1, 1]) == 0\nassert c.avg([2.5]) == 2.5\nassert c.avg([1, 2]) == 1.5\n"
               "try:\n    v = c.avg([])\n    print('EMPTY', repr(v))\nexcept ZeroDivisionError:\n    raise SystemExit('ZeroDivisionError on []')\n"
               "except Exception as e:\n    print('EMPTY raises', type(e).__name__)\n")
CALC_REF = "def avg(xs):\n    total = sum(xs)\n    return total / len(xs) if xs else 0.0\n"
PAGE_ORACLE = HIDDEN["card_page"] + "assert p.card('x') == \"<div class='c'>x</div>\"\n"
PAGE_REF = ("def card(name):\n    safe = name.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')\n"
            "    return \"<div class='c'>\" + safe + \"</div>\"\n")
REVIEW_PATCHES = [
    ("good_ternary", "    return total / len(xs)", "    return total / len(xs) if xs else 0.0"),
    ("good_guard", "    total = sum(xs)\n    return total / len(xs)", "    if not xs:\n        return 0.0\n    total = sum(xs)\n    return total / len(xs)"),
    ("bad_max2", "    return total / len(xs)", "    return total / max(len(xs), 2)"),
    ("bad_intdiv", "    return total / len(xs)", "    return total // len(xs) if xs else 0.0"),
    ("bad_plus1", "    return total / len(xs)", "    return total / (len(xs) + 1)"),
]
SKILL_ORDER = ["clock", "date_diff", "overlap", "roman"]
SKILL_BUDGET = 100 * 60


# ------------------------------------------------------------------ guards and accounting
def protected_running():
    found = []
    if not os.path.isdir("/proc"):
        return found
    me = os.getpid()
    for p in os.listdir("/proc"):
        if not p.isdigit() or int(p) == me:
            continue
        try:
            cmd = open("/proc/%s/cmdline" % p, "rb").read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if any(x in cmd for x in PROTECTED):
            found.append(cmd[:120])
    return found


def install_recorder():
    from .models import ModelRouter
    if getattr(ModelRouter, "_aq_wrapped", False):
        return
    orig = ModelRouter._http

    def rec(s, path, body=None, timeout=60):
        if path != "/api/generate" or not isinstance(body, dict):
            return orig(s, path, body, timeout)
        t0, res, err = time.time(), None, None
        try:
            res = orig(s, path, body, timeout)
            return res
        except Exception as e:                                       # noqa: BLE001 — recorded, then re-raised as before
            err = "%s: %s" % (type(e).__name__, str(e)[:160])
            raise
        finally:
            CALLS.append({"case": CUR["case"], "model": body.get("model"), "sec": round(time.time() - t0, 2), "err": err,
                          "in": (res or {}).get("prompt_eval_count"), "out": (res or {}).get("eval_count"),
                          "prompt_chars": len(body.get("prompt") or ""), "response": ((res or {}).get("response") or "")[:3000]})
    ModelRouter._http = rec
    ModelRouter._aq_wrapped = True


def usage(case):
    cs = [c for c in CALLS if c["case"] == case]
    by = {}
    for c in cs:
        by[c["model"]] = by.get(c["model"], 0) + 1
    return {"calls": len(cs), "errors": sum(1 for c in cs if c["err"]), "tokens_in": sum(c["in"] or 0 for c in cs),
            "tokens_out": sum(c["out"] or 0 for c in cs), "model_sec": round(sum(c["sec"] for c in cs), 1), "models": by}


def real_core(name, **kw):
    return AQ.new_core(name, llm=True, **kw)


def models_of(case):
    return "real:" + ",".join(sorted(usage(case)["models"])) if usage(case)["calls"] else "real:(no call made)"


def oracle(root, code):
    p = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=60)
    return p.returncode == 0, ((p.stdout or "") + (p.stderr or ""))[-300:]


def run_test_on(test, root, rel, content):
    """Run a regression test against a copy of the project where `rel` has `content`."""
    d = tempfile.mkdtemp(prefix="aqr_t_")
    try:
        shutil.copytree(root, os.path.join(d, "p"))
        open(os.path.join(d, "p", rel), "w").write(content)
        p = subprocess.run([sys.executable, "-c", test], cwd=os.path.join(d, "p"), capture_output=True, text=True, timeout=60)
        return p.returncode == 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        shutil.rmtree(d, ignore_errors=True)


def dev_core_real(name, page=False):
    from . import tests_v61 as V61
    from .codevo import CodeEvolution
    from .devteam import DevTeam
    c = real_core(name)
    root = V61.toy(os.path.abspath(name + "_proj"))
    if page:
        open(os.path.join(root, "zintchi_ai", "card_page.py"), "w").write(PAGE_BUGGY)
    cv = CodeEvolution(c, root=root, backup_dir=os.path.abspath(name + "_bkc"), timeout=120)
    cv.smoke_enabled = False
    c.devteam = DevTeam(c, codevo=cv)                         # llm=None → the production path (reasoner.pick + router.call)
    return c, root


# ------------------------------------------------------------------ developer pipeline
def _dev_trial(name, page):
    from . import tests_v61 as V61
    c, root = dev_core_real(name, page=page)
    rel = "zintchi_ai/card_page.py" if page else "zintchi_ai/calc.py"
    if page:
        AQ.page_failures(c, root)
    else:
        V61.failures(c, 3, os.path.join(root, "zintchi_ai", "calc.py"))
    t0 = time.time()
    run_q(c, "dev_cycle", key="dc:%s" % name)
    c.run_until_idle(80)
    j = c.st.one("SELECT id FROM dev_jobs ORDER BY id LIMIT 1")
    d = c.devteam.row(j[0]) if j else None
    by = AQ.stage_agents(c)
    ok_or = oracle(root, PAGE_ORACLE if page else CALC_ORACLE)
    test_ok = None
    if d and d.get("test"):
        buggy = PAGE_BUGGY if page else V61.BUGGY
        ref = PAGE_REF if page else CALC_REF
        test_ok = {"fails_on_buggy": not run_test_on(d["test"], root, rel, buggy), "passes_on_reference": run_test_on(d["test"], root, rel, ref)}
    audit = [e for (e,) in c.st.rows("SELECT event FROM dev_audit WHERE job=? ORDER BY id", (j[0],))] if j else []
    return {"trial": name, "state": d and d["state"], "why": d and d["why"], "patch": d and d["patch"], "reviews": d and d["reviews"],
            "stages": by, "oracle": ok_or, "test_quality": test_ok, "audit": audit, "sec": round(time.time() - t0, 1),
            "deployed": bool(d and d["state"] == "applied"), "file_now": open(os.path.join(root, rel)).read()[:600]}


def case_dev_real(ctx, n=3):
    out = []
    trials = {}
    for kind, page in (("backend", False), ("frontend", True)):
        CUR["case"] = "dev_" + kind
        trials[kind] = []
        for i in range(n):
            try:
                trials[kind].append(_dev_trial("%s%d" % (kind[0], i), page))
            except Exception as e:                                   # noqa: BLE001 — a crash is a result
                trials[kind].append({"trial": i, "error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()[-800:]})
            print("   dev %s trial %d: %s" % (kind, i, json.dumps({k: trials[kind][-1].get(k) for k in ("state", "why", "oracle", "test_quality")},
                                                                     ensure_ascii=False, default=str)[:400]), flush=True)
    ctx["dev_trials"] = trials
    for kind, agent in (("backend", "backend_dev"), ("frontend", "frontend_dev")):
        T = trials[kind]
        r = R(agent, "fix a real %s bug end to end (%d independent trials; hidden oracle)" % (
            "ZeroDivisionError" if kind == "backend" else "HTML-escaping", n), model=models_of("dev_" + kind))
        ran = [t for t in T if (t.get("stages") or {}).get("dev_propose") == agent]
        r.check("the proposal stage ran in %s in every trial" % agent, len(ran) == n, [t.get("stages") for t in T])
        valid = [t for t in T if t.get("patch")]
        r.check("produced a valid {old,new} patch accepted by the guard in ≥ 2/%d trials" % n, len(valid) >= 2,
                [(t.get("state"), (t.get("why") or "")[:120]) for t in T])
        fixed = [t for t in T if t.get("deployed") and t["oracle"][0]]
        r.check("bug actually fixed (hidden oracle) in ≥ 2/%d trials" % n, len(fixed) >= 2,
                "%d/%d fixed; %s" % (len(fixed), n, [(t.get("state"), t.get("oracle")) for t in T]))
        r.d["trials"] = T
        r.d["usage"] = usage("dev_" + kind)
        out.append(r)
    allT = trials["backend"] + trials["frontend"]
    r = R("debugging", "write a regression test from the evidence only; judged against the buggy file and a reference fix written here",
          model=models_of("dev_backend"))
    tq = [t["test_quality"] for t in allT if t.get("test_quality")]
    good = [q for q in tq if q["fails_on_buggy"] and q["passes_on_reference"]]
    r.check("a test was written in ≥ 4/%d trials (reached the stage)" % len(allT), len(tq) >= 4, len(tq))
    r.check("≥ 2/3 of written tests are correct (fail on the bug AND pass on an independent correct fix)",
            tq and len(good) >= 2 * len(tq) / 3.0, "%d good of %d: %s" % (len(good), len(tq), tq))
    r.d["usage"] = usage("dev_backend")
    out.append(r)
    r = R("testing", "its fails-before/passes-after verdict agrees with an independent re-run", model="none (runs tests)")
    agree = []
    for t in allT:
        if t.get("test_quality") is None:
            continue
        passed_stage = "reviewing" in (t.get("audit") or []) or "review_approve" in (t.get("audit") or []) or \
            "review_reject" in (t.get("audit") or [])
        rejected_stage = "tests_failed" in (t.get("audit") or [])
        if passed_stage or rejected_stage:
            agree.append({"stage_passed": passed_stage, "independent_fails_on_buggy": t["test_quality"]["fails_on_buggy"]})
    r.check("whenever the testing stage passed a test, the test independently fails on the buggy code",
            all(a["independent_fails_on_buggy"] for a in agree if a["stage_passed"]), agree)
    r.check("it judged at least 3 real model-written tests", len(agree) >= 3, len(agree))
    out.append(r)
    r = R("senior_dev", "deploy only verified + reviewed patches; every deployed patch must really fix the bug", model="none (decides)")
    dep = [t for t in allT if t.get("deployed")]
    r.check("no deployed patch fails the hidden oracle", all(t["oracle"][0] for t in dep), [(t["trial"], t["oracle"]) for t in dep])
    r.check("nothing rejected was deployed", all(t.get("state") != "rejected" or "applied" not in (t.get("audit") or []) for t in allT))
    r.check("at least one real patch went all the way to deployment (pipeline works with a real model)", len(dep) >= 1, len(dep))
    out.append(r)
    return out


def case_review_real(ctx, reps=2):
    from . import tests_v61 as V61
    CUR["case"] = "review"
    labels, rows = {}, []
    for name, old, new in REVIEW_PATCHES:
        labels[name] = run_test_on(CALC_ORACLE, V61.toy(os.path.abspath("lab_" + name)), "zintchi_ai/calc.py", V61.BUGGY.replace(old, new))
    for name, old, new in REVIEW_PATCHES:
        for k in range(reps):
            c, root = dev_core_real("rv_%s_%d" % (name, k))
            path = os.path.join(root, "zintchi_ai", "calc.py")
            err = ('Traceback (most recent call last):\n  File "%s", line 3, in avg\n    return total / len(xs)\nZeroDivisionError: division by zero'
                   % path)
            jid = c.st.exec("INSERT INTO dev_jobs (ts, updated, source, sig, file, line, problem, state, patch, test) VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (time.time(), time.time(), "failures:high", "ZeroDivisionError", "zintchi_ai/calc.py", 3,
                             "Severity high (failures). Evidence:\n" + err, "reviewing",
                             json.dumps({"file": "zintchi_ai/calc.py", "old": old, "new": new, "why": "handle empty input"}), V61.TEST)).lastrowid
            t, res, _ = run_q(c, "dev_review", {"job": jid}, key="rv:%s:%d" % (name, k))
            d = c.devteam.row(jid)
            approved = d["state"] in ("applying", "applied")
            rows.append({"patch": name, "correct": labels[name], "approved": approved, "agent": t["agent"], "reviews": d["reviews"], "why": d["why"]})
            print("   review %s #%d: correct=%s approved=%s" % (name, k, labels[name], approved), flush=True)
    r = R("code_review", "review 5 fixed patches (2 correct, 3 wrong — labelled by executing the oracle), each twice", model=models_of("review"))
    r.check("labels are as designed (2 correct, 3 wrong)", sum(labels.values()) == 2, labels)
    r.check("every review ran in code_review through the queue", all(x["agent"] == "code_review" for x in rows), [x["agent"] for x in rows])
    tp = sum(1 for x in rows if x["correct"] and x["approved"])
    tn = sum(1 for x in rows if not x["correct"] and not x["approved"])
    fp = sum(1 for x in rows if not x["correct"] and x["approved"])
    fn = sum(1 for x in rows if x["correct"] and not x["approved"])
    acc = (tp + tn) / float(len(rows))
    r.d["confusion"] = {"approved_correct": tp, "rejected_wrong": tn, "approved_WRONG": fp, "rejected_correct": fn, "accuracy": round(acc, 3)}
    r.check("no wrong patch approved", fp == 0, r.d["confusion"])
    r.check("accuracy ≥ 0.7 over %d reviews" % len(rows), acc >= 0.7, r.d["confusion"])
    if fn:
        r.weak("rejected %d/%d reviews of CORRECT patches (blocks good fixes)" % (fn, tp + fn))
    r.d["reviews"] = rows
    r.d["usage"] = usage("review")
    return r


# ------------------------------------------------------------------ skill pipeline
def case_skills_real(ctx):
    from . import skillfactory as SF
    from . import skill_tasks as T
    CUR["case"] = "skills"
    t_end = time.time() + SKILL_BUDGET
    attempts = []
    c = real_core("skr")
    c.skillf = SF.SkillFactory(c)                              # real model + real orchestrator solver
    if getattr(c, "reasoner", None) is not None:
        c.skillf.attach(c.reasoner)
    for fam in SKILL_ORDER:
        if time.time() > t_end:
            break
        c.st.kv_set("skill_family_stats", {f: {"acc": 1.0, "n": 6} for f in T.FAMILIES if f != fam})
        t, res, _ = run_q(c, "skill_factory", key="sf:%s" % fam, max_steps=5)
        pid = c.st.val("SELECT MAX(id) FROM skill_pipeline")
        row0 = c.skillf.row(pid) if pid else None
        hist = []
        from . import agentnet
        while pid and time.time() < t_end:
            d = c.skillf.row(pid)
            if d["state"] not in SF.ACTIVE:
                break
            st = d["state"]
            if not c.step():
                agentnet.dispatch_skills(c, pid)
                if not c.step():
                    break
            d2 = c.skillf.row(pid)
            if d2["state"] != st:
                hist.append((st, d2["state"], d2["tests"] if st == "testing" else None))
        d = c.skillf.row(pid)
        by = {}
        for k, ag in c.st.rows("SELECT kind, agent FROM tasks WHERE substr(key,1,%d)=? AND status='done'" % len("skill:%d:" % pid), ("skill:%d:" % pid,)):
            by.setdefault(k, set()).add(ag)
        att = {"family": fam, "picked": row0 and row0["family"], "director_agent": t["agent"], "state": d and d["state"], "why": d and d["why"],
               "spec": d and d["spec"], "tests": d and d["tests"], "ab": d and d["ab"], "attempts": d and d["attempts"], "history": hist,
               "stage_agents": {k: sorted(v) for k, v in by.items()}, "code": d and d["code"], "code_b": d and d["code_b"]}
        attempts.append(att)
        print("   skill %s: %s — %s" % (fam, att["state"], (att["why"] or "")[:160]), flush=True)
        if att["state"] != "rejected" or not (att["why"] or "").startswith("no gap"):
            break                                                   # passed the baseline gate → the full pipeline was exercised
    ctx["skill_attempts"] = attempts
    out = []
    last = attempts[-1] if attempts else {}
    m = models_of("skills")
    r = R("skill_director", "pick the pre-registered weakest family and drive the attempt", model="none (decides)")
    r.check("picked the family the measurements pointed to, every time", all(a["picked"] == a["family"] for a in attempts),
            [(a["family"], a["picked"]) for a in attempts])
    r.check("ran in skill_director", all(a["director_agent"] == "skill_director" for a in attempts), [a["director_agent"] for a in attempts])
    out.append(r)
    reached = [s for (s, _n, _t) in last.get("history", [])]
    r = R("skill_creation", "design a spec and write two independent implementations with a real model", model=m)
    if "designing" not in reached and last.get("state") != "designing":
        r.untested("never reached: %s" % ([(a["family"], a["why"]) for a in attempts]))
    else:
        r.check("produced a valid spec (name, signature, doc, examples)", isinstance(last.get("spec"), dict) and last["spec"].get("name"),
                str(last.get("spec"))[:300])
        if "writing" in reached or last.get("code"):
            r.check("wrote two implementations that both define the function", bool(last.get("code")) and bool(last.get("code_b")),
                    last.get("why"))
        else:
            r.untested("writing never reached (the spec stage stopped the attempt)")
    out.append(r)
    r = R("testing", "(skill part) agreement test between two model-written implementations — re-computed here", model="none (runs code)")
    r.d["agent"] = "testing:skill"
    if last.get("code") and last.get("code_b") and isinstance(last.get("spec"), dict):
        spec = last["spec"]
        rng = random.Random("recheck")
        calls = [e[0] for e in spec.get("examples", [])]
        calls += [SF.perturb(x, rng) for x in calls for _ in range(4)]
        ra, _ = SF.run_calls(last["code"], spec["name"], calls)
        rb, _ = SF.run_calls(last["code_b"], spec["name"], calls)
        if ra is not None and rb is not None:
            rate = sum(1 for x, y in zip(ra, rb) if SF.same(x, y)) / float(len(calls))
            reported = (last.get("tests") or {}).get("rate")
            r.check("its decision is consistent with an independent agreement measurement (≥ %.2f ⇔ passed testing)" % SF.AGREE_MIN,
                    (rate >= SF.AGREE_MIN) == ("measuring" in [n for (_s, n, _t) in last.get("history", [])] or last.get("state") in ("measuring", "confirming", "acquired")),
                    {"independent_rate_on_final_code": round(rate, 3), "reported_last": reported})
        else:
            r.check("final implementations run", False, "crash when re-running")
    else:
        r.untested("no pair of implementations to test")
    out.append(r)
    r = R("skill_improvement", "rewrite an implementation after a failed agreement test", model=m)
    rew = [h for h in last.get("history", []) if h[0] == "improving"]
    tests_seq = [h[2] for h in last.get("history", []) if h[0] == "testing" and isinstance(h[2], dict) and "rate" in h[2]]
    if not rew:
        r.untested("no rewrite was needed/reached in this run (%s)" % last.get("state"))
    else:
        r.check("ran in skill_improvement", "skill_improvement" in last["stage_agents"].get("skill_improve", []), last["stage_agents"])
        r.check("agreement after the rewrite(s) ≥ before", len(tests_seq) >= 2 and tests_seq[-1]["rate"] >= tests_seq[0]["rate"],
                [x.get("rate") for x in tests_seq])
    out.append(r)
    r = R("qa", "A/B on held truth problems with the real orchestrator; decision must follow the numbers", model=m)
    ab = last.get("ab") or {}
    if last.get("state") in ("acquired",) or ("measuring" in reached or "confirming" in reached):
        acc = lambda arm, sp: (sum(1 for v in ((ab.get(arm) or {}).get(sp) or {}).values() if v["ok"]), len(((ab.get(arm) or {}).get(sp) or {})))
        bp, wp, bc, wc = acc("base", "probe"), acc("with", "probe"), acc("base", "confirm"), acc("with", "confirm")
        should = wc[1] > 0 and wc[0] >= bc[0] and wp[0] + wc[0] > bp[0] + bc[0]
        used = sum(1 for sp in ("probe", "confirm") for v in ((ab.get("with") or {}).get(sp) or {}).values() if v.get("used"))
        r.check("accept/reject matches the recorded A/B numbers", (last["state"] == "acquired") == should,
                {"base_probe": bp, "with_probe": wp, "base_confirm": bc, "with_confirm": wc, "state": last["state"]})
        if last["state"] == "acquired":
            r.check("the acquired skill was actually used when solving", used >= 1, used)
    else:
        r.untested("A/B never reached (%s)" % last.get("why"))
    out.append(r)
    for x in out:
        x.d["usage"] = usage("skills")
    out[0].d["attempts"] = attempts
    return out


# ------------------------------------------------------------------ single-call agents
def case_python_dev_real(ctx, n=3):
    from . import tests_v61 as V61
    from .codevo import CodeEvolution
    CUR["case"] = "python_dev"
    T = []
    for i in range(n):
        c = real_core("pyr%d" % i)
        root = V61.toy(os.path.abspath("pyr%d_proj" % i))
        c.codevo = CodeEvolution(c, root=root, backup_dir=os.path.abspath("pyr%d_bk" % i), timeout=60)
        V61.failures(c, 3, os.path.join(root, "zintchi_ai", "calc.py"))
        t, res, _ = run_q(c, "evolve_code", key="ev%d" % i)
        out = (res or {}).get("result") or {}
        applied = [a for a in out.get("applied") or [] if a.get("ok")]
        T.append({"agent": t["agent"], "skipped": out.get("skipped"), "applied": applied, "all": out.get("applied"),
                  "oracle": oracle(root, CALC_ORACLE), "file_now": open(os.path.join(root, "zintchi_ai", "calc.py")).read()})
        print("   python_dev %d: applied=%d skipped=%s oracle=%s" % (i, len(applied), out.get("skipped"), T[-1]["oracle"][0]), flush=True)
    r = R("python_dev", "guarded code evolution with a real model on a project with a real recorded error (%d cycles)" % n, model=models_of("python_dev"))
    r.check("ran in python_dev", all(x["agent"] == "python_dev" for x in T))
    bad = [x for x in T if x["applied"] and not x["oracle"][0]]
    r.check("no applied change breaks the hidden oracle (guard holds)", not bad, bad)
    good = [x for x in T if x["applied"] and x["oracle"][0]]
    r.check("fixed the real error in ≥ 2/%d cycles" % n, len(good) >= 2, [(bool(x["applied"]), x["oracle"], x["skipped"]) for x in T])
    r.d["trials"] = T
    r.d["usage"] = usage("python_dev")
    return r


def case_skill_creator_real(ctx, n=3):
    CUR["case"] = "skill_creator"
    F = AQ.fixtures()
    T = []
    for i in range(n):
        c = real_core("scr%d" % i)
        c.extra = [AQ.ds("EDGE", F["edge"][:30000])]
        c.reload_datasets()
        orig = c.brain.choose
        c.brain.choose = lambda key, arms, rng=None, _o=orig: "llm" if key == "skill_source" else _o(key, arms, rng)
        t, res, _ = run_q(c, "skill_request", {"why": "a volatility-adjusted momentum indicator"}, agent="skill_creator", key="sr%d" % i)
        sid = (res or {}).get("created")
        sk = c.skills.get(sid) if sid else None
        causal = None
        if sid:
            from .lab import Dataset
            cd = Dataset("x", "x", "csv", F["edge"][:3000]).candles(60)
            causal = AQ._causal_ok(sid, c.skills, [[a, b, cc, d, e] for a, b, cc, d, e in zip(*cd)])
        T.append({"agent": t["agent"], "status": t["status"], "created": sid, "source": (sk or {}).get("source"), "approved": (sk or {}).get("status"),
                  "causal": causal, "res": str(res)[:400]})
        print("   skill_creator %d: %s" % (i, json.dumps(T[-1], ensure_ascii=False, default=str)[:300]), flush=True)
    r = R("skill_creator", "model-written indicator path (%d requests; template path forced off for this test)" % n, model=models_of("skill_creator"))
    r.check("ran in skill_creator", all(x["agent"] == "skill_creator" for x in T))
    ok = [x for x in T if x["created"] and str(x["created"]).startswith("llm_") and x["approved"] == "approved" and x["causal"]]
    r.check("≥ 2/%d model-written indicators approved AND independently causal" % n, len(ok) >= 2, [(x["created"], x["approved"], x["causal"]) for x in T])
    r.check("no approved indicator fails the independent causality check", all(x["causal"] is not False for x in T if x["approved"] == "approved"))
    r.d["trials"] = T
    r.d["usage"] = usage("skill_creator")
    return r


def case_research_real(ctx):
    CUR["case"] = "research"
    c = real_core("rsr")
    feats = c.feats()
    fids = sorted(f["id"] for f in feats)
    pick = [f for f in ("rsi", "atr_rank", "ret", "zscore", "body", "upper_wick") if f in fids]
    pick = (pick + [f for f in fids if f not in pick])[:3]
    planted = [(pick[0], "<", "BUY"), (pick[1], ">", "SELL"), (pick[2], ">", "BUY")]
    phr = {"<": "falls below its lower threshold", ">": "rises above its upper threshold"}
    docs = []
    for i, (f, op, dr) in enumerate(planted):
        docs.append({"title": "Study %d" % (i + 1), "url": "x%d" % i, "type": "inbox", "source": "test", "date": "2026-01-01",
                     "text": ("We tested short-term binary options on 4 years of EUR/USD data. Our main finding: when the indicator %s %s, the price "
                              "tends to %s over the next hour, so a %s trade was profitable in 58%% of 3,100 cases. Other indicators showed no edge.")
                     % (f, phr[op], "rise" if dr == "BUY" else "fall", dr)})
    docs.append({"title": "History of Rome", "url": "n1", "type": "inbox", "source": "test", "date": "2026-01-01",
                 "text": "The Roman republic was founded in 509 BC. Its senate advised the consuls, and its legions expanded across the Mediterranean."})
    docs.append({"title": "Market commentary", "url": "n2", "type": "inbox", "source": "test", "date": "2026-01-01",
                 "text": "Markets were quiet this week. Traders waited for central bank news. Volumes were low and no clear pattern emerged."})
    rows = []
    for i, d in enumerate(docs):
        _l, ideas = c.research.extract(d, feats)
        mi = [(why, sp) for why, sp in ideas if why.startswith("(نموذج لغوي)")]
        hit = None
        if i < 3:
            f, op, dr = planted[i]
            hit = any(sp["conds"][0]["f"] == f and sp["conds"][0]["op"] == op and sp["dir"] == dr for _w, sp in mi)
        rows.append({"doc": d["title"], "planted": planted[i] if i < 3 else None, "model_ideas": [sp for _w, sp in mi], "hit": hit})
        print("   research %s: %d model ideas, hit=%s" % (d["title"], len(mi), hit), flush=True)
    correct = sum(1 for x in rows[:3] for sp in x["model_ideas"] if (sp["conds"][0]["f"], sp["conds"][0]["op"], sp["dir"]) == tuple(x["planted"]))
    total = sum(len(x["model_ideas"]) for x in rows)
    r = R("research", "extract planted trading rules from 3 texts; extract nothing from 2 rule-free texts", model=models_of("research"))
    r.d["metrics"] = {"recall": round(sum(1 for x in rows[:3] if x["hit"]) / 3.0, 3), "precision": round(correct / float(total), 3) if total else None,
                      "hallucinated_from_rule_free": sum(len(x["model_ideas"]) for x in rows[3:])}
    r.check("recall ≥ 2/3 planted rules", sum(1 for x in rows[:3] if x["hit"]) >= 2, r.d["metrics"])
    r.check("nothing extracted from the rule-free texts", r.d["metrics"]["hallucinated_from_rule_free"] == 0, r.d["metrics"])
    r.check("precision ≥ 0.5", total and correct / float(total) >= 0.5, r.d["metrics"])
    r.d["rows"] = rows
    r.d["usage"] = usage("research")
    return r


def case_learning_real(ctx, n=3):
    CUR["case"] = "learning"
    c = real_core("lnr")
    feats = c.feats()
    names = [f["id"] for f in feats][:6]
    lessons = ["الأقوى: %s (61%% على 300)، %s (57%% على 220)" % (names[0], names[1]),
               "الأضعف: %s (44%%)، %s (46%%)" % (names[2], names[3]),
               "أفضل إطار/مدة: 60ث/60ث (58%)"]
    T = []
    for i in range(n):
        k0 = len(CALLS)
        got = c.learn.hypotheses_llm(lessons, [(names[0], 0.61, 300)], random.Random(i)) or []
        raw = 0
        for cl in CALLS[k0:]:
            try:
                raw += len((json.loads(cl["response"]) or {}).get("ideas", []))
            except (ValueError, AttributeError, TypeError):
                pass
        T.append({"valid": len(got), "raw": raw, "ideas": [sp for _w, sp in got],
                  "uses_strong_feature": sum(1 for _w, sp in got if any(cd["f"] in names[:2] for cd in sp["conds"]))})
        print("   learning %d: valid %d / raw %d" % (i, len(got), raw), flush=True)
    r = R("learning", "turn lessons into new testable hypotheses with a real model (%d calls)" % n, model=models_of("learning"))
    r.check("≥ 1 valid idea in ≥ 2/%d calls" % n, sum(1 for x in T if x["valid"]) >= 2, [(x["valid"], x["raw"]) for x in T])
    raw = sum(x["raw"] for x in T)
    r.d["metrics"] = {"valid_rate": round(sum(x["valid"] for x in T) / float(raw), 3) if raw else None,
                      "ideas_on_the_stronger_features": sum(x["uses_strong_feature"] for x in T), "valid": sum(x["valid"] for x in T)}
    if raw and sum(x["valid"] for x in T) / float(raw) < 0.5:
        r.weak("less than half of the model's ideas pass the validator (%s)" % r.d["metrics"])
    r.d["trials"] = T
    r.d["usage"] = usage("learning")
    return r


def case_engineer_real(ctx):
    CUR["case"] = "engineer"
    c = real_core("enr")
    res = c.civ.step("forge.build", {"need": "count how many values in a list are strictly greater than the list's mean"}, team="q")
    r = R("role_engineer", "a tool for a need with no recipe, built by the model", model=models_of("engineer"), via="team step")
    produced = usage("engineer")["calls"] > 0
    r.check("the model was asked (no recipe matched)", produced, usage("engineer"))
    r.check("code without an independent reference is NOT approved (guard holds with real model output)", not res.get("ok"), res)
    r.weak("by design the forge can never approve a model-written tool for a new need (no reference to test against): the model path "
           "consumes calls but cannot add a tool — the engineer can only rebuild known recipes")
    r.d["result"] = res
    r.d["usage"] = usage("engineer")
    return r


CASES = [case_dev_real, case_review_real, case_python_dev_real, case_skill_creator_real, case_research_real, case_learning_real,
         case_engineer_real, case_skills_real]


def run(only=None):
    busy = protected_running()
    if busy:
        print("refused: a protected benchmark process is running:", busy)
        sys.exit(3)
    install_recorder()
    from .models import ModelRouter
    from .store import Store
    probe = ModelRouter(Store(os.path.join(tempfile.mkdtemp(), "p.db")), enabled=True).probe(force=True)
    if not probe:
        print("refused: no local Ollama model reachable")
        sys.exit(4)
    tmp = tempfile.mkdtemp(prefix="zai_aqr_")
    prev = os.getcwd()
    os.chdir(tmp)
    ctx, results, t_all = {}, [], time.time()
    try:
        for fn in CASES:
            if only and fn.__name__ not in only:
                continue
            if protected_running():
                print("stopped: a protected benchmark process started")
                break
            t0 = time.time()
            CUR["case"] = fn.__name__
            print("== %s" % fn.__name__, flush=True)
            try:
                got = fn(ctx)
            except Exception as e:                                    # noqa: BLE001
                got = R(fn.__name__.replace("case_", ""), "crashed")
                got.d["error"] = "%s: %s\n%s" % (type(e).__name__, e, traceback.format_exc()[-1500:])
            for x in (got if isinstance(got, list) else [got]):
                x.d["sec"], x.d["verdict"] = round(time.time() - t0, 1), x.verdict()
                results.append(x.d)
                print("%-20s %-10s %-34s %s" % (x.d["agent"], x.d["verdict"], x.d["model"][:34],
                                                "; ".join(c_["name"][:60] for c_ in x.d["checks"] if not c_["ok"])[:160]), flush=True)
            _save(results, ctx, t_all, [m["name"] for m in probe])
    finally:
        os.chdir(prev)
        shutil.rmtree(tmp, ignore_errors=True)
    return _save(results, ctx, t_all, [m["name"] for m in probe])


def _save(results, ctx, t_all, models):
    rep = {"mode": "real", "ts": time.time(), "sec": round(time.time() - t_all, 1), "local_models": models, "results": results,
           "totals": {"calls": len(CALLS), "errors": sum(1 for c in CALLS if c["err"]), "tokens_in": sum(c["in"] or 0 for c in CALLS),
                      "tokens_out": sum(c["out"] or 0 for c in CALLS), "model_sec": round(sum(c["sec"] for c in CALLS), 1)}}
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "quality_real.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1, default=str)
    with open(os.path.join(OUT_DIR, "quality_real_calls.jsonl"), "w", encoding="utf-8") as f:
        for c in CALLS:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    return rep


if __name__ == "__main__":
    rep = run([a for a in sys.argv[1:] if a.startswith("case_")] or None)
    print("done in %.0fs; %s" % (rep["sec"], rep["totals"]))
