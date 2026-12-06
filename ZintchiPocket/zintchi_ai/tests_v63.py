# -*- coding: utf-8 -*-
"""Acceptance tests for the functional agents (no language model: scripted fakes; everything else is real —
the real core queue, real routing, real devteam/codevo on a toy project, real skill factory, real triage).
For EVERY agent: it receives a real task through core.submit → core.step, executes it, its own success/failure record
changes, it reports to its parent, its output is stored. Plus: multi-agent pipelines, severity triage, agent management,
connectivity (no kind is executed by the core while an agent owns it; every handled kind is submitted somewhere).
Run: python -m zintchi_ai.tests_v63"""
import inspect
import json
import os
import re
import shutil
import tempfile
import time

from . import agentnet as AN
from . import roles as RO
from . import skillfactory as SF
from . import tests_v60 as V60
from . import tests_v61 as V61
from .codevo import CodeEvolution
from .core import Core
from .devteam import DevTeam
from .triage import Triage, decide

SIMPLE = ("eng_scan", "security_scan", "perf_scan", "twin_eval", "mem2_maint", "doc_update", "resource_check", "diagnose", "failure_scan",
          "evolve_code", "skill_factory", "dev_cycle", "agent_study", "science_cycle")


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_v63_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (تفعيل الوكلاء): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check, tmp)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


class ImproveLLM(V60.FakeLLM):
    """First implementation is wrong (no wrap past midnight) → disagreement → the Improvement agent's rewrite is right."""
    def __init__(s):
        V60.FakeLLM.__init__(s, a=V60.BAD_B)
        s.n_prog = 0

    def __call__(s, role, prompt, max_tokens, temperature):
        if role == "program" and not prompt.startswith("Design ONE"):
            s.n_prog += 1
            s.calls.append((role, prompt[:50]))
            return V60.BAD_B if s.n_prog == 1 else V60.GOOD
        return V60.FakeLLM.__call__(s, role, prompt, max_tokens, temperature)


def make_core(tmp, name, llm_skill=None):
    c = Core(host=None, path=name + ".db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    c.skillf = SF.SkillFactory(c, llm=llm_skill or V60.FakeLLM(), make_solver=V60.fake_solver(True, 0.34))
    root = V61.toy(os.path.join(tmp, name + "_proj"))
    cv = CodeEvolution(c, root=root, backup_dir=os.path.join(tmp, name + "_bkc"), timeout=120)
    cv.smoke_enabled = False
    c.devteam = DevTeam(c, llm=V61.FakeLLM(), codevo=cv)
    return c, root


def task(c, tid):
    r = c.st.one("SELECT kind, status, agent, result, err FROM tasks WHERE id=?", (tid,))
    return dict(zip(("kind", "status", "agent", "result", "err"), r))


def drain(c, n=300):
    for _ in range(n):
        if not c.step():
            return


def _run(check, tmp):
    c, root = make_core(tmp, "a")
    svc = {a.id: a for a in c.agents.values() if a.kind == "svc"}

    # ---------- 1-2. audit: every required role is a functional agent, an existing agent, or a documented shared service ----------
    check(set(svc) == set(AN.SPEC), "all %d functional role agents are registered and loaded as agents" % len(AN.SPEC))
    for r in RO.ROLES:
        rid = r[0]
        target = AN.ROLE_AGENT.get(rid, rid)
        ok = (target in c.agents and c.agents[target].status == "active" and c.agents[target].handles) or rid in AN.SHARED_SERVICE
        check(ok, "role %-18s → %s" % (rid, target if target in c.agents else AN.SHARED_SERVICE.get(rid)))
    for a in svc.values():
        check(a.params.get("mission") and a.params.get("responsibilities") and a.handles and a.params.get("tools") and a.parent in c.agents,
              "%s has a mission, responsibilities, task kinds, tools and a parent it reports to (%s)" % (a.id, a.parent))
        check(all(k in AN.HANDLERS for k in a.handles), "%s: every kind it accepts has a working handler" % a.id)

    # ---------- 6. every agent: receive a real task, execute, record, report, store ----------
    owners = {}
    for k in SIMPLE:
        own = [a for a in c.agents.values() if a.status == "active" and k in a.handles]
        check(len(own) >= 1, "%s has an owning agent" % k)
        a = own[0]
        before = dict(a.stats)
        tid = c.submit(k, {}, 9, key="acc:%s" % k)
        check(c.step(), "%s was taken from the persistent queue" % k)
        t = task(c, tid)
        a = c.agents[a.id]
        res = json.loads(t["result"]) if t["result"] else {}
        rec = (a.stats.get("done", 0) - before.get("done", 0), a.stats.get("failed", 0) - before.get("failed", 0))
        if t["status"] == "done" and AN.outcome(res) is None:
            exp = (0, 0)
        elif t["status"] == "done":
            exp = (1, 0) if AN.outcome(res) else (0, 1)
        else:
            exp = (0, 1)
        check(t["agent"] == a.id and t["status"] in ("done", "failed") and rec == exp,
              "%s executed by %s (not the core), status %s, own record +%s" % (k, a.id, t["status"], rec))
        msg = c.st.one("SELECT kind FROM messages WHERE frm=? AND to_=? AND ref=?", (a.id, a.parent or "master", str(tid)))
        if a.kind == "svc":
            check(msg is not None and msg[0] == ("report" if exp == (1, 0) or exp == (0, 0) else "failure"),
                  "%s reported the result to %s" % (a.id, a.parent))
            check(any(v.get("task") == tid for _, v in a.recall("out", 50)), "%s stored its output in its own memory" % a.id)
        owners[k] = a.id
    check(owners["agent_study"] == "research_agent" and owners["diagnose"] == "failure_analysis" and owners["evolve_code"] == "python_dev",
          "the former core-only kinds now reach their agents (agent_study, diagnose, evolve_code)")

    # failure path: a handler that raises → task failed, agent's failure recorded, failure reported to the parent
    a = c.agents["performance"]
    f0 = a.stats.get("failed", 0)
    orig = AN.HANDLERS["perf_scan"]
    AN.HANDLERS["perf_scan"] = lambda ag, t: 1 / 0
    try:
        tid = c.submit("perf_scan", {}, 9, key="acc:fail")
        c.step()
    finally:
        AN.HANDLERS["perf_scan"] = orig
    t = task(c, tid)
    check(t["status"] == "failed" and "ZeroDivisionError" in t["err"] and c.agents["performance"].stats["failed"] == f0 + 1 and
          c.st.one("SELECT 1 FROM messages WHERE frm='performance' AND kind='failure' AND ref=?", (str(tid),)),
          "a crash inside an agent → task failed, the agent's own failure count +1, failure reported to its parent")
    a = c.agents["documentation"]
    f0 = a.stats.get("failed", 0)
    orig = AN.HANDLERS["doc_update"]
    AN.HANDLERS["doc_update"] = lambda ag, t: {"ok": False, "why": "nothing written"}
    try:
        tid = c.submit("doc_update", {}, 9, key="acc:okfalse")
        c.step()
    finally:
        AN.HANDLERS["doc_update"] = orig
    check(c.agents["documentation"].stats["failed"] == f0 + 1, "a result that says ok=false is a failure in the agent's record (not a success)")

    # ---------- 3. developer team as agents: each stage executed by its owner through the queue ----------
    c2, root2 = make_core(tmp, "b")
    V61.failures(c2, 3, os.path.join(root2, "zintchi_ai", "calc.py"))
    c2.submit("dev_cycle", {}, 5, key="dev_cycle:t")
    drain(c2)
    j = c2.st.one("SELECT id, state FROM dev_jobs ORDER BY id LIMIT 1")
    check(j and j[1] == "applied", "a repeated real error went detect → propose → reproduce → verify → review → apply, all through the queue (%s)" % (j,))
    by = dict(c2.st.rows("SELECT kind, agent FROM tasks WHERE substr(key,1,4)='dev:' AND status='done'"))
    check(by == {"dev_propose": "backend_dev", "dev_reproduce": "debugging", "dev_verify": "testing", "dev_review": "code_review",
                 "dev_apply": "senior_dev"}, "each stage ran in its own specialist agent: %s" % by)
    check("return total / len(xs) if xs else 0.0" in open(os.path.join(root2, "zintchi_ai", "calc.py")).read(), "the real file was fixed")
    check(c2.st.val("SELECT status FROM findings WHERE job=?", (j[0],)) == "fixed", "the triaged finding is closed as fixed")
    check(AN.dev_agent_for({"file": "zintchi_ai/aimon_page.py"}) == "frontend_dev" and AN.dev_agent_for({"file": "zintchi_ai/calc.py"}) == "backend_dev",
          "the Senior Developer assigns by expertise: page files → Frontend, logic → Backend")

    # ---------- 5. failure detection: severity, not only 3 repeats ----------
    c3, root3 = make_core(tmp, "c")
    p3 = os.path.join(root3, "zintchi_ai", "calc.py")
    c3.st.exec("INSERT INTO tasks (key, kind, agent, payload, priority, status, created, started, finished, err) VALUES (?,?,?,?,?,?,?,?,?,?)",
               ("crit1", "report", "x", "{}", 1, "failed", time.time(), time.time(), time.time(),
                'Traceback (most recent call last):\n  File "%s", line 3, in avg\n    return total / len(xs)\nsqlite3.DatabaseError: database disk image is malformed' % p3))
    c3.st.exec("INSERT INTO tasks (key, kind, agent, payload, priority, status, created, started, finished, err) VALUES (?,?,?,?,?,?,?,?,?,?)",
               ("ord1", "report", "x", "{}", 1, "failed", time.time(), time.time(), time.time(),
                'Traceback (most recent call last):\n  File "%s", line 2, in avg\n    total = sum(xs)\nTypeError: bad operand' % p3))
    tid = c3.submit("failure_scan", {}, 9, key="fs")
    c3.step()
    tr = Triage(c3)
    F = {f["sig"][:20]: f for f in (tr.get(i) for (i,) in c3.st.rows("SELECT id FROM findings"))}
    crit = [f for f in F.values() if f["severity"] == "critical"]
    low = [f for f in F.values() if f["severity"] == "low"]
    check(crit and crit[0]["decision"] == "develop" and crit[0]["n"] == 1, "a data-corruption failure seen ONCE is critical → development starts")
    check(low and low[0]["decision"] == "watch", "an ordinary error seen once is only watched (no invented work)")
    check(decide("medium", True, 3, "failures") == "develop" and decide("high", True, 1, "security") == "develop" and
          decide("medium", False, 1, "architecture") == "investigate" and decide("high", False, 2, "capability") == "route" and
          decide("medium", True, 1, "review") == "watch", "repeated bugs, security, architecture, missing capabilities and lint hits are each routed by rule")
    c3.submit("dev_cycle", {}, 5, key="dev_cycle:c")
    drain(c3)
    j = c3.st.one("SELECT source, state FROM dev_jobs ORDER BY id LIMIT 1")
    check(j and j[0] == "failures:critical", "the developer team took the single critical failure first (%s)" % (j,))
    from . import priorities as PR
    c3b, _ = make_core(tmp, "c3b")
    c3b.st.exec("INSERT INTO tasks (key, kind, agent, payload, priority, status, created, started, finished, err) VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("crit2", "report", "x", "{}", 1, "failed", time.time(), time.time(), time.time(),
                 'Traceback (most recent call last):\n  File "%s", line 3, in avg\nMemoryError' % p3))
    Triage(c3b).scan_failures()
    items = PR.rank(c3b)
    check(items and items[0]["type"] == "fix" and "critical" in items[0]["why"], "a single critical finding tops the priority list")
    open(os.path.join(root3, "zintchi_ai", "srv.py"), "w").write("import subprocess\nsubprocess.run('ls', shell=True)\nx = 'shell=True'\n")
    ids = tr.scan_security(root3, ["zintchi_ai/srv.py"])
    f = tr.get(ids[0]) if ids else None
    check(len(set(ids)) == 1 and f["line"] == 2 and f["decision"] == "develop",
          "a real shell=True call is a security finding for development; the same text inside a string is not")

    # ---------- skill factory as agents (with a failing first implementation → the Improvement agent) ----------
    c4, _ = make_core(tmp, "d", llm_skill=ImproveLLM())
    V60.only_clock(c4.skillf)
    c4.submit("skill_factory", {}, 5, key="sf:t")
    drain(c4, 600)
    st = c4.st.one("SELECT state FROM skill_pipeline ORDER BY id LIMIT 1")
    by = {}
    for k, ag in c4.st.rows("SELECT kind, agent FROM tasks WHERE substr(key,1,6)='skill:' AND status='done'"):
        by.setdefault(k, set()).add(ag)
    check(st and st[0] == "acquired", "a skill went through every stage via the queue and was acquired (%s)" % (st,))
    check(by.get("skill_build") == {"skill_creation"} and by.get("skill_test") == {"testing"} and by.get("skill_improve") == {"skill_improvement"}
          and by.get("skill_measure") == {"qa"}, "design/write → Creation, tests → Testing, rewrite → Improvement, A/B → QA: %s" % by)
    check(c4.st.val("SELECT COUNT(*) FROM skill_audit WHERE state='improving'", (), 0) >= 1, "the improvement was triggered by a real failed test")

    # ---------- benchmark lock: stage tasks skip and do not loop ----------
    c5, root5 = make_core(tmp, "e")
    V61.failures(c5, 3, os.path.join(root5, "zintchi_ai", "calc.py"))
    c5.devteam.detect()
    AN.dispatch_dev(c5, 1)
    open(os.path.join(os.path.dirname(os.path.abspath(c5.st.path)), "bench.lock"), "w").write("x")
    drain(c5, 50)
    check(c5.st.val("SELECT COUNT(*) FROM tasks WHERE substr(key,1,4)='dev:'", (), 0) == 1 and c5.devteam.row(1)["state"] == "queued",
          "while a benchmark runs, a stage task skips without calling a model and without re-queuing itself")
    os.remove(os.path.join(os.path.dirname(os.path.abspath(c5.st.path)), "bench.lock"))

    # ---------- 4. autonomous agent management (run by the existing Agent Architect) ----------
    c6, _ = make_core(tmp, "f")
    doc = c6.agents["documentation"]
    doc.status = "suspended"
    doc.save()
    c6.reload_agents()
    old = time.time() - 3600
    c6.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created) VALUES ('o1','doc_update','{}',3,'queued',?)", (old,))
    c6.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created) VALUES ('o2','no_such_kind','{}',3,'queued',?)", (old,))
    c6.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created, started, agent) VALUES ('s1','mem2_maint','{}',3,'running',?,?,'knowledge')",
               (old - 86400, old - 86400))
    c6.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created, agent) VALUES ('r1','perf_scan','{}',1,'queued',?,'documentation')", (old,))
    for i in range(12):                                      # a weak, non-core clone of the Security agent
        c6.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created, started, finished, agent, err) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   ("w%d" % i, "security_scan", "{}", 1, "failed", old, old, old + 1, "sec2", "ValueError: boom"))
    c6.st.exec("INSERT INTO agents (id, name, kind, role, goal, instructions, perms, skills, params, status, version, parent, created, updated, stats, private, core) "
               "VALUES ('sec2','SEC CLONE','svc','x','x','x','[]','[]',?, 'active',1,'sw_architect',?,?,?,'{}',0)",
               (json.dumps({"handles": ["security_scan"]}), old, old, json.dumps({"done": 1, "failed": 11})))
    c6.reload_agents()
    tid = c6.submit("agent_mgmt", {}, 9, key="am")
    c6.step()
    t = task(c6, tid)
    r = json.loads(t["result"])
    check(t["agent"] == "architect", "agent management is executed by the existing Agent Architect (no duplicate manager agent)")
    check(r["created"] == ["auto_doc_update"] and "auto_doc_update" in c6.agents and c6.agents["auto_doc_update"].handles == ("doc_update",),
          "a missing specialist is detected from waiting work and a new agent is created for it")
    check(r["unmet"] == ["no_such_kind"], "work with no implementation anywhere is reported as unmet — no empty agent is invented")
    check(c6.st.val("SELECT status FROM tasks WHERE key='s1'") == "queued" and c6.st.val("SELECT agent FROM tasks WHERE key='r1'") is None,
          "a stuck running task is re-queued and a task forced to an inactive agent is released")
    check("sec2" in r["weak"] and "sec2" in r["retired"] and c6.agents["sec2"].status == "retired" and
          c6.st.one("SELECT 1 FROM findings WHERE key='weak_agent:sec2'"),
          "a weak agent becomes a triaged finding with its most common error; the weak non-core clone is retired safely")
    from .agentmgr import AgentManager
    M = AgentManager(c6)
    check(not M.retire(c6.agents["security"], "test") and c6.agents["security"].status == "active",
          "an agent whose work nobody else covers (or a core agent) is never retired")
    drain(c6, 20)
    check(c6.st.val("SELECT agent FROM tasks WHERE key='o1'") == "auto_doc_update" and c6.st.val("SELECT status FROM tasks WHERE key='o1'") == "done",
          "the waiting work is then executed by the newly created agent")
    P = c6.st.kv_get("agent_perf")
    check(P and "sw_architect" in P["teams"] and P["agents"]["sec2"]["rate"] is not None, "individual and team performance are stored from records")
    # duplicates (same kinds, same scope) → the weaker non-core one retires; backend/frontend differ by scope → kept
    for i in (1, 2):
        c6.st.exec("INSERT INTO agents (id, name, kind, role, goal, instructions, perms, skills, params, status, version, parent, created, updated, stats, "
                   "private, core) VALUES (?, 'D','svc','x','x','x','[]','[]',?, 'active',1,'architect',?,?,?,'{}',0)",
                   ("dup%d" % i, json.dumps({"handles": ["perf_scan", "twin_eval"], "scope": "z"}), old, old, json.dumps({"done": 10 * i, "failed": 0})))
    c6.reload_agents()
    out = M.cycle()
    check(out["retired"] == ["dup1"] and c6.agents["backend_dev"].status == "active" and c6.agents["frontend_dev"].status == "active",
          "duplicate responsibilities are found; the weaker duplicate retires, specialists split by expertise are kept")
    ina = {x["id"]: x for x in AgentManager(c6).inactive(time.time() + 8 * 86400)}
    check("research_agent" in ina and "security" in ina, "inactive agents are detected (and whether their kinds are ever submitted)")

    # ---------- 3. connectivity ----------
    from . import agents as AG, universe as UV
    src = inspect.getsource(UV) + inspect.getsource(AG)
    stage = set(AN.DEV_STAGE_KINDS + AN.SKILL_STAGE_KINDS)
    for k in sorted({k for a in svc.values() for k in a.handles}):
        sched = re.search(r'submit\("%s"|\("%s", \d+, \d\)' % (k, k), src)
        check(k in stage or sched, "%s is submitted by the scheduler or handed off by another agent (no disconnected agent)" % k)
    check(not c.st.one("SELECT 1 FROM tasks WHERE agent='core' AND kind IN (%s)" % ",".join("'%s'" % k for a in svc.values() for k in a.handles)),
          "no task of a kind owned by an agent was executed by the core")


if __name__ == "__main__":
    print("✅ %d فحص" % run())
