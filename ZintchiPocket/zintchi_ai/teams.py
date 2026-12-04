# -*- coding: utf-8 -*-
"""🤝 ZINTCHI AGENT CIVILIZATION — 10 أدوار متخصصة (وكلاء مسجّلين بجدول الوكلاء) + فرق مؤقتة لكل هدف.

الفريق: يستلم هدف ← المخطّط يبني خطة (خطوات بأدوار، رسم بدون دورات) ← توزيع ← كل دور ينفّذ وينشر نتيجته على لوحة الفريق (رسائل)
← **المتحقق يعيد الفحص بطريقة مستقلة** (حساب بطريقة ثانية، اختبارات بعملية منفصلة، مقارنة بمرجع) ← اعتراض لو ضعيفة
← إعادة بطريقة بديلة (يختارها العقل الأعلى) ← تقرير نهائي للعقل المركزي.
تقييم الوكلاء: كل خطوة متحقق منها = نقطة للدور. ممتاز (≥80% على ≥5) ← «مرقّى» (أولوية بالفرق)، ضعيف (<50%) ← «تطوير» (يغيّر طريقته
الافتراضية للتالية الأفضل)، عديم الفائدة (<20% على ≥10) ← «موقوف» (المخطّط يتجنّبه)."""
import ast
import json
import operator
import os
import statistics
import time
from fractions import Fraction

from .store import jd

ROLES = {
    "planner": ("🗺 وكيل التخطيط", "planning"), "researcher": ("🔎 وكيل البحث", "research"), "engineer": ("🛠 وكيل الهندسة", "engineering"),
    "scientist": ("🔬 وكيل العلوم", "scientific"), "mathematician": ("➗ وكيل الرياضيات", "mathematical"), "strategist": ("♟ وكيل الاستراتيجيات", "strategy"),
    "archivist": ("🧠 وكيل الذاكرة", "memory"), "creative": ("🎨 وكيل الإبداع", "creative"), "verifier": ("✅ وكيل التحقق", "verification"),
    "data_intel": ("📊 وكيل ذكاء البيانات", "data"),
}

# ---------------- رياضيات دقيقة (كسور) ----------------
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Mod: operator.mod}


def safe_eval(expr, exact=True):
    """حاسبة آمنة (بدون eval): أرقام وعمليات بس. exact=True بالكسور، False بالعشري (للتحقق المستقل)."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return Fraction(str(n.value)) if exact else float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 64 or (exact and Fraction(b).denominator != 1)):
                raise ValueError("أس غير مدعوم")
            return _OPS[type(n.op)](a, int(b) if isinstance(n.op, ast.Pow) and exact else b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("تعبير غير مسموح")
    return ev(ast.parse(expr.replace("^", "**"), mode="eval"))


def solve_linear(A, b):
    """حذف غاوس بالكسور (حل دقيق). يرجع قائمة كسور أو None لو ما فيه حل وحيد."""
    n = len(A)
    M = [[Fraction(x) for x in row] + [Fraction(bb)] for row, bb in zip(A, b)]
    for i in range(n):
        p = next((r for r in range(i, n) if M[r][i] != 0), None)
        if p is None:
            return None
        M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i and M[r][i] != 0:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * c for a, c in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def topo(steps):
    """ترتيب الخطوات حسب الاعتماديات. يرجع None لو فيه دورة."""
    ids = {s["id"] for s in steps}
    deg = {s["id"]: len([d for d in s.get("deps", []) if d in ids]) for s in steps}
    out, ready = [], [s["id"] for s in steps if deg[s["id"]] == 0]
    while ready:
        x = ready.pop(0)
        out.append(x)
        for s in steps:
            if x in s.get("deps", []):
                deg[s["id"]] -= 1
                if deg[s["id"]] == 0:
                    ready.append(s["id"])
    return out if len(out) == len(steps) else None


class Civilization:
    def __init__(s, core):
        s.core = core
        s.st = core.st
        now = time.time()
        for rid, (name, dom) in ROLES.items():
            aid = "role_" + rid
            if not s.st.one("SELECT 1 FROM agents WHERE id=?", (aid,)):
                s.st.exec("INSERT INTO agents (id, name, kind, role, goal, instructions, perms, skills, params, status, version, parent, created, "
                          "updated, stats, private, core) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (aid, name, "role", dom, "دور %s بالفرق المؤقتة" % dom, "نفّذ خطوتك وانشر النتيجة؛ المتحقق يفحصها بشكل مستقل.",
                           jd(["team"]), jd([dom]), "{}", "active", 1, None, now, now, "{}", "{}", 0))
        s.ops = s._ops()

    # ---------------- العمليات: (الدور، المنفّذ، المتحقق المستقل) ----------------
    def _ops(s):
        c = s.core
        return {
            "math.eval": ("mathematician", lambda a: str(safe_eval(a["expr"])),
                          lambda a, r: (abs(float(Fraction(r)) - safe_eval(a["expr"], exact=False)) < 1e-9 * max(1, abs(float(Fraction(r)))), "إعادة حساب بالعشري")),
            "math.linear": ("mathematician", lambda a: [str(x) for x in solve_linear(a["A"], a["b"])],
                            lambda a, r: (all(sum(Fraction(x) * Fraction(y) for x, y in zip(row, r)) == Fraction(bb) for row, bb in zip(a["A"], a["b"])),
                                          "تعويض الحل بالمعادلات")),
            "math.stats": ("mathematician", lambda a: {"mean": sum(a["values"]) / len(a["values"]), "n": len(a["values"])},
                           lambda a, r: (abs(r["mean"] - statistics.fmean(a["values"])) < 1e-9, "statistics.fmean")),
            "research.recall": ("researcher", lambda a: c.mem2.recall(a["q"], k=a.get("k", 5), scope=a.get("scope")),
                                lambda a, r: (isinstance(r, list) and all(x["scope"] in ("shared", a.get("scope") or "shared") for x in r),
                                              "نتائج من النطاقات المسموحة بس (الفاضي = ما فيه معرفة سابقة، مو فشل)")),
            "memory.put": ("archivist", lambda a: c.mem2.put(a.get("layer", "semantic"), a["title"], a.get("body", ""), source=a.get("source", "team"),
                                                             reliability=a.get("reliability", 0.8), scope=a.get("scope", "shared")),
                           lambda a, r: (r["status"] in ("active", "duplicate", "quarantine"), "انحفظت بحالة معروفة")),
            "forge.build": ("engineer", lambda a: c.forge.build(a["need"], author="role_engineer"),
                            lambda a, r: s._verify_tool(r)),
            "project.build": ("engineer", lambda a: s._build(a), lambda a, r: s._verify_build(r)),
            "science.study": ("scientist", lambda a: s._science(a), lambda a, r: (all(x["status"] != "replicated" or x["replication"] for x in r["results"])
                                                                                    and bool(r["report"]), "التقرير متسق مع الأدلة")),
            "strategy.selfplay": ("strategist", lambda a: c.selfplay.play(a.get("world", "simple"), a.get("seed", 1), a.get("budget", 12), a.get("bars", 40_000),
                                                                         a.get("bars", 40_000)),
                                  lambda a, r: (set(r["judge"]) == {"A", "B", "D"}, "الحكم المستقل غطّى كل الطرق")),
            "strategy.genome": ("strategist", lambda a: c.genome.analyze(),
                                lambda a, r: (r["n"] == c.st.val("SELECT COUNT(*) FROM strategies WHERE status IN ('promising','validated','forward','live',"
                                                                  "'rejected','risk_vetoed','suspended')", (), 0), "العدد يطابق قاعدة البيانات")),
            "data.analyze": ("data_intel", lambda a: s._data(a), lambda a, r: s._verify_data(a, r)),
            "creative.variants": ("creative", lambda a: s._variants(a), lambda a, r: (len({json.dumps(v, sort_keys=True) for v in r}) == len(r) >= 2,
                                                                                       "بدائل مختلفة فعلًا")),
            "plan.make": ("planner", lambda a: s.plan(a["goal"], a.get("kind", "software"), a.get("spec", {})),
                          lambda a, r: (topo(r) is not None and all(st["op"] in s.ops for st in r), "خطة بدون دورات وكل خطوة معروفة")),
        }

    # ---------------- منفّذات ومتحققات مركّبة ----------------
    def _build(s, a):
        from . import innovation as I
        I.build(a["kind"], a.get("spec", {}), a["dir"])
        return {"dir": a["dir"], "kind": a["kind"]}

    def _verify_build(s, r):
        from . import innovation as I
        t = I.run_tests(r["dir"])
        r["tests"] = t
        return t["ok"], "اختبارات المشروع بعملية منفصلة: %d %s" % (t["n"], "نجحت" if t["ok"] else "فشلت")

    def _verify_tool(s, r):
        if not r.get("ok"):
            return False, r.get("why", "ما انبنت")
        from .forge import RECIPES
        code = s.core.forge.get(r["name"])[0]
        rate, _, _ = s.core.forge.test(code, RECIPES[r["name"]], seed=99)       # حالات جديدة غير اللي انبنت عليها
        return rate == 1.0, "إعادة اختبار بحالات جديدة: %.0f%%" % (100 * rate)

    def _science(s, a):
        from . import causal
        data = a.get("data") or causal.synth(a.get("n", 3000), a.get("seed", 1))
        return s.core.science.run(a["question"], data, a.get("y", "y"), a.get("candidates") or [k for k in data[0] if k != a.get("y", "y")],
                                  a.get("confounders", ()), scope=a.get("scope", "shared"))

    def _data(s, a):
        from . import multimodal
        raw = open(a["path"], "rb").read() if a.get("path") else a["bytes"]
        return multimodal.analyze(raw, a.get("name", a.get("path", "")), s.core)

    def _verify_data(s, a, r):
        from . import multimodal
        raw = open(a["path"], "rb").read() if a.get("path") else a["bytes"]
        if r["kind"] == "csv":
            import csv
            import io
            n = len([x for x in csv.reader(io.StringIO(raw.decode("utf-8"))) if x]) - 1
            return r["result"].get("rows") == n, "عدد الصفوف بقارئ CSV مستقل"
        return multimodal.detect(raw, a.get("name", "")) == r["kind"] and "error" not in r["result"], "إعادة كشف النوع"

    def _variants(s, a):
        from . import innovation as I
        base = a.get("spec", {})
        kinds = a.get("kinds") or list(I.KINDS)
        return [dict(base, kind=k) for k in kinds[: a.get("n", 3)]]

    # ---------------- التخطيط ----------------
    def plan(s, goal, kind, spec):
        """قوالب خطط حسب نوع المشروع (الخطوات تعتمد على بعض — رسم بدون دورات)."""
        if kind in ("software", "tool_project"):
            sk = spec.get("kind", "tool")
            return [{"id": "study", "op": "research.recall", "args": {"q": goal}, "deps": [], "est": 2},
                    {"id": "options", "op": "creative.variants", "args": {"spec": spec, "kinds": [sk] + [k for k in ("tool", "analysis") if k != sk]},
                     "deps": ["study"], "est": 1},
                    {"id": "build", "op": "project.build", "args": {"kind": sk, "spec": spec}, "deps": ["options"], "est": 20},
                    {"id": "record", "op": "memory.put", "args": {"layer": "procedural", "title": "بناء مشروع %s: %s" % (sk, goal[:80])}, "deps": ["build"], "est": 1}]
        if kind == "research":
            return [{"id": "prior", "op": "research.recall", "args": {"q": goal}, "deps": [], "est": 2},
                    {"id": "study", "op": "science.study", "args": dict(spec, question=goal), "deps": ["prior"], "est": 30},
                    {"id": "record", "op": "memory.put", "args": {"layer": "strategic", "title": "خطة بحث: %s" % goal[:80]}, "deps": ["study"], "est": 1}]
        if kind == "tool":
            return [{"id": "forge", "op": "forge.build", "args": {"need": goal}, "deps": [], "est": 10}]
        if kind == "strategy":
            return [{"id": "play%d" % i, "op": "strategy.selfplay", "args": dict(spec, seed=spec.get("seed", 1) + i), "deps": [], "est": 60}
                    for i in range(spec.get("games", 1))] + [{"id": "genome", "op": "strategy.genome", "args": {}, "deps": [], "est": 5}]
        if kind == "math":
            return [{"id": "solve", "op": spec.get("op", "math.eval"), "args": spec, "deps": [], "est": 1}]
        if kind == "data":
            return [{"id": "analyze", "op": "data.analyze", "args": spec, "deps": [], "est": 3}]
        raise ValueError("نوع مشروع غير معروف: %s" % kind)

    # ---------------- تنفيذ خطوة (مع تحقق واعتراض) ----------------
    def step(s, op, args, team="", scope="shared"):
        role, run, verify = s.ops[op]
        ag = s.core.agent("role_" + role)
        if ag is not None and ag.status == "paused":
            return {"ok": False, "why": "الدور %s موقوف (أداء ضعيف)" % role, "role": role}
        t0 = time.time()
        try:
            res = run(args)
            ok, why = verify(args, res)
        except Exception as e:                                       # noqa: BLE001
            res, ok, why = None, False, "%s: %s" % (type(e).__name__, e)
        ms = int(1000 * (time.time() - t0))
        if ag is not None:
            ag.record(bool(ok), ms, 1.0 if ok else 0.0)
        s.core.st.exec("INSERT INTO messages (ts, frm, to_, kind, ref, content) VALUES (?,?,?,?,?,?)",
                       (time.time(), "role_" + role, "team:" + team, "result" if ok else "objection", op,
                        jd({"op": op, "ok": bool(ok), "verified_by": "role_verifier", "why": why})[:2000]))
        s.core.brain.reward("op:" + op, "default", bool(ok))
        return {"ok": bool(ok), "why": why, "role": role, "result": res, "ms": ms}

    def run_team(s, goal, kind="software", spec=None, team=None, scope="shared"):
        """فريق مؤقت لهدف: يخطط وينفّذ بالترتيب، ويعيد الخطوة الفاشلة مرة (اعتراض) ثم يكتب تقرير."""
        team = team or "t%d" % int(time.time() * 1000)
        spec = dict(spec or {})
        p = s.step("plan.make", {"goal": goal, "kind": kind, "spec": spec}, team)
        if not p["ok"]:
            return {"ok": False, "team": team, "why": "الخطة: " + p["why"], "steps": []}
        steps = {x["id"]: x for x in p["result"]}
        for x in steps.values():                       # فريق بدون مشروع ← مساحة عمل خاصة فيه
            if x["op"] == "project.build" and not x["args"].get("dir"):
                x["args"]["dir"] = os.path.join(getattr(s.core.pm, "root", os.getcwd()), "projects", "teams", team, "build")
        out, done = [], {}
        for sid in topo(p["result"]):
            st = steps[sid]
            if any(not done.get(d) for d in st.get("deps", [])):
                out.append({"id": sid, "ok": False, "why": "اعتمادية فشلت"})
                continue
            r = s.step(st["op"], st["args"], team, scope)
            if not r["ok"]:
                r2 = s.step(st["op"], st["args"], team, scope)              # اعتراض ← إعادة مرة وحدة
                r = r2 if r2["ok"] else dict(r, retried=True)
            done[sid] = r["ok"]
            out.append({"id": sid, "op": st["op"], "role": r["role"], "ok": r["ok"], "why": r["why"], "ms": r["ms"], "result": r["result"]})
        ok = all(x["ok"] for x in out)
        roles = sorted({x.get("role") for x in out if x.get("role")})
        if hasattr(s.core, "mem2") and len(roles) > 1:
            s.core.mem2.social(roles[0], roles[1], goal[:60], ok, "فريق %s: %d خطوة" % (team, len(out)))
        s.core.st.log("team", "🤝 فريق %s (%s): %s — %d/%d خطوة تحقّقت" % (team, "، ".join(roles), goal[:60], sum(x["ok"] for x in out), len(out)),
                      agent="role_planner")
        return {"ok": ok, "team": team, "roles": roles, "steps": out}

    # ---------------- تقييم الوكلاء ----------------
    def evaluate_roles(s):
        out = {}
        for rid in ROLES:
            a = s.core.agent("role_" + rid)
            if a is None:
                continue
            n = a.stats.get("done", 0) + a.stats.get("failed", 0)
            rate = a.stats.get("done", 0) / float(n) if n else None
            state = a.params.get("state", "normal")
            if n >= 10 and rate < 0.2:
                state, a.status = "paused", "paused"
            elif n >= 5 and rate < 0.5:
                state = "developing"
            elif n >= 5 and rate >= 0.8:
                state = "promoted"
            if state != a.params.get("state"):
                a.params["state"] = state
                a.save()
                s.core.st.log("agents", "🏅 تقييم %s: %s (نجاح متحقق %s على %d)" % (a.name, state, "%.0f%%" % (100 * rate) if rate is not None else "-", n),
                              agent="evaluator")
            out[rid] = {"n": n, "rate": round(rate, 3) if rate is not None else None, "state": state, "status": a.status}
        return out


def project_dir(root, pid):
    p = os.path.join(root, "projects", "p%d" % pid)
    os.makedirs(p, exist_ok=True)
    return p
