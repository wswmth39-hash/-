# -*- coding: utf-8 -*-
"""👩‍💻 AUTONOMOUS DEVELOPER TEAM — on top of codevo (guard, isolated copy, full tests, smoke run, backup, auto-rollback stay as they are).

Where work comes from (measured, never invented): the same error repeating in real tasks (≥ REPEAT in 7 days, with a
traceback that points into the project). Cosmetic findings are not work.

A job goes through roles that do not trust each other:
  proposer (role program)   : sees the error, the traceback and the code around it → a minimal patch {old, new, why}
  test writer (role verify)  : sees the error and the code, NEVER the patch → a regression test script
  evidence                   : the test must FAIL on the current code and PASS on the patched code (both in isolated copies)
  reviewer A / reviewer B    : see the problem and the diff, not the proposer's reasoning; two different models when the
                               machine has them; ONE rejection stops the change
  integration                : codevo.apply → full test suite + smoke run in an isolated copy + backup; after deployment
                               codevo.post_check rolls back automatically if errors rise.
Protected files (the guard) are never proposed. No model call while a benchmark lock exists. Every step → dev_audit."""
import json
import os
import re
import shutil
import subprocess
import sys
import time

from .skillfactory import bench_locked

SCHEMA = """CREATE TABLE IF NOT EXISTS dev_jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, updated REAL, source TEXT, sig TEXT, file TEXT,
  line INTEGER, problem TEXT, state TEXT, patch TEXT, test TEXT, reviews TEXT, result TEXT, cv_id INTEGER, why TEXT);
CREATE TABLE IF NOT EXISTS dev_audit (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, job INTEGER, event TEXT, detail TEXT);"""
ACTIVE = ("queued", "proposing", "reproducing", "verifying", "reviewing", "applying")
# each stage is a separate task kind, executed by its own agent through the real queue (agentnet routes them)
STAGE_KIND = {"queued": "dev_propose", "proposing": "dev_propose", "reproducing": "dev_reproduce", "verifying": "dev_verify",
              "reviewing": "dev_review", "applying": "dev_apply"}
REPEAT = 3
TEST_BANNED = re.compile(r"\b(subprocess|socket|shutil|urllib|requests|http\.client|ctypes|multiprocessing|os\.system|os\.remove|os\.unlink|"
                         r"rmtree|os\.rename|os\.replace|__import__|eval|exec)\b")
TB_RE = re.compile(r'File "([^"]*?(?:zintchi_ai[\\/][\w]+\.py|pocket_bot\.py|candle_ai\.py))", line (\d+)')


def signature(err):
    """Same error, different numbers/paths → same signature (to count repeats)."""
    last = [l for l in str(err or "").strip().splitlines() if l.strip()][-1:] or [""]
    return re.sub(r"\d+", "N", re.sub(r"'[^']*'|\"[^\"]*\"", "S", last[0]))[:160]


def _json(text):
    if not isinstance(text, str):
        return None
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


def _code(text):
    if not isinstance(text, str):
        return None
    m = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() or None


class DevTeam:
    def __init__(s, core, llm=None, codevo=None):
        s.core, s.st = core, core.st
        for stmt in SCHEMA.split(";"):
            if stmt.strip():
                s.st.exec(stmt)
        s._llm = llm                         # (role, prompt, max_tokens, temperature, reviewer_index) → text | None  (tests inject a fake)
        s.cv = codevo or getattr(core, "codevo", None)

    # ------------------------------ plumbing ------------------------------
    def audit(s, job, event, detail=None):
        s.st.exec("INSERT INTO dev_audit (ts, job, event, detail) VALUES (?,?,?,?)",
                  (time.time(), job, event, json.dumps(detail, ensure_ascii=False, default=str)[:4000] if detail is not None else None))

    def row(s, jid):
        cols = ("id", "ts", "updated", "source", "sig", "file", "line", "problem", "state", "patch", "test", "reviews", "result", "cv_id", "why")
        r = s.st.one("SELECT %s FROM dev_jobs WHERE id=?" % ", ".join(cols), (jid,))
        if not r:
            return None
        d = dict(zip(cols, r))
        for k in ("patch", "reviews", "result"):
            d[k] = json.loads(d[k]) if d[k] else None
        return d

    def _set(s, jid, state=None, why=None, **f):
        sets, args = ["updated=?"], [time.time()]
        if state:
            sets.append("state=?"); args.append(state)
        if why is not None:
            sets.append("why=?"); args.append(str(why)[:500])
        for k, v in f.items():
            sets.append("%s=?" % k); args.append(json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
        s.st.exec("UPDATE dev_jobs SET %s WHERE id=?" % ", ".join(sets), tuple(args) + (jid,))
        if state:
            s.audit(jid, state, why)

    def llm(s, role, prompt, max_tokens=1200, temperature=0.2, reviewer=0):
        if s._llm is not None:
            return s._llm(role, prompt, max_tokens, temperature, reviewer)
        o = s.core.reasoner
        model = o.pick(role, 2 if reviewer == 1 else 1)
        if reviewer == 2:                                         # second reviewer: a different model when one exists
            alt = [m["name"] for m in (o.r.probe() or []) if m.get("name") != model]
            model = alt[-1] if alt else model
        out, _meta = o.r.call(model, prompt, "", False, max_tokens, temperature, False, seed=int(time.time()) % 100000)
        return out

    def protected(s, rel):
        if s.cv is None:
            return True
        _c, why = s.cv.validate({"file": rel, "old": "\x00", "new": "\x01"})
        return bool(why and "🔒" in why)

    # ------------------------------ finding work ------------------------------
    def weaknesses(s, days=7):
        """Repeated real errors with a traceback into the project, most frequent first."""
        since = time.time() - days * 86400
        groups = {}
        for kind, err in s.st.rows("SELECT kind, err FROM tasks WHERE status='failed' AND err IS NOT NULL AND finished>?", (since,)):
            m = TB_RE.findall(err or "")
            if not m:
                continue
            path, line = m[-1]
            rel = "pocket_bot.py" if path.endswith("pocket_bot.py") else "candle_ai.py" if path.endswith("candle_ai.py") else \
                "zintchi_ai/" + re.split(r"[\\/]", path)[-1]
            sig = signature(err)
            g = groups.setdefault((rel, sig), {"file": rel, "sig": sig, "line": int(line), "n": 0, "kinds": set(), "err": err})
            g["n"] += 1
            g["kinds"].add(kind)
        out = [dict(g, kinds=sorted(g["kinds"])) for g in groups.values() if g["n"] >= REPEAT]
        return sorted(out, key=lambda g: -g["n"])

    def open_weaknesses(s):
        """Weaknesses nobody is already handling: no active job, and not fixed since the error last happened."""
        out = []
        for w in s.weaknesses():
            if s.st.one("SELECT 1 FROM dev_jobs WHERE sig=? AND file=? AND (state IN (%s) OR state='applied')" % ",".join("'%s'" % x for x in ACTIVE),
                        (w["sig"], w["file"])):
                continue
            out.append(w)
        return out

    def detect(s):
        """Next job from triage (severity × impact × reproducibility × evidence), not only repeated errors."""
        from .triage import Triage
        tr = Triage(s.core)
        tr.scan_failures()
        for _ in range(20):
            f = tr.next_for_development()
            if f is None:
                return None
            if s.protected(f["file"]):
                tr.mark(f["id"], "protected")
                s.audit(None, "skipped_protected", {"file": f["file"], "sig": f["sig"]})
                continue
            if s.st.one("SELECT 1 FROM dev_jobs WHERE sig=? AND file=? AND ts>? AND state NOT IN ('rolled_back')", (f["sig"], f["file"], time.time() - 3 * 86400)):
                tr.mark(f["id"], "attempted")
                continue
            jid = s.st.exec("INSERT INTO dev_jobs (ts, updated, source, sig, file, line, problem, state) VALUES (?,?,?,?,?,?,?,?)",
                            (time.time(), time.time(), "%s:%s" % (f["source"], f["severity"]), f["sig"], f["file"], f["line"],
                             "Severity %s (%s). Evidence:\n%s" % (f["severity"], f["source"], f["evidence"]), "queued")).lastrowid
            tr.mark(f["id"], "developing", jid)
            s.audit(jid, "queued", {"finding": f["id"], "severity": f["severity"], "n": f["n"], "file": f["file"], "line": f["line"]})
            s.st.log("code_evolution", "👩‍💻 مهمة تطوير #%d: %s (%s) في %s" % (jid, f["severity"], f["source"], f["file"]), agent="senior_dev")
            return jid
        return None

    def _finding_done(s, jid, status):
        if s.st.one("SELECT name FROM sqlite_master WHERE name='findings'"):
            s.st.exec("UPDATE findings SET status=?, updated=? WHERE job=?", (status, time.time(), jid))

    def active_jobs(s):
        return [s.row(r[0]) for r in s.st.rows("SELECT id FROM dev_jobs WHERE state IN (%s) ORDER BY id" % ",".join("'%s'" % x for x in ACTIVE))]

    def run_stage(s, jid, kind):
        """Executed by the agent that owns `kind`. Runs the job's current stage only if it belongs to that kind."""
        if bench_locked(s.core):
            return {"skipped": "benchmark lock"}
        d = s.row(jid)
        if d is None or d["state"] not in ACTIVE or STAGE_KIND[d["state"]] != kind:
            return {"id": jid, "skipped": "stage already moved on"}
        try:
            getattr(s, "_s_" + d["state"])(d)
            if d["state"] == "queued":
                d = s.row(jid)
                getattr(s, "_s_" + d["state"])(d)
        except Exception as e:                                    # noqa: BLE001
            s.audit(jid, "error", "%s: %s" % (type(e).__name__, str(e)[:300]))
            s._set(jid, "failed", "internal error: %s" % e)
            s._finding_done(jid, "open")
            raise
        return {"id": jid, "state": s.row(jid)["state"]}

    def step(s):
        if bench_locked(s.core):
            return {"skipped": "benchmark lock"}
        s._sync_rollbacks()
        r = s.st.one("SELECT id FROM dev_jobs WHERE state IN (%s) ORDER BY id LIMIT 1" % ",".join("'%s'" % x for x in ACTIVE))
        jid = r[0] if r else s.detect()
        if jid is None:
            return {"idle": "no finding that warrants development"}
        d = s.row(jid)
        try:
            getattr(s, "_s_" + d["state"])(d)
        except Exception as e:                                    # noqa: BLE001
            s.audit(jid, "error", "%s: %s" % (type(e).__name__, str(e)[:300]))
            s._set(jid, "failed", "internal error: %s" % e)
        return {"id": jid, "state": s.row(jid)["state"]}

    # ------------------------------ states ------------------------------
    def _excerpt(s, d, around=40):
        lines = open(os.path.join(s.cv.root, d["file"]), encoding="utf-8").read().splitlines()
        a, b = max(0, d["line"] - around), min(len(lines), d["line"] + around)
        return "\n".join("%d: %s" % (i + 1, lines[i]) for i in range(a, b))

    def _s_queued(s, d):
        s._set(d["id"], "proposing", "proposer starts")

    def _s_proposing(s, d):
        prompt = ("You are fixing a bug in %s.\n%s\n\nCode around line %d (line numbers are not part of the file):\n%s\n\n"
                  "Return JSON only: {\"old\": exact text copied from the file (a few whole lines, without line numbers), "
                  "\"new\": the replacement text, \"why\": one sentence}. Make the smallest change that fixes the cause, not the symptom; "
                  "do not silence the error with a bare except.") % (d["file"], d["problem"], d["line"], s._excerpt(d))
        p = _json(s.llm("program", prompt, 1200, 0.2))
        if not (isinstance(p, dict) and isinstance(p.get("old"), str) and isinstance(p.get("new"), str) and p["old"] != p["new"]):
            return s._fail(d, "the proposal was not a valid {old, new} patch")
        if re.search(r"except\s*:\s*\n\s*pass|except Exception:\s*\n\s*pass", p["new"]):
            return s._fail(d, "the proposal only silences the error")
        patch = {"file": d["file"], "old": p["old"], "new": p["new"], "why": str(p.get("why", ""))[:300]}
        content, bad = s.cv.validate(patch)
        if bad:
            return s._fail(d, "the guard refused the patch: %s" % bad)
        s.audit(d["id"], "proposed", {"why": patch["why"], "lines_old": p["old"].count("\n") + 1})
        s._set(d["id"], "reproducing", "patch proposed", patch=patch)

    def _s_reproducing(s, d):
        """Debugging: reproduce the problem as a test, written WITHOUT seeing the patch."""
        prompt = ("Write a short standalone Python regression test for this bug in %s. It runs from the project root (so `import zintchi_ai...` "
                  "or `import pocket_bot` work). It must exit with an error (raise or assert) while the bug is present and finish normally "
                  "once it is fixed. No network, no subprocess, no file deletion. Do not depend on timing.\n%s\n\nCode:\n%s\n"
                  "Return only the code in a ```python block.") % (d["file"], d["problem"], s._excerpt(d, 25))
        test = _code(s.llm("verify", prompt, 1000, 0.4))
        if not test or TEST_BANNED.search(test):
            return s._fail(d, "no usable regression test (missing or uses forbidden calls)")
        s.audit(d["id"], "tests_written", {"lines": test.count("\n") + 1})
        s._set(d["id"], "verifying", "regression test written", test=test)

    def _s_verifying(s, d):
        """Testing: the test must FAIL on the current code and PASS on the patched code (isolated copies)."""
        test = d["test"]
        content, _bad = s.cv.validate(d["patch"])
        before = s._run_test(test, None)
        after = s._run_test(test, content, d["file"])
        res = {"fails_before": not before["ok"], "passes_after": after["ok"], "before": before["out"][-300:], "after": after["out"][-300:]}
        if not res["fails_before"] or not res["passes_after"]:
            s.audit(d["id"], "tests_failed", res)
            return s._fail(d, "evidence missing: the test %s" % ("does not fail on the current code" if not res["fails_before"]
                                                                 else "still fails with the patch"), result=res)
        s._set(d["id"], "reviewing", "regression test fails before and passes after the patch", result=res)

    def _run_test(s, test, content, rel=None):
        d = s.cv.stage(rel or "pocket_bot.py", content if content is not None else open(os.path.join(s.cv.root, "pocket_bot.py"), encoding="utf-8").read())
        try:
            p = subprocess.run([sys.executable, "-E", "-s", "-c", test], cwd=d, env=s.cv._env(), capture_output=True, timeout=120,
                               stdin=subprocess.DEVNULL)
            return {"ok": p.returncode == 0, "out": (p.stdout + p.stderr).decode("utf-8", "replace")}
        except subprocess.TimeoutExpired:
            return {"ok": False, "out": "timeout"}
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def _s_reviewing(s, d):
        p = d["patch"]
        diff = "--- old\n%s\n+++ new\n%s" % (p["old"], p["new"])
        prompt = ("Review this change to %s. Problem it should fix:\n%s\n\nChange:\n%s\n\nCode around it:\n%s\n\n"
                  "Look for: does it fix the cause, could it break other callers, does it hide errors, is anything unsafe. "
                  "Return JSON only: {\"approve\": true or false, \"reason\": one sentence}.") % (d["file"], d["problem"][-800:], diff, s._excerpt(d, 20))
        reviews = []
        for i in (1, 2):
            v = _json(s.llm("review", prompt + ("" if i == 1 else "\nBe adversarial: assume the change is wrong until the code convinces you."),
                            400, 0.1, reviewer=i))
            ok = isinstance(v, dict) and v.get("approve") is True
            reviews.append({"reviewer": i, "approve": ok, "reason": str((v or {}).get("reason", "no valid review"))[:300]})
            s.audit(d["id"], "review_approve" if ok else "review_reject", reviews[-1])
            if not ok:
                return s._fail(d, "reviewer %d rejected: %s" % (i, reviews[-1]["reason"]), reviews=reviews)
        s._set(d["id"], "applying", "both reviewers approved", reviews=reviews)

    def _s_applying(s, d):
        r = s.cv.apply(dict(d["patch"], why="devteam #%d: %s" % (d["id"], d["patch"].get("why", ""))), source="devteam")
        cv_id = r.get("id") or s.st.val("SELECT MAX(id) FROM code_versions WHERE source='devteam'")
        if r.get("ok"):
            s._set(d["id"], "applied", "full tests + smoke passed; deployed with backup (auto-rollback watches it)", cv_id=cv_id)
            s._finding_done(d["id"], "fixed")
            s.st.log("code_evolution", "👩‍💻✅ تعديل #%d طُبّق بعد اختبار انحدار ومراجعتين ونجاح كل الاختبارات" % d["id"], agent="devteam")
        else:
            s.audit(d["id"], "apply_failed", r.get("why"))
            s._fail(d, "integration refused it: %s" % r.get("why"), cv_id=cv_id)

    def _fail(s, d, why, **f):
        s._set(d["id"], "rejected", why, **f)
        s._finding_done(d["id"], "attempted")
        s.st.log("code_evolution", "👩‍💻❌ مهمة تطوير #%d توقفت: %s" % (d["id"], why[:160]), agent="devteam")
        return why

    def _findings(s):
        if not s.st.one("SELECT name FROM sqlite_master WHERE name='findings'"):
            return []
        from .triage import Triage
        return Triage(s.core).view()[:10]

    def _sync_rollbacks(s):
        for jid, cv_id in s.st.rows("SELECT id, cv_id FROM dev_jobs WHERE state='applied' AND cv_id IS NOT NULL"):
            st = s.st.val("SELECT status FROM code_versions WHERE id=?", (cv_id,))
            if st in ("rolled_back", "auto_rollback"):
                s._set(jid, "rolled_back", "codevo rolled the change back (%s)" % st)
                s._finding_done(jid, "open")

    def view(s):
        by = dict(s.st.rows("SELECT state, COUNT(*) FROM dev_jobs GROUP BY state"))
        rows = s.st.rows("SELECT id, ts, file, state, why FROM dev_jobs ORDER BY id DESC LIMIT 20")
        return {"by_state": by, "recent": [dict(zip(("id", "ts", "file", "state", "why"), r)) for r in rows],
                "weaknesses": [{k: w[k] for k in ("file", "sig", "n")} for w in s.open_weaknesses()[:5]],
                "findings": s._findings(), "locked": bench_locked(s.core)}
