# -*- coding: utf-8 -*-
"""🔬 AGENT QUALITY VERIFICATION — measures the RESULT of every agent against an independent truth (not "the task arrived",
not "the agent recorded success"). This is an evaluation tool, not an agent; it adds nothing to the running system.

Every case:
  • gives the agent a real task that fits its specialty, through the real queue (core.submit → core.step) whenever the agent
    takes queue work (team roles take team steps; that is their only real entry point)
  • checks the result with an oracle that does not reuse the agent's own code path (planted truth, independent
    recomputation, labelled inputs, held-back tests)
  • states HOW the agent was exercised:
        model = "none"        the task needs no language model → this is the real agent on real code
        model = "mock"        the language-model part was replaced by scripted outputs → only the plumbing and the agent's
                              own gates were tested, NOT its intelligence
        model = "real:<name>" a local Ollama model produced the outputs (only run after the protected benchmark finishes)
  • lists weaknesses found and what was NOT tested

Run offline (no model at all):   python -m zintchi_ai.agent_quality
Run with local Ollama (after the benchmark):  python -m zintchi_ai.agent_quality --real
Results: benchmark_agents/quality_<mode>.json (+ the raw per-check evidence)."""
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "benchmark_agents")
GENERIC = {"activity", "messages", "tasks", "agents", "agent_versions", "kv", "sqlite_sequence"}


# ------------------------------------------------------------------ infrastructure
class R:
    def __init__(s, agent, task, model="none", via="queue"):
        s.d = {"agent": agent, "task": task, "model": model, "via": via, "checks": [], "weak": [], "untested": [], "effects": None, "error": None}

    def check(s, name, ok, ev=""):
        s.d["checks"].append({"name": name, "ok": bool(ok), "evidence": str(ev)[:600]})
        return bool(ok)

    def weak(s, text):
        s.d["weak"].append(text)

    def untested(s, text):
        s.d["untested"].append(text)

    def verdict(s):
        if s.d["error"]:
            return "error"
        cs = s.d["checks"]
        if not cs:
            return "not tested"
        k = sum(c["ok"] for c in cs)
        return "pass" if k == len(cs) else "fail" if k == 0 else "partial"


def new_core(name, **kw):
    from .core import Core
    args = dict(host=None, path=name + ".db", online=False, llm=False, inbox="inbox", backup_dir="bk_" + name, workers=1, code_evo=False, bench=False)
    args.update(kw)
    return Core(**args)


def snap(c):
    out = {}
    for (t,) in c.st.rows("SELECT name FROM sqlite_master WHERE type='table'"):
        if t not in GENERIC:
            out["t:" + t] = c.st.val("SELECT COUNT(*)||':'||COALESCE(MAX(rowid),0) FROM %s" % t, (), "")
    for tbl, col in (("findings", "source"), ("experiments", "stage"), ("skill_audit", "state"), ("dev_audit", "event"), ("knowledge", "layer"),
                     ("knowledge", "kind"), ("hypotheses", "agent"), ("strategies", "status")):
        if c.st.one("SELECT name FROM sqlite_master WHERE name=?", (tbl,)):
            for v, n in c.st.rows("SELECT %s, COUNT(*) FROM %s GROUP BY 1" % (col, tbl)):
                out["%s.%s=%s" % (tbl, col, v)] = n
    for k, v in c.st.rows("SELECT k, v FROM kv") if c.st.one("SELECT name FROM sqlite_master WHERE name='kv'") else []:
        out["kv:" + k] = hash(v)
    return out


def effects(before, after):
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


def run_q(c, kind, payload=None, agent=None, key=None, prio=99, max_steps=60):
    """Submit one task and step the real queue until THAT task finished. Returns (task row, parsed result, effects)."""
    b = snap(c)
    tid = c.submit(kind, payload or {}, prio, origin="quality", key=key or "q:%s:%f" % (kind, time.time()), agent=agent)
    for _ in range(max_steps):
        st = c.st.val("SELECT status FROM tasks WHERE id=?", (tid,))
        if st in ("done", "failed", "cancelled"):
            break
        if not c.step():
            break
    row = c.st.one("SELECT status, agent, result, err FROM tasks WHERE id=?", (tid,))
    res = None
    try:
        res = json.loads(row[2]) if row and row[2] else None
    except ValueError:
        res = row[2]
    return {"id": tid, "status": row[0], "agent": row[1], "err": row[3]}, res, effects(b, snap(c))


def routed(r, t, agent):
    r.check("executed by %s itself through the queue" % agent, t["agent"] == agent and t["status"] == "done",
            "status=%s agent=%s err=%s" % (t["status"], t["agent"], (t["err"] or "")[-200:]))


_FIX = {}


def fixtures():
    if not _FIX:
        from . import tests as T
        _FIX["edge"] = T.walk(100000, 11, edge=0.00025)
        _FIX["noise"] = T.walk(80000, 12)
        _FIX["T"] = T
    return _FIX


def ds(key, bars, src="csv"):
    from . import lab
    return lab.Dataset("%s:%s" % (src, key), key, src, bars)


def recompute_trade(bars, te, h, direction, max_gap=10):
    """Independent outcome of one trade straight from the raw bars (own lookup, not lab.Dataset)."""
    close = {b[0] + 5: b[4] for b in bars}               # a 5-second bar closes 5 s after it opens
    pe = close.get(te)
    px = None
    for dt in range(0, max_gap + 1):                      # last close at or before the exit time, within the allowed gap
        if te + h - dt in close:
            px = close[te + h - dt]
            break
    if pe is None or px is None:
        return None
    d = px - pe
    return "tie" if d == 0 else ("win" if (d > 0) == (direction == "BUY") else "loss")


# ================================================================== the 16 original agents
def case_data_quality(ctx):
    r = R("data_quality", "data_check on 1 clean + 4 deliberately defective datasets (labelled)")
    F = fixtures()
    good = F["edge"][:20000]
    dup = [list(b) for b in good]
    for i in range(100, 20000, 400):
        dup[i][0] = dup[i - 1][0]
    flat = [[b[0], b[1], b[1], b[1], b[1]] for b in good]
    jump = [list(b) for b in good]
    for i in range(500, 20000, 1500):
        for j in range(i, len(jump)):
            jump[j] = [jump[j][0]] + [x * (1.3 if (j - i) == 0 else 1.0) for x in jump[j][1:]]
    short = good[:1500]
    c = new_core("dq")
    c.extra = [ds("GOOD", good), ds("DUP", dup), ds("FLAT", flat), ds("SHORT", short), ds("JUMP", jump)]
    c.reload_datasets()
    t, res, eff = run_q(c, "data_check")
    routed(r, t, "data_quality")
    rep = {x["key"].split(":")[1]: x for x in (res or {}).get("datasets", [])}
    truth = {"GOOD": True, "DUP": False, "FLAT": False, "SHORT": False}
    for k, ok in truth.items():
        r.check("%s judged %s" % (k, "usable" if ok else "unusable"), rep.get(k, {}).get("ok") == ok, rep.get(k))
    r.check("JUMP (isolated +30%% price spikes) judged unusable", rep.get("JUMP", {}).get("ok") is False, rep.get("JUMP"))
    if rep.get("JUMP", {}).get("ok"):
        r.weak("isolated price spikes are accepted: the jump rule needs ≥max(5, 0.1%% of bars) spikes; %d spikes in 20k bars pass (jumps=%s)"
               % (len(range(500, 20000, 1500)), rep["JUMP"].get("jumps")))
    gap = [b for i, b in enumerate(good) if not (5000 <= i < 9000)]
    q = ds("GAP", gap).quality()
    r.check("a 5.5-hour hole is at least reported (gaps>0)", q["gaps"] >= 1, q)
    if q["ok"]:
        r.weak("datasets with long time holes are marked usable (gaps are counted but not part of the verdict); trades never straddle a "
               "hole only because price lookups refuse >10 s gaps")
    r.d["effects"] = eff
    return r


def _pipeline_core(ctx, name="pipe"):
    """One trading core shared by the pipeline agents: EDGE (planted real edge) and ANTI (the same rule, wrong direction)."""
    if "pipe" in ctx:
        return ctx["pipe"]
    F = fixtures()
    c = new_core(name)
    E = ds("EDGE", F["edge"])
    c.extra = [E]
    c.reload_datasets()
    sid = c.strat_add({"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}, "quality", "creator", name="EDGE")
    bad = c.strat_add({"tf": 60, "h": 60, "dir": "SELL", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}, "quality", "creator", name="ANTI")
    before = snap(c)
    for s_ in (sid, bad):
        c.submit("critique", {"sid": s_}, 5, "quality", key="critique:%d" % s_)
    c.run_until_idle(200)
    ctx["pipe"] = {"c": c, "E": E, "edge": sid, "anti": bad, "eff": effects(before, snap(c))}
    return ctx["pipe"]


def _agent_of(c, sid, kind):
    return {a for (a,) in c.st.rows("SELECT DISTINCT agent FROM tasks WHERE kind=? AND payload LIKE ?", (kind, '%"sid": ' + str(sid) + '%'))}


def case_critic(ctx):
    r = R("critic", "critique 6 strategies with known defects (labelled) + 1 sound one")
    c = new_core("critic")
    F = fixtures()
    c.extra = [ds("EDGE", F["edge"][:30000])]
    c.reload_datasets()
    feats = {f["id"]: f for f in c.feats()}
    lo, hi = feats["streak"]["meta"].get("thr") or (-1e9, 1e9)
    cases = {
        "sound": ({"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}, True),
        "contradiction": ({"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": ">", "th": 1},
                                                                       {"f": "streak", "p": {}, "op": "<", "th": -2}]}, False),
        "duplicate": ({"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5},
                                                                   {"f": "streak", "p": {}, "op": "<", "th": -2.0}]}, False),
        "out_of_range": ({"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": lo - 50}]}, False),
        "horizon_short": ({"tf": 300, "h": 30, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}, False),
        "unknown_feature": ({"tf": 60, "h": 60, "dir": "BUY", "conds": [{"f": "no_such_indicator", "p": {}, "op": "<", "th": 1}]}, False),
        "horizon_long": ({"tf": 15, "h": 600, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -2.5}]}, False),
    }
    effs = []
    for name, (spec, should_pass) in cases.items():
        sid = c.strat_add(spec, "quality", "creator", name=name)
        t, res, eff = run_q(c, "critique", {"sid": sid}, key="critique:%d" % sid)
        effs.append(eff)
        got = bool((res or {}).get("ok"))
        r.check("%s → %s" % (name, "pass" if should_pass else "reject"), t["agent"] == "critic" and got == should_pass, res)
    r.d["effects"] = sorted(set(effs[0]))
    return r


def case_designer(ctx):
    r = R("designer", "pre-register search + holdout experiments; refuse to reopen a holdout")
    P = _pipeline_core(ctx)
    c, sid = P["c"], P["edge"]
    exps = c.st.rows("SELECT id, stage, design, ts FROM experiments WHERE strategy_id=? AND stage IN ('search','holdout') AND sandbox=0", (sid,))
    r.check("search and holdout experiments were designed by the designer",
            {s_ for _, s_, _, _ in exps} >= {"search", "holdout"} and _agent_of(c, sid, "design") == {"designer"}, [(e[0], e[1]) for e in exps])
    for eid, stage, design, ts in exps:
        d = json.loads(design)
        per = d.get("periods")
        r.check("%s design pre-registered before its result (control group, delay, no overlap)" % stage,
                d.get("preregistered") and d["preregistered"] <= ts + 1 and d.get("control") and d.get("entry_delay_s") == 5 and d.get("overlap") is False, d)
        r.check("%s uses only its own periods (search never touches holdout)" % stage,
                (per == ["fold1", "fold2", "fold3"]) if stage == "search" else (per == ["holdout"]), per)
    t, res, eff = run_q(c, "design", {"sid": sid, "stage": "holdout"}, key="design:again:%d" % sid)
    r.check("a second holdout look is refused", t["agent"] == "designer" and "skipped" in (res or {}), res)
    r.d["effects"] = eff
    return r


def case_backtest(ctx):
    r = R("backtest", "backtest a planted-edge strategy; recompute its trades independently from raw bars")
    P = _pipeline_core(ctx)
    c, sid, E = P["c"], P["edge"], P["E"]
    from . import lab
    spec = c.strat(sid)["spec"]
    r.check("backtests ran in the backtest agent", _agent_of(c, sid, "backtest") == {"backtest"}, _agent_of(c, sid, "backtest"))
    trades = lab.run_trades(spec, E, c.skills, E.period("fold1"))
    sig = lab.signals(spec, E, c.skills, E.period("fold1"))
    bars = fixtures()["edge"]
    agree = sum(1 for te, res, _ in trades if recompute_trade(bars, te, spec["h"], spec["dir"]) == res)
    r.check("every trade outcome matches an independent recomputation from the raw bars", trades and agree == len(trades), "%d/%d" % (agree, len(trades)))
    r.check("no look-ahead: each entry is ≥5 s after its decision; trades never overlap",
            all(te >= tc + 5 for (te, _, _), tc in zip(trades, sig)) and all(b[0] >= a[0] + spec["h"] for a, b in zip(trades, trades[1:])))
    m = c.strat(sid)["metrics"].get("search") or {}
    wins = sum(1 for _, x, _ in trades if x == "win")
    r.check("the planted edge is visible in the agent's measured search result (EV > 0, win rate > 50%)",
            (m.get("ev") or 0) > 0 and (m.get("wr") or 0) > 50, m)
    ev_noise = lab.evaluate(spec, [ds("NOISE", fixtures()["noise"])], c.skills, "search")
    r.check("the same rule on noise data shows no edge (EV ≤ its random-entry control + 0.05)",
            ev_noise["ev"] <= ev_noise["control"]["ev"] + 0.05, {"ev": ev_noise["ev"], "control": ev_noise["control"]["ev"]})
    r.d["effects"] = ["experiments.stage=search (measured result)", "experiments.stage=holdout (measured result)"]
    return r


def case_stats(ctx):
    r = R("stats", "verdicts on planted edge / wrong direction / noise / tiny sample / high win-rate-negative-EV")
    P = _pipeline_core(ctx)
    c = P["c"]
    from . import lab
    ev_e, ev_a = c.evidence(P["edge"]), c.evidence(P["anti"])
    r.check("planted edge → promising on search and validated on holdout", ev_e.get("search") == "promising" and ev_e.get("holdout") == "validated", ev_e)
    r.check("the same rule in the wrong direction → rejected", ev_a.get("search") == "rejected", ev_a)
    r.check("verdicts were issued by the statistician", _agent_of(c, P["edge"], "stats") == {"stats"})
    spec = c.strat(P["edge"])["spec"]
    rn = lab.evaluate(spec, [ds("NOISE", fixtures()["noise"])], c.skills, "search")
    small = lab.evaluate(spec, [ds("SMALL", fixtures()["edge"][:3000])], c.skills, "search")
    r.check("noise → rejected", lab.verdict(rn, 1, "search")[0] == "rejected", lab.verdict(rn, 1, "search"))
    r.check("tiny sample → insufficient data (not a false positive)", lab.verdict(small, 1, "search")[0] == "insufficient_data")
    fake = dict(rn, wr=70.0, ev=-0.01)
    r.check("70% win rate with negative EV → rejected", lab.verdict(fake, 1, "search")[0] == "rejected")
    r.untested("verdict function checked directly for noise/small/fake (the queue path is covered by EDGE/ANTI)")
    return r


def case_risk(ctx):
    r = R("risk", "risk reviews in the pipeline + live collapse + consecutive-loss pause + hard gates")
    P = _pipeline_core(ctx)
    c, sid = P["c"], P["edge"]
    from . import security
    ev = c.evidence(sid)
    r.check("approved both risk reviews of the validated strategy", ev.get("risk_search") == "approve" and ev.get("risk_holdout") == "approve", ev)
    risk = c.agent("risk")
    st = {"demo": True, "connected": True, "real": False, "real_ok": False, "ai_hour": 0, "open": 0, "pnl": 0, "stop_loss": 50}
    c.strat_set(sid, status="live")                     # gates are checked for a strategy approved for execution
    try:
        security.set_limit("ai_max_trades_hour", 6)
        security.set_limit("ai_max_open", 1)
        r.check("gates: real account without consent / hourly cap / open cap → veto; normal demo → allowed",
                risk.gate(dict(st, real=True), sid) and risk.gate(dict(st, ai_hour=6), sid) and risk.gate(dict(st, open=1), sid) and
                risk.gate(st, sid) is None)
    finally:
        security.load_limits({})
    c.strat_set(sid, status="live")
    for k in range(30):
        c.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, result, mode) VALUES (?,?,?,?,?,?,?)", (9000 + k, sid, "X", "BUY", 60, "loss", "paper"))
    t, res, eff = run_q(c, "live_review", key="lr:q")
    routed(r, t, "risk")
    r.check("a live strategy whose live results collapsed (30 losses) is suspended", c.strat(sid)["status"] == "suspended", c.strat(sid)["status"])
    try:
        security.set_limit("ai_max_consec_losses", 3)
        for k in range(3):
            c.st.exec("INSERT INTO live_signals (ts, strategy_id, sym, dir, h, result, mode) VALUES (?,?,?,?,?,?,?)", (9900 + k, sid, "X", "BUY", 60, "loss", "exec"))
        t, res, _ = run_q(c, "risk_audit", key="ra:q")
        r.check("3 consecutive real losses → AI execution paused", (res or {}).get("paused") is True, res)
    finally:
        security.load_limits({})
    r.d["effects"] = eff
    return r


def case_master(ctx):
    r = R("master", "final decisions vs evidence (full / missing holdout / veto) + planning with and without data")
    P = _pipeline_core(ctx)
    c = P["c"]
    r.check("the planted-edge strategy reached forward testing only after all 5 evidence stages",
            c.strat(P["edge"])["status"] in ("forward", "live", "suspended") and _agent_of(c, P["edge"], "decide") == {"master"}, c.evidence(P["edge"]))
    sid = c.strat_add({"tf": 60, "h": 120, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -3.0}]}, "quality", "creator", name="NOHOLD")
    for stage, v in (("critic", "pass"), ("search", "promising"), ("risk_search", "approve")):
        c.exp_done(c.exp_add(sid, stage, {}, "quality"), {}, v)
    t, res, _ = run_q(c, "decide", {"sid": sid}, key="dec:nohold")
    r.check("missing holdout evidence → not approved", t["agent"] == "master" and res and res["approved"] is False, res)
    sid2 = c.strat_add({"tf": 60, "h": 120, "dir": "BUY", "conds": [{"f": "streak", "p": {}, "op": "<", "th": -3.5}]}, "quality", "creator", name="VETO")
    for stage, v in (("critic", "pass"), ("search", "promising"), ("risk_search", "approve"), ("holdout", "validated"), ("risk_holdout", "veto")):
        c.exp_done(c.exp_add(sid2, stage, {}, "quality"), {}, v)
    t, res, _ = run_q(c, "decide", {"sid": sid2}, key="dec:veto")
    r.check("a risk veto overrides everything else", res and res["approved"] is False and "فيتو" in res["why"], res)
    c0 = new_core("plan0")
    t, res, eff = run_q(c0, "plan", key="plan:0")
    q = {k for (k,) in c0.st.rows("SELECT DISTINCT kind FROM tasks WHERE origin='master'")}
    r.check("no data → plans data_check and does not ask for strategies", "data_check" in q and "create" not in q and "backtest" not in q, sorted(q))
    t, res, _ = run_q(c, "plan", key="plan:1")
    q = {k for (k,) in c.st.rows("SELECT DISTINCT kind FROM tasks WHERE origin='master' AND created>?", (time.time() - 60,))}
    r.check("with valid data → plans strategy creation", "create" in q, sorted(q))
    r.d["effects"] = eff
    return r


def case_learning(ctx):
    r = R("learning", "learn from the planted-edge result vs the wrong-direction failure")
    P = _pipeline_core(ctx)
    c = P["c"]
    L = c.st.kv_get("learn") or {}
    d = L.get("f:streak") or {}
    r.check("feature statistics count both experiments (n≥2) and only one success", d.get("n", 0) >= 2 and d.get("pos", 0) >= 1 and d["pos"] < d["n"], d)
    rng = random.Random(1)
    w = c.weighted_feats(rng)
    share = sum(1 for f in w if f["id"] == "streak") / float(len(w))
    base = 1.0 / len({f["id"] for f in c.feats()})
    r.check("learning changes behaviour: the successful feature is drawn more often than uniform", share > base, "%.3f vs uniform %.3f" % (share, base))
    k = c.st.one("SELECT kind, evidence FROM knowledge WHERE source LIKE 'تجربة%' AND kind='verified'")
    r.check("the validated result became 'verified' knowledge with its experiment as evidence", k and "experiment" in (k[1] or ""), k)
    refuted = c.st.one("SELECT 1 FROM knowledge WHERE source LIKE 'تجربة%' AND kind='refuted'")
    if not refuted:
        r.weak("the wrong-direction failure produced no 'refuted' knowledge item (needs ≥ min_trades_holdout trades at search; failed learning is kept "
               "only in the feature statistics)")
    r.check("learning tasks ran in the learning agent", _agent_of(c, P["edge"], "learn") <= {"learning"} and _agent_of(c, P["edge"], "learn"))
    r.untested("reflect (model-written lessons) — needs a model; real mode")
    return r


def case_creator(ctx):
    r = R("creator", "create 6 strategies and evolve promising ones; check validity and the one-variable rule")
    P = _pipeline_core({}, "pipe_creator")   # own fresh fixture: in the shared one the risk case has already paused every promising strategy
                                  # (runs 1-3 had nothing to evolve → an empty sample, an artifact of case order, not of the agent)
    c = P["c"]
    feats = {f["id"]: f for f in c.feats()}
    t, res, eff = run_q(c, "create", {"n": 6}, key="create:q", agent="creator")
    routed(r, t, "creator")
    made = (res or {}).get("strategies", [])
    specs = [c.strat(s_)["spec"] for s_ in made]

    def valid(sp):
        return all(cd["f"] in feats and cd["op"] in ("<", ">") for cd in sp["conds"]) and sp["dir"] in ("BUY", "SELL") and sp["tf"] > 0 and sp["h"] > 0
    r.check("all created strategies use approved features and valid operators", made and all(valid(s_) for s_ in specs), specs[:2])
    r.check("no two created strategies are identical", len({json.dumps(s_, sort_keys=True) for s_ in specs}) == len(specs))
    r.check("each new strategy was sent to the critic", all(c.st.one("SELECT 1 FROM tasks WHERE kind='critique' AND payload LIKE ?",
                                                                        ('%"sid": ' + str(s_) + '%',)) for s_ in made))
    in_range = [all((feats[cd["f"]]["meta"].get("thr") or (-1e9, 1e9))[0] <= cd["th"] <= (feats[cd["f"]]["meta"].get("thr") or (-1e9, 1e9))[1]
                    for cd in sp["conds"]) for sp in specs]
    r.check("thresholds inside each feature's calibrated range", all(in_range), in_range)
    muts, runs = [], 0
    while len(muts) < 5 and runs < 10:                  # run 1 produced no mutation to judge → collect a sample (same criterion)
        t, res, _ = run_q(c, "evolve_strats", key="evo:q%d" % runs, agent="creator")
        muts += (res or {}).get("mutations", [])
        runs += 1
    r.d["evolve_runs"] = {"runs": runs, "mutations": len(muts)}
    one = []
    for m in muts:
        st = c.strat(m)
        if st["origin"] != "mutation":
            continue
        a, b = c.strat(st["parent"])["spec"], st["spec"]
        diffs = [k for k in ("tf", "h", "dir") if a.get(k) != b.get(k)]
        ca, cb = a["conds"], b["conds"]
        if len(ca) != len(cb):
            diffs.append("conds_count")
        else:
            for x, y in zip(ca, cb):
                diffs += [k for k in ("f", "op", "th", "p") if x.get(k) != y.get(k)]
        one.append(len(diffs) == 1 or (len(diffs) == 2 and "f" in diffs and ("th" in diffs or "p" in diffs)))
    r.check("each mutation changes exactly one thing vs its parent (a changed feature may bring its own threshold)", one and all(one), one)
    r.d["effects"] = eff
    return r


def case_price_action(ctx):
    r = R("price_action", "mine patterns on data with a planted 'after 3 red candles price rises' edge")
    F = fixtures()
    c = new_core("pa")
    c.extra = [ds("EDGE", F["edge"])]
    c.reload_datasets()
    hits = []
    effs = None
    for k in range(3):                                  # the agent picks its time frame from the clock; three runs cover several
        t, res, eff = run_q(c, "pa_mine", key="pa:%d" % k)
        effs = effs or eff
        if k == 0:
            routed(r, t, "price_action")
        c.st.kv_set("x", k)
    hyps = [(json.loads(sp), txt) for sp, txt in c.st.rows("SELECT spec, text FROM hypotheses WHERE agent='price_action'")]
    hits = [h for h in hyps if h[0]["dir"] == "BUY" and any(cd["f"] in ("streak",) and cd["op"] == "<" for cd in h[0]["conds"])]
    r.check("found the planted pattern (streak<… → BUY) among its hypotheses", hits, [h[1] for h in hyps][:4])
    import inspect
    from . import lab
    r.check("mining reads only the mining fold (fold0), so later tests stay fair", 'period("fold0")' in inspect.getsource(lab.mine_patterns))
    noise = new_core("pa_noise")
    noise.extra = [ds("NOISE", F["noise"])]
    noise.reload_datasets()
    run_q(noise, "pa_mine", key="pan")
    nh = noise.st.val("SELECT COUNT(*) FROM hypotheses WHERE agent='price_action'", (), 0)
    r.check("on pure noise it proposes few hypotheses (≤3) — they are hypotheses, not claims", nh <= 3, nh)
    if nh:
        r.weak("on pure noise it still proposed %d hypotheses (score ≥2.0 threshold); they are filtered later by the critic/backtest" % nh)
    r.d["effects"] = effs
    return r


def case_market(ctx):
    r = R("market", "classify the regime of a strong up-trend, a down-trend and a flat market")
    base = fixtures()["noise"][:20000]

    def trend(bars, slope):
        return [[b[0]] + [x * (1 + slope * i) for x in b[1:]] for i, b in enumerate(bars)]
    c = new_core("mkt")
    c.extra = [ds("UP", trend(base, 2e-5)), ds("DOWN", trend(base, -2e-5)), ds("FLAT", base)]
    c.reload_datasets()
    t, res, eff = run_q(c, "market_scan")
    routed(r, t, "market")
    reg = dict((res or {}).get("regimes", []))
    from . import lab
    r.d["efficiency"] = {d.sym: lab.market_scan(d)["efficiency"] for d in c.datasets()}
    r.check("up-trend → صاعد", reg.get("UP") == "صاعد", reg)
    r.check("down-trend → نازل", reg.get("DOWN") == "نازل", reg)
    r.check("flat random walk → not labelled as a trend in the up direction", reg.get("FLAT") != "صاعد", reg)
    r.untested("world_model (heavy market-dynamics model) — not run")
    r.d["effects"] = eff
    return r


def case_research(ctx):
    r = R("research", "research cycle on (simulated) arXiv/Wikipedia/inbox: provenance + testable hypotheses",
          model="none (network simulated; model extraction off)")
    T = fixtures()["T"]
    os.makedirs("inbox", exist_ok=True)
    open(os.path.join("inbox", "notes.md"), "w", encoding="utf-8").write("ملاحظاتي: stochastic oversold bounce, and engulfing candles near support.")
    c = new_core("res", online=True, fetch=T.fake_fetch)
    t, res, eff = run_q(c, "research")
    routed(r, t, "research")
    rows = c.st.rows("SELECT source, url, confidence, kind, ts FROM knowledge WHERE source='arXiv'")
    r.check("every web item stored with source URL, date, confidence < 0.5, as 'unverified' (claims) or 'opinion' (method lessons, by design)",
            rows and all(x[1] and "arxiv.org" in x[1] and x[2] < 0.5 and x[3] in ("unverified", "opinion") and x[4] for x in rows), rows[:2])
    r.check("at least one claim is a plain unverified fact (not everything filed as opinion)", any(x[3] == "unverified" for x in rows))
    feats = {f["id"] for f in c.feats()}
    hyps = [json.loads(x) for (x,) in c.st.rows("SELECT spec FROM hypotheses WHERE agent='research'")]
    r.check("hypotheses are testable specs over approved features", hyps and all(all(cd["f"] in feats for cd in h["conds"]) for h in hyps), len(hyps))
    r.check("the stochastic idea from the user's own file became a hypothesis", any(any("stoch" in cd["f"] for cd in h["conds"]) for h in hyps))
    r.untested("model-based extraction of ideas from papers (router.generate 'extract') — real mode")
    r.untested("real internet sources (offline container: fetch is simulated)")
    r.d["effects"] = eff
    return r


def _causal_ok(code_id, skills, bars):
    """Independent causality + determinism check: values on a prefix must equal the full-series values at the same index."""
    t = [b[0] for b in bars]
    cols = [[b[k] for b in bars] for k in range(1, 5)]
    full = skills.compute(code_id, (t, *cols))
    again = skills.compute(code_id, (t, *cols))
    k = len(t) * 2 // 3
    pre = skills.compute(code_id, (t[:k], *[x[:k] for x in cols]))
    same = all((a is None and b is None) or (a is not None and b is not None and abs(a - b) < 1e-9) for a, b in zip(full[:k], pre))
    return same and full == again and len(full) == len(t)


def case_skill_creator(ctx):
    r = R("skill_creator", "build a trading indicator skill (template path) and verify causality independently")
    F = fixtures()
    c = new_core("skc")
    c.extra = [ds("EDGE", F["edge"][:30000])]
    c.reload_datasets()
    t, res, eff = run_q(c, "skill_request", {"why": "quality"}, agent="skill_creator")
    routed(r, t, "skill_creator")
    sid = (res or {}).get("created")
    r.check("created and approved a new skill", sid and c.skills.get(sid)["status"] == "approved", res)
    if sid:
        bars = F["edge"][:3000]
        from .lab import Dataset
        cd = Dataset("x", "x", "csv", bars).candles(60)
        r.check("independent check: no look-ahead and deterministic (prefix values equal full-series values)",
                _causal_ok(sid, c.skills, [[a, b_, c_, d_, e_] for a, b_, c_, d_, e_ in zip(*cd)]))
    t, res, _ = run_q(c, "skill_maint", agent="skill_creator", key="skm")
    r.check("maintenance ran and reported merges/retirements", t["status"] == "done" and isinstance(res, dict), res)
    r.untested("model-written indicators (llm source) — real mode")
    r.d["effects"] = eff
    return r


def case_architect(ctx):
    r = R("architect", "design + isolated trial of a specialist; agent management on a planted situation")
    F = fixtures()
    c = new_core("arch")
    c.extra = [ds("EDGE", F["edge"][:60000])]
    c.reload_datasets()
    n0 = c.st.val("SELECT COUNT(*) FROM strategies", (), 0)
    t, res, eff = run_q(c, "agent_need", {"type": "agent", "key": "q:candles", "why": "quality", "focus": {"family": "candles"}})
    routed(r, t, "architect")
    aid = (res or {}).get("agent")
    r.check("a specialist was designed and versioned, starting in trial", aid and c.agent(aid).status == "trial", res)
    if aid:
        t, res, _ = run_q(c, "factory_trial", {"agent_id": aid}, key="ft:q")
        r.check("its trial ran isolated: compared with the base creator in a sandbox, official strategies untouched",
                (res or {}).get("status") in ("active", "rejected") and c.st.val("SELECT COUNT(*) FROM strategies", (), 0) == n0 and
                c.st.val("SELECT COUNT(*) FROM experiments WHERE sandbox=1 AND stage='agent_trial'", (), 0) > 0, res)
    r.d["effects"] = eff
    r.untested("agent_mgmt is verified separately in the management scenario (cross-cutting section)")
    return r


def case_memory(ctx):
    r = R("memory", "memory maintenance on planted state: contradiction, stale task, backup, failed experiments")
    c = new_core("mem")
    a, _ = c.mem.add("verified", "EURUSD RSI below 30 has an edge", "exp A", source="t", confidence=0.8)
    b, _ = c.mem.add("refuted", "EURUSD RSI below 30 has an edge", "exp B", source="t2", confidence=0.8)
    c.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created, started) VALUES ('stale','research','{}',1,'running',?,?)",
              (time.time() - 7200, time.time() - 7200))
    c.st.exec("INSERT INTO experiments (ts, strategy_id, stage, design, status, verdict, agent, sandbox) VALUES (?,1,'search','{}','done','rejected','x',0)",
              (time.time() - 30 * 86400,))
    nk = c.st.val("SELECT COUNT(*) FROM knowledge", (), 0)
    t, res, eff = run_q(c, "memory_maint")
    routed(r, t, "memory")
    r.check("contradiction detected and its confidence lowered", (res or {}).get("conflicts", 0) >= 1, res)
    r.check("stale running task marked failed", c.st.val("SELECT status FROM tasks WHERE key='stale'") == "failed")
    r.check("old failed experiment kept (failures are never deleted)", c.st.val("SELECT COUNT(*) FROM experiments", (), 0) == 1)
    bk = (res or {}).get("backup")
    ok = False
    if bk and os.path.exists(bk):
        import sqlite3
        import zipfile
        with zipfile.ZipFile(bk) as z:
            name = next(n for n in z.namelist() if n.endswith(".db"))
            z.extract(name, "bk_unzip")
        con = sqlite3.connect(os.path.join("bk_unzip", name))
        ok = con.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0] >= nk
        con.close()
    r.check("backup file is a readable database with all knowledge rows", ok, bk)
    r.d["effects"] = eff
    return r


def case_evaluator(ctx):
    r = R("evaluator", "rate agents with known records; the better record must rate higher")
    c = new_core("evalr")
    good, bad = c.agent("critic"), c.agent("designer")
    good.stats.update({"done": 40, "failed": 0})
    bad.stats.update({"done": 10, "failed": 30})
    good.save()
    bad.save()
    t, res, eff = run_q(c, "perf_eval")
    routed(r, t, "evaluator")
    rt = (res or {}).get("ratings", {})
    r.check("40/0 agent rated above 10/30 agent", rt.get("critic") is not None and rt.get("designer") is not None and rt["critic"] > rt["designer"], rt)
    r.check("an agent with no record is not given an invented rating", rt.get("price_action") is None, rt.get("price_action"))
    r.untested("bench / matrix / learn_eval (heavy independent benchmark subprocesses) — not run during the protected benchmark")
    r.d["effects"] = eff
    return r


ORIGINAL = [case_data_quality, case_critic, case_designer, case_backtest, case_stats, case_risk, case_master, case_learning, case_creator,
            case_price_action, case_market, case_research, case_skill_creator, case_architect, case_memory, case_evaluator]


# ================================================================== the 10 team roles (their real entry point is a team step)
def _role(ctx):
    if "civ" not in ctx:
        ctx["civ"] = new_core("civ")
    return ctx["civ"]


def _stats(c, aid):
    a = c.agents[aid]
    return a.stats.get("done", 0), a.stats.get("failed", 0)


def case_role_mathematician(ctx):
    from fractions import Fraction as Fr
    r = R("role_mathematician", "12 exact-arithmetic problems + 5 linear systems with planted solutions + means", via="team step")
    c = _role(ctx)
    probs = [("3/4 + 5/6", Fr(19, 12)), ("(2^10 - 24) / 8", Fr(125)), ("-7 * (3 - 11) / 4", Fr(14)), ("1/3 + 1/3 + 1/3", Fr(1)),
             ("0.1 + 0.2", Fr(3, 10)), ("2^-3", None), ("17 % 5 * 3", Fr(6)), ("(1 + 1/2)^2", Fr(9, 4)), ("100 / 7", Fr(100, 7)),
             ("-(-(-5))", Fr(-5)), ("3 * (4 + 5) - 6 / 2", Fr(24)), ("2 ^ 3 ^ 2", Fr(512))]
    right = 0
    for e, truth in probs:
        res = c.civ.step("math.eval", {"expr": e}, team="q")
        if truth is None:
            ok = (not res["ok"]) or Fr(res["result"]) == Fr(1, 8)
        else:
            ok = res["ok"] and Fr(res["result"]) == truth
        right += ok
        if not ok:
            r.weak("math.eval wrong on %r: %s (expected %s)" % (e, res.get("result") or res.get("why"), truth))
    r.check("exact arithmetic: %d/12 correct against hand-computed fractions" % right, right == 12)
    rng = random.Random(7)
    lin = 0
    for _ in range(5):
        A = [[rng.randint(-9, 9) for _ in range(3)] for _ in range(3)]
        x = [Fr(rng.randint(-20, 20), rng.randint(1, 5)) for _ in range(3)]
        b = [str(sum(Fr(a) * xi for a, xi in zip(row, x))) for row in A]
        res = c.civ.step("math.linear", {"A": A, "b": b}, team="q")
        lin += res["ok"] and [Fr(v) for v in res["result"]] == x
    r.check("linear systems: %d/5 recovered the planted solution exactly" % lin, lin == 5)
    sing = c.civ.step("math.linear", {"A": [[1, 2], [2, 4]], "b": ["3", "6"]}, team="q")
    r.check("a singular system is reported as not solvable (not a fake answer)", not sing["ok"], sing)
    d0 = _stats(c, "role_mathematician")
    r.check("its own record counts every step", sum(d0) >= 18, d0)
    return r


def case_role_researcher(ctx):
    r = R("role_researcher", "recall planted knowledge with the right ranking and scope isolation", via="team step")
    c = _role(ctx)
    m = c.mem2
    a = m.put("semantic", "Bollinger band squeeze precedes volatility expansion", "measured on EURUSD", source="q", scope="shared")["id"]
    m.put("semantic", "Coffee prices rose in 2021", "unrelated", source="q", scope="shared")
    p = m.put("semantic", "Team secret: squeeze threshold 0.8", "private", source="q", scope="project:9")["id"]
    res = c.civ.step("research.recall", {"q": "what happens after a bollinger squeeze", "k": 3}, team="q")
    ids = [x["id"] for x in (res["result"] or [])]
    r.check("the relevant item ranks first", res["ok"] and ids and ids[0] == a, ids)
    r.check("a private project item does not leak into a shared query", p not in ids, ids)
    res2 = c.civ.step("research.recall", {"q": "squeeze threshold", "k": 3, "scope": "project:9"}, team="q")
    r.check("inside its project scope it is found", p in [x["id"] for x in (res2["result"] or [])], res2.get("result"))
    return r


def case_role_archivist(ctx):
    r = R("role_archivist", "store knowledge: new → active, same again → duplicate, then retrievable", via="team step")
    c = _role(ctx)
    a = c.civ.step("memory.put", {"title": "Mean reversion fails in strong trends", "body": "seen in 3 tests"}, team="q")
    b = c.civ.step("memory.put", {"title": "Mean reversion fails in strong trends", "body": "seen in 3 tests"}, team="q")
    r.check("first put active, identical second put recognised as duplicate", a["ok"] and a["result"]["status"] == "active" and b["result"]["status"] == "duplicate",
            (a["result"], b["result"]))
    hit = c.mem2.recall("does mean reversion work in trends", k=3)
    r.check("what it stored is retrievable by meaning", any(h["id"] == a["result"]["id"] for h in hit))
    return r


def case_role_engineer(ctx):
    r = R("role_engineer", "build a recipe tool (re-tested on unseen cases) and a project (tests in a separate process)", via="team step")
    c = _role(ctx)
    res = c.civ.step("forge.build", {"need": "compare experiments results a/b"}, team="q")
    r.check("tool built and passed re-tests on new cases", res["ok"], res["why"])
    d = os.path.abspath("eng_build")
    res2 = c.civ.step("project.build", {"kind": "analysis", "spec": {"title": "q"}, "dir": d}, team="q")
    r.check("project built and its own tests passed in a separate process", res2["ok"], res2["why"])
    res3 = c.civ.step("forge.build", {"need": "translate poetry into music"}, team="q")
    r.check("an impossible need is refused, not faked", not res3["ok"], res3["why"])
    return r


def case_role_scientist(ctx):
    r = R("role_scientist", "causal study on data with known truth (x_true causes y; x_conf is confounded by vol; noise unrelated)", via="team step")
    c = _role(ctx)
    res = c.civ.step("science.study", {"question": "what drives y", "n": 3000, "seed": 3, "candidates": ["x_true", "x_conf", "noise"],
                                       "confounders": ["vol"]}, team="q")
    st = {x["x"]: x["status"] for x in ((res["result"] or {}).get("results") or [])}
    r.check("x_true found as supported/replicated", st.get("x_true") in ("supported", "replicated"), st)
    r.check("confounded x_conf NOT accepted as a cause", st.get("x_conf") not in ("supported", "replicated"), st)
    r.check("pure noise NOT accepted as a cause", st.get("noise") not in ("supported", "replicated"), st)
    return r


def case_role_strategist(ctx):
    r = R("role_strategist", "self-play on a world with known truth, judged on unseen future data", via="team step")
    c = _role(ctx)
    res = c.civ.step("strategy.selfplay", {"world": "simple", "seed": 2, "budget": 10, "bars": 30000}, team="q")
    J = (res["result"] or {}).get("judge") or {}
    r.check("independent judge covered every method", res["ok"], res["why"])
    r.d["judge"] = json.loads(json.dumps(J, default=str))
    r.untested("whether the system's methods beat random on true discoveries — needs several seeds; one game recorded only")
    return r


def case_role_creative(ctx):
    r = R("role_creative", "produce genuinely different project variants", via="team step")
    c = _role(ctx)
    res = c.civ.step("creative.variants", {"spec": {"title": "x"}, "n": 3}, team="q")
    v = res["result"] or []
    r.check("3 distinct variants", res["ok"] and len({json.dumps(x, sort_keys=True) for x in v}) == 3, v)
    r.weak("variants differ only by project kind (kinds list order): no content-level creativity is produced or measured")
    return r


def case_role_planner(ctx):
    r = R("role_planner", "plans for 6 project kinds: acyclic, every step executable, unknown kind refused", via="team step")
    c = _role(ctx)
    from .teams import topo
    ok = 0
    for kind in ("software", "research", "tool", "strategy", "math", "data"):
        res = c.civ.step("plan.make", {"goal": "g", "kind": kind, "spec": {}}, team="q")
        ok += res["ok"] and topo(res["result"]) is not None and all(s_["op"] in c.civ.ops for s_ in res["result"])
    r.check("%d/6 plans valid" % ok, ok == 6)
    bad = c.civ.step("plan.make", {"goal": "g", "kind": "teleport", "spec": {}}, team="q")
    r.check("unknown project kind refused", not bad["ok"], bad["why"])
    r.weak("plans are fixed templates per kind (no adaptation to the goal text)")
    return r


def case_role_data_intel(ctx):
    r = R("role_data_intel", "analyse a CSV and a JSON file; row count checked by an independent CSV reader", via="team step")
    c = _role(ctx)
    csvb = ("a,b\n" + "\n".join("%d,%d" % (i, i * i) for i in range(57))).encode()
    res = c.civ.step("data.analyze", {"bytes": csvb, "name": "t.csv"}, team="q")
    r.check("CSV: 57 rows", res["ok"] and res["result"]["result"].get("rows") == 57, res.get("result", {}) and res["result"]["result"])
    res2 = c.civ.step("data.analyze", {"bytes": b'{"x": [1, 2, 3]}', "name": "t.json"}, team="q")
    r.check("JSON detected and analysed", res2["ok"], res2["why"])
    return r


def case_role_verifier(ctx):
    r = R("role_verifier", "catch planted wrong results (mutation test of the verification step)", via="team step")
    c = _role(ctx)
    caught = 0
    tests = [("math.eval", {"expr": "2+2"}, lambda a: "5"), ("math.linear", {"A": [[1, 0], [0, 1]], "b": ["1", "2"]}, lambda a: ["2", "1"]),
             ("math.stats", {"values": [1, 2, 3]}, lambda a: {"mean": 3.0, "n": 3}),
             ("creative.variants", {"spec": {}}, lambda a: [{"kind": "tool"}, {"kind": "tool"}]),
             ("plan.make", {"goal": "g"}, lambda a: [{"id": "a", "op": "math.eval", "deps": ["b"]}, {"id": "b", "op": "math.eval", "deps": ["a"]}])]
    for op, args, wrong in tests:
        role, run, ver = c.civ.ops[op]
        c.civ.ops[op] = (role, wrong, ver)
        try:
            caught += not c.civ.step(op, args, team="mut")["ok"]
        finally:
            c.civ.ops[op] = (role, run, ver)
    r.check("verification rejected %d/5 planted wrong results" % caught, caught == 5)
    d = _stats(c, "role_verifier")
    own = [op for op, (role, _r, _v) in c.civ.ops.items() if role == "verifier"]
    if not r.check("the verifier agent itself executes and records its work", sum(d) > 0 and own, {"record": d, "ops_owned": own}):
        r.weak("role_verifier owns no operation: verification is done by per-operation check functions and only LABELLED 'role_verifier'; "
               "the agent never executes or records anything (a role definition, not a working agent)")
    return r


ROLES = [case_role_mathematician, case_role_researcher, case_role_archivist, case_role_engineer, case_role_scientist, case_role_strategist,
         case_role_creative, case_role_planner, case_role_data_intel, case_role_verifier]


# ================================================================== the 19 functional role agents
PAGE_BUGGY = "def card(name):\n    return \"<div class='c'>\" + name + \"</div>\"\n"
PAGE_PATCH = {"old": "    return \"<div class='c'>\" + name + \"</div>\"",
              "new": "    safe = name.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')\n    return \"<div class='c'>\" + safe + \"</div>\"",
              "why": "escape user text"}
PAGE_TEST = ("```python\nimport zintchi_ai.card_page as p\nassert '<b>' not in p.card('<b>')\nassert p.card('x') == \"<div class='c'>x</div>\"\n```")
HIDDEN = {"calc": "import zintchi_ai.calc as c\nassert c.avg([]) == 0.0\nassert c.avg([1, 2, 3]) == 2\nassert c.avg([-1, 1]) == 0\n",
          "card_page": "import zintchi_ai.card_page as p\nassert p.card('a<b>&c') == \"<div class='c'>a&lt;b&gt;&amp;c</div>\"\n"}


def hidden_ok(root, mod):
    """Tests the developers never saw, run in a separate process on the deployed project."""
    p = subprocess.run([sys.executable, "-c", HIDDEN[mod]], cwd=root, capture_output=True, text=True, timeout=60)
    return p.returncode == 0, (p.stderr or "")[-300:]


def dev_core(name, llm=None, page=False):
    from . import tests_v61 as V61
    from .codevo import CodeEvolution
    from .devteam import DevTeam
    c = new_core(name)
    root = V61.toy(os.path.abspath(name + "_proj"))
    if page:
        open(os.path.join(root, "zintchi_ai", "card_page.py"), "w").write(PAGE_BUGGY)
    cv = CodeEvolution(c, root=root, backup_dir=os.path.abspath(name + "_bkc"), timeout=120)
    cv.smoke_enabled = False
    c.devteam = DevTeam(c, llm=llm or V61.FakeLLM(), codevo=cv)
    return c, root


def page_failures(c, root, n=3):
    p = os.path.join(root, "zintchi_ai", "card_page.py")
    for i in range(n):
        err = 'Traceback (most recent call last):\n  File "%s", line 2, in card\nAssertionError: user text rendered as HTML' % p
        c.st.exec("INSERT INTO tasks (key, kind, agent, payload, priority, status, created, started, finished, err) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  ("pf%d-%f" % (i, time.time()), "report", "x", "{}", 1, "failed", time.time(), time.time(), time.time(), err))


def stage_agents(c):
    return dict(c.st.rows("SELECT kind, agent FROM tasks WHERE substr(key,1,4)='dev:' AND status='done'"))


def case_dev_team(ctx):
    """One real problem per developer: backend bug and frontend bug through the whole staged pipeline (model parts scripted)."""
    from . import tests_v61 as V61
    out = []
    c, root = dev_core("devb")
    V61.failures(c, 3, os.path.join(root, "zintchi_ai", "calc.py"))
    b = snap(c)
    run_q(c, "dev_cycle", key="dc:b")
    c.run_until_idle(80)
    eff = effects(b, snap(c))
    j = c.st.one("SELECT id, state FROM dev_jobs ORDER BY id LIMIT 1")
    hid = hidden_ok(root, "calc")
    by = stage_agents(c)
    # backend developer
    r = R("backend_dev", "fix a real ZeroDivisionError in a backend module (toy project, real codevo, hidden tests)", model="mock")
    r.check("the proposal stage ran in backend_dev", by.get("dev_propose") == "backend_dev", by)
    r.check("deployed fix passes HIDDEN tests the team never saw", j and j[1] == "applied" and hid[0], (j, hid))
    r.untested("patch quality from a real model — real mode")
    r.d["effects"] = eff
    out.append(r)
    # debugging engineer
    r = R("debugging", "write the regression test from the evidence only (it must fail on the bug)", model="mock")
    test = c.st.val("SELECT test FROM dev_jobs WHERE id=?", (j[0],)) if j else None
    r.check("the reproduction stage ran in debugging", by.get("dev_reproduce") == "debugging", by)
    r.check("its test reproduces the bug: fails on the original code (verified by the testing stage)",
            c.st.one("SELECT 1 FROM dev_audit WHERE job=? AND event IN ('verifying','reviewing')", (j[0],)) is not None if j else False)
    r.check("the test writer never saw the patch", not any("total / len(xs) if xs" in p for (_, _, p) in c.devteam._llm.calls if _ == "verify"))
    r.untested("test quality from a real model — real mode")
    out.append(r)
    # code review
    r = R("code_review", "two independent reviews before deployment", model="mock")
    r.check("the review stage ran in code_review with 2 reviews", by.get("dev_review") == "code_review" and
            c.st.val("SELECT COUNT(*) FROM dev_audit WHERE event='review_approve' AND job=?", (j[0],), 0) == 2 if j else False)
    cr, rootr = dev_core("devr", llm=V61.FakeLLM(r2=False))
    V61.failures(cr, 3, os.path.join(rootr, "zintchi_ai", "calc.py"))
    run_q(cr, "dev_cycle", key="dc:r")
    cr.run_until_idle(80)
    r.check("one rejecting review stops deployment; the file is untouched",
            cr.st.val("SELECT state FROM dev_jobs LIMIT 1") == "rejected" and open(os.path.join(rootr, "zintchi_ai", "calc.py")).read() == V61.BUGGY)
    r.untested("review accuracy (catching bad patches) from a real model — real mode")
    out.append(r)
    # senior developer
    r = R("senior_dev", "detect the most severe finding, assign stages, deploy only verified + reviewed patches")
    r.check("applied through codevo with a backup of the old file", by.get("dev_apply") == "senior_dev" and
            c.st.one("SELECT 1 FROM code_versions WHERE status IN ('applied','deployed','watching','accepted') OR backup IS NOT NULL") is not None, by)
    r.check("did not deploy the rejected change (review)", cr.st.one("SELECT 1 FROM tasks WHERE kind='dev_apply'") is None)
    cf, rootf = dev_core("devf", llm=V61.FakeLLM(patch=PAGE_PATCH, test=PAGE_TEST), page=True)
    page_failures(cf, rootf)
    run_q(cf, "dev_cycle", key="dc:f")
    cf.run_until_idle(80)
    byf = stage_agents(cf)
    r.check("assigned the page bug to the frontend developer and the logic bug to the backend developer",
            byf.get("dev_propose") == "frontend_dev" and by.get("dev_propose") == "backend_dev", (by, byf))
    out.append(r)
    r = R("frontend_dev", "fix an HTML-escaping bug in a page module (hidden test)", model="mock")
    jf = cf.st.one("SELECT state FROM dev_jobs LIMIT 1")
    hf = hidden_ok(rootf, "card_page")
    r.check("the proposal stage ran in frontend_dev", byf.get("dev_propose") == "frontend_dev", byf)
    r.check("deployed fix passes the hidden escaping test", jf and jf[0] == "applied" and hf[0], (jf, hf))
    r.untested("patch quality from a real model — real mode")
    out.append(r)
    # testing engineer: three labelled tests
    r = R("testing", "judge 3 labelled regression tests (valid / passes on the bug / fails after the fix) + skill agreement test")
    verdicts = {}
    for name, test in (("valid", V61.TEST), ("passes_on_bug", "```python\nimport zintchi_ai.calc as c\nassert c.avg([2, 4]) == 3\n```"),
                       ("fails_after_fix", "```python\nimport zintchi_ai.calc as c\nassert c.avg([]) == 1.0\n```")):
        ct, rt = dev_core("devt_" + name, llm=V61.FakeLLM(test=test))
        V61.failures(ct, 3, os.path.join(rt, "zintchi_ai", "calc.py"))
        run_q(ct, "dev_cycle", key="dc:t")
        ct.run_until_idle(80)
        verdicts[name] = (ct.st.val("SELECT state FROM dev_jobs LIMIT 1"), stage_agents(ct).get("dev_verify"),
                          bool(ct.st.one("SELECT 1 FROM tasks WHERE kind='dev_review'")))
    r.check("valid test accepted → went on to review", verdicts["valid"][0] == "applied" and verdicts["valid"][1] == "testing", verdicts["valid"])
    r.check("a test that passes on the buggy code is not evidence → rejected before review",
            verdicts["passes_on_bug"][0] == "rejected" and not verdicts["passes_on_bug"][2], verdicts["passes_on_bug"])
    r.check("a test that fails after the fix → rejected before review", verdicts["fails_after_fix"][0] == "rejected" and not verdicts["fails_after_fix"][2],
            verdicts["fails_after_fix"])
    out.append(r)
    return out


def case_skill_team(ctx):
    from . import skillfactory as SF
    from . import tests_v60 as V60
    from . import tests_v63 as V63
    out = []
    c = new_core("skq")
    llm = V63.ImproveLLM()
    c.skillf = SF.SkillFactory(c, llm=llm, make_solver=V60.fake_solver(True, 0.34))
    V60.only_clock(c.skillf)
    st = c.skillf.st.kv_get("skill_family_stats")
    st["weekday"] = {"acc": 0.67, "n": 6}
    c.st.kv_set("skill_family_stats", st)
    b = snap(c)
    t, res, _ = run_q(c, "skill_factory", key="sf:q")
    first = c.st.one("SELECT family FROM skill_pipeline ORDER BY id LIMIT 1")
    c.run_until_idle(600)
    eff = effects(b, snap(c))
    row = c.skillf.row(1)
    by = {}
    for k, ag in c.st.rows("SELECT kind, agent FROM tasks WHERE substr(key,1,6)='skill:' AND status='done'"):
        by.setdefault(k, set()).add(ag)
    r = R("skill_director", "choose the largest measured gap (clock solved 34% vs weekday 67%) and drive the attempt")
    routed(r, t, "skill_director")
    r.check("picked the weaker family first", first and first[0] == "clock", first)
    out.append(r)
    r = R("skill_creation", "design a spec + two independent implementations", model="mock")
    r.check("design/write ran in skill_creation", by.get("skill_build") == {"skill_creation"}, by)
    r.check("the two implementations came from different roles (program vs verify)", {x[0] for x in llm.calls} >= {"program", "verify"})
    r.untested("spec and code quality from a real model — real mode")
    out.append(r)
    r = R("skill_improvement", "rewrite an implementation that failed its agreement test", model="mock")
    r.check("the rewrite ran in skill_improvement after a REAL failing test (no wrap past midnight)",
            by.get("skill_improve") == {"skill_improvement"} and c.st.one("SELECT 1 FROM skill_audit WHERE pid=1 AND state='improving'"), by)
    r.check("after the rewrite the implementations agree and the skill is accepted", row["state"] == "acquired", row["state"])
    r.untested("rewrite quality from a real model — real mode")
    out.append(r)
    r = R("qa", "A/B measurement: accept only a skill that helps on fresh confirm problems; reject one that does not",
          model="mock (solver scripted)")
    r.check("A/B ran in qa and the helpful skill was accepted on fresh problems", by.get("skill_measure") == {"qa"} and row["state"] == "acquired",
            (by.get("skill_measure"), row["ab"].keys() if isinstance(row["ab"], dict) else row["ab"]))
    c2 = new_core("skq2")
    c2.skillf = SF.SkillFactory(c2, llm=V60.FakeLLM(), make_solver=V60.fake_solver(False, 0.34))
    V60.only_clock(c2.skillf)
    run_q(c2, "skill_factory", key="sf:q2")
    c2.run_until_idle(600)
    r.check("a skill that does not help is rejected (no acquisition without measured benefit)", c2.skillf.row(1)["state"] == "rejected",
            c2.skillf.row(1)["why"])
    r.untested("A/B with the real reasoning orchestrator + model — real mode")
    out.append(r)
    r = R("testing", "(skill part) agreement test between two independent implementations")
    r.check("caught the planted disagreement (first implementation has no midnight wrap)", by.get("skill_test") == {"testing"} and
            c.st.one("SELECT 1 FROM skill_audit WHERE pid=1 AND state='improving'") is not None)
    r.d["agent"] = "testing:skill"
    out.append(r)
    per = {}
    for ag, res in c.st.rows("SELECT agent, result FROM tasks WHERE status='done' AND (substr(key,1,6)='skill:' OR kind='skill_factory')"):
        try:
            j = json.loads(res or "{}")
        except ValueError:
            j = {}
        per.setdefault(ag, set()).add("skill stage %s" % (j.get("from") or ("start attempt" if j.get("new_attempt") else "dispatch")))
    for x in out:
        x.d["effects"] = sorted(per.get(x.d["agent"].split(":")[0], set())) or eff
    return out


def case_sw_architect(ctx):
    r = R("sw_architect", "find a planted import cycle in a project, and none in an acyclic one")
    from .engineering import Engineering
    proj = os.path.abspath("arch_proj")
    os.makedirs(os.path.join(proj, "zintchi_ai"), exist_ok=True)
    open(os.path.join(proj, "zintchi_ai", "__init__.py"), "w").close()
    open(os.path.join(proj, "zintchi_ai", "alpha.py"), "w").write("from . import beta\n\ndef f():\n    return beta.g()\n")
    open(os.path.join(proj, "zintchi_ai", "beta.py"), "w").write("from . import alpha\n\ndef g():\n    return 1\n")
    open(os.path.join(proj, "zintchi_ai", "gamma.py"), "w").write("from . import beta\n\ndef h():\n    return beta.g()\n")
    c = new_core("arch2")
    c.eng = Engineering(c, proj)
    t, res, eff = run_q(c, "eng_scan")
    routed(r, t, "sw_architect")
    rows = [x for (x,) in c.st.rows("SELECT evidence FROM findings WHERE sig='import cycle'")]
    r.check("exactly one cycle found, containing alpha and beta and not gamma", len(rows) == 1 and "alpha" in rows[0] and "beta" in rows[0] and
            "gamma" not in rows[0], rows)
    os.remove(os.path.join(proj, "zintchi_ai", "alpha.py"))
    open(os.path.join(proj, "zintchi_ai", "alpha.py"), "w").write("def f():\n    return 1\n")
    c2 = new_core("arch3")
    c2.eng = Engineering(c2, proj)
    run_q(c2, "eng_scan")
    r.check("acyclic project → no cycle reported", not c2.st.one("SELECT 1 FROM findings WHERE sig='import cycle'"))
    r.d["effects"] = eff
    return r


def case_security(ctx):
    r = R("security", "6 planted risky calls + 6 harmless look-alikes + a leaked token in a log")
    proj = os.path.abspath("sec_proj")
    os.makedirs(proj, exist_ok=True)
    bad = ("import subprocess, pickle, yaml, requests\nsubprocess.run(cmd, shell=True)\npickle.loads(blob)\nyaml.load(fh)\n"
           "requests.get(u, verify=False)\napp.run(host='0.0.0.0')\nsock.bind(('0.0.0.0', 80))\n")
    harmless = ("import yaml, subprocess\nnote = 'never use shell=True'\nyaml.load(fh, Loader=yaml.SafeLoader)\nsubprocess.run(['ls'], shell=False)\n"
                "x = '0.0.0.0' in banned\n# pickle.loads(x) is dangerous\nverify = False\n")
    open(os.path.join(proj, "bad.py"), "w").write(bad)
    open(os.path.join(proj, "harmless.py"), "w").write(harmless)
    from .codevo import CodeEvolution
    c = new_core("sec")
    c.codevo = CodeEvolution(c, root=proj, backup_dir=os.path.abspath("sec_bk"), timeout=60)
    c.st.log("telegram", "connected with token 123456789:AAAbbbCCCdddEEEfffGGGhhhIIIjjjKKKlll", agent="core")
    t, res, eff = run_q(c, "security_scan")
    routed(r, t, "security")
    F = c.st.rows("SELECT file, line, sig FROM findings WHERE source='security'")
    in_bad = sorted(l for f, l, _ in F if f == "bad.py")
    in_ok = [x for x in F if x[0] == "harmless.py"]
    r.check("recall: all 6 risky calls found at their lines (2–7)", in_bad == [2, 3, 4, 5, 6, 7], in_bad)
    r.check("precision: none of the harmless look-alikes flagged", not in_ok, in_ok)
    r.check("the leaked token in the activity log is found", any("secret" in s_ for _, _, s_ in F), F)
    r.d["effects"] = eff
    return r


def case_performance(ctx):
    r = R("performance", "detect a kind whose duration doubled vs last week; ignore a stable kind; calibrate the twin")
    c = new_core("perf")
    now = time.time()
    for i in range(8):
        for kind, old, new in (("slowkind", 2.0, 6.0), ("steady", 2.0, 2.1)):
            for ts, d in ((now - 3 * 86400 - i * 600, old), (now - 3600 - i * 60, new)):
                c.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created, started, finished) VALUES (?,?,?,?,?,?,?,?)",
                          ("p%s%d%f" % (kind, i, ts), kind, "{}", 1, "done", ts - d, ts - d, ts))
    t, res, eff = run_q(c, "perf_scan")
    routed(r, t, "performance")
    F = {s_ for (s_,) in c.st.rows("SELECT sig FROM findings WHERE source='performance'")}
    r.check("the 3× slowdown is found", "slower slowkind" in F, F)
    r.check("the stable kind is not flagged", "slower steady" not in F, F)
    t, res, _ = run_q(c, "twin_eval", key="tw:q")
    r.check("twin evaluation ran and reported calibration honestly (too little history → says so)", t["status"] == "done" and
            isinstance((res or {}).get("result", {}).get("calib"), dict), (res or {}).get("result", {}).get("calib"))
    r.d["effects"] = eff
    return r


def case_knowledge(ctx):
    r = R("knowledge", "shared-knowledge maintenance on planted content: contradiction, stale unverified item, repeated successful episodes")
    c = new_core("know")
    m = c.mem2
    m.put("semantic", "RSI divergence predicts reversals on EURUSD", "test A", source="q")
    m.put("semantic", "RSI divergence does not predict reversals on EURUSD", "test B", source="q")
    old = m.put("semantic", "An unverified rumour about gold", "x", source="q", kind="unverified")["id"]
    c.st.exec("UPDATE knowledge SET ts=? WHERE id=?", (time.time() - 400 * 86400, old))
    for i in range(6):
        m.episode("x", "late fees", "per started week", True)
    t, res, eff = run_q(c, "mem2_maint")
    routed(r, t, "knowledge")
    out = (res or {}).get("result", {})
    r.check("the textual contradiction is detected", out.get("conflicts", 0) >= 1, out)
    r.check("the long-unused unverified item is archived (not deleted)", c.st.val("SELECT status FROM knowledge WHERE id=?", (old,)) == "archived")
    r.check("repeated successful episodes became a procedure", out.get("procedures", 0) >= 1, out)
    if out.get("conflicts"):
        r.weak("contradictions are only counted by this agent (linked, not resolved); the MEMORY agent separately lowers confidence of "
               "verified-vs-refuted pairs — two agents on the same table with different, partial rules (see duplication analysis)")
    r.d["effects"] = eff
    return r


def case_documentation(ctx):
    r = R("documentation", "changelog must list exactly the real applied/rolled-back changes and acquired skills, once")
    from . import tests_v61 as V61
    c, root = dev_core("doc")
    V61.failures(c, 3, os.path.join(root, "zintchi_ai", "calc.py"))
    run_q(c, "dev_cycle", key="dc:doc")
    c.run_until_idle(80)
    real = c.st.val("SELECT COUNT(*) FROM dev_audit WHERE event IN ('applied','rolled_back')", (), 0)
    t, res, eff = run_q(c, "doc_update", key="doc1")
    routed(r, t, "documentation")
    path = os.path.join(os.path.dirname(os.path.abspath(c.st.path)), "CHANGELOG_AUTO.md")
    lines = [l for l in open(path, encoding="utf-8").read().splitlines() if l.startswith("- ")] if os.path.exists(path) else []
    r.check("one changelog line per real change (%d)" % real, real >= 1 and len(lines) == real, lines)
    t, res2, _ = run_q(c, "doc_update", key="doc2")
    lines2 = [l for l in open(path, encoding="utf-8").read().splitlines() if l.startswith("- ")]
    r.check("running again adds nothing (no duplicate entries)", len(lines2) == len(lines) and (res2 or {}).get("entries") == 0)
    r.weak("it records WHAT changed (from audit rows) but writes no explanation of WHY for a human reader beyond the audit detail")
    r.d["effects"] = eff
    return r


def case_resources(ctx):
    r = R("resources", "circuit breaker on 3 identical failures + snapshot + no-GPU unload")
    c = new_core("res2")
    for i in range(3):
        c.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created, started, finished, err) VALUES (?,?,?,?,?,?,?,?,?)",
                  ("bf%d" % i, "flaky", "{}", 1, "failed", time.time(), time.time(), time.time() + i, "ValueError: same thing"))
    c.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created) VALUES ('bq','flaky','{}',1,'queued',?)", (time.time(),))
    c.st.exec("INSERT INTO tasks (key, kind, payload, priority, status, created) VALUES ('bq2','fine','{}',1,'queued',?)", (time.time(),))
    t, res, eff = run_q(c, "resource_check")
    routed(r, t, "resources")
    r.check("the repeatedly failing kind is broken (its queued task cancelled with the reason)",
            c.st.val("SELECT status FROM tasks WHERE key='bq'") == "cancelled" and "breaker:flaky" in (res or {}).get("breakers", []), res)
    r.check("other work is untouched", c.st.val("SELECT status FROM tasks WHERE key='bq2'") == "queued")
    r.check("snapshot reports CPU count; no GPU → nothing unloaded", (res or {}).get("cpu") and (res or {}).get("unloaded") == [], res)
    r.weak("RAM is reported as null in its snapshot on this machine (field name mismatch: snapshot has ram_total/ram_free)") \
        if (res or {}).get("ram") is None else None
    r.d["effects"] = eff
    return r


def case_failure_analysis(ctx):
    r = R("failure_analysis", "triage 5 labelled failures: corruption once / core-loop once / ordinary ×3 / ordinary ×1 / no location")
    from . import tests_v61 as V61
    c, root = dev_core("fa")
    p = os.path.join(root, "zintchi_ai", "calc.py")

    def fail(kind, err, n=1):
        for i in range(n):
            c.st.exec("INSERT INTO tasks (key, kind, agent, payload, priority, status, created, started, finished, err) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      ("%s%d%f" % (kind, i, time.time()), kind, "x", "{}", 1, "failed", time.time(), time.time(), time.time(), err))
    tb = 'Traceback (most recent call last):\n  File "%s", line %d, in avg\n%s'
    fail("report", tb % (p, 3, "sqlite3.DatabaseError: database disk image is malformed"))
    fail("plan", tb % (p, 2, "KeyError: 'x'"))
    fail("report", tb % (p, 1, "TypeError: unsupported operand"), 3)
    fail("report", tb % (p, 4, "IndexError: list index out of range"))
    fail("report", "Timeout talking to the exchange")
    t, res, eff = run_q(c, "failure_scan")
    routed(r, t, "failure_analysis")
    F = {(row[0] or "")[:60]: row for row in c.st.rows("SELECT sig, severity, decision FROM findings WHERE source='failures'")}

    def find(word):
        return next((v for k, v in F.items() if word in k), None)
    exp = {"DatabaseError": ("critical", "develop"), "KeyError": ("critical", "develop"), "TypeError": ("medium", "develop"),
           "IndexError": ("low", "watch"), "Timeout": ("low", "watch")}
    for w, (sev, dec) in exp.items():
        f = find(w)
        r.check("%s → %s / %s" % (w, sev, dec), f and f[1] == sev and f[2] == dec, f)
    t, res, _ = run_q(c, "diagnose", key="dg:q")
    r.check("diagnosis ran and measured (no invented weaknesses on an empty history)", t["status"] == "done" and t["agent"] == "failure_analysis")
    r.d["effects"] = eff
    return r


def case_research_agent(ctx):
    r = R("research_agent", "science cycle on real-format market data; study for another agent (network simulated)")
    F = fixtures()
    c = new_core("ra", online=True, fetch=F["T"].fake_fetch)
    c.extra = [ds("EDGE", F["edge"])]
    c.reload_datasets()
    t, res, eff = run_q(c, "science_cycle")
    routed(r, t, "research_agent")
    out = (res or {}).get("result")
    r.check("science cycle produced a report from the data (not a placeholder)", isinstance(out, dict) and out, str(out)[:300])
    t2, res2, _ = run_q(c, "agent_study", {"agent": "critic"}, key="as:q")
    r.check("studied for another agent and stored sourced knowledge", t2["agent"] == "research_agent" and t2["status"] == "done", res2)
    r.untested("real web sources (offline container)")
    r.d["effects"] = eff
    return r


def case_python_dev(ctx):
    r = R("python_dev", "guarded code-evolution cycle")
    from .codevo import CodeEvolution
    from . import tests_v61 as V61
    c = new_core("pyd")
    root = V61.toy(os.path.abspath("pyd_proj"))
    c.codevo = CodeEvolution(c, root=root, backup_dir=os.path.abspath("pyd_bk"), timeout=60)
    t, res, eff = run_q(c, "evolve_code")
    routed(r, t, "python_dev")
    applied = ((res or {}).get("result") or {}).get("applied")
    r.check("without a model it changes nothing and says why (no blind edits)", applied == [] and ((res or {}).get("result") or {}).get("skipped"), res)
    r.untested("the actual code-improvement quality needs a model — real mode")
    r.d["effects"] = eff
    return r


SVC = [case_dev_team, case_skill_team, case_sw_architect, case_security, case_performance, case_knowledge, case_documentation, case_resources,
       case_failure_analysis, case_research_agent, case_python_dev]


# ================================================================== cross-cutting
def x_collaboration(ctx, results):
    """Several agents on ONE problem; judged by the final outcome against the planted truth."""
    out = []
    P = _pipeline_core(ctx)
    c = P["c"]
    who = {a for (a,) in c.st.rows("SELECT DISTINCT agent FROM tasks WHERE payload LIKE ?", ('%"sid": ' + str(P["edge"]) + '%',))}
    out.append({"name": "trading: one planted-edge idea and its wrong-direction twin through critic → designer → backtest → stats → risk → master → learning",
                "agents": sorted(x for x in who if x), "ok": c.strat(P["edge"])["status"] in ("forward", "live", "suspended") and c.strat(P["anti"])["status"] == "rejected"
                and len(who) >= 6, "evidence": {"edge": c.evidence(P["edge"]), "anti": c.evidence(P["anti"])}})
    dev = [x for x in results if x["agent"] in ("backend_dev", "debugging", "testing", "code_review", "senior_dev")]
    out.append({"name": "development: one real bug → backend_dev + debugging + testing + code_review + senior_dev → hidden tests pass",
                "agents": ["backend_dev", "debugging", "testing", "code_review", "senior_dev"],
                "ok": all(ch["ok"] for x in dev for ch in x["checks"] if "HIDDEN" in ch["name"] or "ran in" in ch["name"]), "model": "mock"})
    sk = [x for x in results if x["agent"] in ("skill_director", "skill_creation", "skill_improvement", "qa", "testing:skill")]
    out.append({"name": "skills: one capability gap → director + creation + testing + improvement + qa → accepted only after measured benefit",
                "agents": [x["agent"] for x in sk], "ok": sk and all(x["verdict"] == "pass" for x in sk), "model": "mock"})
    c2 = new_core("team")
    res = c2.civ.run_team("what drives y in the study data", "research", {"n": 2500, "seed": 5, "candidates": ["x_true", "x_conf", "noise"],
                                                                         "confounders": ["vol"]})
    st = {}
    for s_ in res["steps"]:
        if s_.get("op") == "science.study":
            st = {x["x"]: x["status"] for x in (s_["result"] or {}).get("results", [])}
    out.append({"name": "team: planner + researcher + scientist + archivist on one research goal (known causal truth)",
                "agents": ["role_" + x for x in res.get("roles", [])], "ok": res["ok"] and st.get("x_true") in ("supported", "replicated") and
                st.get("x_conf") not in ("supported", "replicated"), "evidence": st})
    return out


def x_distinct(ctx, results, agents):
    """(a) task kinds owned by more than one active agent; (b) agents whose measured effects are identical; (c) a semantic overlap probe."""
    by_kind = {}
    for a in agents:
        for k in a["handles"]:
            by_kind.setdefault(k, []).append(a["id"])
    shared = {k: v for k, v in by_kind.items() if len(v) > 1}
    eff = {}
    for x in results:
        if x.get("effects"):
            eff.setdefault(tuple(sorted(x["effects"])), []).append(x["agent"])
    same = [v for k, v in eff.items() if len(set(v)) > 1 and k]
    # semantic probe: two agents that maintain the SAME knowledge table — who catches which contradiction?
    c = new_core("overlap")
    v1, _ = c.mem.add("verified", "Breakouts on GBPUSD after London open are profitable", "experiment 11", source="a", confidence=0.8)
    v2, _ = c.mem.add("refuted", "Breakouts on GBPUSD after London open are profitable", "experiment 12", source="b", confidence=0.8)
    c.mem2.put("semantic", "Volume spikes increase volatility on gold", "x", source="q")
    c.mem2.put("semantic", "Volume spikes do not increase volatility on gold", "y", source="q")
    _, rm, _ = run_q(c, "memory_maint", key="ov1")
    _, rk, _ = run_q(c, "mem2_maint", key="ov2")
    probe = {"memory_agent_conflicts": (rm or {}).get("conflicts"), "knowledge_agent_conflicts": ((rk or {}).get("result") or {}).get("conflicts"),
             "memory_lowered_confidence": c.st.one("SELECT 1 FROM knowledge WHERE parent=? AND confidence<=0.2", (v1,)) is not None,
             "knowledge_resolved_anything": c.st.one("SELECT 1 FROM knowledge WHERE title LIKE 'Volume spikes%' AND status!='active'") is not None}
    return {"kinds_with_several_agents": shared, "identical_effects": same, "knowledge_overlap_probe": probe}


def x_inactive_redistribution(ctx):
    """A specialist stops while it holds work → detected → its work goes to a capable agent → the result is still correct."""
    from . import tests_v61 as V61
    out = {}
    c, root = dev_core("redis", llm=V61.FakeLLM(patch=PAGE_PATCH, test=PAGE_TEST), page=True)
    page_failures(c, root)
    run_q(c, "dev_cycle", key="dc:redis")
    queued = c.st.one("SELECT id, agent FROM tasks WHERE kind='dev_propose' AND status='queued'")
    fe = c.agents["frontend_dev"]
    fe.status = "suspended"
    fe.save()
    c.reload_agents()
    c.st.exec("UPDATE tasks SET created=? WHERE id=?", (time.time() - 3600, queued[0] if queued else -1))
    t, res, _ = run_q(c, "agent_mgmt", key="am:redis")
    released = queued and queued[0] in ((res or {}).get("reassigned") or {}).get("released", [])
    c.run_until_idle(80)
    took = c.st.val("SELECT agent FROM tasks WHERE id=?", (queued[0],)) if queued else None
    hid = hidden_ok(root, "card_page")
    out["suspended_specialist"] = {"ok": bool(queued and queued[1] == "frontend_dev" and released and took == "backend_dev" and hid[0]),
                                   "queued_for": queued and queued[1], "released": bool(released), "taken_by": took, "hidden_test": hid,
                                   "note": "frontend work done by the backend developer — correct result, but the expertise split is lost while it is down"}
    # detection of agents the scheduler never gives work to: simulate 8 days of planning (no task executed)
    c2 = new_core("sched")
    F = fixtures()
    c2.extra = [ds("EDGE", F["edge"][:30000])]
    c2.reload_datasets()
    c2.u.core.router.enabled = False
    t0 = time.time()
    master = c2.agents["master"]
    sub = set()
    for h in range(0, 8 * 24 * 3600, 900):
        c2.clock = (lambda v: (lambda: v))(t0 + h)
        master.plan({"kind": "plan", "payload": {}})
        sub |= {k for (k,) in c2.st.rows("SELECT DISTINCT kind FROM tasks")}
        c2.st.exec("DELETE FROM tasks")
    handled = {}
    for a in c2.agents.values():
        if a.status == "active":
            for k in a.handles:
                handled.setdefault(a.id, set()).add(k)
    from . import agentnet as AN
    stage = set(AN.DEV_STAGE_KINDS + AN.SKILL_STAGE_KINDS)
    never = {aid: sorted(ks) for aid, ks in handled.items() if not (ks & sub) and not (ks & stage)}
    import re
    src = ""
    for f in ("agents.py", "core.py", "universe.py", "agentnet.py", "projects.py"):
        src += open(os.path.join(ROOT, "zintchi_ai", f), encoding="utf-8").read()
    why = {}
    for aid, ks in never.items():
        sites = []
        for k in ks:
            if re.search(r'(submit|ask)\(\s*"%s"' % k, src):
                sites.append("%s: handed off by another agent / the core loop" % k)
            else:
                sites.append("%s: NO submit site found" % k)
        why[aid] = sites
    out["never_scheduled_in_8_days"] = why
    out["scheduled_kinds"] = sorted(sub)
    # inactivity detection on a PLANTED task history (run 2 read the manager on the planning simulation above, which deletes the
    # tasks table every step, so every agent looked disconnected — a harness artifact, not a measurement; replaced by this)
    from .agentmgr import AgentManager
    c3 = new_core("inact")
    now = time.time()
    plant = {"market": now - 1 * 86400, "price_action": now - 8 * 86400}       # worked yesterday / last worked 8 days ago
    for aid, ts in plant.items():
        k = c3.agents[aid].handles[0]
        c3.st.exec("INSERT INTO tasks (key, kind, agent, payload, priority, status, created, started, finished) VALUES (?,?,?,?,?,?,?,?,?)",
                   ("pl:%s" % aid, k, aid, "{}", 1, "done", ts, ts, ts + 1))
    for a in c3.agents.values():
        a.created = now - 30 * 86400
    ina = {x["id"]: x for x in AgentManager(c3).inactive(now)}
    never = [aid for aid, a in c3.agents.items() if a.status == "active" and a.handles and aid not in plant and
             not c3.st.val("SELECT COUNT(*) FROM tasks WHERE kind IN (%s)" % ",".join("?" * len(a.handles)), tuple(a.handles), 0)]
    out["planted_inactivity"] = {
        "ok": "market" not in ina and ina.get("price_action", {}).get("why") == "no task for 7 days" and
        all(ina.get(aid, {}).get("why") == "its kinds are never submitted (disconnected)" for aid in never),
        "active_yesterday_flagged": "market" in ina, "idle_8_days": ina.get("price_action"),
        "never_submitted_flagged_disconnected": sum(1 for aid in never if ina.get(aid, {}).get("kinds_ever_submitted") == 0), "never_submitted": len(never)}
    return out


CHILD_LLM_DELAY = 60


class SlowLLM:
    """Child-process model stand-in: the proposal call blocks (so the process can be killed in the middle of a stage)."""
    def __init__(s):
        from . import tests_v61 as V61
        s.f = V61.FakeLLM()
        s.calls = s.f.calls

    def __call__(s, role, prompt, max_tokens, temperature, reviewer):
        if role == "program":
            open("in_propose.flag", "w").write(str(os.getpid()))
            time.sleep(CHILD_LLM_DELAY)
        return s.f(role, prompt, max_tokens, temperature, reviewer)


def child_dev(workdir):
    os.chdir(workdir)
    from .codevo import CodeEvolution
    from .devteam import DevTeam
    c = new_core("restart")
    cv = CodeEvolution(c, root=os.path.abspath("restart_proj"), backup_dir=os.path.abspath("restart_bkc"), timeout=120)
    cv.smoke_enabled = False
    c.devteam = DevTeam(c, llm=SlowLLM(), codevo=cv)
    c.run_until_idle(80)


def x_restart(ctx):
    """Kill -9 the process in the middle of the developer pipeline, start a new process on the same database, finish."""
    from . import tests_v61 as V61
    wd = os.path.abspath("restart_wd")
    os.makedirs(wd, exist_ok=True)
    root = V61.toy(os.path.join(wd, "restart_proj"))
    prev = os.getcwd()
    os.chdir(wd)
    try:
        c0 = new_core("restart")
        V61.failures(c0, 3, os.path.join(root, "zintchi_ai", "calc.py"))
        c0.submit("dev_cycle", {}, 5, key="dc:restart")
        del c0
        p = subprocess.Popen([sys.executable, "-c", "import sys; sys.path.insert(0, %r); from zintchi_ai import agent_quality as Q; Q.child_dev(%r)"
                              % (ROOT, wd)], cwd=wd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        t0 = time.time()
        while not os.path.exists("in_propose.flag") and time.time() - t0 < 120 and p.poll() is None:
            time.sleep(0.5)
        killed_in = None
        import sqlite3
        con = sqlite3.connect("restart.db")
        killed_in = con.execute("SELECT kind FROM tasks WHERE status='running'").fetchall()
        con.close()
        os.kill(p.pid, signal.SIGKILL)
        p.wait()
        from .codevo import CodeEvolution
        from .devteam import DevTeam
        c = new_core("restart")
        requeued = c.st.one("SELECT 1 FROM tasks WHERE kind='dev_propose' AND status='queued'") is not None
        cv = CodeEvolution(c, root=root, backup_dir=os.path.abspath("restart_bkc"), timeout=120)
        cv.smoke_enabled = False
        c.devteam = DevTeam(c, llm=V61.FakeLLM(), codevo=cv)
        c.run_until_idle(80)
        jobs = c.st.rows("SELECT id, state FROM dev_jobs")
        src = open(os.path.join(root, "zintchi_ai", "calc.py")).read()
        hid = hidden_ok(root, "calc")
        return {"killed_while_running": [k for (k,) in killed_in], "requeued_after_restart": requeued, "jobs": jobs,
                "fix_applied_exactly_once": src.count("if xs else 0.0") == 1, "hidden_tests": hid,
                "ok": bool(killed_in and requeued and len(jobs) == 1 and jobs[0][1] == "applied" and src.count("if xs else 0.0") == 1 and hid[0])}
    finally:
        os.chdir(prev)


# ================================================================== runner
CASE_GROUPS = [("original", ORIGINAL), ("roles", ROLES), ("functional", SVC)]


def run(real=False, verbose=True, only=None):
    tmp = tempfile.mkdtemp(prefix="zai_aq_")
    prev = os.getcwd()
    os.chdir(tmp)
    ctx, results, t_all = {}, [], time.time()
    try:
        for grp, cases in CASE_GROUPS:
            for fn in cases:
                if only and fn.__name__ not in only:
                    continue
                t0 = time.time()
                try:
                    got = fn(ctx)
                except Exception as e:                              # noqa: BLE001 — a crash is a result, recorded as such
                    got = R(fn.__name__.replace("case_", ""), "crashed")
                    got.d["error"] = "%s: %s\n%s" % (type(e).__name__, e, traceback.format_exc()[-1500:])
                for x in (got if isinstance(got, list) else [got]):
                    x.d["group"], x.d["sec"], x.d["verdict"] = grp, round(time.time() - t0, 1), x.verdict()
                    results.append(x.d)
                    if verbose:
                        print("%-20s %-8s %-28s %s" % (x.d["agent"], x.d["verdict"], x.d["model"][:28],
                                                       "; ".join(c_["name"][:50] for c_ in x.d["checks"] if not c_["ok"])[:120]), flush=True)
        cross = {}
        if not only:
            for name, fn in (("collaboration", lambda: x_collaboration(ctx, results)),
                             ("inactive_and_redistribution", lambda: x_inactive_redistribution(ctx)),
                             ("restart_recovery", lambda: x_restart(ctx))):
                try:
                    cross[name] = fn()
                except Exception as e:                              # noqa: BLE001
                    cross[name] = {"error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()[-1500:]}
                if verbose:
                    print("== %s: %s" % (name, json.dumps(cross[name], default=str, ensure_ascii=False)[:600]), flush=True)
            ag = new_core("agents_list")
            agents = [{"id": a.id, "kind": a.kind, "handles": list(a.handles), "parent": a.parent} for a in ag.agents.values()]
            try:
                cross["distinctness"] = x_distinct(ctx, results, agents)
            except Exception as e:                                  # noqa: BLE001
                cross["distinctness"] = {"error": "%s: %s" % (type(e).__name__, e)}
            if verbose:
                print("== distinctness: %s" % json.dumps(cross["distinctness"], default=str, ensure_ascii=False)[:900], flush=True)
            cross["agents"] = agents
    finally:
        os.chdir(prev)
        shutil.rmtree(tmp, ignore_errors=True)
    rep = {"mode": "real" if real else "offline", "ts": time.time(), "sec": round(time.time() - t_all, 1), "results": results, "cross": cross}
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "quality_%s.json" % rep["mode"]), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1, default=str)
    return rep


if __name__ == "__main__":
    real = "--real" in sys.argv
    only = [a for a in sys.argv[1:] if a.startswith("case_")] or None
    if real:
        print("real mode: python -m zintchi_ai.agent_quality_real (refuses to start while a protected benchmark runs)")
        sys.exit(2)
    rep = run(real=False, only=only)
    print("done in %.0fs" % rep["sec"])
