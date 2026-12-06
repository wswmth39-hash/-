# -*- coding: utf-8 -*-
"""🧑‍🤝‍🧑 AGENT NETWORK — the required roles as REAL agents on the core task queue (not role labels).

Every agent here is a row in the `agents` table (kind "svc") and an object the core routes tasks to:
  • mission + responsibilities (SPECS), the task kinds it handles, the tools (modules/functions) it calls
  • it receives tasks only through core.submit → core.step (the persistent queue, the resource manager, the heavy lock)
  • it executes them with the real component (devteam / skillfactory / triage / codevo / memory2 / …)
  • it records success or failure in its own stats (core.step → Agent.record), keeps its last outputs in private memory,
    and reports every result (or failure) to its parent agent in the messages table
  • multi-stage work is passed between agents as new queue tasks (dispatch_dev / dispatch_skills), so the stage owner
    really executes its stage — e.g. the Debugging agent writes the regression test, the Testing agent runs it,
    the Code Review agent reviews, the Senior Developer applies.

Roles that are NOT separate agents (architectural decision, documented in the audit):
  • chief → MASTER agent, research_director → RESEARCH agent, memory_opt → MEMORY agent, benchmarking → EVALUATOR agent
    (they already exist and do exactly that work; a second agent would be a duplicate)
  • reasoning_lead / critical_thinking / problem_solving / verification → a SHARED SERVICE inside the reasoning
    orchestrator (reason.py). They act inside ONE answer within milliseconds of each other; putting them on the queue would
    add latency and extra model calls for every question (rule 6) without any new capability.
  • agent management → the existing AGENT ARCHITECT agent (task kind agent_mgmt, agentmgr.py)."""
import os
import time

from .agents import AGENT_CLASSES, Agent
from .store import jd, jl

FRONTEND = (".html", ".js", ".css", "_page.py")
SCOPE = {"backend_dev": "backend files (Python logic)", "frontend_dev": "frontend files (%s)" % ", ".join(FRONTEND)}  # same kind, split by expertise

# id, name, parent, mission, responsibilities, handles, tools
SPECS = [
    ("research_agent", "RESEARCH AGENTS", "research", "Study sources for other agents and run the market science cycle",
     ["study what an agent needs from free legal sources", "run the measured market science cycle"], ("agent_study", "science_cycle"),
     ["webintel.study", "universe.market_science"]),
    ("sw_architect", "SOFTWARE ARCHITECT", "master", "Keep the code structure healthy and report architectural weaknesses",
     ["scan imports for cycles", "turn high-severity review findings into triaged findings"], ("eng_scan",),
     ["engineering.architecture", "engineering.review", "triage.scan_architecture"]),
    ("senior_dev", "SENIOR DEVELOPER", "sw_architect", "Lead the developer team: take triaged problems, assign stages, deploy",
     ["pick the next problem by severity × impact × evidence", "assign each stage to the right specialist", "apply approved patches via codevo"],
     ("dev_cycle", "dev_apply"), ["devteam.detect", "devteam.run_stage", "codevo.apply"]),
    ("backend_dev", "BACKEND DEVELOPER", "senior_dev", "Write the smallest patch for a backend (Python logic) problem",
     ["propose a patch for problems in backend files"], ("dev_propose",), ["devteam._s_proposing", "codevo.validate"]),
    ("frontend_dev", "FRONTEND DEVELOPER", "senior_dev", "Write the smallest patch for a page / UI problem",
     ["propose a patch for problems in page, script or style files"], ("dev_propose",), ["devteam._s_proposing", "codevo.validate"]),
    ("python_dev", "PYTHON DEVELOPER", "senior_dev", "Run the guarded code-evolution cycle (improvements with tests, backup and rollback)",
     ["run codevo cycles"], ("evolve_code",), ["codevo.cycle"]),
    ("debugging", "DEBUGGING ENGINEER", "sw_architect", "Reproduce a reported problem as a regression test without seeing the fix",
     ["write a regression test from the evidence only"], ("dev_reproduce",), ["devteam._s_reproducing"]),
    ("testing", "TESTING ENGINEER", "sw_architect", "Run tests before/after a change and test new skills against an independent implementation",
     ["prove a regression test fails before and passes after", "run the agreement test of a skill"], ("dev_verify", "skill_test"),
     ["devteam._s_verifying", "codevo.stage", "skillfactory._s_testing"]),
    ("code_review", "CODE REVIEWER", "sw_architect", "Review every patch independently before it can be deployed",
     ["two independent reviews; one rejection stops the change"], ("dev_review",), ["devteam._s_reviewing"]),
    ("security", "SECURITY ENGINEER", "sw_architect", "Find risky code and leaked secrets", ["scan project code for risky calls",
     "scan stored logs/results for leaked secrets"], ("security_scan",), ["triage.scan_security"]),
    ("performance", "PERFORMANCE ENGINEER", "sw_architect", "Detect slowdowns and calibrate the digital twin",
     ["compare task durations against the previous week", "calibrate the twin"], ("perf_scan", "twin_eval"), ["triage.scan_performance", "twin"]),
    ("skill_director", "SKILL DIRECTOR", "master", "Find measured capability gaps and drive skill attempts through their stages",
     ["start an attempt for the largest measured gap", "assign each stage to its owner"], ("skill_factory",), ["skillfactory.detect"]),
    ("skill_creation", "SKILL CREATION AGENT", "skill_director", "Design a skill specification and write two independent implementations",
     ["designing", "writing"], ("skill_build",), ["skillfactory._s_designing", "skillfactory._s_writing"]),
    ("skill_improvement", "SKILL IMPROVEMENT AGENT", "skill_director", "Rewrite a skill that failed its tests, from the failing evidence",
     ["improving"], ("skill_improve",), ["skillfactory._s_improving"]),
    ("qa", "QUALITY ASSURANCE AGENT", "evaluator", "Measure every skill A/B on probe and fresh confirm problems before it is accepted",
     ["baseline", "measuring", "confirming"], ("skill_measure",), ["skillfactory._s_baseline", "skillfactory._s_measuring",
                                                                   "skillfactory._s_confirming"]),
    ("knowledge", "KNOWLEDGE MANAGER", "master", "Keep shared knowledge clean: archive, consolidate procedures, detect conflicts",
     ["archive", "consolidate", "conflicts"], ("mem2_maint",), ["memory2.archive", "memory2.consolidate", "memory2.conflicts"]),
    ("documentation", "DOCUMENTATION AGENT", "evaluator", "Keep a changelog of every real change the system made to itself",
     ["write applied patches, acquired/retired skills and rollbacks to the changelog"], ("doc_update",), ["dev_audit", "skill_audit"]),
    ("resources", "RESOURCE MANAGER", "master", "Watch memory/CPU/models; unload idle models; trip circuit breakers",
     ["resource snapshot", "unload idle models", "circuit breakers"], ("resource_check",), ["universe.ResourceIntel"]),
    ("failure_analysis", "FAILURE ANALYST", "master", "Diagnose the system and triage every failure by severity, impact and evidence",
     ["diagnose", "scan failed tasks into findings", "find queued work no agent can take"], ("diagnose", "failure_scan"),
     ["diagnostics", "triage.scan_failures", "triage.scan_capability"]),
]
SPEC = {x[0]: dict(zip(("id", "name", "parent", "mission", "responsibilities", "handles", "tools"), x)) for x in SPECS}
# roles that map to an existing agent (not duplicated) or to a shared service
ROLE_AGENT = {"chief": "master", "research_director": "research", "memory_opt": "memory", "benchmarking": "evaluator",
              "architect": "sw_architect"}
SHARED_SERVICE = {"reasoning_lead": "reason.Orchestrator", "critical_thinking": "reason.Orchestrator (critic stage)",
                  "problem_solving": "reason.Orchestrator (candidates)", "verification": "reason.Orchestrator (verify stage)"}

DEV_STAGE_KINDS = ("dev_propose", "dev_reproduce", "dev_verify", "dev_review", "dev_apply")
SKILL_STAGE_KINDS = ("skill_build", "skill_test", "skill_improve", "skill_measure")


def seed(core):
    """Insert the agent rows once (never overwrites an agent the system has changed since)."""
    now = time.time()
    for a in SPECS:
        d = SPEC[a[0]]
        if core.st.one("SELECT 1 FROM agents WHERE id=?", (d["id"],)):
            continue
        params = {"handles": list(d["handles"]), "mission": d["mission"], "responsibilities": d["responsibilities"], "tools": d["tools"],
                  "scope": SCOPE.get(d["id"])}
        core.st.exec("INSERT INTO agents (id, name, kind, role, goal, instructions, perms, skills, params, status, version, parent, created, updated, "
                     "stats, private, core) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (d["id"], d["name"], "svc", d["name"].title(), d["mission"], "; ".join(d["responsibilities"]), jd(list(d["handles"])),
                      jd(d["tools"]), jd(params), "active", 1, d["parent"], now, now, "{}", "{}", 1))
        core.st.exec("INSERT OR IGNORE INTO agent_versions (agent_id, version, ts, spec, note) VALUES (?,?,?,?,?)",
                     (d["id"], 1, now, jd(dict(d, handles=list(d["handles"]))), "functional role agent"))


# ------------------------------ queue hand-offs between agents ------------------------------
def _pending(core, prefix, exclude=None):
    return core.st.one("SELECT id FROM tasks WHERE substr(key,1,?)=? AND status IN ('queued','running') AND id!=?",
                       (len(prefix), prefix, exclude or -1)) is not None


def dev_agent_for(job):
    f = (job.get("file") or "").lower()
    return "frontend_dev" if f.endswith(FRONTEND) else "backend_dev"


def dispatch_dev(core, jid, exclude=None, priority=3):
    """Queue the job's current stage for the agent that owns it (one open task per job)."""
    from .devteam import ACTIVE, STAGE_KIND
    d = core.devteam.row(jid)
    if not d or d["state"] not in ACTIVE or _pending(core, "dev:%d:" % jid, exclude):
        return None
    kind = STAGE_KIND[d["state"]]
    forced = dev_agent_for(d) if kind == "dev_propose" else None
    if forced and (forced not in core.agents or core.agents[forced].status != "active"):
        forced = None
    return core.submit(kind, {"job": jid}, priority, origin="dispatch", key="dev:%d:%s:%d" % (jid, d["state"], int(time.time() * 1000)),
                       agent=forced, heavy=True)


def dispatch_skills(core, pid, exclude=None, priority=3):
    from .skillfactory import ACTIVE, STATE_KIND
    d = core.skillf.row(pid)
    if not d or d["state"] not in ACTIVE or _pending(core, "skill:%d:" % pid, exclude):
        return None
    return core.submit(STATE_KIND[d["state"]], {"attempt": pid}, priority, origin="dispatch",
                       key="skill:%d:%s:%d" % (pid, d["state"], int(time.time() * 1000)), heavy=True)


# ------------------------------ handlers (one per task kind) ------------------------------
def _root(core):
    cv = getattr(core, "codevo", None)
    return getattr(cv, "root", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def h_agent_study(a, t):
    r = a.core.web.study(t["payload"].get("agent"))
    return {"ok": not (isinstance(r, dict) and r.get("error")), "study": r}


def h_universe(a, t):
    return {"ok": True, "result": a.core.u.run(t["kind"], t["payload"])}


def h_eng_scan(a, t):
    from .triage import Triage
    ids = Triage(a.core).scan_architecture(a.core.eng)
    arch = a.core.eng.architecture()
    return {"ok": True, "cycles": len(arch.get("cycles", [])), "findings": len(set(ids))}


def h_dev_cycle(a, t):
    dt = a.core.devteam
    from .skillfactory import bench_locked
    if bench_locked(a.core):
        return {"ok": True, "skipped": "benchmark lock"}
    dt._sync_rollbacks()
    new = None if dt.active_jobs() else dt.detect()
    sent = [x for x in (dispatch_dev(a.core, j["id"], t["id"]) for j in dt.active_jobs()) if x]
    return {"ok": True, "new_job": new, "dispatched": len(sent), "active": len(dt.active_jobs())}


def h_dev_stage(a, t):
    jid = t["payload"]["job"]
    r = a.core.devteam.run_stage(jid, t["kind"])
    if "skipped" not in r:
        dispatch_dev(a.core, jid, t["id"])
    st = r.get("state")
    return {"ok": st not in ("failed",), "job": jid, "state": st, "skipped": r.get("skipped")}


def h_evolve_code(a, t):
    cv = getattr(a.core, "codevo", None)
    if cv is None:
        return {"ok": True, "skipped": "code evolution is not enabled on this core"}
    return {"ok": True, "result": cv.cycle()}


def h_security(a, t):
    from .triage import Triage
    root = _root(a.core)
    files = []
    for sub in ("", "zintchi_ai"):
        d = os.path.join(root, sub)
        if os.path.isdir(d):
            files += [os.path.join(sub, f) if sub else f for f in sorted(os.listdir(d)) if f.endswith(".py")]
    ids = Triage(a.core).scan_security(root, files)
    return {"ok": True, "files": len(files), "findings": len(set(ids))}


def h_perf(a, t):
    from .triage import Triage
    return {"ok": True, "findings": len(set(Triage(a.core).scan_performance()))}


def h_skill_factory(a, t):
    sf = a.core.skillf
    from .skillfactory import bench_locked
    if bench_locked(a.core):
        return {"ok": True, "skipped": "benchmark lock"}
    new = None if sf.active() else sf.detect()
    sent = [x for x in (dispatch_skills(a.core, x["id"], t["id"]) for x in sf.active()) if x]
    return {"ok": True, "new_attempt": new, "dispatched": len(sent), "active": len(sf.active())}


def h_skill_stage(a, t):
    pid = t["payload"]["attempt"]
    r = a.core.skillf.run_state(pid, t["kind"])
    if "skipped" not in r and "noop" not in r:
        dispatch_skills(a.core, pid, t["id"])
    return {"ok": "error" not in r, "attempt": pid, "from": r.get("from"), "state": r.get("state"), "skipped": r.get("skipped") or r.get("noop")}


def h_docs(a, t):
    """Deterministic changelog from the audit tables (no model call, nothing invented)."""
    st = a.core.st
    since = (st.kv_get("doc_update_ts") or 0)
    lines = []
    if st.one("SELECT name FROM sqlite_master WHERE name='dev_audit'"):
        for ts, job, ev, det in st.rows("SELECT ts, job, event, detail FROM dev_audit WHERE ts>? AND event IN ('applied','rolled_back') ORDER BY ts",
                                        (since,)):
            lines.append("- %s dev job #%s %s: %s" % (time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts)), job, ev, (det or "")[:200]))
    if st.one("SELECT name FROM sqlite_master WHERE name='skill_audit'"):
        for ts, pid, state, ev, det in st.rows("SELECT ts, pid, state, event, detail FROM skill_audit WHERE ts>? AND state IN ('acquired','retired') "
                                               "ORDER BY ts", (since,)):
            lines.append("- %s skill attempt #%s %s (%s): %s" % (time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts)), pid, state, ev, (det or "")[:200]))
    path = os.path.join(os.path.dirname(os.path.abspath(st.path)), "CHANGELOG_AUTO.md")
    if lines:
        new = not os.path.exists(path)
        with open(path, "a", encoding="utf-8") as f:
            if new:
                f.write("# Changes the system made to itself (written by the Documentation agent from the audit logs)\n\n")
            f.write("\n".join(lines) + "\n")
    st.kv_set("doc_update_ts", time.time())
    return {"ok": True, "entries": len(lines), "file": os.path.basename(path)}


def h_resources(a, t):
    c = a.core
    snap = c.res2.snapshot()
    unloaded = c.res2.unload_idle()
    br = c.res2.breakers()
    return {"ok": True, "cpu": snap.get("cpu"), "ram": snap.get("ram"), "models": len(snap["models"]["loaded"]), "unloaded": unloaded,
            "breakers": sorted(br)}


def h_diagnose(a, t):
    return {"ok": True, "result": a.core.diag.run()}


def h_failure_scan(a, t):
    from .triage import Triage
    tr = Triage(a.core)
    f = tr.scan_failures()
    handled = {k for ag in a.core.agents.values() if ag.status == "active" for k in ag.handles}
    from .agents import CORE_TASKS
    from .universe import TASKS
    o = tr.scan_capability(handled | set(CORE_TASKS) | set(TASKS))
    crit = a.core.st.val("SELECT COUNT(*) FROM findings WHERE severity='critical' AND status='open'", (), 0)
    return {"ok": True, "failure_findings": len(set(f)), "orphan_kinds": len(set(o)), "open_critical": crit}


HANDLERS = {"agent_study": h_agent_study, "science_cycle": h_universe, "twin_eval": h_universe, "mem2_maint": h_universe,
            "eng_scan": h_eng_scan, "dev_cycle": h_dev_cycle, "dev_apply": h_dev_stage, "dev_propose": h_dev_stage,
            "dev_reproduce": h_dev_stage, "dev_verify": h_dev_stage, "dev_review": h_dev_stage, "evolve_code": h_evolve_code,
            "security_scan": h_security, "perf_scan": h_perf, "skill_factory": h_skill_factory, "skill_build": h_skill_stage,
            "skill_test": h_skill_stage, "skill_improve": h_skill_stage, "skill_measure": h_skill_stage, "doc_update": h_docs,
            "resource_check": h_resources, "diagnose": h_diagnose, "failure_scan": h_failure_scan}


def _summary(kind, res):
    keep = {k: v for k, v in (res or {}).items() if k not in ("result", "study") and not isinstance(v, (dict, list))}
    return "%s → %s" % (kind, jd(keep)[:300])


class ServiceAgent(Agent):
    """A functional agent: its handles/mission/tools come from its row (so the Agent Manager can create new ones as data)."""

    def __init__(s, core, row):
        Agent.__init__(s, core, row)
        s.handles = tuple(s.params.get("handles") or SPEC.get(s.id, {}).get("handles", ()))
        s.heavy = tuple(k for k in s.handles if k in DEV_STAGE_KINDS + SKILL_STAGE_KINDS + ("dev_cycle", "skill_factory", "science_cycle"))

    def run(s, task):
        fn = HANDLERS.get(task["kind"])
        if fn is None:
            raise ValueError("no handler for %s" % task["kind"])
        to = s.parent or "master"
        try:
            res = fn(s, task)
        except Exception as e:
            s.say(to, "failure", "%s failed: %s: %s" % (task["kind"], type(e).__name__, str(e)[:300]), ref=task["id"])
            s.remember("out", {"task": task["id"], "kind": task["kind"], "ok": False, "err": str(e)[:200]})
            raise
        s.say(to, "report" if res.get("ok", True) else "failure", _summary(task["kind"], res), ref=task["id"])
        s.remember("out", {"task": task["id"], "kind": task["kind"], "ok": bool(res.get("ok", True)), "res": _summary(task["kind"], res)})
        return res

    def view(s):
        v = Agent.view(s)
        v.update({"handles": list(s.handles), "mission": s.params.get("mission", s.goal), "responsibilities": s.params.get("responsibilities", []),
                  "tools": s.params.get("tools", s.skills)})
        return v


AGENT_CLASSES["svc"] = ServiceAgent


def outcome(res):
    """Success flag for the agent's record: a result that says ok=False is a failure; a skip is not counted at all."""
    if isinstance(res, dict):
        if res.get("skipped") or res.get("idle"):
            return None
        if res.get("ok") is False:
            return False
    return True


def view(core):
    rows = []
    for a in sorted(core.agents.values(), key=lambda x: x.id):
        st = a.stats
        rows.append({"id": a.id, "name": a.name, "kind": a.kind, "parent": a.parent, "status": a.status, "handles": list(a.handles),
                     "done": st.get("done", 0), "failed": st.get("failed", 0), "last": st.get("last")})
    return rows


__all__ = ["SPECS", "seed", "dispatch_dev", "dispatch_skills", "ServiceAgent", "HANDLERS", "outcome", "view", "jl"]
