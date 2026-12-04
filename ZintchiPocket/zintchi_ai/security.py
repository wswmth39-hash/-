# -*- coding: utf-8 -*-
"""الأمان: حدود الذكاء وقواعد تعديلها، المحمي اللي ما يلمسه النظام، وبيئة معزولة لتشغيل الكود المولّد."""
import ast
import json
import os
import subprocess
import sys
from types import MappingProxyType

# حدود الذكاء ومعايير الإثبات. التطور الذاتي يقدر يعدّلها، بس بقواعد (LIMIT_RULES):
#  • حدود التنفيذ (صفقات/ساعة، مفتوحة، نسبة الخسارة) تتعدّل داخل نطاق — وفوقها دايمًا حدود حسابك أنت (المبلغ، حد الخسارة اليومي…)
#    اللي ما يلمسها النظام أبدًا.
#  • معايير الإثبات (الدلالة، أقل عدد صفقات…) تتشدد بس — ما يقدر يخففها عشان «يقنع نفسه» باستراتيجية ضعيفة.
#  • real_needs_consent ثابت: الحساب الحقيقي يحتاج موافقتك.
DEFAULT_LIMITS = {
    "ai_max_trades_hour": 0,          # أقصى صفقات من الاستراتيجيات بالساعة لكل حساب (0 = بدون حد — طلبك)
    "ai_max_open": 0,                 # صفقات مفتوحة من الاستراتيجيات لكل حساب (0 = بدون حد)
    "ai_daily_loss_frac": 0.5,        # صفقات الذكاء توقف لو خسارة اليوم وصلت هالنسبة من حد الخسارة اليومي للحساب
    "min_trades_validation": 120,     # أقل عدد صفقات (غير متداخلة) بالاختبار عشان نحكم
    "min_trades_holdout": 60,
    "min_forward_trades": 30,         # أقل صفقات بالاختبار المباشر (على الهواء) قبل ما يسمح بالتنفيذ
    "alpha": 0.05,                    # مستوى الدلالة (يتقسّم على عدد الاستراتيجيات المختبرة — تصحيح Bonferroni)
    "min_folds_positive": 0.75,       # نسبة فترات الاختبار المتحرك اللي لازم تكون رابحة
    "max_drawdown_units": 25.0,       # أقصى تراجع مسموح (بوحدات مبلغ الصفقة)
    "holdout_frac": 0.25,             # آخر 25% من كل بيانات = عينة نهائية محجوزة ما يشوفها البحث
    "ai_max_consec_losses": 0,        # بعد كذا خسارة متتالية لصفقات الذكاء ← توقف ساعة (0 = بدون توقف)
    "real_needs_consent": True,       # الحساب الحقيقي ما يتداول فيه الذكاء إلا بموافقة صاحبه (ثابت)
}
# القاعدة: ("range", أقل، أعلى) أو ("tighten", اتجاه التشديد +1 = يزيد بس / -1 = ينقص بس، الحد) أو ("fixed",)
LIMIT_RULES = {
    "ai_max_trades_hour": ("range", 0, 100000), "ai_max_open": ("range", 0, 100000), "ai_daily_loss_frac": ("range", 0.1, 1.0),
    "ai_max_consec_losses": ("range", 0, 1000),
    "min_trades_validation": ("tighten", +1, 2000), "min_trades_holdout": ("tighten", +1, 1000), "min_forward_trades": ("tighten", +1, 500),
    "alpha": ("tighten", -1, 0.001), "min_folds_positive": ("tighten", +1, 1.0), "max_drawdown_units": ("tighten", -1, 5.0),
    "holdout_frac": ("fixed",), "real_needs_consent": ("fixed",),
}
_LIMITS = dict(DEFAULT_LIMITS)
LIMITS = MappingProxyType(_LIMITS)     # للقراءة — التعديل بس عبر set_limit (بقواعده)


def check_limit(key, value):
    """يرجع (القيمة المسموحة، None) أو (None، سبب الرفض)."""
    if key not in LIMIT_RULES:
        return None, "حد غير معروف"
    rule = LIMIT_RULES[key]
    if rule[0] == "fixed":
        return None, "«%s» ثابت" % key
    try:
        v = type(DEFAULT_LIMITS[key])(value)
    except (TypeError, ValueError):
        return None, "قيمة غلط"
    if rule[0] == "range":
        if not rule[1] <= v <= rule[2]:
            return None, "خارج النطاق %s–%s" % (rule[1], rule[2])
        return v, None
    d, lim = rule[1], rule[2]
    base = DEFAULT_LIMITS[key]
    if (v - base) * d < 0:
        return None, "معيار إثبات: ما ينخفف عن الأصل (%s)" % base
    if (v - lim) * d > 0:
        return None, "تشديد زيادة عن الحد (%s)" % lim
    return v, None


def set_limit(key, value):
    v, why = check_limit(key, value)
    if why:
        return False, why
    _LIMITS[key] = v
    return True, v


def load_limits(d):
    """يطبّق حدود محفوظة (من التطور) — اللي يخالف القواعد يتجاهله."""
    _LIMITS.clear()
    _LIMITS.update(DEFAULT_LIMITS)
    for k, v in (d or {}).items():
        set_limit(k, v)
    return dict(_LIMITS)


# اللي ما يلمسه النظام أبدًا: مفاتيح/توكنات، صلاحيات الحسابات، وحدود حسابك أنت (account.*)، ومحرك الحماية نفسه
PROTECTED_PREFIXES = ("account.", "api.", "token", "security.", "guardian.", "settings.")


def is_protected(key):
    key = str(key)
    return any(key.startswith(p) for p in PROTECTED_PREFIXES) or LIMIT_RULES.get(key.split(".", 1)[-1], ("",))[0] == "fixed"


# ---------- البيئة المعزولة للكود المولّد ----------
BANNED_NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "getattr", "setattr", "delattr", "vars", "input",
                "breakpoint", "help", "exit", "quit", "memoryview", "type", "object", "super", "classmethod", "staticmethod", "property",
                "dir", "id", "hash", "iter", "next", "print", "bytearray", "bytes", "format"}
ALLOWED_NODES = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Assign, ast.AugAssign, ast.For, ast.While, ast.If,
                 ast.Expr, ast.Call, ast.Name, ast.Load, ast.Store, ast.Constant, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare,
                 ast.IfExp, ast.List, ast.Tuple, ast.Subscript, ast.Slice, ast.Attribute, ast.ListComp, ast.comprehension, ast.Break,
                 ast.Continue, ast.Pass, ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.keyword, ast.Dict, ast.GeneratorExp)
if hasattr(ast, "Index"):
    ALLOWED_NODES = ALLOWED_NODES + (ast.Index,)


def validate_code(src, max_len=6000):
    """فحص ثابت قبل التشغيل: بدون import، بدون وصول لملفات أو شبكة، بدون أسماء خطرة أو __خاصة__."""
    if len(src) > max_len:
        return False, "الكود طويل"
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return False, "خطأ صياغة: %s" % e
    fns = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    if not any(f.name == "feature" for f in fns):
        return False, "لازم دالة feature(t, o, h, l, c)"
    for n in ast.walk(tree):
        if not isinstance(n, ALLOWED_NODES):
            return False, "عنصر ممنوع: %s" % type(n).__name__
        if isinstance(n, ast.Name) and (n.id in BANNED_NAMES or n.id.startswith("_")):
            return False, "اسم ممنوع: %s" % n.id
        if isinstance(n, ast.Attribute) and (n.attr.startswith("_") or not (isinstance(n.value, ast.Name) and n.value.id == "math")):
            return False, "وصول ممنوع: .%s" % n.attr
        if isinstance(n, ast.FunctionDef) and (n.decorator_list or n.name.startswith("_")):
            return False, "تعريف ممنوع"
    return True, ""


RUNNER = r'''
import json, math, sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
except Exception:
    pass
def ema(x, n):
    out, e, k = [], None, 2.0 / (n + 1)
    for v in x:
        if v is None:
            out.append(e); continue
        e = v if e is None else e + k * (v - e)
        out.append(e)
    return out
def sma(x, n):
    out, s, q = [], 0.0, []
    for v in x:
        q.append(v); s += v
        if len(q) > n: s -= q.pop(0)
        out.append(s / len(q) if len(q) == n else None)
    return out
def stdev(x, n):
    out = []
    for i in range(len(x)):
        w = x[max(0, i - n + 1):i + 1]
        if len(w) < n: out.append(None); continue
        m = sum(w) / n
        out.append((sum((a - m) ** 2 for a in w) / n) ** 0.5)
    return out
def rsi(x, n=14):
    out, ag, al = [None] * len(x), None, None
    for i in range(1, len(x)):
        d = x[i] - x[i - 1]
        g, l = max(d, 0.0), max(-d, 0.0)
        if ag is None:
            ag, al = g, l
        else:
            ag, al = (ag * (n - 1) + g) / n, (al * (n - 1) + l) / n
        if i >= n:
            out[i] = 100.0 if al == 0 else 100.0 - 100.0 / (1 + ag / al)
    return out
def lag(x, n):
    return [None] * n + x[:-n] if n > 0 else list(x)
SAFE = {k: __builtins__[k] if isinstance(__builtins__, dict) else getattr(__builtins__, k) for k in
        ("abs", "min", "max", "sum", "len", "range", "enumerate", "zip", "float", "int", "round", "list", "dict", "tuple", "bool",
         "sorted", "reversed", "any", "all", "map", "filter", "pow", "divmod", "isinstance", "ValueError", "ZeroDivisionError")}
inp = json.loads(sys.stdin.read())
g = {"__builtins__": SAFE, "math": math, "ema": ema, "sma": sma, "stdev": stdev, "rsi": rsi, "lag": lag}
exec(compile(inp["code"], "<skill>", "exec"), g)
out = []
for case in inp["cases"]:
    try:
        r = g["feature"](case["t"], case["o"], case["h"], case["l"], case["c"])
        out.append([None if (v is None or not isinstance(v, (int, float)) or v != v or v in (float("inf"), float("-inf"))) else float(v) for v in r])
    except Exception as e:
        out.append({"error": "%s: %s" % (type(e).__name__, e)})
sys.stdout.write(json.dumps(out))
'''


def run_sandboxed(code, cases, timeout=20):
    """يشغّل الكود بعملية منفصلة معزولة (بدون مكتبات، بدون ملفات، حد ذاكرة ووقت). يرجع (ok، المخرجات أو الخطأ)."""
    ok, why = validate_code(code)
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
