# -*- coding: utf-8 -*-
"""🛠 ZINTCHI AUTONOMOUS ENGINEERING 2.0 — أدوات هندسية حقيقية فوق مسار التطوير الذاتي (codevo — الحارس والنسخة المعزولة كما هم):

  • Code Understanding: فهرس AST لكل ملف (دوال، أصناف، مدخلات، طول، تعقيد، استدعاءات، استيرادات).
  • Architecture Analyzer: رسم الاستيراد، الدورات (Tarjan)، أكثر الملفات اعتمادًا، أكبر/أعقد الدوال.
  • Code Reviewer: قواعد ثابتة بسطر محدد (except فاضي يبلع الخطأ، قيم افتراضية متغيّرة، استيراد غير مستخدم، eval/exec، دالة طويلة/معقدة، مفاتيح مكشوفة).
  • Automated Debugger: من نص الخطأ ← الملف والسطر والدالة والكود حوله ← تصنيف السبب ← هل الكود تغيّر من وقت الخطأ؟ ← أخطاء مشابهة سابقة.
  • Test Generator: اختبارات توصيفية (golden) من تشغيل فعلي: يسجّل (مدخلات ← مخرجات) لدوال حتمية ويكتب ملف unittest،
    وبعدين **يتحقق من قوته**: الاختبار ينجح على الكود الحالي ويفشل لو الدالة تغيّر سلوكها (طفرة).
  • Performance Optimizer: cProfile على عبء حقيقي ← أبطأ الدوال + دوال تنستدعى بنفس المدخلات كثير (مرشّحة للكاش).
  • Release Manager: كل الاختبارات تنجح + سجل التغييرات فيه الإصدار + ما فيه أسرار بالملفات ← نسخة احتياطية ZIP ← سجل إصدارات (رجوع ممكن)."""
import ast
import cProfile
import io
import json
import os
import pstats
import re
import time
import zipfile

SECRET = re.compile(r"(\d{8,10}:AA[0-9A-Za-z_-]{30,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,})")
BUILTINS = {"list", "dict", "str", "id", "type", "input", "max", "min", "sum", "len", "file", "map", "filter", "next", "iter", "hash", "format"}


def _complexity(fn):
    return 1 + sum(isinstance(n, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.BoolOp, ast.IfExp, ast.comprehension, ast.ExceptHandler))
                   for n in ast.walk(fn))


def index_source(src, name="<src>"):
    tree = ast.parse(src)
    out = {"file": name, "lines": len(src.splitlines()), "functions": [], "classes": [], "imports": []}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mod = n.module if isinstance(n, ast.ImportFrom) else None
            for a in n.names:
                out["imports"].append({"module": (("." * getattr(n, "level", 0)) + (mod or "")) if mod is not None or getattr(n, "level", 0) else a.name,
                                       "name": a.asname or a.name, "line": n.lineno})
        elif isinstance(n, ast.ClassDef):
            out["classes"].append({"name": n.name, "line": n.lineno, "methods": [m.name for m in n.body if isinstance(m, ast.FunctionDef)]})
        elif isinstance(n, ast.FunctionDef):
            calls = sorted({c.func.id if isinstance(c.func, ast.Name) else c.func.attr for c in ast.walk(n) if isinstance(c, ast.Call)
                            and isinstance(c.func, (ast.Name, ast.Attribute))})
            out["functions"].append({"name": n.name, "line": n.lineno, "end": getattr(n, "end_lineno", n.lineno),
                                     "args": [a.arg for a in n.args.args], "len": getattr(n, "end_lineno", n.lineno) - n.lineno + 1,
                                     "complexity": _complexity(n), "calls": calls[:40]})
    return out


def review_source(src, name="<src>", max_len=150, max_cx=30):
    """يرجع قائمة ملاحظات [{line, rule, msg, severity}]."""
    tree = ast.parse(src)
    F = []
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.value.id for n in ast.walk(tree)
                                                                        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
    allnames = re.findall(r"__all__", src)
    for n in ast.walk(tree):
        if isinstance(n, ast.ExceptHandler):
            silent = all(isinstance(b, ast.Pass) for b in n.body)
            if n.type is None:
                F.append({"line": n.lineno, "rule": "bare-except", "msg": "except بدون نوع — يمسك حتى KeyboardInterrupt", "severity": "high"})
            elif silent and isinstance(n.type, ast.Name) and n.type.id in ("Exception", "BaseException"):
                F.append({"line": n.lineno, "rule": "swallow", "msg": "يبلع كل الأخطاء بصمت (except Exception: pass)", "severity": "medium"})
        elif isinstance(n, ast.FunctionDef):
            for d in n.args.defaults + n.args.kw_defaults:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                    F.append({"line": n.lineno, "rule": "mutable-default", "msg": "قيمة افتراضية متغيّرة في %s — تنشارك بين الاستدعاءات" % n.name,
                              "severity": "high"})
            ln = getattr(n, "end_lineno", n.lineno) - n.lineno + 1
            if ln > max_len:
                F.append({"line": n.lineno, "rule": "long-function", "msg": "%s طولها %d سطر" % (n.name, ln), "severity": "low"})
            cx = _complexity(n)
            if cx > max_cx:
                F.append({"line": n.lineno, "rule": "complex", "msg": "%s تعقيدها %d" % (n.name, cx), "severity": "low"})
            for a in n.args.args:
                if a.arg in BUILTINS:
                    F.append({"line": n.lineno, "rule": "shadow", "msg": "المتغير %s يغطي دالة جاهزة" % a.arg, "severity": "low"})
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("eval", "exec"):
            F.append({"line": n.lineno, "rule": "eval", "msg": "%s — خطر تنفيذ كود" % n.func.id, "severity": "high"})
        elif isinstance(n, (ast.Import, ast.ImportFrom)) and not allnames:
            for a in n.names:
                nm = (a.asname or a.name).split(".")[0]
                if nm != "*" and nm not in used and not name.endswith("__init__.py"):
                    F.append({"line": n.lineno, "rule": "unused-import", "msg": "استيراد غير مستخدم: %s" % nm, "severity": "low"})
    for i, line in enumerate(src.splitlines(), 1):
        if SECRET.search(line):
            F.append({"line": i, "rule": "secret", "msg": "شكل مفتاح/توكن مكشوف بالكود", "severity": "high"})
    return sorted(F, key=lambda f: f["line"])


def _tarjan(g):
    idx, low, st, on, out, c = {}, {}, [], set(), [], [0]

    def visit(v):
        idx[v] = low[v] = c[0]
        c[0] += 1
        st.append(v)
        on.add(v)
        for w in g.get(v, ()):
            if w not in idx:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = st.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                out.append(sorted(comp))
    for v in list(g):
        if v not in idx:
            visit(v)
    return out


TB = re.compile(r'File "([^"]+)", line (\d+), in (\S+)')
CAUSES = [("KeyError", "مفتاح ناقص: البيانات جت بشكل مختلف — استخدم .get أو تحقق قبل"), ("NoneType", "متغير قيمته None وانستخدم — أضف فحص"),
          ("ZeroDivisionError", "قسمة على صفر — عينة فاضية"), ("IndexError", "قائمة أقصر من المتوقع"), ("TypeError", "نوع قيمة غير متوقع"),
          ("AttributeError", "خاصية غير موجودة — غالبًا كائن من نوع ثاني أو None"), ("ValueError", "قيمة بصيغة غير صالحة"),
          ("JSONDecodeError", "نص مو JSON صالح"), ("TimeoutError", "انتهى الوقت — شبكة أو مهمة بطيئة"), ("sqlite3", "قاعدة البيانات")]


class Engineering:
    def __init__(s, core=None, root=None):
        s.core = core
        s.root = root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def files(s):
        out = []
        for base in (s.root, os.path.join(s.root, "zintchi_ai")):
            if os.path.isdir(base):
                out += [os.path.join(base, f) for f in sorted(os.listdir(base)) if f.endswith(".py")]
        return out

    def _rel(s, p):
        return os.path.relpath(p, s.root).replace("\\", "/")

    # ---------- الفهم والمعمارية ----------
    def index(s):
        out = {}
        for p in s.files():
            try:
                out[s._rel(p)] = index_source(open(p, encoding="utf-8").read(), s._rel(p))
            except (SyntaxError, UnicodeDecodeError) as e:
                out[s._rel(p)] = {"error": str(e)}
        return out

    def architecture(s, idx=None):
        idx = idx or s.index()
        mods = {k: k[:-3].replace("/", ".") for k in idx}
        rev = {v: k for k, v in mods.items()}
        g = {}
        for f, d in idx.items():
            deps = set()
            for im in d.get("imports", []):
                m = im["module"]
                if m.startswith("."):
                    base = mods[f].rsplit(".", 1)[0]
                    m = base + "." + m.lstrip(".") if m.strip(".") else base
                    m = m + "." + im["name"] if (m + "." + im["name"]) in rev else m
                if m in rev:
                    deps.add(rev[m])
            g[f] = sorted(deps - {f})
        fan_in = {f: sum(1 for v in g.values() if f in v) for f in g}
        funcs = [dict(fn, file=f) for f, d in idx.items() for fn in d.get("functions", [])]
        return {"modules": len(g), "lines": sum(d.get("lines", 0) for d in idx.values()), "functions": len(funcs), "graph": g,
                "cycles": _tarjan(g), "most_depended": sorted(fan_in.items(), key=lambda kv: -kv[1])[:8],
                "largest_files": sorted(((f, d.get("lines", 0)) for f, d in idx.items()), key=lambda kv: -kv[1])[:8],
                "most_complex": [(f["file"], f["name"], f["complexity"]) for f in sorted(funcs, key=lambda x: -x["complexity"])[:10]]}

    def review(s, files=None):
        out = {}
        for p in files or s.files():
            try:
                F = review_source(open(p, encoding="utf-8").read(), p)
            except SyntaxError as e:
                F = [{"line": e.lineno or 0, "rule": "syntax", "msg": str(e), "severity": "high"}]
            if F:
                out[s._rel(p)] = F
        return out

    # ---------- المصحح ----------
    def debug(s, err_text, captured_src=None):
        frames = [(f, int(ln), fn) for f, ln, fn in TB.findall(err_text or "")]
        ours = [fr for fr in frames if "zintchi_ai" in fr[0] or "pocket_bot" in fr[0] or fr[0].startswith(s.root)]
        last = (ours or frames or [None])[-1]
        exc = (err_text or "").strip().splitlines()[-1] if err_text else ""
        cause = next((w for k, w in CAUSES if k in exc), "غير مصنّف")
        out = {"exception": exc[:200], "cause": cause, "frame": None, "context": None, "changed_since": None, "similar": []}
        if last:
            path = last[0] if os.path.exists(last[0]) else os.path.join(s.root, last[0].replace("\\", "/").split("ZintchiPocket/")[-1])
            out["frame"] = {"file": s._rel(path) if os.path.exists(path) else last[0], "line": last[1], "function": last[2]}
            if os.path.exists(path):
                L = open(path, encoding="utf-8").read().splitlines()
                a, b = max(0, last[1] - 4), min(len(L), last[1] + 3)
                out["context"] = "\n".join("%s%4d  %s" % (">>" if i + 1 == last[1] else "  ", i + 1, L[i]) for i in range(a, b))
                if captured_src is not None and 0 < last[1] <= len(L):
                    out["changed_since"] = L[last[1] - 1].strip() != captured_src.strip()
        if s.core is not None and hasattr(s.core, "brain"):
            from .cognition import signature
            sig = signature(err_text)
            out["similar"] = [f for f in s.core.brain.failures(30, 1) if f["sig"] == sig][:3]
        return out

    # ---------- مولّد الاختبارات ----------
    @staticmethod
    def record_calls(module, names, workload, max_per=12):
        """يسجّل (مدخلات ← مخرجات) لدوال حتمية أثناء تشغيل عبء حقيقي (القيم القابلة للتحويل JSON بس)."""
        rec = {n: [] for n in names}
        orig = {n: getattr(module, n) for n in names}

        def wrap(n, f):
            def w(*a, **k):
                r = f(*a, **k)
                if len(rec[n]) < max_per:
                    try:
                        rec[n].append(json.loads(json.dumps({"args": a, "kwargs": k, "out": r})))
                    except (TypeError, ValueError):
                        pass
                return r
            return w
        try:
            for n in names:
                setattr(module, n, wrap(n, orig[n]))
            workload()
        finally:
            for n in names:
                setattr(module, n, orig[n])
        return rec

    @staticmethod
    def write_tests(modname, rec):
        L = ["# اختبارات توصيفية مولّدة تلقائيًا (golden) — من تشغيل فعلي", "import importlib, json, sys, unittest",
             "M = sys.modules.get(%r) or importlib.import_module(%r)" % (modname, modname), "",
             "CASES = json.loads(%r)" % json.dumps(rec), "", "", "class Golden(unittest.TestCase):"]
        for n in rec:
            L += ["    def test_%s(self):" % n, "        for c in CASES[%r]:" % n,
                  "            out = json.loads(json.dumps(M.%s(*c['args'], **c['kwargs'])))" % n, "            self.assertEqual(out, c['out'])", ""]
        if not rec:
            L.append("    pass")
        return "\n".join(L) + "\n"

    @staticmethod
    def run_generated(test_src, module):
        """يشغّل الاختبار المولّد بالذاكرة على وحدة (أصلية أو متحوّرة). يرجع (نجح؟، عدد)."""
        import types
        import unittest
        g = {"__name__": "gen_tests"}
        import sys
        old = sys.modules.get(module.__name__)
        sys.modules[module.__name__] = module
        try:
            exec(compile(test_src, "<generated>", "exec"), g)
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(g["Golden"])
            r = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
            return r.wasSuccessful(), r.testsRun
        finally:
            if old is not None:
                sys.modules[module.__name__] = old
            _ = types

    def gen_tests(s, module, names, workload, mutate=None):
        """يولّد الاختبارات + يتحقق: تنجح على الكود الحالي، وتفشل على نسخة متحوّرة (لو mutate معطاة: دالة ← دالة)."""
        import types
        rec = s.record_calls(module, names, workload)
        rec = {k: v for k, v in rec.items() if v}
        if not rec:
            return {"source": "", "functions": [], "cases": 0, "pass_now": False, "tests": 0, "mutation_kill": None,
                    "why": "ما انسجلت حالات: المخرجات مو قابلة للتحويل JSON أو الدوال ما انستدعت"}
        src = s.write_tests(module.__name__, rec)
        ok, n = s.run_generated(src, module)
        killed = None
        if mutate and rec:
            m2 = types.ModuleType(module.__name__)
            m2.__dict__.update(module.__dict__)
            killed = 0
            for nm in rec:
                setattr(m2, nm, mutate(getattr(module, nm)))
                ok2, _ = s.run_generated(src, m2)
                killed += not ok2
                setattr(m2, nm, getattr(module, nm))
            killed = killed / float(len(rec))
        return {"source": src, "functions": list(rec), "cases": sum(len(v) for v in rec.values()), "pass_now": ok, "tests": n,
                "mutation_kill": killed}

    # ---------- الأداء ----------
    @staticmethod
    def profile(workload, top=10):
        pr = cProfile.Profile()
        t0 = time.time()
        pr.enable()
        workload()
        pr.disable()
        sec = time.time() - t0
        st = pstats.Stats(pr)
        rows = []
        for (f, ln, fn), (cc, nc, tt, ct, _) in st.stats.items():
            rows.append({"func": "%s:%d(%s)" % (os.path.basename(f), ln, fn), "calls": nc, "self": round(tt, 4), "cum": round(ct, 4)})
        rows.sort(key=lambda r: -r["self"])
        hot = [r for r in rows if r["calls"] > 1000][:5]
        return {"sec": round(sec, 3), "top": rows[:top], "hot_calls": hot,
                "advice": ["%s انستدعت %d مرة — مرشّحة للكاش لو مدخلاتها تتكرر" % (r["func"], r["calls"]) for r in hot[:3]]}

    # ---------- مدير الإصدارات ----------
    def release(s, version, run_tests, changelog="التغييرات.md", out_dir=None):
        checks = {}
        ok_t, n_t = run_tests()
        checks["tests"] = {"ok": bool(ok_t), "n": n_t}
        cl = os.path.join(s.root, changelog)
        checks["changelog"] = {"ok": os.path.exists(cl) and ("## الإصدار %s" % version) in open(cl, encoding="utf-8").read()}
        leaks = []
        for p in s.files():
            for i, line in enumerate(open(p, encoding="utf-8").read().splitlines(), 1):
                if SECRET.search(line):
                    leaks.append("%s:%d" % (s._rel(p), i))
        checks["secrets"] = {"ok": not leaks, "where": leaks[:5]}
        ok = all(c["ok"] for c in checks.values())
        out = {"version": version, "ok": ok, "checks": checks, "ts": time.time(), "backup": None}
        if ok:
            out_dir = out_dir or os.path.join(s.root, "ai_backups", "releases")
            os.makedirs(out_dir, exist_ok=True)
            zp = os.path.join(out_dir, "release_%s_%d.zip" % (version, time.time()))
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
                for p in s.files() + [cl]:
                    if os.path.exists(p):
                        z.write(p, s._rel(p))
            out["backup"] = zp
        if s.core is not None:
            h = s.core.st.kv_get("releases", []) or []
            h.append({k: v for k, v in out.items()})
            s.core.st.kv_set("releases", h[-30:])
        return out
