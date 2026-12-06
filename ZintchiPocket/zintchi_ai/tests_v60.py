# -*- coding: utf-8 -*-
"""Tests for the general skill factory (no language model: the model and the solver are replaced by scripted fakes).
They check the LOGIC (states, acceptance rule, independence, resume, lock, guard). They do NOT show that real local
models can build useful skills — that needs the real end-to-end run. Run: python -m zintchi_ai.tests_v60"""
import json
import os
import shutil
import tempfile
import time

from . import reason as RZ
from . import skill_tasks as T
from . import skillfactory as SF
from .core import Core
from .tests_reason import FakeRouter


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_v60_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (مصنع المهارات): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


SPEC = {"name": "add_minutes", "signature": "add_minutes(hhmm, minutes)", "doc": "returns the 24-hour time HH:MM after adding minutes",
        "examples": [[["15:35", 438], "22:53"], [["23:50", 20], "00:10"], [["00:00", 1440], "00:00"]]}
GOOD = ("```python\ndef add_minutes(hhmm, minutes):\n    h, m = hhmm.split(':')\n    t = (int(h) * 60 + int(m) + minutes) % 1440\n"
        "    return '%02d:%02d' % (t // 60, t % 60)\n```")
GOOD_B = ("```python\ndef add_minutes(hhmm, minutes):\n    parts = [int(x) for x in hhmm.split(':')]\n    total = parts[0] * 60 + parts[1] + minutes\n"
          "    total = total - 1440 * (total // 1440)\n    return str(total // 60).zfill(2) + ':' + str(total % 60).zfill(2)\n```")
BAD_B = "```python\ndef add_minutes(hhmm, minutes):\n    h, m = hhmm.split(':')\n    t = int(h) * 60 + int(m) + minutes\n    return '%02d:%02d' % (t // 60, t % 60)\n```"
EVIL = "```python\nimport os\ndef add_minutes(hhmm, minutes):\n    return os.getcwd()\n```"


class FakeLLM:
    def __init__(s, spec=SPEC, a=GOOD, b=GOOD_B):
        s.spec, s.a, s.b, s.calls = spec, a, b, []

    def __call__(s, role, prompt, max_tokens, temperature):
        s.calls.append((role, prompt[:50]))
        if prompt.startswith("Design ONE"):
            return json.dumps(s.spec)
        return s.b if role == "verify" else s.a


def fake_solver(helps=True, base_ok=0.0):
    """WITH the candidate skill in the list → correct answers (if helps); without → correct on a fixed share only."""
    def make(skills):
        has = any(k.get("name") == "add_minutes" for k in skills)

        def solve(t):
            truth = next(x for sp in ("probe", "confirm", "train") for x in T.tasks("clock", sp) if "skill-" + x["id"] == t["id"])["truth"]
            i = int(t["id"].rsplit("-", 1)[1]) % 100
            good = (has and helps) or i < 6 * base_ok
            return {"answer": truth if good else "99:99", "llm_calls": 3, "tokens": 100, "skills_used": ["add_minutes"] if has else []}
        return solve
    return make


def only_clock(f):
    """Point the factory at the clock family (the other families measured as already solved)."""
    f.st.kv_set("skill_family_stats", {fam: {"acc": 1.0, "n": 6} for fam in T.FAMILIES if fam != "clock"})


def _run(check):
    # ---------- the oracle ----------
    n = 0
    for fam in T.FAMILIES:
        for sp in ("train", "probe", "confirm"):
            for t in T.tasks(fam, sp):
                n += t["check"](t["truth"])
    check(n == len(T.FAMILIES) * 16, "every oracle answer (computed by code) passes its own checker (%d problems)" % n)
    qs = [t["question"] for fam in T.FAMILIES for sp in ("train", "probe", "confirm") for t in T.tasks(fam, sp)]
    check(len(set(qs)) == len(qs), "no question repeats across families and splits (train / probe / confirm)")
    check(not (set(qs) & T._foreign_questions()), "no oracle question equals any Z-RB or Z-RB2 question (dev or held)")
    t0 = T.tasks("clock", "probe")[0]
    check(not t0["check"]("99:99") and not t0["check"](None), "the oracle checker rejects a wrong answer")
    trig = SF.triggers_of([t["question"] for t in T.tasks("weekday", "train")])
    check(SF.relevant(trig, T.tasks("weekday", "probe")[0]["question"]) and not SF.relevant(trig, T.tasks("compound", "probe")[0]["question"]),
          "computed triggers: a weekday skill is offered for a weekday problem, not for a compound-interest problem")

    c = Core(host=None, path="v60.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)

    # ---------- happy path: acquired only after independent agreement AND measured benefit on probe + confirm ----------
    L = FakeLLM()
    f = SF.SkillFactory(c, llm=L, make_solver=fake_solver(helps=True, base_ok=0.34))
    only_clock(f)
    check(f.gaps()[0]["family"] == "clock", "gap detection ranks the family with the lowest measured accuracy first")
    steps = f.run_until(80)
    pid = steps[0]["id"]
    d = f.row(pid)
    check(d["state"] == "acquired", "a skill that agrees with an independent implementation and helps on probe+confirm is acquired")
    check(d["tests"]["agree"] == d["tests"]["inputs"] and d["tests"]["inputs"] >= 10, "agreement measured on spec examples + perturbed inputs")
    check(any(r == "verify" for r, _ in L.calls) and any(r == "program" for r, _ in L.calls),
          "the second implementation comes from a different role (verify) than the first (program)")
    check(not any("def add_minutes" in p for r, p in L.calls if r == "verify"), "the second implementation never sees the first one's code")
    ab = d["ab"]
    check(len(ab["base"]["probe"]) == 6 and len(ab["with"]["confirm"]) == 6, "A/B: both arms solved all probe and confirm problems")
    lib = f.library(T.tasks("clock", "confirm")[0]["question"])
    check(len(lib) == 1 and lib[0]["name"] == "add_minutes", "the acquired skill is offered for a relevant new problem")
    check(f.library(T.tasks("roman", "probe")[0]["question"]) == [], "…and not offered for an unrelated problem")
    ev = [r[0] for r in c.st.rows("SELECT state FROM skill_audit WHERE pid=? AND event='state'", (pid,))]
    check(ev[:3] == ["baseline", "designing", "writing"] and ev[-1] == "acquired", "every state transition is in the audit log")

    # ---------- the orchestrator really runs the skill inside its program ----------
    q = T.tasks("clock", "confirm")[1]["question"]
    prog = "```python\nprint('ANSWER: ' + add_minutes('%s', %s))\n```" % (q.split("at ")[1][:5], q.split("for ")[1].split(" ")[0])
    c.router = FakeRouter([("Write a short Python 3 program", prog)])
    o = RZ.Orchestrator(c)
    used = []
    f.attach(o)
    o.skill_hook = lambda names, ver: used.append((names, ver))
    S = {"t0": time.time(), "calls": 0, "tokens": 0, "models": {}, "steps": [], "tools": [], "stopped": None}
    P = {"type": "compute", "expect": "template", "parse": RZ.parse_task(q)}
    out = o.m_program(S, q, P, [], [])
    check(out.get("answer") == T.tasks("clock", "confirm")[1]["truth"] and S.get("skills_used") == ["add_minutes"],
          "the orchestrator's program calls the acquired skill (defined before the program runs) and records its use")
    o2 = RZ.Orchestrator(c, cfg={"skills": False})
    f.attach(o2)
    S2 = dict(S, calls=0, tools=[], steps=[])
    S2.pop("_skills", None); S2.pop("skills_used", None)
    out2 = o2.m_program(S2, q, P, [], [])
    check(out2.get("answer") is None and not S2.get("skills_used"), "with skills switched off (A/B) the helper is not available")

    # ---------- monitoring in real use → retirement ----------
    for i in range(SF.RETIRE_MIN_USES):
        f.record_use(["add_minutes"], i < 3)
    check(f.row(pid)["state"] == "retired", "a skill whose real answers are mostly unverified is retired automatically")
    c.st.exec("UPDATE skill_pipeline SET state='acquired', uses=0, uses_ok=0 WHERE id=?", (pid,))

    # ---------- refusals ----------
    c2 = Core(host=None, path="v60b.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    f2 = SF.SkillFactory(c2, llm=FakeLLM(b=BAD_B), make_solver=fake_solver(True, 0.0))
    only_clock(f2)
    st = f2.run_until(40)
    d2 = f2.row(st[0]["id"])
    check(d2["state"] == "rejected" and d2["attempts"] == SF.MAX_IMPROVE and "testing" in d2["why"],
          "two implementations that disagree (midnight wrap) → rewritten %d times, then rejected" % SF.MAX_IMPROVE)
    check(d2["tests"]["disagree"], "the disagreeing inputs are recorded")
    check(not f2.library(), "a rejected attempt is never offered to the solver")

    c3 = Core(host=None, path="v60c.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    f3 = SF.SkillFactory(c3, llm=FakeLLM(), make_solver=fake_solver(helps=False, base_ok=0.5))
    only_clock(f3)
    d3 = f3.row(f3.run_until(40)[0]["id"])
    check(d3["state"] == "rejected" and "no benefit" in d3["why"], "correct code that does not raise accuracy is rejected (no formal skills)")

    c4 = Core(host=None, path="v60d.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    L4 = FakeLLM()
    f4 = SF.SkillFactory(c4, llm=L4, make_solver=fake_solver(True, 1.0))
    only_clock(f4)
    d4 = f4.row(f4.run_until(40)[0]["id"])
    check(d4["state"] == "rejected" and "no gap" in d4["why"] and not L4.calls, "no gap (baseline already perfect) → stop before any model call")
    check(f4.detect() is None, "a rejected family waits (cooldown) instead of looping on the same failure")

    c5 = Core(host=None, path="v60e.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    f5 = SF.SkillFactory(c5, llm=FakeLLM(a=EVIL), make_solver=fake_solver(True, 0.0))
    only_clock(f5)
    d5 = f5.row(f5.run_until(40)[0]["id"])
    check(d5["state"] == "rejected" and "static check" in d5["why"], "code with a forbidden import never runs (static check)")

    # ---------- benchmark lock ----------
    c6 = Core(host=None, path="v60f.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    L6 = FakeLLM()
    f6 = SF.SkillFactory(c6, llm=L6, make_solver=fake_solver(True, 0.0))
    open("bench.lock", "w").close()
    r6 = f6.step()
    os.remove("bench.lock")
    check(r6.get("skipped") and not L6.calls and not c6.st.rows("SELECT id FROM skill_pipeline"),
          "while a benchmark lock exists: no model call and no new attempt")

    # ---------- resume after a kill in the middle of measuring ----------
    c7 = Core(host=None, path="v60g.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    solved = []

    def counting(skills):
        inner = fake_solver(True, 0.34)(skills)

        def s(t):
            solved.append(t["id"])
            return inner(t)
        return s
    f7 = SF.SkillFactory(c7, llm=FakeLLM(), make_solver=counting)
    only_clock(f7)
    f7.step(); f7.step()                                     # detected → baseline, first chunk (3 of 6)
    pid7 = c7.st.val("SELECT id FROM skill_pipeline")
    check(f7.row(pid7)["state"] == "baseline" and len(solved) == 3, "measuring is done in chunks and saved after each chunk")
    f7b = SF.SkillFactory(c7, llm=FakeLLM(), make_solver=counting)   # "restart": a new object on the same database
    f7b.run_until(80)
    check(f7b.row(pid7)["state"] == "acquired" and len(solved) == 24 and all(solved.count(x) == 2 for x in solved),
          "after a restart the attempt resumes where it stopped: 24 solves (12 problems × 2 arms), none repeated within an arm")

    # ---------- a new version replaces the old one only if it wins against it ----------
    stats = f.st.kv_get("skill_family_stats")
    stats["clock"]["acc"] = 0.5
    f.st.kv_set("skill_family_stats", stats)
    c.st.exec("UPDATE skill_pipeline SET updated=? WHERE id=?", (time.time(), pid))
    f._make_solver = fake_solver(True, 0.0)
    nv = f.run_until(80)
    newid = [x["id"] for x in nv if "id" in x][-1]
    dn, do = f.row(newid), f.row(pid)
    check(dn["version"] == 2 and dn["parent"] == pid, "an improved version is attempted with the current one as its parent")
    check(dn["state"] == "rejected" and do["state"] == "acquired",
          "the new version did not beat the current one (same help) → rejected, the current version stays")

    # ---------- guard ----------
    from . import codevo
    ce = codevo.CodeEvolution(c, root=os.path.dirname(os.path.dirname(os.path.abspath(T.__file__))))
    for rel in ("zintchi_ai/skill_tasks.py", "zintchi_ai/skillfactory.py"):
        new, why = ce.validate({"file": rel, "old": "x", "new": "y"})
        check(new is None and "🔒" in (why or ""), "self-evolution cannot change %s (the judge of skills)" % rel)

if __name__ == "__main__":
    print("✅ %d فحص" % run())
