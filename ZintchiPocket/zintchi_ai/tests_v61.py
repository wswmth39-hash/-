# -*- coding: utf-8 -*-
"""Tests for the role registry and the developer team (no language model: scripted fakes).
The developer team runs against the REAL codevo on a tiny throw-away project with a real bug, so the whole path
(repeated error → patch → regression test before/after → two reviews → full tests → backup → deploy) really executes.
Run: python -m zintchi_ai.tests_v61"""
import json
import os
import shutil
import tempfile
import time

from . import roles as RO
from .codevo import CodeEvolution
from .core import Core
from .devteam import DevTeam, signature


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_v61_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (الأدوار/المطوّرين): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check, tmp)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


BUGGY = "def avg(xs):\n    total = sum(xs)\n    return total / len(xs)\n"
RUN_TESTS = ("def run_tests():\n    import zintchi_ai.calc as c\n    assert c.avg([1, 2]) == 1.5\n"
             "    print('كل الاختبارات نجحت ✔ (1 فحص)')\n")


def toy(root):
    os.makedirs(os.path.join(root, "zintchi_ai"))
    open(os.path.join(root, "zintchi_ai", "__init__.py"), "w").close()
    open(os.path.join(root, "zintchi_ai", "calc.py"), "w").write(BUGGY)
    open(os.path.join(root, "pocket_bot.py"), "w").write(RUN_TESTS)
    return root


PATCH = {"old": "    return total / len(xs)", "new": "    return total / len(xs) if xs else 0.0", "why": "average of an empty list is 0"}
TEST = "```python\nimport zintchi_ai.calc as c\nassert c.avg([]) == 0.0\nassert c.avg([2, 4]) == 3\n```"


class FakeLLM:
    def __init__(s, patch=PATCH, test=TEST, r1=True, r2=True):
        s.patch, s.test, s.r = patch, test, {1: r1, 2: r2}
        s.calls = []

    def __call__(s, role, prompt, max_tokens, temperature, reviewer):
        s.calls.append((role, reviewer, prompt))
        if role == "program":
            return json.dumps(s.patch)
        if role == "verify":
            return s.test
        return json.dumps({"approve": s.r[reviewer], "reason": "ok" if s.r[reviewer] else "breaks callers that expect an error"})


def failures(c, n, path):
    for i in range(n):
        err = ('Traceback (most recent call last):\n  File "%s", line 3, in avg\n    return total / len(xs)\nZeroDivisionError: division by zero'
               % path)
        c.st.exec("INSERT INTO tasks (key, kind, agent, payload, priority, status, created, started, finished, err) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  ("t%d-%f" % (i, time.time()), "report", "x", "{}", 1, "failed", time.time(), time.time(), time.time(), err))


def _run(check, tmp):
    # ---------- role registry ----------
    ids = [r[0] for r in RO.ROLES]
    check(len(ids) == len(set(ids)) and len(ids) >= 27, "every requested role is registered once (%d roles, no duplicates)" % len(ids))
    t = RO.tree()
    check(len(t) == len(ids) and t[0]["id"] == "chief" and all(r["parent"] in ids for r in t if r["parent"]),
          "roles form one hierarchy under the Chief Orchestrator")
    c = Core(host=None, path="v61.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    rep = {r["id"]: r for r in RO.report(c)}
    check(all(r["status"] != "not built" for r in rep.values()), "every role points to a module that exists")
    check(all(rep[k]["measure"] is None for k in ("skill_creation", "verification", "code_review", "research_director")),
          "no records → no number (a role never shows a made-up metric)")
    c.st.kv_set("reason_recent", [{"ts": time.time(), "verified": True, "cands": [{"ok": True}, {"ok": False}]},
                                  {"ts": time.time(), "verified": False, "stopped": "budget", "cands": [{"ok": False}]}])
    rep = {r["id"]: r for r in RO.report(c)}
    check(rep["reasoning_lead"]["measure"]["value"] == 0.5 and rep["reasoning_lead"]["measure"]["n"] == 2 and
          rep["critical_thinking"]["measure"]["value"] == round(2 / 3.0, 3), "role metrics are computed from real solve records")

    # ---------- developer team on a real toy project ----------
    root = toy(os.path.join(tmp, "proj"))
    cv = CodeEvolution(c, root=root, backup_dir=os.path.join(tmp, "bk_code"), timeout=120)
    cv.smoke_enabled = False
    calc = os.path.join(root, "zintchi_ai", "calc.py")
    L = FakeLLM()
    dt = DevTeam(c, llm=L, codevo=cv)
    check(dt.step().get("idle"), "no repeated error → no work (the team does not invent tasks)")
    failures(c, 2, calc)
    check(not dt.weaknesses(), "an error seen only twice is not yet a weakness")
    failures(c, 1, calc)
    w = dt.weaknesses()
    check(len(w) == 1 and w[0]["file"] == "zintchi_ai/calc.py" and w[0]["n"] == 3 and w[0]["line"] == 3,
          "the same error 3 times with a traceback into the project → a weakness at file:line")
    for _ in range(8):
        r = dt.step()
        if r.get("state") in ("applied", "rejected", "failed"):
            break
    j = dt.row(r["id"])
    check(j["state"] == "applied", "repeated error → patch → regression test → 2 reviews → full tests → applied (%s)" % j["why"])
    check(j["result"]["fails_before"] and j["result"]["passes_after"], "evidence: the regression test failed before the patch and passed after")
    check("if xs else 0.0" in open(calc).read(), "the real file was changed")
    check(c.st.val("SELECT status FROM code_versions WHERE id=?", (j["cv_id"],)) == "applied" and
          os.path.exists(c.st.val("SELECT backup FROM code_versions WHERE id=?", (j["cv_id"],)) or ""),
          "deployment went through codevo with a backup of the old file")
    tw = [p for role, rv, p in L.calls if role == "verify"]
    check(tw and "if xs else 0.0" not in tw[0], "the test writer never saw the patch")
    rv = [rv for role, rv, p in L.calls if role == "review"]
    check(rv == [1, 2], "two separate reviews were requested")
    ev = [e for (e,) in c.st.rows("SELECT event FROM dev_audit WHERE job=?", (j["id"],))]
    check(all(x in ev for x in ("proposed", "tests_written", "review_approve", "applied")), "every step is in the audit log")
    check(dt.detect() is None, "a fixed error is not taken again")
    c.st.exec("UPDATE code_versions SET status='auto_rollback' WHERE id=?", (j["cv_id"],))
    dt.step()
    check(dt.row(j["id"])["state"] == "rolled_back", "a codevo rollback is reflected in the job (developer metrics count it)")

    # ---------- refusals (fresh project each time) ----------
    def fresh(name, **kw):
        c2 = Core(host=None, path=name + ".db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
        r2 = toy(os.path.join(tmp, name))
        cv2 = CodeEvolution(c2, root=r2, backup_dir=os.path.join(tmp, name + "_bk"), timeout=120)
        cv2.smoke_enabled = False
        failures(c2, 3, os.path.join(r2, "zintchi_ai", "calc.py"))
        d2 = DevTeam(c2, llm=FakeLLM(**kw), codevo=cv2)
        for _ in range(8):
            x = d2.step()
            if x.get("state") in ("applied", "rejected", "failed"):
                break
        return d2.row(x["id"]), open(os.path.join(r2, "zintchi_ai", "calc.py")).read(), c2
    j2, src, _ = fresh("rev2", r2=False)
    check(j2["state"] == "rejected" and "reviewer 2" in j2["why"] and src == BUGGY, "one reviewer rejecting stops the change; the file is untouched")
    j3, src, c3 = fresh("weak", test="```python\nimport zintchi_ai.calc as c\nassert c.avg([2, 4]) == 3\n```")
    check(j3["state"] == "rejected" and "does not fail on the current code" in j3["why"] and src == BUGGY,
          "a test that passes on the buggy code is not evidence → rejected")
    check(c3.st.val("SELECT COUNT(*) FROM dev_audit WHERE event='tests_failed'") == 1, "…and recorded as caught by testing")
    j4, src, _ = fresh("silence", patch={"old": "    return total / len(xs)", "new": "    try:\n        return total / len(xs)\n    except Exception:\n        pass",
                                         "why": "x"})
    check(j4["state"] == "rejected" and "silences" in j4["why"] and src == BUGGY, "a patch that only silences the error is refused")
    j5, src, _ = fresh("evil", test="```python\nimport subprocess\nsubprocess.run(['true'])\n```")
    check(j5["state"] == "rejected" and "forbidden" in j5["why"], "a test using subprocess/network/deletion never runs")
    j6, src, _ = fresh("bad", patch={"old": "not in the file", "new": "x", "why": "x"})
    check(j6["state"] == "rejected" and "guard refused" in j6["why"], "a patch whose old text is not in the file is refused by codevo")

    # protected file → never proposed
    c7 = Core(host=None, path="prot.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    r7 = toy(os.path.join(tmp, "prot"))
    open(os.path.join(r7, "zintchi_ai", "rbench.py"), "w").write(BUGGY)
    cv7 = CodeEvolution(c7, root=r7, backup_dir=os.path.join(tmp, "prot_bk"), timeout=120)
    failures(c7, 3, os.path.join(r7, "zintchi_ai", "rbench.py"))
    L7 = FakeLLM()
    d7 = DevTeam(c7, llm=L7, codevo=cv7)
    check(d7.step().get("idle") and not L7.calls and c7.st.val("SELECT COUNT(*) FROM dev_audit WHERE event='skipped_protected'") == 1,
          "an error inside a protected file (the benchmark) is never given to the developers")

    # benchmark lock
    c8 = Core(host=None, path="lock.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    failures(c8, 3, calc)
    L8 = FakeLLM()
    open("bench.lock", "w").close()
    r8 = DevTeam(c8, llm=L8, codevo=cv).step()
    os.remove("bench.lock")
    check(r8.get("skipped") and not L8.calls, "while a benchmark lock exists the developers make no model call")
    check(signature("x.py line 12: KeyError: 'abc'") == signature("x.py line 99: KeyError: 'zz'"), "error signature ignores numbers and quoted values")

    # role metrics now see the developer records
    rep = {r["id"]: r for r in RO.report(c3)}
    check(rep["testing"]["measure"] and rep["testing"]["measure"]["value"] >= 1, "Testing Engineers' metric counts the failure caught by a test")
    rep = {r["id"]: r for r in RO.report(c)}
    check(rep["code_review"]["measure"]["n"] == 2 and rep["senior_dev"]["measure"]["mistakes"] == 1,
          "Code Reviewers and Developers are measured from the dev audit (including the rollback as a mistake)")


if __name__ == "__main__":
    print("✅ %d فحص" % run())
