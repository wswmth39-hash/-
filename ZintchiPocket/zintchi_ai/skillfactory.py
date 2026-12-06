# -*- coding: utf-8 -*-
"""🧩 ZINTCHI SKILL FACTORY (general skills, not trading indicators) — runs by itself from the scheduler, no button.

A skill = a pure Python function (spec + code + tests) that the reasoning orchestrator can call inside its programs.
It is ACQUIRED only when three independent checks pass; writing the file is not enough:

  1. static safety + sandbox (same rules as the orchestrator's programs: safe imports only, no files/network/eval);
  2. N-version agreement: a second implementation, written by a different role from the spec alone (it never sees the
     first one), must give the same outputs on the spec examples and on perturbed inputs;
  3. measured benefit on an oracle the factory did not write (skill_tasks.py, answers computed by code):
       probe   : the solver WITH the candidate (plus the current library) must beat the solver WITHOUT it;
       confirm : on fresh problems, WITH must not be worse, and probe+confirm WITH must be strictly better.
     (Pre-specified rule; a lucky probe alone cannot get a skill accepted.)

Pipeline states (one row per attempt, every transition persisted, so a restart resumes at the same state):
  detected → baseline → designing → writing → testing ⇄ improving → measuring → confirming → acquired | rejected
  acquired skills are monitored in real use (skill_hook) and retired when a newer version wins or real use goes bad.

Rules: no Ollama call while a benchmark lock exists; nothing is ever trained on Z-RB / Z-RB2 (skill_tasks refuses
identical questions); every decision and its numbers go to skill_audit and the activity log."""
import ast
import json
import os
import random
import re
import time

from . import skill_tasks as T
from .reason import check_code, pyexec, words

SCHEMA = """CREATE TABLE IF NOT EXISTS skill_pipeline (id INTEGER PRIMARY KEY AUTOINCREMENT, family TEXT, name TEXT, version INTEGER, parent INTEGER,
  state TEXT, created REAL, updated REAL, attempts INTEGER DEFAULT 0, spec TEXT, code TEXT, code_b TEXT, tests TEXT, ab TEXT, triggers TEXT,
  uses INTEGER DEFAULT 0, uses_ok INTEGER DEFAULT 0, why TEXT);
CREATE TABLE IF NOT EXISTS skill_audit (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, pid INTEGER, state TEXT, event TEXT, detail TEXT);"""

ACTIVE = ("detected", "baseline", "designing", "writing", "testing", "improving", "measuring", "confirming")
# which agent (by task kind) owns each stage — the factory is run by several agents, not by one loop
STATE_KIND = {"detected": "skill_measure", "baseline": "skill_measure", "designing": "skill_build", "writing": "skill_build",
              "testing": "skill_test", "improving": "skill_improve", "measuring": "skill_measure", "confirming": "skill_measure"}
TERMINAL = ("acquired", "rejected", "retired")
MAX_IMPROVE = 2              # rewrites after a failed test before the attempt is rejected
AGREE_MIN = 0.9              # share of inputs on which the two independent implementations must agree
COOLDOWN = 3 * 86400         # after a rejected attempt the same family waits (no tight loops on the same failure)
RETIRE_MIN_USES, RETIRE_BAD = 10, 0.5

HARNESS = r'''
import json
_calls = %s
_res = []
for _a in _calls:
    try:
        _v = %s(*_a)
        _n = None
        if not isinstance(_v, (bool, str)):
            try:
                _n = float(_v)
            except Exception:
                _n = None
        _res.append({"ok": True, "v": repr(_v), "n": _n})
    except Exception as _e:
        _res.append({"ok": False, "v": repr(type(_e)) + ": " + str(_e)[:80]})
print("RESULTS:" + json.dumps(_res))
'''


def bench_locked(core):
    """A protected benchmark is running → no model calls from autonomous work (user rule: no competing Ollama load)."""
    base = os.path.dirname(os.path.abspath(core.st.path))
    for p in (os.environ.get("ZINTCHI_BENCH_LOCK") or "", os.path.join(base, "bench.lock")):
        if p and os.path.exists(p):
            return True
    return False


def triggers_of(questions):
    """Words shared by most train questions of a family (computed, not hand-written) → when the skill is offered."""
    sets = [words(q) for q in questions]
    if not sets:
        return []
    cnt = {}
    for w in set().union(*sets):
        cnt[w] = sum(1 for x in sets if w in x)
    need = max(2, int(0.75 * len(sets) + 0.999))
    return sorted(w for w, n in cnt.items() if n >= need)


def relevant(trig, q):
    t = set(trig or [])
    return bool(t) and len(t & words(q)) >= max(2, 0.5 * len(t))


def run_calls(code, name, calls, timeout=20):
    """Run name(*args) for each args tuple in the sandbox; returns [{ok, v}] or None if the program itself failed."""
    src = code + "\n" + HARNESS % (repr([tuple(a) for a in calls]), name)
    r = pyexec(src, "", timeout=timeout)
    m = re.search(r"RESULTS:(.*)", r["out"] or "")
    if not m:
        return None, (r["err"] or r["out"] or "no output")[-300:]
    return json.loads(m.group(1)), ""


def same(x, y):
    """Two results agree: equal numbers (any numeric type, 1e-6) or identical repr."""
    if not (x["ok"] and y["ok"]):
        return False
    if x.get("n") is not None and y.get("n") is not None:
        return abs(x["n"] - y["n"]) <= 1e-6 * max(1.0, abs(x["n"]))
    return x["v"] == y["v"]


def perturb(args, r):
    """Nearby inputs of the same types (ints/floats moved, strings kept): the two implementations must agree on these too."""
    out = []
    for a in args:
        if isinstance(a, bool):
            out.append(a)
        elif isinstance(a, int):
            out.append(max(0, a + r.randint(-max(3, abs(a) // 3), max(3, abs(a) // 3))) if a >= 0 else a + r.randint(-5, 5))
        elif isinstance(a, float):
            out.append(round(a * r.uniform(0.7, 1.3), 2))
        elif isinstance(a, (list, tuple)) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in a):
            out.append(type(a)(x + r.randint(-3, 3) if isinstance(x, int) else round(x * r.uniform(0.8, 1.2), 2) for x in a))
        else:
            out.append(a)
    return out


def _code(text):
    if not isinstance(text, str):
        return None
    m = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() or None


def _defines(code, name):
    try:
        return any(isinstance(n, ast.FunctionDef) and n.name == name for n in ast.parse(code).body)
    except SyntaxError:
        return False


class SkillFactory:
    def __init__(s, core, llm=None, make_solver=None):
        s.core, s.st = core, core.st
        for stmt in SCHEMA.split(";"):
            if stmt.strip():
                s.st.exec(stmt)
        s._llm = llm                      # (role, prompt, max_tokens, temperature) → text | None   (tests inject a fake)
        s._make_solver = make_solver      # (skills list) → solver(task) → {answer, ...}             (tests inject a fake)
        s.per_step = 3                    # problems solved per step during measuring (resumable, shares the machine)

    # ------------------------------ plumbing ------------------------------
    def audit(s, pid, state, event, detail=None):
        s.st.exec("INSERT INTO skill_audit (ts, pid, state, event, detail) VALUES (?,?,?,?,?)",
                  (time.time(), pid, state, event, json.dumps(detail, ensure_ascii=False, default=str)[:4000] if detail is not None else None))

    def row(s, pid):
        cols = ("id", "family", "name", "version", "parent", "state", "created", "updated", "attempts", "spec", "code", "code_b", "tests", "ab",
                "triggers", "uses", "uses_ok", "why")
        r = s.st.one("SELECT %s FROM skill_pipeline WHERE id=?" % ", ".join(cols), (pid,))
        if not r:
            return None
        d = dict(zip(cols, r))
        for k in ("spec", "tests", "ab", "triggers"):
            d[k] = json.loads(d[k]) if d[k] else ({} if k != "triggers" else [])
        return d

    def _set(s, pid, state=None, why=None, **f):
        sets, args = ["updated=?"], [time.time()]
        if state:
            sets.append("state=?"); args.append(state)
        if why is not None:
            sets.append("why=?"); args.append(str(why)[:500])
        for k, v in f.items():
            sets.append("%s=?" % k); args.append(json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
        s.st.exec("UPDATE skill_pipeline SET %s WHERE id=?" % ", ".join(sets), tuple(args) + (pid,))
        if state:
            s.audit(pid, state, "state", why)

    def llm(s, role, prompt, max_tokens=900, temperature=0.2):
        if s._llm is not None:
            return s._llm(role, prompt, max_tokens, temperature)
        o = s.core.reasoner
        model = o.pick(role, 2)
        out, _meta = o.r.call(model, prompt, "", False, max_tokens, temperature, False, seed=random.randrange(1, 10 ** 6))
        return out

    def solver(s, skills):
        if s._make_solver is not None:
            return s._make_solver(skills)
        from .reason import Orchestrator
        o = Orchestrator(s.core)
        o.skill_source = lambda q, ks=skills: [k for k in ks if relevant(k.get("triggers"), q)]
        return o.solve

    # ------------------------------ library (used by the orchestrator) ------------------------------
    def library(s, q=None):
        out = []
        for r in s.st.rows("SELECT id FROM skill_pipeline WHERE state='acquired' ORDER BY family, version DESC"):
            d = s.row(r[0])
            if q is None or relevant(d["triggers"], q):
                out.append({"id": d["id"], "name": d["name"], "family": d["family"], "version": d["version"], "code": d["code"],
                            "doc": (d["spec"] or {}).get("doc", ""), "sig": (d["spec"] or {}).get("signature", d["name"]), "triggers": d["triggers"]})
        return out

    def attach(s, orchestrator):
        """Make acquired skills available to the live orchestrator, and watch how they do in real use."""
        orchestrator.skill_source = lambda q: s.library(q)
        orchestrator.skill_hook = s.record_use

    def record_use(s, names, verified):
        for n in names:
            r = s.st.one("SELECT id FROM skill_pipeline WHERE name=? AND state='acquired' ORDER BY version DESC LIMIT 1", (n,))
            if not r:
                continue
            s.st.exec("UPDATE skill_pipeline SET uses=uses+1, uses_ok=uses_ok+? WHERE id=?", (1 if verified else 0, r[0]))
            d = s.row(r[0])
            if d["uses"] >= RETIRE_MIN_USES and (d["uses"] - d["uses_ok"]) / float(d["uses"]) > RETIRE_BAD:
                s._set(r[0], "retired", "in real use %d of %d answers using it were not verified (> %.0f%%)" % (
                    d["uses"] - d["uses_ok"], d["uses"], 100 * RETIRE_BAD))
                s._outdate(r[0])
                s.st.log("skills", "🧩 مهارة «%s» تقاعدت: أداؤها الفعلي ضعيف" % n, agent="skill_creator")

    # ------------------------------ gap detection & priority ------------------------------
    def gaps(s):
        """Families ranked by measured weakness. Score = (1 − measured accuracy) × (1 + real unmet needs that match it).
        Unmeasured families get a neutral prior (0.5). Families with an active attempt, a recent rejection, or an acquired skill
        that already solves its probe set are skipped."""
        now = time.time()
        stats = s.st.kv_get("skill_family_stats", {}) or {}
        needs = [r[0] for r in s.st.rows("SELECT text FROM tool_needs WHERE status IN ('open','unmet','failed') ORDER BY id DESC LIMIT 100")] \
            if s.st.one("SELECT name FROM sqlite_master WHERE name='tool_needs'") else []
        out = []
        for fam in T.FAMILIES:
            rows = s.st.rows("SELECT state, updated FROM skill_pipeline WHERE family=?", (fam,))
            if any(st in ACTIVE for st, _ in rows):
                continue
            if any(st == "rejected" and now - (u or 0) < COOLDOWN for st, u in rows):
                continue
            acc = (stats.get(fam) or {}).get("acc")
            if any(st == "acquired" for st, _ in rows) and (acc is None or acc >= 0.8):
                continue
            hits = sum(1 for n in needs if len(words(n) & words(T.describe(fam))) >= 2)
            out.append({"family": fam, "score": round((1 - (0.5 if acc is None else acc)) * (1 + hits), 3), "acc": acc, "needs": hits})
        return sorted(out, key=lambda g: (-g["score"], g["family"]))

    def detect(s):
        g = s.gaps()
        if not g or g[0]["score"] <= 0:
            return None
        fam = g[0]["family"]
        cur = s.st.one("SELECT id, version FROM skill_pipeline WHERE family=? AND state='acquired' ORDER BY version DESC LIMIT 1", (fam,))
        ver = (s.st.val("SELECT MAX(version) FROM skill_pipeline WHERE family=?", (fam,), 0) or 0) + 1
        trig = triggers_of([t["question"] for t in T.tasks(fam, "train")])
        pid = s.st.exec("INSERT INTO skill_pipeline (family, name, version, parent, state, created, updated, triggers, ab, tests, spec) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?)", (fam, None, ver, cur[0] if cur else None, "detected", time.time(), time.time(),
                                                           json.dumps(trig), "{}", "{}", "{}")).lastrowid
        s.audit(pid, "detected", "gap", g[0])
        s.st.log("skills", "🧩 فجوة: %s (درجة %.2f) ← محاولة مهارة #%d" % (T.describe(fam), g[0]["score"], pid), agent="skill_creator")
        return pid

    # ------------------------------ the loop step ------------------------------
    def step(s):
        """Advance ONE attempt by ONE state (or one chunk of measuring). Called by the scheduler; safe to kill at any point."""
        if bench_locked(s.core):
            return {"skipped": "benchmark lock"}
        r = s.st.one("SELECT id FROM skill_pipeline WHERE state IN (%s) ORDER BY id LIMIT 1" % ",".join("'%s'" % x for x in ACTIVE))
        pid = r[0] if r else s.detect()
        if pid is None:
            return {"idle": "no measured gap"}
        d = s.row(pid)
        fn = getattr(s, "_s_" + d["state"])
        try:
            res = fn(d)
        except Exception as e:                                       # noqa: BLE001 — recorded, the attempt stays resumable
            s.audit(pid, d["state"], "error", "%s: %s" % (type(e).__name__, str(e)[:300]))
            return {"id": pid, "state": d["state"], "error": str(e)[:200]}
        return {"id": pid, "state": s.row(pid)["state"], "result": res}

    def active(s):
        """Open attempts with the task kind of the agent that owns their current stage."""
        q = "SELECT id, state FROM skill_pipeline WHERE state IN (%s) ORDER BY id" % ",".join("'%s'" % x for x in ACTIVE)
        return [{"id": i, "state": st, "kind": STATE_KIND[st]} for i, st in s.st.rows(q)]

    def run_state(s, pid, kind):
        """Run ONE stage of attempt `pid` for the agent whose task kind is `kind` (refuses a stage it does not own)."""
        if bench_locked(s.core):
            return {"skipped": "benchmark lock"}
        d = s.row(pid)
        if not d or d["state"] not in ACTIVE:
            return {"id": pid, "noop": "attempt is %s" % (d or {}).get("state")}
        if STATE_KIND[d["state"]] != kind:
            return {"id": pid, "noop": "stage %s belongs to %s, not %s" % (d["state"], STATE_KIND[d["state"]], kind)}
        try:
            res = getattr(s, "_s_" + d["state"])(d)
        except Exception as e:                                       # noqa: BLE001 — recorded, the attempt stays resumable
            s.audit(pid, d["state"], "error", "%s: %s" % (repr(type(e)), str(e)[:300]))
            return {"id": pid, "state": d["state"], "error": str(e)[:200]}
        return {"id": pid, "from": d["state"], "state": s.row(pid)["state"], "result": res}

    def run_until(s, max_steps=200):
        out = []
        for _ in range(max_steps):
            r = s.step()
            out.append(r)
            if "idle" in r or "skipped" in r:
                break
        return out

    # ------------------------------ states ------------------------------
    def _solve_set(s, d, arm, split, skills):
        """Solve the split's problems with `skills`, a few per call; results kept in ab[arm][split] → resumable. Returns True when done."""
        ab = d["ab"]
        res = ab.setdefault(arm, {}).setdefault(split, {})
        todo = [t for t in T.tasks(d["family"], split) if t["id"] not in res]
        if todo:
            sol = s.solver(skills)
            for t in todo[: s.per_step]:
                try:
                    out = sol({"id": "skill-" + t["id"], "kind": t["kind"], "question": t["question"]}) or {}
                except Exception as e:                               # noqa: BLE001
                    out = {"error": str(e)[:120]}
                res[t["id"]] = {"ok": bool(t["check"](out.get("answer"))), "calls": out.get("llm_calls", 0), "tokens": out.get("tokens", 0),
                                "used": out.get("skills_used", [])}
            s._set(d["id"], ab=ab)
        return len(res) == len(T.tasks(d["family"], split))

    @staticmethod
    def _acc(res):
        return sum(1 for v in res.values() if v["ok"]), len(res)

    def _lib_without(s, d):
        return [k for k in s.library() if k["family"] != d["family"] or (d["parent"] and k["id"] == d["parent"])]

    def _s_detected(s, d):
        s._set(d["id"], "baseline", "measuring the current solver on the probe set first")

    def _s_baseline(s, d):
        if not s._solve_set(d, "base", "probe", s._lib_without(d)):
            return "baseline in progress"
        k, n = s._acc(s.row(d["id"])["ab"]["base"]["probe"])
        stats = s.st.kv_get("skill_family_stats", {}) or {}
        stats[d["family"]] = {"acc": k / float(n), "n": n, "ts": time.time()}
        s.st.kv_set("skill_family_stats", stats)
        if k == n:
            s._set(d["id"], "rejected", "no gap: the current solver already solves %d/%d probe problems" % (k, n))
        else:
            s._set(d["id"], "designing", "baseline %d/%d on probe" % (k, n))

    def _s_designing(s, d):
        ex = T.tasks(d["family"], "train")[:2]
        prompt = ("Design ONE reusable Python helper function for this kind of problem: %s.\n"
                  "Examples of such problems (with correct answers):\n%s\n"
                  "Return JSON only: {\"name\": snake_case function name, \"signature\": \"name(arg1, arg2, ...)\", "
                  "\"doc\": one sentence saying what it returns and the type and meaning of every argument, "
                  "\"examples\": [[[arguments as a JSON list], expected return value], ...] with 3 examples}.\n"
                  "The function must be general (any numbers), pure (no input/print/files), standard library only.") % (
            T.describe(d["family"]), "\n".join("- %s  → %s" % (t["question"], t["truth"]) for t in ex))
        out = s.llm("plan", prompt, 700, 0.2)
        spec = None
        if isinstance(out, str):
            m = re.search(r"\{.*\}", out, re.S)
            try:
                spec = json.loads(m.group(0)) if m else None
            except ValueError:
                spec = None
        ok = isinstance(spec, dict) and re.fullmatch(r"[a-z_][a-z0-9_]{2,40}", str(spec.get("name", ""))) and isinstance(spec.get("examples"), list)
        if not ok:
            return s._fail(d, "designing", "the spec was not valid JSON with name/signature/doc/examples")
        spec["examples"] = [e for e in spec["examples"] if isinstance(e, list) and len(e) == 2 and isinstance(e[0], list)][:5]
        if not spec["examples"]:
            return s._fail(d, "designing", "the spec has no usable examples")
        taken = s.st.one("SELECT 1 FROM skill_pipeline WHERE name=? AND family<>? AND state='acquired'", (spec["name"], d["family"]))
        if taken:
            spec["name"] = spec["name"] + "_" + d["family"]
        s._set(d["id"], "writing", "spec %s" % spec.get("signature"), spec=spec, name=spec["name"])

    def _impl_prompt(s, spec, extra=""):
        return ("Write the Python function below. Standard library only (math, fractions, datetime, itertools, re, ...), no input/print/files.\n"
                "Signature: %s\nWhat it does: %s\nExamples (arguments → result): %s\n%sReturn only the code in a ```python block.") % (
            spec.get("signature"), spec.get("doc"), json.dumps(spec.get("examples"))[:800], extra)

    def _write(s, spec, role, temperature, extra=""):
        code = _code(s.llm(role, s._impl_prompt(spec, extra), 900, temperature))
        if not code:
            return None, "no code"
        ok, why = check_code(code)
        if not ok:
            return None, "static check: " + why
        if not _defines(code, spec["name"]):
            return None, "the code does not define %s" % spec["name"]
        return code, ""

    def _s_writing(s, d):
        code, why = s._write(d["spec"], "program", 0.2)
        if not code:
            return s._fail(d, "writing", why)
        # the independent second implementation: another role, higher temperature, sees the spec only (never the first code)
        code_b, why_b = s._write(d["spec"], "verify", 0.6)
        if not code_b:
            return s._fail(d, "writing", "second implementation: " + why_b)
        s._set(d["id"], "testing", "two independent implementations written", code=code, code_b=code_b)

    def _s_testing(s, d):
        spec, rng = d["spec"], random.Random("skilltest:%d:%d" % (d["id"], d["attempts"]))
        calls = [e[0] for e in spec["examples"]]
        calls += [perturb(c, rng) for c in calls for _ in range(4)]
        ra, ea = run_calls(d["code"], d["name"], calls)
        rb, eb = run_calls(d["code_b"], d["name"], calls)
        if ra is None or rb is None:
            return s._improve(d, {"crash": ea or eb})
        n_ex = len(spec["examples"])
        crashes = [i for i in range(n_ex) if not ra[i]["ok"]]
        agree = sum(1 for x, y in zip(ra, rb) if same(x, y))
        rate = agree / float(len(calls))
        tests = {"inputs": len(calls), "agree": agree, "rate": round(rate, 3), "example_crashes": len(crashes),
                 "disagree": [{"args": calls[i], "a": ra[i]["v"], "b": rb[i]["v"]} for i in range(len(calls)) if not same(ra[i], rb[i])][:4]}
        s._set(d["id"], tests=tests)
        if crashes or rate < AGREE_MIN:
            return s._improve(d, tests)
        s._set(d["id"], "measuring", "independent implementations agree on %d/%d inputs" % (agree, len(calls)))

    def _improve(s, d, info):
        """Hand the attempt to the improvement stage (owned by the Skill Improvement agent) with the failing evidence."""
        if d["attempts"] >= MAX_IMPROVE:
            return s._fail(d, "testing", "still failing after %d rewrites: %s" % (MAX_IMPROVE, json.dumps(info, default=str)[:300]))
        s._set(d["id"], "improving", "failed its tests → rewrite %d" % (d["attempts"] + 1), tests=info)

    def _s_improving(s, d):
        extra = ("A previous version disagreed with an independent implementation or crashed on these cases (one of the two is wrong — "
                 "recheck the logic carefully, do not just copy a value): %s\n") % json.dumps(d["tests"], default=str)[:900]
        code, why = s._write(d["spec"], "program", 0.4, extra)
        s._set(d["id"], "testing", "retest after rewrite %d" % (d["attempts"] + 1) if code else
               "rewrite failed (%s); retesting the previous code" % why, attempts=d["attempts"] + 1, **({"code": code} if code else {}))

    def _candidate(s, d):
        d = s.row(d["id"])
        return {"id": d["id"], "name": d["name"], "family": d["family"], "version": d["version"], "code": d["code"],
                "doc": d["spec"].get("doc", ""), "sig": d["spec"].get("signature", d["name"]), "triggers": d["triggers"]}

    def _s_measuring(s, d):
        with_lib = [k for k in s._lib_without(d) if not (d["parent"] and k["id"] == d["parent"])] + [s._candidate(d)]
        if not s._solve_set(d, "with", "probe", with_lib):
            return "probe A/B in progress"
        ab = s.row(d["id"])["ab"]
        (kb, n), (kw, _) = s._acc(ab["base"]["probe"]), s._acc(ab["with"]["probe"])
        used = sum(1 for v in ab["with"]["probe"].values() if v["used"])
        if kw <= kb:
            return s._fail(d, "measuring", "no benefit on probe: with %d/%d vs without %d/%d (skill called in %d)" % (kw, n, kb, n, used))
        s._set(d["id"], "confirming", "probe with %d/%d vs without %d/%d → confirm on fresh problems" % (kw, n, kb, n))

    def _s_confirming(s, d):
        if not s._solve_set(d, "base", "confirm", s._lib_without(d)):
            return "confirm baseline in progress"
        d = s.row(d["id"])
        with_lib = [k for k in s._lib_without(d) if not (d["parent"] and k["id"] == d["parent"])] + [s._candidate(d)]
        if not s._solve_set(d, "with", "confirm", with_lib):
            return "confirm A/B in progress"
        ab = s.row(d["id"])["ab"]
        (bp, n1), (wp, _), (bc, n2), (wc, _) = (s._acc(ab["base"]["probe"]), s._acc(ab["with"]["probe"]),
                                                 s._acc(ab["base"]["confirm"]), s._acc(ab["with"]["confirm"]))
        summary = "probe %d→%d/%d, confirm %d→%d/%d" % (bp, wp, n1, bc, wc, n2)
        if wc >= bc and wp + wc > bp + bc:
            if d["parent"]:
                s._set(d["parent"], "retired", "replaced by version %d (#%d): %s" % (d["version"], d["id"], summary))
                s._outdate(d["parent"])
            s._set(d["id"], "acquired", summary)
            stats = s.st.kv_get("skill_family_stats", {}) or {}
            stats[d["family"]] = {"acc": (wp + wc) / float(n1 + n2), "n": n1 + n2, "ts": time.time(), "with_skill": d["name"]}
            s.st.kv_set("skill_family_stats", stats)
            s.st.log("skills", "🧩✅ مهارة «%s» v%d اكتُسبت: %s" % (d["name"], d["version"], summary), agent="skill_creator")
            s._share(d, summary)
        else:
            s._fail(d, "confirming", "not confirmed: " + summary)

    def _share(s, d, summary):
        """Knowledge transfer: an acquired skill becomes shared procedural memory, so every agent that recalls (teams, meta-brain,
        science) learns the capability exists and when it applies."""
        m = getattr(s.core, "mem2", None)
        if m is None:
            return
        try:
            m.put("procedural", "Skill %s: %s" % ((d["spec"] or {}).get("signature", d["name"]), (d["spec"] or {}).get("doc", "")[:200]),
                  "Use for: %s. Acquired after an independent A/B test (%s)." % (T.describe(d["family"]), summary), source="skill_factory",
                  reliability=0.9, kind="verified", tags=["skill:" + d["name"], "skillv:%d" % d["version"]], agent="skill_creator")
        except Exception as e:                                       # noqa: BLE001
            s.audit(d["id"], "acquired", "share failed: %s" % e)

    def _outdate(s, pid):
        """A retired/replaced skill's memory is marked outdated: recall stops offering it to agents."""
        d = s.row(pid)
        if d and d["name"]:
            s.st.exec("UPDATE knowledge SET tags=REPLACE(tags, ']', ',\"outdated\"]') WHERE tags LIKE ? AND tags LIKE ? AND tags NOT LIKE '%\"outdated\"%'",
                      ('%%"skill:%s"%%' % d["name"], '%%"skillv:%d"%%' % d["version"]))

    def _fail(s, d, state, why):
        s._set(d["id"], "rejected", "%s: %s" % (state, why))
        s.st.log("skills", "🧩❌ محاولة مهارة #%d (%s) رُفضت عند %s: %s" % (d["id"], d["family"], state, why[:160]), agent="skill_creator")
        return why

    # ------------------------------ reporting (control center) ------------------------------
    def view(s):
        rows = s.st.rows("SELECT id, family, name, version, state, attempts, updated, why, uses, uses_ok FROM skill_pipeline ORDER BY id DESC LIMIT 40")
        by = {}
        for st, n in s.st.rows("SELECT state, COUNT(*) FROM skill_pipeline GROUP BY state"):
            by[st] = n
        return {"by_state": by, "recent": [dict(zip(("id", "family", "name", "version", "state", "attempts", "updated", "why", "uses", "uses_ok"), r))
                                           for r in rows],
                "gaps": s.gaps()[:5], "locked": bench_locked(s.core)}
