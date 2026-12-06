# -*- coding: utf-8 -*-
"""🏛 ROLE REGISTRY — the requested agent roles mapped onto the components that ALREADY do that work (no duplicate agents,
no idle LLM loops). Every role has: a parent (hierarchy), the module that implements it, the task kinds / records it owns,
a measurable responsibility computed ONLY from real records, and a mistake count. A role with no records shows "no data"
(never a made-up number). Roles become active when their kind of work actually exists ("on demand"), and are reported
idle otherwise — so the number of working roles follows the real workload, not a fixed list."""
import importlib
import time

DAY, WEEK = 86400, 7 * 86400

# id, name, parent, module, task kinds, metric key
ROLES = [
    ("chief", "Chief Intelligence Orchestrator", None, "agents", ("plan", "decide"), "tasks"),
    ("research_director", "Research Director", "chief", "research", ("research", "agent_study"), "research"),
    ("research_agent", "Research Agents", "research_director", "webintel", ("agent_study", "science_cycle"), "tasks"),
    ("reasoning_lead", "Reasoning Agents", "chief", "reason", (), "reasoning"),
    ("critical_thinking", "Critical Thinking Agents", "reasoning_lead", "reason", (), "critic"),
    ("problem_solving", "Problem-Solving Agents", "reasoning_lead", "reason", (), "reasoning"),
    ("verification", "Independent Verification Agents", "reasoning_lead", "reason", (), "verification"),
    ("architect", "Software Architects", "chief", "engineering", ("eng_scan",), "tasks"),
    ("senior_dev", "Senior Developers", "architect", "devteam", ("dev_cycle", "dev_apply"), "code"),
    ("python_dev", "Python Developers", "senior_dev", "codevo", ("evolve_code",), "code"),
    ("backend_dev", "Backend Developers", "senior_dev", "devteam", ("dev_propose",), "code_backend"),
    ("frontend_dev", "Frontend Developers", "senior_dev", "devteam", ("dev_propose",), "code_frontend"),
    ("testing", "Testing Engineers", "architect", "devteam", ("dev_verify", "skill_test"), "testing"),
    ("debugging", "Debugging Engineers", "architect", "devteam", ("dev_reproduce",), "debugging"),
    ("code_review", "Code Reviewers", "architect", "devteam", ("dev_review",), "review"),
    ("security", "Security Engineers", "architect", "triage", ("security_scan",), "security"),
    ("performance", "Performance Engineers", "architect", "triage", ("perf_scan", "twin_eval"), "tasks"),
    ("skill_director", "Skill Discovery Agents", "chief", "skillfactory", ("skill_factory",), "skill_gaps"),
    ("skill_creation", "Skill Creation Agents", "skill_director", "skillfactory", ("skill_build",), "skill_build"),
    ("skill_improvement", "Skill Improvement Agents", "skill_director", "skillfactory", ("skill_improve",), "skill_improve"),
    ("knowledge", "Knowledge Management Agents", "chief", "memory2", ("mem2_maint",), "knowledge"),
    ("memory_opt", "Memory Optimization Agents", "knowledge", "memory", ("memory_maint", "mem2_maint"), "tasks"),
    ("benchmarking", "Benchmarking Agents", "chief", "bench", ("bench", "bench2", "matrix", "learn_eval"), "tasks"),
    ("qa", "Quality Assurance Agents", "benchmarking", "skillfactory", ("skill_measure",), "qa"),
    ("documentation", "Documentation Agents", "benchmarking", "agentnet", ("doc_update",), "docs"),
    ("resources", "Resource Management Agents", "chief", "universe", ("resource_check",), "resources"),
    ("failure_analysis", "Failure Analysis Agents", "chief", "triage", ("diagnose", "failure_scan"), "failures"),
]
KEYS = ("id", "name", "parent", "module", "kinds", "metric")


def _table(st, name):
    return bool(st.one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)))


def _tasks(st, kinds, since):
    if not kinds:
        return 0, 0, None
    q = ",".join("?" * len(kinds))
    done = st.val("SELECT COUNT(*) FROM tasks WHERE kind IN (%s) AND status='done' AND finished>?" % q, tuple(kinds) + (since,), 0)
    failed = st.val("SELECT COUNT(*) FROM tasks WHERE kind IN (%s) AND status='failed' AND finished>?" % q, tuple(kinds) + (since,), 0)
    last = st.val("SELECT MAX(COALESCE(finished, started, created)) FROM tasks WHERE kind IN (%s)" % q, tuple(kinds))
    return done, failed, last


def _m(value, n, what, mistakes=0):
    return {"value": value, "n": n, "what": what, "mistakes": mistakes}


def metric(core, key, kinds, since):
    """Measured responsibility of a role. Returns None when there is nothing real to measure yet."""
    st = core.st
    if key == "tasks":
        d, f, _ = _tasks(st, kinds, since)
        return _m(round(d / float(d + f), 3), d + f, "share of its tasks that finished without error", f) if d + f else None
    if key in ("reasoning", "verification", "critic"):
        R = [r for r in (st.kv_get("reason_recent", []) or []) if r.get("ts", 0) > since]
        if not R:
            return None
        if key == "reasoning":
            return _m(round(sum(1 for r in R if r.get("verified")) / float(len(R)), 3), len(R), "share of real answers that passed verification",
                      sum(1 for r in R if r.get("stopped")))
        cands = [c for r in R for c in r.get("cands", [])]
        if not cands:
            return None
        rej = sum(1 for c in cands if not c.get("ok"))
        if key == "critic":
            return _m(round(rej / float(len(cands)), 3), len(cands), "share of candidate answers the critic rejected")
        ev = _eval(core)
        vw = ev.get("verified_wrong") if ev else None
        return _m(round(1 - rej / float(len(cands)), 3), len(cands), "share of candidates accepted by verification"
                  + ("; verified-but-wrong in the last evaluation: %s" % vw if vw is not None else ""), vw or 0)
    if key == "research":
        n = st.val("SELECT COUNT(*) FROM knowledge WHERE ts>? AND source_type IS NOT NULL", (since,), 0)
        ok = st.val("SELECT COUNT(*) FROM knowledge WHERE ts>? AND source_type IS NOT NULL AND status='verified'", (since,), 0)
        return _m(round(ok / float(n), 3), n, "share of collected knowledge that became verified") if n else None
    if key == "knowledge":
        n = st.val("SELECT COUNT(*) FROM knowledge", (), 0)
        bad = st.val("SELECT COUNT(*) FROM knowledge WHERE status IN ('contradicted','conflict')", (), 0)
        return _m(n, n, "knowledge items stored (with %d marked contradictory)" % bad, bad) if n else None
    if key.startswith("code") or key in ("testing", "review", "debugging"):
        return _code_metric(st, key, since)
    if key == "security":
        n = st.val("SELECT COUNT(*) FROM code_versions WHERE status='refused' AND ts>?", (since,), 0) if _table(st, "code_versions") else 0
        m = st.val("SELECT COUNT(*) FROM tool_needs WHERE status='failed' AND why LIKE '%فحص%' AND ts>?", (since,), 0) if _table(st, "tool_needs") else 0
        k = st.val("SELECT COUNT(*) FROM skill_audit WHERE event='state' AND detail LIKE '%static check%' AND ts>?", (since,), 0) \
            if _table(st, "skill_audit") else 0
        f = st.val("SELECT COUNT(*) FROM findings WHERE source='security' AND updated>?", (since,), 0) if _table(st, "findings") else 0
        return _m(n + m + k + f, n + m + k + f, "unsafe changes blocked before running + security findings (%d)" % f) if n + m + k + f else None
    if key.startswith("skill_"):
        return _skill_metric(st, key, since)
    if key == "qa":
        if not _table(st, "dev_audit") and not _table(st, "skill_audit"):
            return None
        caught = (st.val("SELECT COUNT(*) FROM skill_audit WHERE state='rejected' AND ts>?", (since,), 0) if _table(st, "skill_audit") else 0) + \
                 (st.val("SELECT COUNT(*) FROM dev_audit WHERE event='tests_failed' AND ts>?", (since,), 0) if _table(st, "dev_audit") else 0)
        return _m(caught, caught, "changes or skills stopped by tests before reaching use") if caught else None
    if key == "docs":
        n = (st.val("SELECT COUNT(*) FROM tools WHERE status='approved' AND doc IS NOT NULL AND doc<>''", (), 0) if _table(st, "tools") else 0) + \
            (st.val("SELECT COUNT(*) FROM skill_pipeline WHERE state='acquired' AND spec LIKE '%\"doc\"%'", (), 0) if _table(st, "skill_pipeline") else 0)
        return _m(n, n, "approved tools and skills with documentation") if n else None
    if key == "resources":
        r = getattr(core, "res", None)
        if r is None:
            return None
        d = getattr(r, "deferred", 0) + getattr(r, "deferred_low", 0)
        return _m(d, d, "tasks deferred because the machine was short of memory/CPU (since start)") if d else None
    if key == "failures":
        n = st.val("SELECT COUNT(*) FROM tasks WHERE status='failed' AND finished>?", (since,), 0)
        if not n:
            return None
        if not _table(st, "findings"):
            return _m(0.0, n, "share of failed tasks triaged into findings (not triaged yet)")
        t = st.val("SELECT COALESCE(SUM(n),0) FROM findings WHERE source='failures' AND updated>?", (since,), 0)
        return _m(round(min(1.0, t / float(n)), 3), n, "share of failed tasks triaged into findings (severity/impact/evidence)")
    return None


def _code_metric(st, key, since):
    if key in ("code", "code_backend", "code_frontend", "review", "testing") and _table(st, "dev_jobs"):
        cond = {"code": "", "code_backend": " AND file LIKE '%.py'", "code_frontend": " AND (file LIKE '%page%' OR file LIKE '%.html' OR file LIKE '%.js')"}
        if key in cond:
            n = st.val("SELECT COUNT(*) FROM dev_jobs WHERE ts>?%s" % cond[key], (since,), 0)
            ok = st.val("SELECT COUNT(*) FROM dev_jobs WHERE ts>? AND state='applied'%s" % cond[key], (since,), 0)
            rb = st.val("SELECT COUNT(*) FROM dev_jobs WHERE ts>? AND state='rolled_back'%s" % cond[key], (since,), 0)
            return _m(round(ok / float(n), 3), n, "share of proposed changes applied and kept", rb) if n else None
        if key == "review":
            n = st.val("SELECT COUNT(*) FROM dev_audit WHERE event IN ('review_approve','review_reject') AND ts>?", (since,), 0)
            rej = st.val("SELECT COUNT(*) FROM dev_audit WHERE event='review_reject' AND ts>?", (since,), 0)
            return _m(round(rej / float(n), 3), n, "share of reviews that rejected the change") if n else None
        n = st.val("SELECT COUNT(*) FROM dev_audit WHERE event IN ('tests_written','tests_failed') AND ts>?", (since,), 0)
        return _m(n, n, "test suites written / failures caught by tests") if n else None
    if not _table(st, "code_versions"):
        return None
    n = st.val("SELECT COUNT(*) FROM code_versions WHERE ts>?", (since,), 0)
    if not n:
        return None
    kept = st.val("SELECT COUNT(*) FROM code_versions WHERE ts>? AND status IN ('applied','active')", (since,), 0)
    rb = st.val("SELECT COUNT(*) FROM code_versions WHERE ts>? AND status IN ('rolled_back','auto_rollback')", (since,), 0)
    ft = st.val("SELECT COUNT(*) FROM code_versions WHERE ts>? AND status IN ('failed_tests','failed_smoke')", (since,), 0)
    if key == "testing":
        return _m(ft, n, "code changes stopped by tests or the smoke run")
    if key == "debugging":
        return _m(rb, n, "changes rolled back after they caused errors", rb)
    return _m(round(kept / float(n), 3), n, "share of self-proposed code changes applied and kept", rb)


def _skill_metric(st, key, since):
    if not _table(st, "skill_pipeline"):
        return None
    if key == "skill_gaps":
        n = st.val("SELECT COUNT(*) FROM skill_pipeline WHERE created>?", (since,), 0)
        acq = st.val("SELECT COUNT(*) FROM skill_pipeline WHERE created>? AND state='acquired'", (since,), 0)
        return _m(round(acq / float(n), 3), n, "share of detected gaps that ended with an acquired skill") if n else None
    if key == "skill_build":
        n = st.val("SELECT COUNT(DISTINCT pid) FROM skill_audit WHERE state='testing' AND ts>?", (since,), 0)
        ok = st.val("SELECT COUNT(DISTINCT pid) FROM skill_audit WHERE state='measuring' AND ts>?", (since,), 0)
        rej = st.val("SELECT COUNT(DISTINCT pid) FROM skill_audit WHERE state='rejected' AND ts>?", (since,), 0)
        return _m(round(ok / float(n), 3), n, "share of written skills that passed independent agreement tests", rej) if n else None
    n = st.val("SELECT COUNT(*) FROM skill_audit WHERE state='improving' AND ts>?", (since,), 0)
    ok = st.val("SELECT COUNT(DISTINCT a.pid) FROM skill_audit a JOIN skill_audit b ON a.pid=b.pid WHERE a.state='improving' AND b.state='measuring' "
                "AND a.ts>?", (since,), 0)
    return _m(ok, n, "rewrites that made a failing skill pass its tests") if n else None


def _eval(core):
    try:
        from .aimon import EVAL_FILE
        import json
        import os
        p = EVAL_FILE if os.path.isabs(EVAL_FILE) else os.path.join(os.path.dirname(os.path.abspath(core.st.path)), EVAL_FILE)
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    except Exception:                                            # noqa: BLE001
        return None


def implemented(module):
    try:
        importlib.import_module("zintchi_ai." + module)
        return True
    except Exception:                                            # noqa: BLE001
        return False


def report(core, window=WEEK):
    """One row per role, from real records only. status: active (work in the last 24h) · idle (worked before) · on demand (no work of
    its kind has existed yet) · not built (its module does not exist yet)."""
    now, out = time.time(), []
    for r in ROLES:
        d = dict(zip(KEYS, r))
        _dn, _fl, last = _tasks(core.st, d["kinds"], now - window)
        m = metric(core, d["metric"], d["kinds"], now - window)
        if not implemented(d["module"]):
            status = "not built"
        elif last and now - last < DAY:
            status = "active"
        elif last or m:
            status = "idle"
        else:
            status = "on demand"
        from . import agentnet as AN                      # who executes the role: a functional agent, an existing agent, or a shared service
        aid = AN.ROLE_AGENT.get(d["id"], d["id"])
        a = getattr(core, "agents", {}).get(aid)
        d["agent"] = ("%s (%s)" % (a.id, a.status)) if a is not None else ("shared service: " + AN.SHARED_SERVICE[d["id"]]
                                                                          if d["id"] in AN.SHARED_SERVICE else None)
        d.update({"kinds": list(d["kinds"]), "status": status, "last": last, "measure": m})
        out.append(d)
    return out


def tree(rows=None):
    rows = rows if rows is not None else [dict(zip(KEYS, r)) for r in ROLES]
    kids = {}
    for r in rows:
        kids.setdefault(r["parent"], []).append(r)

    def walk(pid, depth):
        res = []
        for r in kids.get(pid, []):
            res.append(dict(r, depth=depth))
            res += walk(r["id"], depth + 1)
        return res
    return walk(None, 0)
