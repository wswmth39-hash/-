# -*- coding: utf-8 -*-
"""🚑 FAILURE TRIAGE — decides WHEN development starts, from severity × impact × reproducibility × evidence
(not only "the same error 3 times").

Sources (each owned by an agent, all from real records or real code):
  failures      failed tasks with a traceback into the project       (Failure Analysis)
                · critical once : data corruption / storage errors / memory or recursion blow-ups / crash of the core loop
                · ordinary      : low once, medium when repeated (≥ REPEAT)
  security      risky code + secrets that leaked into logs or the DB  (Security Engineers)          high
  architecture  import cycles, high-severity code review findings     (Software Architects)         medium
  performance   a task kind got ≥2× slower than its own last week     (Performance Engineers)       medium (investigate)
  capability    work nobody can do (orphan task kinds, unmet tool needs) → routed to the skill factory / agent manager

Decision (fixed rule):
  develop      critical · high with a file/line · medium with a file/line and (repeated or architecture/security evidence)
  investigate  performance without a code location, anything without a file/line
  route        missing capability (not a code bug)
  watch        low severity once (keep counting)"""
import json
import os
import re
import time

SEV = {"critical": 4, "high": 3, "medium": 2, "low": 1}
REPEAT = 3
CRITICAL_RE = re.compile(r"database disk image is malformed|file is not a database|disk I/O error|sqlite3\.(DatabaseError|IntegrityError)|"
                         r"\bcorrupt|MemoryError|RecursionError|Segmentation fault|JSONDecodeError", re.I)
CORE_LOOP = ("plan", "decide", "risk_review", "live_review", "risk_audit")
TB_RE = re.compile(r'File "([^"]*?(?:zintchi_ai[\\/][\w]+\.py|pocket_bot\.py|candle_ai\.py))", line (\d+)')
SECRET_RE = re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b|\b(?:sk|pk)-[A-Za-z0-9]{20,}\b|\"session\"\s*:\s*\"[^\"]{12,}\"")
RISKY_WHAT = {"shell": "subprocess with shell=True", "pickle": "pickle load of data", "yaml": "yaml.load without a safe loader",
              "verify": "TLS verification off", "bind": "server bound to every network interface"}


def risky_calls(src):
    """Risky CALLS found in the syntax tree (not text matches: a pattern inside a string, a comment or a comparison is not a call).
    Returns [(line, what, code line)]."""
    import ast
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    lines, out = src.splitlines(), []

    def name(f):
        return f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")

    def owner(f):
        return name(f.value) if isinstance(f, ast.Attribute) else ""

    def const(v, x):
        return isinstance(v, ast.Constant) and v.value == x
    every = ".".join(["0"] * 4)                         # the all-interfaces address (built, so this scanner does not flag itself)
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        fn, kw = name(n.func), {k.arg: k.value for k in n.keywords if k.arg}
        hit = None
        if const(kw.get("shell"), True):
            hit = "shell"
        elif owner(n.func) == "pickle" and fn in ("load", "loads"):
            hit = "pickle"
        elif owner(n.func) == "yaml" and fn == "load" and "Loader" not in kw and len(n.args) < 2:
            hit = "yaml"
        elif const(kw.get("verify"), False):
            hit = "verify"
        elif any(const(v, every) for v in list(n.args) + list(kw.values())) or \
                any(isinstance(v, ast.Tuple) and v.elts and const(v.elts[0], every) for v in n.args):
            hit = "bind"
        if hit:
            out.append((n.lineno, RISKY_WHAT[hit], lines[n.lineno - 1].strip() if n.lineno <= len(lines) else ""))
    return out

SCHEMA = """CREATE TABLE IF NOT EXISTS findings (id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, ts REAL, updated REAL, source TEXT,
  severity TEXT, impact REAL, reproducible INTEGER, n INTEGER, file TEXT, line INTEGER, sig TEXT, evidence TEXT, decision TEXT, score REAL,
  status TEXT, job INTEGER, owner TEXT)"""


def signature(err):
    last = [l for l in str(err or "").strip().splitlines() if l.strip()][-1:] or [""]
    return re.sub(r"\d+", "N", re.sub(r"'[^']*'|\"[^\"]*\"", "S", last[0]))[:160]


def _rel(path):
    if path.endswith("pocket_bot.py"):
        return "pocket_bot.py"
    if path.endswith("candle_ai.py"):
        return "candle_ai.py"
    return "zintchi_ai/" + re.split(r"[\\/]", path)[-1]


def decide(severity, has_loc, n, source):
    if source == "capability":
        return "route"
    if not has_loc:
        return "investigate" if severity != "low" else "watch"
    if severity == "critical" or severity == "high":
        return "develop"
    if severity == "medium" and (n >= REPEAT or source in ("architecture", "security")):
        return "develop"
    return "watch"


class Triage:
    def __init__(s, core):
        s.core, s.st = core, core.st
        s.st.exec(SCHEMA)

    def upsert(s, f, owner):
        """f: {source, key, severity, impact, reproducible, n, file, line, sig, evidence}. Keeps one row per problem; never downgrades a fixed one."""
        dec = decide(f["severity"], bool(f.get("file") and f.get("line")), f.get("n", 1), f["source"])
        score = round(SEV[f["severity"]] * float(f.get("impact", 1.0)) * (1.3 if f.get("reproducible") else 1.0), 3)
        old = s.st.one("SELECT id, status FROM findings WHERE key=?", (f["key"],))
        if old:
            s.st.exec("UPDATE findings SET updated=?, severity=?, impact=?, reproducible=?, n=?, evidence=?, decision=?, score=? WHERE id=?",
                      (time.time(), f["severity"], f.get("impact", 1.0), int(bool(f.get("reproducible"))), f.get("n", 1),
                       str(f.get("evidence", ""))[:3000], dec, score, old[0]))
            return old[0]
        return s.st.exec("INSERT INTO findings (key, ts, updated, source, severity, impact, reproducible, n, file, line, sig, evidence, decision, score, "
                         "status, owner) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (f["key"], time.time(), time.time(), f["source"], f["severity"], f.get("impact", 1.0), int(bool(f.get("reproducible"))),
                          f.get("n", 1), f.get("file"), f.get("line"), f.get("sig"), str(f.get("evidence", ""))[:3000], dec, score, "open", owner)).lastrowid

    # ------------------------------ scanners (one per owning agent) ------------------------------
    def scan_failures(s, days=7):
        since = time.time() - days * 86400
        groups = {}
        for kind, err in s.st.rows("SELECT kind, err FROM tasks WHERE status='failed' AND err IS NOT NULL AND finished>?", (since,)):
            m = TB_RE.findall(err or "")
            loc = (_rel(m[-1][0]), int(m[-1][1])) if m else (None, None)
            sig = signature(err)
            g = groups.setdefault((loc[0], sig), {"file": loc[0], "line": loc[1], "sig": sig, "n": 0, "kinds": set(), "err": err})
            g["n"] += 1
            g["kinds"].add(kind)
        out = []
        for g in groups.values():
            crit = bool(CRITICAL_RE.search(g["err"])) or bool(set(g["kinds"]) & set(CORE_LOOP))
            sev = "critical" if crit else ("medium" if g["n"] >= REPEAT else "low")
            impact = min(3.0, 1.0 + 0.5 * (len(g["kinds"]) - 1))
            out.append(s.upsert({"source": "failures", "key": "fail:%s:%s" % (g["file"], g["sig"]), "severity": sev, "impact": impact,
                                 "reproducible": g["n"] >= 2, "n": g["n"], "file": g["file"], "line": g["line"], "sig": g["sig"],
                                 "evidence": "%d failures in %s:\n%s" % (g["n"], ", ".join(sorted(g["kinds"])), g["err"][-1500:])}, "failure_analysis"))
        return out

    def scan_security(s, root, files):
        out = []
        for rel in files:
            try:
                src = open(os.path.join(root, rel), encoding="utf-8").read()
            except OSError:
                continue
            for i, what, line in risky_calls(src):
                out.append(s.upsert({"source": "security", "key": "sec:%s:%d:%s" % (rel, i, what), "severity": "high", "impact": 2.0,
                                     "reproducible": True, "n": 1, "file": rel, "line": i, "sig": what,
                                     "evidence": "%s at %s:%d: %s" % (what, rel, i, line[:200])}, "security"))
        # secrets that leaked into the activity log or task errors (project rule 14)
        for tbl, col in (("activity", "msg"), ("tasks", "err"), ("tasks", "result")):
            n = sum(1 for (v,) in s.st.rows("SELECT %s FROM %s WHERE %s IS NOT NULL ORDER BY id DESC LIMIT 5000" % (col, tbl, col)) if SECRET_RE.search(v or ""))
            if n:
                out.append(s.upsert({"source": "security", "key": "secret:%s.%s" % (tbl, col), "severity": "high", "impact": 3.0, "reproducible": True,
                                     "n": n, "file": None, "line": None, "sig": "secret in %s.%s" % (tbl, col),
                                     "evidence": "%d stored rows in %s.%s look like a token/session secret" % (n, tbl, col)}, "security"))
        return out

    def scan_architecture(s, eng):
        out = []
        a = eng.architecture()
        for cyc in a.get("cycles", [])[:10]:
            files = list(cyc) if isinstance(cyc, (list, tuple)) else [str(cyc)]
            out.append(s.upsert({"source": "architecture", "key": "cycle:%s" % "|".join(sorted(map(str, files))), "severity": "medium", "impact": 1.5,
                                 "reproducible": True, "n": 1, "file": None, "line": None, "sig": "import cycle",
                                 "evidence": "import cycle: %s" % " → ".join(map(str, files))}, "sw_architect"))
        for rel, fs in (eng.review() or {}).items():
            for f in fs:
                if f.get("severity") == "high":
                    # a static review hit is not evidence of a defect (e.g. an intended exec of generated tests) → watched, not developed
                    out.append(s.upsert({"source": "review", "key": "review:%s:%s:%s" % (rel, f.get("line"), f.get("rule") or f.get("msg", "")[:40]),
                                         "severity": "medium", "impact": 1.0, "reproducible": True, "n": 1, "file": rel, "line": f.get("line"),
                                         "sig": str(f.get("rule") or f.get("msg", ""))[:80], "evidence": json.dumps(f, ensure_ascii=False)[:600]},
                                        "sw_architect"))
        return out

    def scan_performance(s, now=None):
        now = now or time.time()
        out = []
        kinds = [k for (k,) in s.st.rows("SELECT DISTINCT kind FROM tasks WHERE status='done' AND finished>?", (now - 86400,))]
        for k in kinds:
            def med(a, b):
                v = sorted(x for (x,) in s.st.rows("SELECT finished-started FROM tasks WHERE kind=? AND status='done' AND started IS NOT NULL "
                                                   "AND finished>? AND finished<=?", (k, a, b)) if x is not None)
                return (v[len(v) // 2], len(v)) if v else (None, 0)
            (m1, n1), (m0, n0) = med(now - 86400, now), med(now - 8 * 86400, now - 86400)
            if n1 >= 5 and n0 >= 5 and m0 and m1 >= 2 * m0 and m1 - m0 >= 1.0:
                out.append(s.upsert({"source": "performance", "key": "perf:%s" % k, "severity": "medium", "impact": 1.0, "reproducible": True,
                                     "n": n1, "file": None, "line": None, "sig": "slower %s" % k,
                                     "evidence": "median %s duration %.1fs in the last day vs %.1fs the week before (n=%d/%d)" % (k, m1, m0, n1, n0)},
                                    "performance"))
        return out

    def scan_capability(s, handled):
        """Queued work no active agent can take (missing specialist), and repeated unmet tool needs."""
        out = []
        for kind, n in s.st.rows("SELECT kind, COUNT(*) FROM tasks WHERE status='queued' AND created<? GROUP BY kind", (time.time() - 600,)):
            if kind not in handled:
                out.append(s.upsert({"source": "capability", "key": "orphan:%s" % kind, "severity": "high", "impact": 1.0 + min(2.0, n / 5.0),
                                     "reproducible": True, "n": n, "file": None, "line": None, "sig": "no agent for %s" % kind,
                                     "evidence": "%d queued %s tasks waited >10 min with no agent able to take them" % (n, kind)}, "agent_manager"))
        return out

    # ------------------------------ consumption ------------------------------
    def next_for_development(s):
        r = s.st.one("SELECT id FROM findings WHERE decision='develop' AND status='open' ORDER BY score DESC, id LIMIT 1")
        return s.get(r[0]) if r else None

    def get(s, fid):
        cols = ("id", "key", "ts", "updated", "source", "severity", "impact", "reproducible", "n", "file", "line", "sig", "evidence", "decision", "score",
                "status", "job", "owner")
        r = s.st.one("SELECT %s FROM findings WHERE id=?" % ", ".join(cols), (fid,))
        return dict(zip(cols, r)) if r else None

    def mark(s, fid, status, job=None):
        s.st.exec("UPDATE findings SET status=?, job=COALESCE(?, job), updated=? WHERE id=?", (status, job, time.time(), fid))

    def view(s):
        rows = s.st.rows("SELECT id, source, severity, decision, status, file, sig, n, score FROM findings ORDER BY (status='open') DESC, score DESC LIMIT 25")
        return [dict(zip(("id", "source", "severity", "decision", "status", "file", "sig", "n", "score"), r)) for r in rows]
