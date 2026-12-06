# -*- coding: utf-8 -*-
"""🧭 AGENT MANAGER — run by the existing AGENT ARCHITECT (task kind agent_mgmt). Everything it decides comes from the task and
agent records; there is no maximum number of agents and no agent is created or retired without a measured reason.

  • missing specialist : queued work of a kind that no active agent can take (and the core cannot run) → if a tested handler
                         for that kind exists (agentnet.HANDLERS) a new agent is created for it; otherwise it is reported as an
                         unmet capability (never a fake agent without an implementation)
  • stuck / orphaned tasks : 'running' far past its budget (worker died) → back to the queue; queued tasks forced to an agent
                         that is no longer active → released to any capable agent
  • inactive agents    : active, created > 7 days ago, no task in 7 days — and whether anything ever submits its kinds
  • duplicates         : active agents with the same set of task kinds → the measurably weaker non-core one is retired
  • weak agents        : success rate < 50% over ≥ 10 recorded tasks → a triaged finding with its most common error (so the
                         developer team can fix the cause); a weak non-core duplicate/clone is retired
  • safe retirement    : only when every kind it handles has another active agent (or a core fallback); its queued tasks are
                         released first
  • performance        : per agent and per team (parent → children) from the tasks table, stored for the control center"""
import json
import time

from .store import jd

WEEK = 7 * 86400
STUCK_MIN = 6 * 3600
WEAK_RATE, WEAK_N = 0.5, 10


class AgentManager:
    def __init__(s, core, by="architect"):
        s.core, s.st, s.by = core, core.st, by

    def _log(s, msg):
        s.st.log("agents", msg, agent=s.by)

    def handled(s):
        from .agents import CORE_TASKS
        from .universe import TASKS
        return {k for a in s.core.agents.values() if a.status == "active" for k in a.handles} | set(CORE_TASKS) | set(TASKS)

    # ------------------------------ tasks ------------------------------
    def reassign(s, now=None):
        now = now or time.time()
        out = {"requeued": [], "released": []}
        for tid, kind, payload, started in s.st.rows("SELECT id, kind, payload, started FROM tasks WHERE status='running' AND started IS NOT NULL"):
            try:
                budget = float((json.loads(payload or "{}") or {}).get("budget") or 0)
            except ValueError:
                budget = 0
            if now - started > max(STUCK_MIN, 3 * budget):
                s.st.exec("UPDATE tasks SET status='queued', started=NULL, agent=NULL WHERE id=?", (tid,))
                out["requeued"].append(tid)
        active = {a.id for a in s.core.agents.values() if a.status == "active"}
        for tid, ag in s.st.rows("SELECT id, agent FROM tasks WHERE status='queued' AND agent IS NOT NULL"):
            if ag not in active:
                s.st.exec("UPDATE tasks SET agent=NULL WHERE id=?", (tid,))
                out["released"].append(tid)
        if out["requeued"] or out["released"]:
            s._log("🔁 أعدت توزيع مهام: %d عالقة رجعت للطابور، %d كانت لوكيل غير نشط" % (len(out["requeued"]), len(out["released"])))
        return out

    # ------------------------------ creation ------------------------------
    def missing(s, older=600, now=None):
        now = now or time.time()
        h = s.handled()
        return [(k, n) for k, n in s.st.rows("SELECT kind, COUNT(*) FROM tasks WHERE status='queued' AND created<? GROUP BY kind", (now - older,))
                if k not in h]

    def create(s, kind, why):
        from . import agentnet
        if kind not in agentnet.HANDLERS:
            return None
        aid = "auto_%s" % kind
        n = 1
        while s.st.one("SELECT 1 FROM agents WHERE id=?", (aid,)):
            n += 1
            aid = "auto_%s_%d" % (kind, n)
        now = time.time()
        params = {"handles": [kind], "mission": "take the %s work no active agent could take" % kind, "responsibilities": [kind],
                  "tools": [agentnet.HANDLERS[kind].__name__], "created_because": why}
        s.st.exec("INSERT INTO agents (id, name, kind, role, goal, instructions, perms, skills, params, status, version, parent, created, updated, "
                  "stats, private, core) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (aid, "%s SPECIALIST" % kind.upper(), "svc", "specialist", params["mission"], why, jd([kind]), jd(params["tools"]), jd(params),
                   "active", 1, s.by, now, now, "{}", "{}", 0))
        s.st.exec("INSERT OR IGNORE INTO agent_versions (agent_id, version, ts, spec, note) VALUES (?,?,?,?,?)", (aid, 1, now, jd(params), why))
        s.core.reload_agents()
        s._log("🆕 وكيل جديد %s: %s" % (aid, why))
        return aid

    # ------------------------------ measurement ------------------------------
    def perf(s, now=None):
        now = now or time.time()
        P = {}
        for ag, status, n, dur in s.st.rows("SELECT agent, status, COUNT(*), AVG(finished-started) FROM tasks WHERE finished>? AND agent IS NOT NULL "
                                            "AND status IN ('done','failed') GROUP BY agent, status", (now - WEEK,)):
            d = P.setdefault(ag, {"done": 0, "failed": 0, "avg_s": None})
            d[status] = n
            if status == "done":
                d["avg_s"] = round(dur or 0, 2)
        for a in s.core.agents.values():                 # the agent's own record also counts results that said ok=False
            d = P.setdefault(a.id, {"done": 0, "failed": 0, "avg_s": None})
            d["rec_done"], d["rec_failed"] = a.stats.get("done", 0), a.stats.get("failed", 0)
            n = d["rec_done"] + d["rec_failed"]
            d["rate"] = round(d["rec_done"] / float(n), 3) if n else None
            d["n"] = n
        teams = {}
        for a in s.core.agents.values():
            if a.parent:
                t = teams.setdefault(a.parent, {"members": [], "done": 0, "failed": 0})
                t["members"].append(a.id)
                t["done"] += P[a.id]["rec_done"]
                t["failed"] += P[a.id]["rec_failed"]
        for t in teams.values():
            n = t["done"] + t["failed"]
            t["rate"] = round(t["done"] / float(n), 3) if n else None
        return P, teams

    def inactive(s, now=None):
        now = now or time.time()
        out = []
        for a in s.core.agents.values():
            if a.status != "active" or not a.handles or now - (a.created or now) < WEEK:
                continue
            last = s.st.val("SELECT MAX(COALESCE(finished, started)) FROM tasks WHERE agent=?", (a.id,))
            if last is None or now - last > WEEK:
                q = ",".join("?" * len(a.handles))
                ever = s.st.val("SELECT COUNT(*) FROM tasks WHERE kind IN (%s)" % q, tuple(a.handles), 0)
                out.append({"id": a.id, "last": last, "kinds_ever_submitted": ever,
                            "why": "its kinds are never submitted (disconnected)" if not ever else "no task for 7 days"})
        return out

    def duplicates(s):
        by = {}
        for a in s.core.agents.values():
            if a.status == "active" and a.handles:
                by.setdefault((tuple(sorted(a.handles)), a.params.get("scope")), []).append(a)   # same kinds AND same scope
        return [v for v in by.values() if len(v) > 1]

    def can_retire(s, a):
        others = {k for b in s.core.agents.values() if b.status == "active" and b.id != a.id for k in b.handles}
        from .agents import CORE_TASKS
        from .universe import TASKS
        return all(k in others or k in CORE_TASKS or k in TASKS for k in a.handles)

    def retire(s, a, why):
        if a.is_core or not s.can_retire(a):
            return False
        a.status = "retired"
        a.save()
        s.st.exec("UPDATE tasks SET agent=NULL WHERE status='queued' AND agent=?", (a.id,))
        s.core.reload_agents()
        s._log("🪦 تقاعد الوكيل %s: %s (مهامه المعلّقة أعيد توزيعها)" % (a.id, why))
        return True

    # ------------------------------ one management cycle ------------------------------
    def cycle(s):
        from .triage import Triage
        now = time.time()
        out = {"reassigned": s.reassign(now), "created": [], "unmet": [], "retired": [], "weak": []}
        for kind, n in s.missing(now=now):
            aid = s.create(kind, "%d queued %s tasks waited >10 min with no agent able to take them" % (n, kind))
            (out["created"] if aid else out["unmet"]).append(aid or kind)
        P, teams = s.perf(now)
        tr = Triage(s.core)
        for a in list(s.core.agents.values()):
            d = P.get(a.id) or {}
            if a.status != "active" or (d.get("n") or 0) < WEAK_N or d["rate"] >= WEAK_RATE:
                continue
            err = s.st.one("SELECT err, COUNT(*) c FROM tasks WHERE agent=? AND status='failed' GROUP BY substr(err,1,120) ORDER BY c DESC LIMIT 1", (a.id,))
            tr.upsert({"source": "agents", "key": "weak_agent:%s" % a.id, "severity": "medium", "impact": 1.0 + len(a.handles) / 4.0,
                       "reproducible": True, "n": d["n"], "file": None, "line": None, "sig": "weak agent %s" % a.id,
                       "evidence": "agent %s succeeded %.0f%% of %d recorded tasks; most common error: %s" % (
                           a.id, 100 * d["rate"], d["n"], (err[0] if err else "none recorded (results said ok=false)")[-600:])}, s.by)
            out["weak"].append(a.id)
            if not a.is_core and s.retire(a, "weak: %.0f%% success over %d tasks, another agent covers its work" % (100 * d["rate"], d["n"])):
                out["retired"].append(a.id)
        for grp in s.duplicates():
            grp = sorted(grp, key=lambda a: (bool(a.is_core), P[a.id]["rate"] if P[a.id]["rate"] is not None else 0.5, P[a.id]["n"]), reverse=True)
            for a in grp[1:]:
                if s.retire(a, "duplicate of %s (same task kinds; weaker or newer)" % grp[0].id):
                    out["retired"].append(a.id)
        out["inactive"] = s.inactive(now)
        s.st.kv_set("agent_perf", {"ts": now, "agents": P, "teams": teams, "inactive": out["inactive"]})
        return out
