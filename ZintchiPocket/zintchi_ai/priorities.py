# -*- coding: utf-8 -*-
"""🎯 AUTONOMOUS PRIORITIES — one ranked list of what to improve next, built ONLY from measured signals:

  1. critical weaknesses   : triaged findings to develop (triage.py: a critical failure counts once; ordinary ones after
                             repeats) — or, before the first triage, the same error repeating (devteam.weaknesses)   weight 3
  2. missing capabilities  : problem families the solver measurably fails (skillfactory.gaps)     weight 2
  3. reliability           : reasoning types whose real answers are rarely verified               weight 1.5
  4. unmet needs           : tools the system asked for and could not get (forge tool_needs)       weight 1
Ordered by category (1 → 4, as listed), then by measured strength inside a category.
Nothing without a measurement enters the list (no cosmetic work). The scheduler uses the list to set the priority of the
skill-factory and developer tasks, and the control center shows it with the reason for every item."""
import time

W = {"fix": 3.0, "skill": 2.0, "reliability": 1.5, "need": 1.0}
ORDER = {"fix": 0, "skill": 1, "reliability": 2, "need": 3}     # the user's order: category first, measured strength within it


def rank(core, limit=12):
    out = []
    dt = getattr(core, "devteam", None)
    if core.st.one("SELECT name FROM sqlite_master WHERE name='findings'"):
        # triaged findings (severity × impact × reproducibility × evidence) — a critical failure counts the first time it happens
        for fid, src, sev, f, sig, n, score, dec in core.st.rows(
                "SELECT id, source, severity, file, sig, n, score, decision FROM findings WHERE status='open' AND decision IN ('develop','route','investigate') "
                "ORDER BY score DESC LIMIT 20"):
            typ = "fix" if dec == "develop" else "need"
            out.append({"type": typ, "target": "%s (%s)" % (f or src, (sig or "")[:60]), "score": round(W[typ] * min(1.0, score / 12.0), 3),
                        "why": "%s %s finding, seen %d time(s), triage score %.2f → %s" % (sev, src, n, score, dec),
                        "owner": "devteam" if dec == "develop" else ("agent_manager" if src == "capability" else "failure_analysis")})
    elif dt is not None:
        for w in dt.open_weaknesses():
            out.append({"type": "fix", "target": "%s (%s)" % (w["file"], w["sig"][:60]), "score": round(W["fix"] * min(1.0, w["n"] / 10.0), 3),
                        "why": "same error %d times in real tasks" % w["n"], "owner": "devteam"})
    sf = getattr(core, "skillf", None)
    if sf is not None:
        for g in sf.gaps():
            if (g["acc"] is None and not g["needs"]) or g["score"] <= 0:
                continue                                        # never measured and nobody asked → not a measured gap yet
            out.append({"type": "skill", "target": g["family"], "score": round(W["skill"] * g["score"], 3),
                        "why": "solver accuracy %s on its probe set%s" % ("%.0f%%" % (100 * g["acc"]) if g["acc"] is not None else "unmeasured",
                                                                         ", %d unmet requests match it" % g["needs"] if g["needs"] else ""),
                        "owner": "skill_factory"})
    since = time.time() - 7 * 86400
    by = {}
    for r in (core.st.kv_get("reason_recent", []) or []):
        if r.get("ts", 0) > since:
            d = by.setdefault(r.get("type"), [0, 0])
            d[0] += 1
            d[1] += bool(r.get("verified"))
    for typ, (n, v) in by.items():
        if n >= 3 and v / float(n) < 0.5:
            out.append({"type": "reliability", "target": "reasoning: %s" % typ, "score": round(W["reliability"] * (1 - v / float(n)), 3),
                        "why": "%d of %d real answers verified" % (v, n), "owner": "reasoner"})
    if core.st.one("SELECT name FROM sqlite_master WHERE name='tool_needs'"):
        for (text, k) in core.st.rows("SELECT text, COUNT(*) FROM tool_needs WHERE status IN ('unmet','failed') AND ts>? GROUP BY text "
                                      "ORDER BY COUNT(*) DESC LIMIT 5", (since,)):
            out.append({"type": "need", "target": text[:80], "score": round(W["need"] * min(1.0, k / 3.0), 3),
                        "why": "requested %d times, no tool could meet it" % k, "owner": "forge"})
    return sorted([x for x in out if x["score"] > 0], key=lambda x: (ORDER[x["type"]], -x["score"]))[:limit]


def task_priority(items, owner, base=2):
    """Priority for the owner's next scheduled task: higher when it owns the top measured item."""
    mine = [x for x in items if x["owner"] == owner]
    if not mine:
        return base
    top = items[0]["owner"] == owner
    return base + (2 if top else 1)
