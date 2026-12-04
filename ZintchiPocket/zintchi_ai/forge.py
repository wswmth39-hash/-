# -*- coding: utf-8 -*-
"""🔨 ZINTCHI TOOL FORGE — النظام يصنع أدواته لما يحتاج قدرة جديدة:

اكتشاف الحاجة (نص الحاجة ← وصفة) ← تصميم (اسم، غرض، مدخلات/مخرجات) ← كتابة الكود (من وصفة مجرّبة، أو Qwen لو موجود)
← فحص ثابت (بدون import/ملفات/شبكة/eval/__خاص__) ← تشغيل ببيئة معزولة (عملية منفصلة، حد وقت وذاكرة)
← اختبارات: كل حالة تنقارن بـ **تطبيق مرجعي مستقل** داخل النظام (مكتبات بايثون القياسية) — الأداة ما تحكم على نفسها
← قياس الفائدة (الصحة + الوقت) ← توثيق ← مكتبة الأدوات (إصدارات). الحاجة اللي ما لها وصفة ولا نموذج ← «حاجة غير ملبّاة» يشوفها مولّد الأهداف."""
import ast
import csv
import io
import json
import math
import os
import random
import statistics
import subprocess
import sys
import time

from .store import jd, jl

SCHEMA = """CREATE TABLE IF NOT EXISTS tools (name TEXT, version INTEGER, ts REAL, purpose TEXT, code TEXT, spec TEXT, status TEXT,
    tests TEXT, usefulness REAL, uses INTEGER DEFAULT 0, doc TEXT, author TEXT, PRIMARY KEY(name, version));
CREATE TABLE IF NOT EXISTS tool_needs (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, text TEXT, status TEXT, tool TEXT, why TEXT);"""

BANNED = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "getattr", "setattr", "delattr", "input",
          "breakpoint", "help", "exit", "quit", "memoryview", "type", "object", "super", "classmethod", "staticmethod", "property"}
BAD_NODES = (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.AsyncFunctionDef, ast.Await, ast.ClassDef, ast.With, ast.AsyncWith)

RUNNER = r'''
import json, math, sys, statistics
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
except Exception:
    pass
B = __builtins__ if isinstance(__builtins__, dict) else vars(__builtins__)
SAFE = {k: B[k] for k in ("abs", "min", "max", "sum", "len", "range", "enumerate", "zip", "float", "int", "str", "round", "list", "dict",
        "tuple", "set", "bool", "sorted", "reversed", "any", "all", "map", "filter", "pow", "divmod", "isinstance", "ValueError",
        "ZeroDivisionError", "KeyError", "IndexError", "TypeError", "Exception", "frozenset", "chr", "ord", "hash", "iter", "next")}
inp = json.loads(sys.stdin.read())
g = {"__builtins__": SAFE, "math": math, "statistics": statistics}
exec(compile(inp["code"], "<tool>", "exec"), g)
out = []
for case in inp["cases"]:
    try:
        out.append({"ok": True, "out": g["tool"](case)})
    except Exception as e:
        out.append({"ok": False, "err": "%s: %s" % (type(e).__name__, e)})
sys.stdout.write(json.dumps(out))
'''


def validate(src, max_len=12000):
    if len(src) > max_len:
        return False, "الكود طويل"
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return False, "خطأ صياغة: %s" % e
    if not any(isinstance(n, ast.FunctionDef) and n.name == "tool" for n in tree.body):
        return False, "لازم دالة tool(data)"
    for n in ast.walk(tree):
        if isinstance(n, BAD_NODES):
            return False, "عنصر ممنوع: %s" % type(n).__name__
        if isinstance(n, ast.Name) and (n.id in BANNED or n.id.startswith("_")):
            return False, "اسم ممنوع: %s" % n.id
        if isinstance(n, ast.Attribute) and n.attr.startswith("_"):
            return False, "وصول ممنوع: .%s" % n.attr
    return True, ""


def run_sandboxed(code, cases, timeout=20):
    ok, why = validate(code)
    if not ok:
        return False, why
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
    try:
        p = subprocess.run([sys.executable, "-I", "-S", "-c", RUNNER], input=json.dumps({"code": code, "cases": cases}),
                           capture_output=True, text=True, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        return False, "تجاوز الوقت (%ds)" % timeout
    if p.returncode != 0:
        return False, (p.stderr or "فشل")[-300:]
    try:
        return True, json.loads(p.stdout)
    except ValueError:
        return False, "مخرجات غير صالحة"


# ======================= الوصفات: الكود + مولّد حالات + مرجع مستقل =======================
def _ref_compare(d):
    groups = d["groups"]
    base = groups[0]["values"]
    out = []
    for g in groups:
        v = g["values"]
        m, sd = statistics.mean(v), statistics.stdev(v) if len(v) > 1 else 0.0
        t = None
        if g is not groups[0] and len(v) > 1 and len(base) > 1:
            se = math.sqrt(statistics.variance(v) / len(v) + statistics.variance(base) / len(base)) or 1e-12
            t = round((m - statistics.mean(base)) / se, 4)
        out.append({"name": g["name"], "n": len(v), "mean": round(m, 6), "sd": round(sd, 6), "t_vs_first": t})
    return {"rows": out, "best": max(out, key=lambda r: r["mean"])["name"]}


def _cases_compare(rng):
    return [{"groups": [{"name": "g%d" % i, "values": [round(rng.gauss(i * 0.3, 1), 4) for _ in range(rng.randint(5, 40))]}
                        for i in range(rng.randint(2, 4))]} for _ in range(6)]


def _ref_csv(d):
    rows = list(csv.DictReader(io.StringIO(d["text"]), delimiter=d.get("delim", ",")))
    out = []
    for r in rows:
        o = {}
        for k, v in r.items():
            v = v.strip()
            try:
                o[k] = int(v)
            except ValueError:
                try:
                    o[k] = float(v)
                except ValueError:
                    o[k] = v
        out.append(o)
    return out


def _cases_csv(rng):
    cs = []
    for _ in range(6):
        cols = ["a", "b", "name"][: rng.randint(2, 3)]
        lines = [",".join(cols)] + [",".join(str(rng.randint(-9, 99)) if c == "a" else ("%.2f" % rng.uniform(-5, 5)) if c == "b"
                                             else rng.choice(["x", "y z", "zz"]) for c in cols) for _ in range(rng.randint(1, 30))]
        cs.append({"text": "\n".join(lines), "delim": ","})
    return cs


def _ref_bigtext(d):
    words, lines, nums = {}, 0, []
    for ln in d["lines"]:
        lines += 1
        for w in ln.lower().split():
            try:
                nums.append(float(w))
            except ValueError:
                words[w] = words.get(w, 0) + 1
    top = sorted(words.items(), key=lambda kv: (-kv[1], kv[0]))[: d.get("k", 5)]
    return {"lines": lines, "words": sum(words.values()), "top": [list(t) for t in top],
            "num": {"n": len(nums), "mean": round(sum(nums) / len(nums), 6) if nums else None, "max": max(nums) if nums else None}}


def _cases_bigtext(rng):
    voc = ["alpha", "beta", "gamma", "delta", "error", "ok", "warn"]
    return [{"lines": [" ".join(rng.choice(voc + [str(rng.randint(0, 50))]) for _ in range(rng.randint(0, 12))) for _ in range(rng.randint(5, 400))],
             "k": 3} for _ in range(5)]


def _ref_monitor(d):
    alerts, run, start = [], 0, None
    for i, x in enumerate(d["series"]):
        lvl = "crit" if x >= d["crit"] else "warn" if x >= d["warn"] else None
        if lvl:
            if run == 0:
                start = i
            run += 1
            if run == d.get("min_run", 1):
                alerts.append({"at": start, "level": lvl})
        else:
            run = 0
    return {"alerts": alerts, "max": max(d["series"]) if d["series"] else None}


def _cases_monitor(rng):
    return [{"series": [round(rng.uniform(0, 100), 1) for _ in range(rng.randint(5, 200))], "warn": 70, "crit": 90, "min_run": rng.randint(1, 3)}
            for _ in range(6)]


def _ref_dedupe(d):
    seen, uniq, dup = set(), [], 0
    for r in d["rows"]:
        k = tuple(str(r.get(x)) for x in d["keys"])
        if k in seen:
            dup += 1
        else:
            seen.add(k)
            uniq.append(r)
    return {"unique": uniq, "duplicates": dup}


def _cases_dedupe(rng):
    return [{"rows": [{"id": rng.randint(1, 15), "v": rng.randint(0, 3)} for _ in range(rng.randint(1, 60))], "keys": rng.choice([["id"], ["id", "v"]])}
            for _ in range(6)]


RECIPES = {
    "compare_experiments": {
        "need": ("compare", "مقارنة", "experiments", "تجارب", "a/b", "نتائج"), "purpose": "مقارنة مجموعات نتائج: متوسط، انحراف، t مقابل الأولى، الأفضل",
        "io": "{groups:[{name, values:[...]}]} ← {rows:[{name,n,mean,sd,t_vs_first}], best}", "ref": _ref_compare, "cases": _cases_compare,
        "code": '''def tool(data):
    groups = data["groups"]
    def mean(v): return sum(v) / len(v)
    def var(v):
        m = mean(v)
        return sum((x - m) ** 2 for x in v) / (len(v) - 1)
    base = groups[0]["values"]
    rows = []
    for i, g in enumerate(groups):
        v = g["values"]
        m = mean(v)
        sd = math.sqrt(var(v)) if len(v) > 1 else 0.0
        t = None
        if i > 0 and len(v) > 1 and len(base) > 1:
            se = math.sqrt(var(v) / len(v) + var(base) / len(base)) or 1e-12
            t = round((m - mean(base)) / se, 4)
        rows.append({"name": g["name"], "n": len(v), "mean": round(m, 6), "sd": round(sd, 6), "t_vs_first": t})
    best = rows[0]
    for r in rows:
        if r["mean"] > best["mean"]:
            best = r
    return {"rows": rows, "best": best["name"]}
'''},
    "csv_to_json": {
        "need": ("csv", "convert", "تحويل", "جدول", "json"), "purpose": "تحويل نص CSV لقائمة سجلات مع استنتاج الأنواع (عدد صحيح/عشري/نص)",
        "io": "{text, delim} ← [{col: value}]", "ref": _ref_csv, "cases": _cases_csv,
        "code": '''def tool(data):
    lines = [ln for ln in data["text"].split("\\n") if ln != ""]
    d = data.get("delim", ",")
    head = lines[0].split(d)
    out = []
    for ln in lines[1:]:
        o = {}
        for k, v in zip(head, ln.split(d)):
            v = v.strip()
            try:
                o[k] = int(v)
            except ValueError:
                try:
                    o[k] = float(v)
                except ValueError:
                    o[k] = v
        out.append(o)
    return out
'''},
    "large_file_stats": {
        "need": ("large", "كبيرة", "ملفات", "log", "سجل", "file", "تحليل ملف"), "purpose": "تحليل ملف نصي كبير بمرور واحد: الأسطر، الكلمات، الأكثر تكرارًا، إحصاء الأرقام",
        "io": "{lines:[...], k} ← {lines, words, top, num}", "ref": _ref_bigtext, "cases": _cases_bigtext,
        "code": '''def tool(data):
    words = {}
    lines = 0
    nums = []
    for ln in data["lines"]:
        lines += 1
        for w in ln.lower().split():
            try:
                nums.append(float(w))
            except ValueError:
                words[w] = words.get(w, 0) + 1
    top = sorted(words.items(), key=lambda kv: (-kv[1], kv[0]))[:data.get("k", 5)]
    return {"lines": lines, "words": sum(words.values()), "top": [list(t) for t in top],
            "num": {"n": len(nums), "mean": round(sum(nums) / len(nums), 6) if nums else None, "max": max(nums) if nums else None}}
'''},
    "monitor_thresholds": {
        "need": ("monitor", "مراقبة", "alert", "تنبيه", "threshold", "حد"), "purpose": "مراقبة سلسلة قراءات: تنبيه تحذير/حرج بعد عدد قراءات متتالية",
        "io": "{series, warn, crit, min_run} ← {alerts:[{at, level}], max}", "ref": _ref_monitor, "cases": _cases_monitor,
        "code": '''def tool(data):
    alerts = []
    run = 0
    start = None
    for i, x in enumerate(data["series"]):
        lvl = "crit" if x >= data["crit"] else ("warn" if x >= data["warn"] else None)
        if lvl:
            if run == 0:
                start = i
            run += 1
            if run == data.get("min_run", 1):
                alerts.append({"at": start, "level": lvl})
        else:
            run = 0
    return {"alerts": alerts, "max": max(data["series"]) if data["series"] else None}
'''},
    "dedupe_records": {
        "need": ("dedupe", "تكرار", "duplicate", "مكرر", "unique"), "purpose": "إزالة السجلات المكررة حسب مفاتيح",
        "io": "{rows, keys} ← {unique, duplicates}", "ref": _ref_dedupe, "cases": _cases_dedupe,
        "code": '''def tool(data):
    seen = set()
    uniq = []
    dup = 0
    for r in data["rows"]:
        k = tuple(str(r.get(x)) for x in data["keys"])
        if k in seen:
            dup += 1
        else:
            seen.add(k)
            uniq.append(r)
    return {"unique": uniq, "duplicates": dup}
'''},
}


def _norm(x):
    return json.loads(json.dumps(x, sort_keys=True))


class Forge:
    def __init__(s, core):
        s.core = core
        s.st = core.st
        for stmt in SCHEMA.split(";"):
            if stmt.strip():
                s.st.exec(stmt)

    def match(s, need):
        t = (need or "").lower()
        best, bs = None, 0
        for name, r in RECIPES.items():
            sc = sum(1 for w in r["need"] if w in t)
            if sc > bs:
                best, bs = name, sc
        return best

    def test(s, code, recipe, seed=11):
        """كل حالة تنقارن بالمرجع المستقل. يرجع (نسبة النجاح، تفاصيل، ثواني)."""
        rng = random.Random(seed)
        cases = recipe["cases"](rng)
        t0 = time.time()
        ok, out = run_sandboxed(code, cases)
        sec = time.time() - t0
        if not ok:
            return 0.0, [{"err": out}], sec
        det = []
        for case, o in zip(cases, out):
            exp = _norm(recipe["ref"](case))
            det.append({"ok": o.get("ok") and _norm(o["out"]) == exp, "err": o.get("err")})
        return sum(1 for d in det if d["ok"]) / float(len(det)), det, sec

    def build(s, need, author="forge", code=None):
        """من الحاجة للأداة المعتمدة. code = كود بديل (من النموذج اللغوي أو اختبار) يمر بنفس الفحوص."""
        nid = s.st.exec("INSERT INTO tool_needs (ts, text, status) VALUES (?,?,?)", (time.time(), need, "open")).lastrowid
        name = s.match(need)
        if name is None and code is None:
            code, name = s._llm(need)
            if code is None:
                s.st.exec("UPDATE tool_needs SET status='unmet', why=? WHERE id=?", ("ما فيه وصفة مطابقة والنموذج اللغوي غير متاح", nid))
                return {"ok": False, "why": "حاجة غير ملبّاة (ما فيه وصفة ولا نموذج لغوي) — انضافت لقائمة الاكتشاف", "need_id": nid}
        rec = RECIPES.get(name)
        code = code or rec["code"]
        okv, why = validate(code)
        if not okv:
            s.st.exec("UPDATE tool_needs SET status='failed', why=? WHERE id=?", (why, nid))
            return {"ok": False, "why": "الفحص الثابت: " + why}
        if rec is None:
            s.st.exec("UPDATE tool_needs SET status='failed', why=? WHERE id=?", ("ما فيه مرجع مستقل للتحقق", nid))
            return {"ok": False, "why": "كود بدون مرجع مستقل للتحقق ← ما ينعتمد"}
        rate, det, sec = s.test(code, rec)
        ver = (s.st.val("SELECT MAX(version) FROM tools WHERE name=?", (name,), 0) or 0) + 1
        status = "approved" if rate == 1.0 else "rejected"
        doc = "# أداة %s (إصدار %d)\n%s\n\nالمدخلات/المخرجات: `%s`\n\nالاختبارات: %d حالة مقابل مرجع مستقل — نجح %.0f%%\n" % (
            name, ver, rec["purpose"], rec["io"], len(det), 100 * rate)
        s.st.exec("INSERT INTO tools (name, version, ts, purpose, code, spec, status, tests, usefulness, doc, author) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (name, ver, time.time(), rec["purpose"], code, jd({"io": rec["io"], "need": need}), status, jd(det), round(rate, 3), doc, author))
        s.st.exec("UPDATE tool_needs SET status=?, tool=?, why=? WHERE id=?", ("met" if status == "approved" else "failed", name,
                                                                                "اختبارات %.0f%%" % (100 * rate), nid))
        s.st.log("forge", "🔨 أداة «%s» v%d: %s (اختبارات %.0f%%، %.1fث)" % (name, ver, "✅ انعتمدت" if status == "approved" else "❌ انرفضت",
                                                                         100 * rate, sec), agent=author)
        return {"ok": status == "approved", "name": name, "version": ver, "pass_rate": rate, "sec": round(sec, 2), "doc": doc}

    def _llm(s, need):
        r = getattr(s.core, "router", None)
        if r is None or not r.enabled or not r.probe():
            return None, None
        res = r.generate("code", "Write a pure Python function `def tool(data):` (no imports; math and statistics are available) for: %s. "
                                 "Return only code." % need, timeout=180)
        code = res if isinstance(res, str) else None
        return (code, None) if code and validate(code)[0] else (None, None)

    def get(s, name):
        r = s.st.one("SELECT code, version FROM tools WHERE name=? AND status='approved' ORDER BY version DESC LIMIT 1", (name,))
        return r

    def use(s, name, data):
        r = s.get(name)
        if not r:
            return {"ok": False, "why": "الأداة غير موجودة بالمكتبة"}
        ok, out = run_sandboxed(r[0], [data])
        s.st.exec("UPDATE tools SET uses=uses+1 WHERE name=? AND version=?", (name, r[1]))
        if not ok or not out[0].get("ok"):
            return {"ok": False, "why": out if not ok else out[0].get("err")}
        return {"ok": True, "out": out[0]["out"]}

    def library(s):
        return [{"name": r[0], "version": r[1], "purpose": r[2], "usefulness": r[3], "uses": r[4]} for r in s.st.rows(
            "SELECT name, MAX(version), purpose, usefulness, uses FROM tools WHERE status='approved' GROUP BY name ORDER BY name")]

    def needs(s, status=None):
        q = "SELECT id, ts, text, status, tool, why FROM tool_needs" + (" WHERE status=?" if status else "") + " ORDER BY id DESC LIMIT 50"
        return [dict(zip(("id", "ts", "text", "status", "tool", "why"), r)) for r in s.st.rows(q, (status,) if status else ())]

    def need_list(s):
        return jl(jd([]))
