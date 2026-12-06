# -*- coding: utf-8 -*-
"""🧠 DEEP REASONING ORCHESTRATOR — إعادة بناء التفكير (5.8).

المشكلة اللي شخّصناها: النموذج كان ينسأل مرة وحدة (بدون أدوات ولا تحقق ولا ذاكرة)، والموجّه يختار أصغر نموذج لكل شي.
الحل هنا: 12 مرحلة لكل وحدة **مدخلات ومخرجات صريحة**، ومخرجها يغيّر اللي بعدها فعلًا:

 1 فهم المهمة      ← {type, format, needed[], givens}             يحدد المسارات المسموحة + هل المعلومات ناقصة
 2 استرجاع السياق   ← دروس مثبتة من الذاكرة لنفس النوع               تنحط بتعليمات المسارات
 3 التفكيك         ← خطوات فرعية                                  تنحط ببرومبت كتابة البرنامج
 4 الفرضيات        ← طرق حل مرشحة (مرتبة بتعلّم Thompson لكل نوع)    تحدد أي مسار ينفّذ أول
 5 جمع الأدلة       ← مخرجات أدوات الاستخراج (جداول/علاقات/مصادر/اختبارات)
 6 تعدد المسارات    ← عدد المسارات حسب الصعوبة والميزانية (1-3)
 7 اختيار الخطة     ← أفضل الطرق حسب التعلّم + المتاح
 8 تنفيذ الأدوات    ← تشغيل بايثون معزول / حلّال علاقات / جدولة / اختبارات
 9 تحقق مستقل       ← المنتقد (Critic): يرفض أي نتيجة بدون دليل
10 تصحيح الأخطاء    ← نقد ← مسار جديد / نموذج أقوى (جولة وحدة)
11 القرار النهائي   ← أقوى جواب مدعوم + الثقة + «ناقص» لو الأدلة ما تكفي
12 استخلاص التعلّم   ← مكافأة الطريقة لنوع المهمة + درس من الفشل (يتعتمد بس بعد ما يثبت على مسائل جديدة)

ما نحفظ «تفكير داخلي» للنموذج — نحفظ ملخصات: الأدلة، الفرضيات، القرارات، نتائج الأدوات والتحقق."""
import ast
import itertools
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter

TYPES = ("compute", "logic_order", "table", "code_find_bug", "code_fix", "sources", "consistency", "schedule", "other")
METHODS = {"compute": ["program", "program_alt", "direct"], "logic_order": ["relations", "program", "direct"],
           "table": ["program", "program_alt", "direct"], "code_find_bug": ["spec_tests", "review"], "code_fix": ["fix_tests"],
           "sources": ["source_audit", "direct"], "consistency": ["triples", "program"], "schedule": ["dag", "program"],
           "other": ["direct", "program"]}
SAFE_IMPORTS = {"math", "statistics", "itertools", "fractions", "collections", "re", "csv", "io", "json", "datetime", "decimal", "functools",
                "operator", "heapq", "string"}
BANNED_NAMES = {"open", "exec", "eval", "compile", "__import__", "input", "globals", "locals", "vars", "getattr", "setattr", "delattr",
                "breakpoint", "exit", "quit", "memoryview"}


# ============================== الأدوات (عامة، مو خاصة بمقياس) ==============================
def check_code(src):
    """فحص ثابت قبل التنفيذ: استيرادات آمنة بس، بدون ملفات/شبكة/خصائص مخفية."""
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return False, "صياغة: %s" % e
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name.split(".")[0] for a in n.names] if isinstance(n, ast.Import) else [(n.module or "").split(".")[0]]
            bad = [m for m in mods if m not in SAFE_IMPORTS]
            if bad:
                return False, "استيراد ممنوع: %s" % ",".join(bad)
        if isinstance(n, ast.Name) and n.id in BANNED_NAMES:
            return False, "اسم ممنوع: %s" % n.id
        if isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            return False, "وصول ممنوع: %s" % n.attr
    return True, ""


RUN = r'''
import sys, json, resource
try:
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
except Exception:
    pass
d = json.loads(sys.stdin.read())
g = {"__name__": "__main__", "TASK": d["task"]}
exec(compile(d["code"], "<program>", "exec"), g)
'''


def pyexec(code, task="", timeout=20):
    """ينفّذ برنامج بعملية معزولة (-I -S، حد ذاكرة ووقت). يرجع {ok, out, err}."""
    ok, why = check_code(code)
    if not ok:
        return {"ok": False, "out": "", "err": why}
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
    try:
        p = subprocess.run([sys.executable, "-I", "-S", "-c", RUN], input=json.dumps({"code": code, "task": task}), capture_output=True,
                           text=True, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        return {"ok": False, "out": "", "err": "تجاوز الوقت"}
    return {"ok": p.returncode == 0, "out": p.stdout[-3000:], "err": p.stderr[-800:]}


def answer_line(out):
    m = re.findall(r"ANSWER:\s*(.+)", out or "")
    return m[-1].strip() if m else None


def order_solver(items, rel):
    """rel: [(a, b)] = a قبل b (أطول/أكبر/أسبق). يرجع كل الترتيبات المتسقة (حتى 8 عناصر)."""
    items = list(dict.fromkeys(items))
    if len(items) > 8:
        return []
    out = []
    for p in itertools.permutations(items):
        pos = {x: i for i, x in enumerate(p)}
        if all(a in pos and b in pos and pos[a] < pos[b] for a, b in rel):
            out.append(list(p))
            if len(out) > 50:
                break
    return out


def dag_finish(tasks):
    """tasks: {id: {"d": مدة, "deps": [..]}} ← أقل زمن إنهاء (المسار الحرج). None لو فيه دورة أو اعتماد مفقود."""
    fin, seen = {}, set()

    def f(t):
        if t in fin:
            return fin[t]
        if t in seen or t not in tasks:
            raise ValueError(t)
        seen.add(t)
        fin[t] = max([f(x) for x in tasks[t].get("deps", [])] or [0]) + float(tasks[t]["d"])
        return fin[t]
    try:
        return max(f(t) for t in tasks) if tasks else None
    except (ValueError, RecursionError):
        return None


def triple_conflicts(triples):
    """[(كيان، صفة، قيمة، رقم العبارة)] ← أزواج العبارات اللي نفس الكيان والصفة وقيمة مختلفة."""
    by = {}
    for e, a, v, i in triples:
        by.setdefault((_canon(e), _canon(a)), []).append((str(v).strip(), i))
    out = []
    for k, L in by.items():
        for (v1, i1), (v2, i2) in itertools.combinations(L, 2):
            if v1 != v2 and i1 != i2:
                out.append(tuple(sorted((int(i1), int(i2)))))
    return sorted(set(out))


def _canon(x):
    x = re.sub(r"^(the )?(company|firm|city|town|organization|organisation)\s+", "", str(x).lower().strip())
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"^the ", "", x)).strip()


WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
STOP = set("a an the of to in on at for and or is are was were be by with from as it its this that what which who how many much does do "
           "will would can could if then than after before each every answer number only with otherwise".split())


def words(x):
    """كلمات المحتوى (جذر تقريبي: بدون s/es/ing/ed) — للمقارنة بالصلة بين درس ومسألة."""
    out = set()
    for w in re.findall(r"[a-z]{3,}", str(x).lower()):
        if w in STOP:
            continue
        out.add(re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 5 else w)
    return out


def relevance(a, b):
    """عدد كلمات المحتوى المشتركة (مو نوع المهمة): درس «أيام العمل» ما ينطبق على مسألة «رسوم السحب»."""
    return len(words(a) & words(b))


def applies(lesson, q):
    """الدرس ينطبق لو ≥2 كلمة مشتركة **و** ≥25% من كلمات الدرس نفسه موجودة بالمسألة (كلمات عامة مثل standard/dollars ما تكفي)."""
    w = words(lesson)
    n = len(w & words(q))
    return n >= 2 and n >= 0.25 * max(1, len(w))


def jaccard(a, b):
    A, B = words(a), words(b)
    return len(A & B) / float(max(1, len(A | B)))


def expected_kind(q, fmt):
    """نوع الجواب المطلوب من نص السؤال نفسه (حتمي): weekday / name / number / template / any."""
    f = (fmt or "") + " " + q[-300:]
    if re.search(r"weekday", f, re.I):
        return "weekday"
    if re.search(r"name only|function name", fmt or "", re.I):
        return "name"
    if re.search(r"[A-Z]{3,}, ?NUMBER", fmt or ""):
        return "template"
    if re.search(r"\bnumber\b", fmt or "", re.I):
        return "number"
    return "any"


QTY = re.compile(r"\bhow (many|much|old|long|far)\b|\blength\b|\bprice\b|\bcost\b|\bminutes\b|\bhours\b|\bdays\b|\bpay\b|\breceive\b", re.I)
COUNT = re.compile(r"\bhow many (?!hours|minutes|days|seconds|weeks|years|months|km|kilometers|meters|litres|liters|dollars|kg)\w+", re.I)


def plausibility(q, val):
    """فحوص عامة على قيمة رقمية: كمية/زمن/سعر/عمر ما يكون سالب؛ عدّ أشياء لازم عدد صحيح. يرجع قائمة أسباب الرفض."""
    out = []
    try:
        from fractions import Fraction
        v = Fraction(str(val))
    except (ValueError, ZeroDivisionError):
        return out
    if v < 0 and QTY.search(q) and not re.search(r"\b(change|difference|profit|loss|balance|temperature|net)\b", q, re.I):
        out.append("قيمة سالبة لكمية ما تكون سالبة")
    if COUNT.search(q) and v.denominator != 1:
        out.append("عدّ أشياء لازم يكون عدد صحيح")
    return out


def parse_task(q):
    """تحليل حتمي للنص (عام): كود، جداول CSV، مصادر [S1]، عبارات مرقمة، تعليمات صيغة الجواب."""
    fmt = re.findall(r"(Answer (?:with|as)[^.\n]*\.?|Return [^.\n]*\.?|answer '[^']*')", q)
    defs = re.findall(r"^def (\w+)\(", q, re.M)
    csv_lines = [ln for ln in q.splitlines() if ln.count(",") >= 2 and not ln.strip().startswith(("(", "["))]
    return {"format": " ".join(fmt), "defs": defs, "has_csv": len(csv_lines) >= 5, "sources": re.findall(r"^\[(S\d+)\]", q, re.M),
            "numbered": re.findall(r"^\((\d+)\)", q, re.M), "numbers": re.findall(r"-?\d+(?:\.\d+)?", q)}


# ============================== المنتقد المستقل ==============================
class Critic:
    """ما يشوف تفكير المسار — يشوف المهمة والجواب والأدلة بس، ويحاول يكسره بطرق ثانية. الافتراضي: **رفض** لين يثبت."""

    def __init__(s, orch):
        s.o = orch

    def check(s, task, P, cand, cands):
        reasons, support = [], 0.0
        if cand.get("answer") in (None, ""):
            return {"ok": False, "support": 0.0, "reasons": ["ما فيه جواب"]}
        if cand.get("insufficient"):
            ok = P["missing_confirmed"]
            return {"ok": ok, "support": 0.8 if ok else 0.0, "reasons": ["النقص مؤكد من فحصين مستقلين" if ok else "ادعاء نقص بدون تأكيد"]}
        if P["missing_confirmed"]:
            reasons.append("تنبيه: فحص الفهم يقول المعلومات ناقصة")
            support -= 0.6
        v2 = s.o.cfg.get("verify2")
        if v2:                                                     # نوع الجواب لازم يطابق المطلوب (يوم أسبوع ≠ رقم)
            ek = P.get("expect", "any")
            a = str(cand.get("answer")).strip().lower()
            bad = (ek == "weekday" and not any(d in a for d in WEEKDAYS)) or \
                  (ek in ("number", "template") and not re.search(r"\d", a)) or \
                  (ek == "name" and (re.fullmatch(r"[-\d./ ]+", a) is not None))
            if bad:
                return {"ok": False, "support": -1.0, "reasons": ["نوع الجواب ما يطابق المطلوب (%s)" % ek]}
        # 1) الدليل من أداة (مو كلام النموذج). برنامج كتبه النموذج = دليل إنه **انحسب**، مو إنه **صحيح** (5.9)
        if cand.get("tool_ok"):
            weak = v2 and cand.get("method") in ("program", "program_alt")
            support += 0.2 if weak else 0.35
            reasons.append("ناتج برنامج نُفّذ (يحتاج تأكيد مستقل)" if weak else "ناتج أداة نُفّذت فعلًا")
        if v2 and cand.get("key") is not None:
            chk = s.o.checker_verdict(task, P, cand)
            if chk == "pass":
                support += 0.5
                reasons.append("فاحص مستقل (كُتب من السؤال بس) قبله ورفض القيم القريبة")
            elif chk == "weak":
                support += 0.05
                reasons.append("الفاحص قبله لكنه ما يميّز (قبل قيم ثانية)")
            elif chk == "fail":
                support -= 0.5
                reasons.append("فاحص مستقل رفضه")
            for why in plausibility(task["question"], cand.get("key")):
                support -= 0.8
                reasons.append(why)
        if cand.get("tests_passed"):
            support += 0.6
            reasons.append("نجح بـ %d اختبار كتبها مسار مستقل" % cand["tests_passed"])
        if cand.get("tests_failed"):
            support -= 0.8
            reasons.append("فشل %d اختبار" % cand["tests_failed"])
        # 2) اتفاق مسارات مستقلة
        agree = sum(1 for c in cands if c is not cand and c.get("key") is not None and c.get("key") == cand.get("key"))
        rivals = [c for c in cands if c is not cand and c.get("key") is not None and c.get("key") != cand.get("key")]
        if agree:
            support += 0.3 * min(agree, 2)
            reasons.append("اتفق معه %d مسار مستقل" % agree)
        if any(c.get("tool_ok") for c in rivals):                 # الاختلاف يحسب بس لو المنافس عنده دليل أداة
            support -= 0.3
            reasons.append("مسار مدعوم بأداة يعطي نتيجة ثانية")
        elif rivals and not cand.get("tool_ok"):
            support -= 0.15
            reasons.append("المسارات اختلفت")
        if cand.get("coverage") is not None and cand["coverage"] < 0.75:
            support -= 0.4
            reasons.append("الاستخراج غطّى %.0f%% بس من النص" % (100 * cand["coverage"]))
        # 3) فحوص سلامة عامة
        kind = P["type"]
        if kind in ("compute", "schedule", "table") and cand.get("key") is not None:
            try:
                v = float(str(cand["key"]).split(",")[-1])
                if v != v or abs(v) > 1e12:
                    support -= 1
                    reasons.append("رقم غير منطقي")
            except ValueError:
                pass
        if kind == "logic_order" and cand.get("unique") is False:
            support -= 0.5
            reasons.append("العلاقات المستخرجة ما تحدد ترتيب وحيد")
        if cand.get("quote_fail"):
            support -= 0.5
            reasons.append("قيم مستخرجة ما لها أصل بالنص")
        # 4) إعادة التنفيذ (الحتمية): نفس البرنامج لازم يعطي نفس الجواب
        if cand.get("code") and cand.get("tool_ok"):
            r = pyexec(cand["code"], task["question"])
            if answer_line(r["out"]) != cand.get("raw"):
                support -= 0.5
                reasons.append("إعادة التنفيذ أعطت نتيجة مختلفة")
        return {"ok": support >= 0.3, "support": round(support, 2), "reasons": reasons}


# ============================== المنسّق ==============================
class Orchestrator:
    # 5.9: كل تحسين له مفتاح، عشان نقيسه A/B ونطفيه لو ما ساعد (القيم الافتراضية = اللي ثبتت فايدته بالتقييم)
    CFG = {"verify2": True, "repair2": True, "ask2": True, "learn2": True, "adapt2": True, "skills": True}

    def __init__(s, core, budget_s=420, max_calls=14, cfg=None):
        s.core = core
        s.r = core.router
        s.budget_s, s.max_calls = budget_s, max_calls
        s.cfg = dict(s.CFG, **(cfg or {}))
        s.critic = Critic(s)
        # مهارات مكتسبة من مصنع المهارات: skill_source(q) → [{name, code, doc}] · skill_hook(names, verified) لمراقبة أدائها
        s.skill_source = s.skill_hook = None

    def _skills(s, S, q):
        """المهارات المكتسبة ذات الصلة بالسؤال (مرة وحدة لكل حل). ترجع (نص للتعليمات، كود يسبق البرنامج)."""
        if not s.cfg.get("skills") or s.skill_source is None:
            return "", ""
        if "_skills" not in S:
            try:
                S["_skills"] = [k for k in (s.skill_source(q) or []) if k.get("name") and k.get("code")][:4]
            except Exception:                                       # noqa: BLE001 — مكتبة المهارات ما توقف الحل
                S["_skills"] = []
        ks = S["_skills"]
        if not ks:
            return "", ""
        doc = "".join("- %s: %s\n" % (k.get("sig") or k["name"], (k.get("doc") or "")[:200]) for k in ks)
        return ("Helper functions are ALREADY defined in the program (call them, do not redefine or import them):\n%s" % doc,
                "\n\n".join(k["code"] for k in ks) + "\n\n")

    def _note_skill_use(s, S, code):
        for k in S.get("_skills") or []:
            if code and re.search(r"\b%s\s*\(" % re.escape(k["name"]), code):
                S.setdefault("skills_used", [])
                if k["name"] not in S["skills_used"]:
                    S["skills_used"].append(k["name"])

    # ---------- 9) فاحص مستقل (5.9) ----------
    def checker_verdict(s, task, P, cand):
        """فاحص يكتبه النموذج من **السؤال بس** (ما يشوف أي جواب ولا كود): check(answer) → True/False.
        يُقبل الدليل بس لو الفاحص يقبل المرشح **ويرفض** قيم قريبة منه (فاحص يقبل كل شي ما يثبت شي).
        يرجع pass / weak / fail / None (ما قدر يبني فاحص)."""
        if P["type"] not in ("compute", "table", "schedule", "other") or P.get("expect") not in ("number", "template", "weekday", "any"):
            return None
        S = P.get("_S")
        if "_checker" not in P:
            P["_checker"] = s.build_checker(S, task["question"], P) if S is not None else None
        code = P["_checker"]
        if not code:
            return None
        cache = P.setdefault("_verdicts", {})
        k = str(cand.get("key"))
        if k in cache:
            return cache[k]
        a = str(cand.get("answer"))
        alts = s._perturb(a, P)
        r = pyexec(code + "\nimport json as _j\nprint('CHECK:' + _j.dumps([bool(check(x)) for x in %r]))\n" % ([a] + alts), task["question"])
        m = re.findall(r"CHECK:(\[.*\])", r["out"])
        if not r["ok"] or not m:
            cache[k] = None
            return None
        res = json.loads(m[-1])
        v = "fail" if not res[0] else ("pass" if alts and not any(res[1:]) else "weak")
        cache[k] = v
        S["tools"].append("checker")
        return v

    @staticmethod
    def _perturb(a, P):
        n = re.findall(r"-?\d+(?:\.\d+)?(?:/\d+)?", a)
        if P.get("expect") == "weekday":
            low = a.lower()
            return [d.capitalize() for d in WEEKDAYS if d not in low][:3]
        if not n:
            return []
        from fractions import Fraction
        try:
            v = Fraction(n[-1])
        except (ValueError, ZeroDivisionError):
            return []
        out = []
        for w in (v + 1, v - 1, v * Fraction(11, 10) + 1, -v - 2):
            s_ = str(int(w)) if w.denominator == 1 else str(float(w))
            out.append(a[: a.rfind(n[-1])] + s_ + a[a.rfind(n[-1]) + len(n[-1]):])
        return out

    def build_checker(s, S, q, P):
        lessons = P.get("_lessons") or []
        prompt = ("%sWrite a Python function check(answer) for the task below. `answer` is a string, the proposed final answer in the required "
                  "format. check must return True only if the answer is correct, otherwise False.\n"
                  "- Do not trust the answer: independently recompute the required quantity from the task (or simulate the described process "
                  "step by step) and compare. Use fractions.Fraction for exact arithmetic and allow tiny rounding differences.\n"
                  "- The full task text is in a string variable TASK if you need to parse a table; otherwise write the given numbers directly.\n"
                  "- Standard library only. Define only check (and helpers); do not call it.\n\nTASK:\n%s\n\nReturn only the code in a ```python block.") % (
            s._lesson_txt(lessons), q)
        model = s.pick("verify", 2)
        out = s.llm(S, "verify", prompt, max_tokens=700, difficulty=2, model=model)
        code = _code(out)
        if not code or "def check" not in code:
            return None
        ok, _ = check_code(code)
        if not ok:
            return None
        r = pyexec(code + "\ncheck('0')\n", q)                   # يتحمّل مدخل عادي بدون ما يطيح؟
        if not r["ok"] and not S["stopped"]:
            out = s.llm(S, "verify", "%s\n\nCalling check('0') failed: %s\nReturn the corrected code in a ```python block." % (code, r["err"][-400:]),
                        max_tokens=700, difficulty=2, model=model)
            code = _code(out) or code
            if not pyexec(code + "\ncheck('0')\n", q)["ok"]:
                return None
        return code

    # ---------- النماذج ----------
    def models(s):
        return [m["name"] for m in s.r.probe()]

    def pick(s, role, difficulty=1):
        """اختيار نموذج المرحلة من **جودة مقاسة** (kv model_quality من المعايرة) — مو أصغر/أكبر تلقائيًا."""
        m, why = s._pick(role, difficulty)
        if m:
            note = getattr(s.core.router, "note_pick", None)
            if callable(note):
                try:
                    note("reason:" + role, m, why)
                except Exception:                                  # noqa: BLE001 — المراقبة ما تأثر على الاختيار
                    pass
        return m

    def _pick(s, role, difficulty=1):
        ms = s.models()
        if not ms:
            return None, ""
        if s._force:
            return (s._force if role != "review" else s._review or s._force), "نموذج مفروض (معايرة/مقياس)"
        Q = s.core.st.kv_get("model_quality", {}) or {}
        q = Q.get(role) or {}
        if q:
            ok = [m for m in ms if m in q and q[m].get("n", 99) >= 3]              # قياس من ≥3 مسائل بس (مو نتيجة وحدة)
            if ok:
                best = max(q[m]["acc"] for m in ok)
                good = [m for m in ok if q[m]["acc"] >= best - 0.05]                 # الأسرع بين الأفضل (ضمن 5 نقاط)
                m = min(good, key=lambda m: q[m].get("sec", 1e9))
                return m, "دقة مقاسة %.0f%% على %d مسألة — الأسرع بين الأدق" % (100 * q[m]["acc"], q[m].get("n", 0))
        size = {m: float(re.findall(r"(\d+(?:\.\d+)?)b", m)[0]) if re.findall(r"(\d+(?:\.\d+)?)b", m) else 4 for m in ms}
        target = {"format": 1, "understand": 3, "extract": 3, "program": 3, "direct": 5, "review": 9}.get(role, 3) + (2 if difficulty > 1 else 0)
        fits = [m for m in ms if size[m] <= target] or [min(ms, key=size.get)]
        return max(fits, key=size.get), "بدون قياس كافٍ: الأكبر ضمن حد المرحلة (%sB)" % target

    def llm(s, S, role, prompt, system="", js=False, max_tokens=700, temperature=0.2, think=False, difficulty=1, model=None):
        if S["calls"] >= s.max_calls or time.time() - S["t0"] > s.budget_s:
            S["stopped"] = "الميزانية خلصت (حد استدعاءات/وقت) ← نوقف بدل ما نكمل بدون أدلة"
            return None
        model = model or s.pick(role, difficulty)
        if s.cfg.get("adapt2") and role in s.LONG_ROLES:            # 5.9: حد الإخراج للكود كان 700 ← 12% من البرامج انقطعت بنصها
            max_tokens = max(max_tokens, 1600)
        out, meta = s.r.call(model, prompt, system, js, max_tokens, temperature, think, seed=S["calls"] + 1)
        S["calls"] += 1
        S["tokens"] += meta["tokens"]
        S["models"][model] = S["models"].get(model, 0) + 1
        S.setdefault("roles", {}).setdefault(role, {"model": model, "sec": 0.0})["sec"] += meta.get("ms", 0) / 1000.0
        if meta.get("truncated"):
            S["truncated"] = S.get("truncated", 0) + 1
            if s.cfg.get("adapt2") and max_tokens < 3000 and S["calls"] < s.max_calls and time.time() - S["t0"] < s.budget_s:
                return s.llm(S, role, prompt, system, js, min(3000, max_tokens * 2), temperature, think, difficulty, model)   # تمديد مرة وحدة
        return out

    LONG_ROLES = ("program", "verify", "direct", "review")

    def rank(s, typ):
        """ترتيب الطرق: لو فيه ≥3 نتائج متحقق منها لطريقة ← متوسط نجاحها (تعلّم يغيّر السلوك)؛ وإلا الترتيب الافتراضي."""
        A = s.core.st.kv_get("meta_methods", {}) or {}
        base = METHODS[typ]

        def sc(i_m):
            i, m = i_m
            a, b = A.get("reason:%s|%s" % (typ, m), (1.0, 1.0))
            n = a + b - 2
            return (a / (a + b) if n >= 3 else 0.5) - 0.01 * i
        return [m for i, m in sorted(enumerate(base), key=lambda im: -sc(im))]

    def step(s, S, n, name, summary):
        S["steps"].append({"n": n, "stage": name, "summary": str(summary)[:400], "t": round(time.time() - S["t0"], 1)})

    # ---------- الحل ----------
    def solver(s, force_model=None, review_model=None):
        s._force, s._review = force_model, review_model

        def solve(t):
            return s.solve(t)
        solve.feedback = s.feedback
        return solve

    _force = _review = None

    def solve(s, task):
        q = task["question"]
        S = {"t0": time.time(), "calls": 0, "tokens": 0, "models": {}, "steps": [], "tools": [], "stopped": None}
        # 1) فهم المهمة
        P = s.understand(S, q)
        s.step(S, 1, "فهم المهمة", "النوع %s · الصيغة «%s» · معطيات ناقصة: %s" % (P["type"], P["fmt"][:60], P["missing"] or "لا"))
        # 2) استرجاع السياق
        s._S_now = S
        lessons = s.lessons(P["type"], q)
        P["_S"], P["_lessons"] = S, lessons
        s.step(S, 2, "استرجاع السياق", ("%d درس مثبت له صلة بالمسألة" if s.cfg.get("learn2") else "%d درس مثبت لنفس النوع") % len(lessons))
        # 3) التفكيك
        sub = s.decompose(S, q, P) if P["type"] in ("compute", "table", "other") else []
        s.step(S, 3, "التفكيك", " ← ".join(sub)[:300] or "ما يحتاج (الأداة تفكّك بنفسها)")
        # 4) الفرضيات (طرق مرشحة مرتبة بالتعلّم)
        ranked = s.rank(P["type"])
        s.step(S, 4, "الفرضيات", "طرق مرشحة: %s" % " > ".join(ranked))
        # 6) عدد المسارات حسب الصعوبة
        k = 1 if P["difficulty"] == 1 else 2
        if P["type"] in ("code_fix",):
            k = 1
        s.step(S, 6, "تعدد المسارات", "%d مسار (الصعوبة %d)" % (k, P["difficulty"]))
        # 7) اختيار الخطة
        plan = ranked[:k]
        s.step(S, 7, "اختيار الخطة", " + ".join(plan))
        cands = []
        if P["missing_confirmed"]:
            cands.append({"method": "missing", "answer": "INSUFFICIENT: " + ", ".join(P["missing"]), "insufficient": True, "key": "insufficient"})
        # 5 + 8) جمع الأدلة وتنفيذ الأدوات
        for m in plan:
            c = s.run_method(S, m, q, P, lessons, sub)
            cands.append(c)
            s.step(S, 8, "تنفيذ: %s" % m, "النتيجة: %s · أدلة: %s" % (str(c.get("key"))[:80], c.get("evidence", "")[:160]))
        # 9) التحقق المستقل
        V = [s.critic.check(task, P, c, cands) for c in cands]
        s.step(S, 9, "تحقق مستقل", " | ".join("%s: %s (%s)" % (c["method"], "✓" if v["ok"] else "✗", "؛ ".join(v["reasons"])[:120]) for c, v in zip(cands, V)))
        # 10) تصحيح الأخطاء: لو ولا مرشح انقبل ← طرق باقية / نموذج أقوى
        if not any(v["ok"] for v in V) and not S["stopped"]:
            rest = [m for m in ranked if m not in plan][:1] or plan[:1]
            if s.cfg.get("verify2"):                               # جولتين كحد أقصى، والثانية بس لو الأولى انرفضت وفيه ميزانية
                rest = ([m for m in ranked if m not in plan] + [m for m in ranked if m in plan])[:2]
            for m in rest:
                if any(v["ok"] for v in V) or S["stopped"]:
                    break
                c = s.run_method(S, m, q, P, lessons, sub, critique="; ".join(r for v in V for r in v["reasons"])[:400], difficulty=2)
                cands.append(c)
                V.append(s.critic.check(task, P, c, cands))
                s.step(S, 10, "تصحيح", "%s بنموذج أقوى ← %s (%s)" % (m, str(c.get("key"))[:60], "مقبول" if V[-1]["ok"] else "مرفوض"))
        # 11) القرار النهائي
        best = max(range(len(cands)), key=lambda i: (V[i]["ok"], V[i]["support"])) if cands else None
        final = cands[best] if best is not None else {"answer": None, "method": "none"}
        verified = bool(best is not None and V[best]["ok"])
        ans = s.format(S, q, P, final)
        s.step(S, 11, "القرار النهائي", "%s · الطريقة %s · %s" % (str(ans)[:120], final.get("method"), "متحقق منه" if verified else "غير متحقق (ثقة منخفضة)"))
        # 12) استخلاص التعلّم (الحقيقة غير معروفة هنا ← المكافأة من حكم المنتقد؛ التغذية الراجعة الحقيقية بـ feedback)
        if hasattr(s.core, "brain"):
            for c, v in zip(cands, V):
                if c["method"] in METHODS[P["type"]]:
                    s.core.brain.reward("reason:" + P["type"], c["method"], v["ok"])
        s._last = {"type": P["type"], "methods": [c["method"] for c in cands], "verified": verified, "lessons": [x["id"] for x in lessons],
                   "roles": {r: d for r, d in S.get("roles", {}).items() if r != "format"}}
        s.step(S, 12, "استخلاص التعلّم", "كافأت الطرق حسب التحقق · دروس مستخدمة %d" % len(lessons))
        if S["stopped"]:
            s.step(S, 0, "توقف", S["stopped"])
        s._record(task, P, cands, V, ans, verified, S)
        if S.get("skills_used") and s.skill_hook is not None:
            try:
                s.skill_hook(list(S["skills_used"]), bool(verified))
            except Exception:                                       # noqa: BLE001
                pass
        return {"answer": ans, "model": ", ".join("%s×%d" % kv for kv in S["models"].items()), "tools": S["tools"], "steps": S["steps"],
                "llm_calls": S["calls"], "tokens": S["tokens"], "verified": verified, "skills_used": list(S.get("skills_used") or [])}

    def _record(s, task, P, cands, V, ans, verified, S):
        """سجل حقيقي لآخر 20 حل (لمركز التحكم): الفرضيات (المرشحين)، أدلتهم، حكم التحقق، القرار، والتكلفة. مسائل الفحص الداخلي (probe) ما تنعرض."""
        if str(task.get("id", "")).startswith("probe-"):
            return
        try:
            rec = {"ts": time.time(), "id": str(task.get("id"))[:40], "q": task["question"][:220], "type": P["type"], "expect": P.get("expect"),
                   "missing": P.get("missing") or [], "answer": str(ans)[:160], "verified": verified,
                   "cands": [{"method": c.get("method"), "key": str(c.get("key"))[:40], "evidence": str(c.get("evidence", ""))[:140],
                              "ok": v["ok"], "support": v["support"], "why": "؛ ".join(v["reasons"])[:220]} for c, v in zip(cands, V)],
                   "calls": S["calls"], "tokens": S["tokens"], "sec": round(time.time() - S["t0"], 1), "stopped": S["stopped"],
                   "truncated": S.get("truncated", 0),
                   "models": dict(S["models"]), "tools": sorted(set(S["tools"]))}
            R = s.core.st.kv_get("reason_recent", []) or []
            R.append(rec)
            s.core.st.kv_set("reason_recent", R[-20:])
        except Exception:                                          # noqa: BLE001 — السجل ما يأثر على الحل
            pass

    # ---------- 1) الفهم ----------
    def understand(s, S, q):
        T = parse_task(q)
        guess = ("code_fix" if T["defs"] and re.search(r"\b(fix|correct)", q, re.I) else
                 "code_find_bug" if len(T["defs"]) >= 2 else
                 "sources" if len(T["sources"]) >= 2 else
                 "consistency" if len(T["numbered"]) >= 3 and re.search(r"contradict|inconsisten", q, re.I) else
                 "table" if T["has_csv"] else None)
        out = s.llm(S, "understand", (
            "Classify the task and list what is needed to answer it.\nTypes: compute (numeric word problem), logic_order (ordering/ranking from "
            "relations), table (analyse tabular data), code_find_bug, code_fix, sources (decide a fact from several sources), consistency (find "
            "contradicting statements), schedule (tasks with durations and dependencies), other.\n"
            'Return JSON {"type": "...", "needed": [{"item": "short name of a quantity/fact required", "given": true|false, "quote": "exact text '
            'from the task that gives it, or empty"}], "hard": true|false}\n\nTASK:\n%s') % q, js=True, max_tokens=400)
        out = out if isinstance(out, dict) else {}
        typ = guess or (out.get("type") if out.get("type") in TYPES else None)
        if typ is None:
            typ = "schedule" if re.search(r"depend|after (?:task|[A-Z]\b)|days", q) and re.search(r"minimum", q, re.I) else \
                "logic_order" if re.search(r"(taller|older|faster|heavier|shorter) than", q) else "compute" if T["numbers"] else "other"
        needed = out.get("needed") if isinstance(out.get("needed"), list) else []
        missing = []
        for n in needed[:8]:
            if not isinstance(n, dict):
                continue
            quote = str(n.get("quote") or "")
            nums_in = re.findall(r"\d+", quote)
            grounded = bool(quote) and (quote.lower() in q.lower() or (nums_in and all(x in q for x in nums_in)))
            if not n.get("given") or not grounded:
                missing.append(str(n.get("item"))[:60])
        confirmed = False
        offers = re.search(r"insufficient|not enough information|cannot be determined", q, re.I)
        if s.cfg.get("ask2") and offers and typ in ("compute", "other", "table", "schedule"):
            # 5.9: السؤال نفسه يعرض خيار «ناقص» ← نفحص دائمًا (مو بس لو الفهم الأول لاحظ)، والنقص يتأكد بفحصين مستقلين يتفقون
            c1 = None if missing else s.llm(S, "understand", (
                'List every quantity needed to compute the answer, and for each say whether its value is explicitly stated in the question. '
                'Return JSON {"needed": [{"item": "...", "stated": true|false}]}\n\nQUESTION:\n%s') % q, js=True, max_tokens=300, difficulty=2)
            gaps = list(missing) or [str(n.get("item"))[:60] for n in (c1.get("needed") or [] if isinstance(c1, dict) else [])
                                     if isinstance(n, dict) and n.get("stated") is False]
            if gaps:
                c2 = s.llm(S, "verify", (
                    'Can the question below be answered exactly using ONLY numbers stated in it (no assumed values)? Return JSON '
                    '{"answerable": true|false, "missing": "what is missing or empty"}\n\nQUESTION:\n%s') % q, js=True, max_tokens=150, difficulty=2)
                confirmed = isinstance(c2, dict) and c2.get("answerable") is False and bool(c2.get("missing"))
                if confirmed:
                    missing = [str(c2.get("missing"))[:60]]
        elif missing and typ in ("compute", "other", "table") and "insufficient" in q.lower():
            chk = s.llm(S, "understand", (
                'Can the question below be answered exactly using ONLY numbers stated in it? Return JSON {"answerable": true|false, '
                '"missing": "what is missing or empty"}\n\nQUESTION:\n%s') % q, js=True, max_tokens=150, difficulty=2)
            confirmed = isinstance(chk, dict) and chk.get("answerable") is False and bool(chk.get("missing"))
            if confirmed:
                missing = [str(chk.get("missing"))[:60]]
        diff = 2 if (out.get("hard") or len(q) > 700 or typ in ("logic_order", "consistency", "code_find_bug")) else 1
        return {"type": typ, "fmt": T["format"], "parse": T, "missing": missing if confirmed else [], "missing_confirmed": confirmed,
                "difficulty": diff, "expect": expected_kind(q, T["format"])}

    # ---------- 2) الدروس ----------
    def lessons(s, typ, q):
        if not hasattr(s.core, "mem2"):
            return []
        rows = s.core.st.rows("SELECT id, title, body, tags FROM knowledge WHERE layer='procedural' AND status='active' AND tags LIKE ? "
                              "AND tags LIKE '%\"lesson:proven\"%' ORDER BY id DESC LIMIT 20", ('%%"rtype:%s"%%' % typ,))
        hits = {h["id"] for h in s.core.mem2.recall(q, k=8, layer="procedural")}
        out = [{"id": r[0], "text": r[1], "why": r[2]} for r in rows]
        if s.cfg.get("learn2"):                                    # 5.9: بس الدروس اللي لها صلة فعلية بنص المسألة (مو كل دروس النوع)
            out = sorted([x for x in out if applies(x["text"], q)], key=lambda x: (-relevance(x["text"], q), x["id"] not in hits))[:3]
            return [x for x in out if s._lesson_fits(x, q)]
        return sorted(out, key=lambda x: x["id"] not in hits)[:3]

    def _src_question(s, kid):
        tags = s.core.st.val("SELECT tags FROM knowledge WHERE id=?", (kid,)) or ""
        src = re.findall(r'"src:([^"]+)"', tags)
        FB = {f["id"]: f["question"] for f in (s.core.st.kv_get("reason_feedback", []) or [])}
        return FB.get(src[0]) if src else None

    def _lesson_fits(s, x, q):
        """5.9: الكلمات المشتركة ترشّح بس. ينطبق لو المسألة تشبه مسألة مصدر الدرس بوضوح، وإلا نسأل النموذج: هل القاعدة تنطبق هنا؟"""
        src = s._src_question(x["id"])
        if src and jaccard(src, q) >= 0.5:
            return True
        S = getattr(s, "_S_now", None)
        if S is None:
            return False
        out = s.llm(S, "understand", 'Rule: %s\n\nTask: %s\n\nIs this rule about the same thing the task asks about, so it must be used to '
                                      'solve the task? Return JSON {"applies": true|false}' % (x["text"], q[:1500]), js=True, max_tokens=40)
        return isinstance(out, dict) and out.get("applies") is True

    # ---------- 3) التفكيك ----------
    def decompose(s, S, q, P):
        out = s.llm(S, "understand", 'Break the problem into 2-5 short steps describing WHAT to compute (do not calculate any numbers). Return JSON {"steps": ["..."]}\n\nPROBLEM:\n%s' % q,
                    js=True, max_tokens=250)
        st = out.get("steps") if isinstance(out, dict) else None
        return [str(x)[:120] for x in st[:5]] if isinstance(st, list) else []

    # ---------- 5/8) الطرق ----------
    def run_method(s, S, m, q, P, lessons, sub, critique="", difficulty=1):
        fn = getattr(s, "m_" + m, None)
        c = {"method": m, "answer": None, "key": None}
        if fn is None:
            return c
        try:
            c.update(fn(S, q, P, lessons, sub, critique, difficulty) or {})
        except Exception as e:                                  # noqa: BLE001 — مسار يطيح = مرشح فاضي (المنتقد يرفضه)
            c["evidence"] = "خطأ: %s" % type(e).__name__
        return c

    def _lesson_txt(s, lessons):
        return ("Proven lessons from past mistakes on similar tasks:\n- " + "\n- ".join(l["text"] for l in lessons) + "\n\n") if lessons else ""

    def m_program(self, S, q, P, lessons, sub, critique="", difficulty=1, temperature=0.2):
        if self.cfg.get("repair2"):
            return self._program2(S, q, P, lessons, sub, critique, difficulty, temperature)
        prompt = ("%sWrite a short Python 3 program that solves the task below.\n- The full task text is available in a string variable TASK; "
                  "parse tables or lists from TASK instead of retyping them.\n- Use exact arithmetic (fractions.Fraction) when division is involved.\n"
                  "- Print the final result on the last line exactly as: ANSWER: <result>\n- Standard library only, no input().\n%s%s\nTASK:\n%s\n\n"
                  "Return only the code in a ```python block.") % (
            self._lesson_txt(lessons), ("Plan: " + " -> ".join(sub) + "\n") if sub else "",
            ("A previous attempt was rejected: %s\n" % critique) if critique else "", q)
        sk_doc, sk_code = self._skills(S, q)
        out = self.llm(S, "program", sk_doc + prompt, max_tokens=700, temperature=temperature, difficulty=difficulty)
        code = _code(out)
        if not code:
            return {"evidence": "ما طلع كود"}
        r = pyexec(sk_code + code, q)
        self._note_skill_use(S, code)
        S["tools"].append("python")
        if (not r["ok"] or answer_line(r["out"]) is None) and not S["stopped"]:     # تصحيح ذاتي مرة وحدة من الخطأ الحقيقي
            err = r["err"][-500:] if not r["ok"] else "it printed no line starting with 'ANSWER:'. Output was:\n" + r["out"][-300:]
            out = self.llm(S, "program", "%s\n\nThis program failed: %s\nReturn the corrected program in a ```python block." % (code, err),
                           max_tokens=700, difficulty=difficulty)
            code = _code(out) or code
            r = pyexec(sk_code + code, q)
            self._note_skill_use(S, code)
        raw = answer_line(r["out"])
        return {"answer": raw, "raw": raw, "key": _key(raw), "code": code, "tool_ok": r["ok"] and raw is not None,
                "evidence": "تنفيذ بايثون: %s" % ("نجح" if r["ok"] else r["err"][-120:])}

    def _program2(self, S, q, P, lessons, sub, critique, difficulty, temperature):
        """5.9: (1) الأرقام القصيرة تنكتب متغيرات مباشرة — تحليل TASK بس للجداول/القوائم الطويلة (كان أكثر سبب لانهيار البرامج).
        (2) حتى جولتين إصلاح من الخطأ الحقيقي (traceback / ما طبع ANSWER / ما طلع كود)."""
        data = P["parse"].get("has_csv") or len(q) > 700
        expect = {"weekday": "a weekday name", "name": "a name", "number": "a number", "template": "the required format"}.get(P.get("expect"), "the answer")
        prompt = ("%sWrite a short Python 3 program that solves the task below.\n"
                  "%s"
                  "- Use fractions.Fraction for exact arithmetic when division is involved.\n"
                  "- The last line printed must be exactly: ANSWER: <result>, where <result> is %s.\n"
                  "- Standard library only, no input().\n%s%s\nTASK:\n%s\n\nReturn only the code in a ```python block.") % (
            self._lesson_txt(lessons),
            ("- The task text is in a string variable TASK. Parse the table/list rows from TASK line by line (skip the header and blank lines, "
             "strip spaces) instead of retyping them.\n") if data else
            "- Write the numbers given in the task directly as Python variables, one per line with a comment saying what each is.\n",
            expect, ("Plan: " + " -> ".join(sub) + "\n") if sub else "", ("A previous attempt was rejected: %s\n" % critique) if critique else "", q)
        sk_doc, sk_code = self._skills(S, q)
        if sk_doc:
            prompt = sk_doc + prompt
        out = self.llm(S, "program", prompt, max_tokens=800, temperature=temperature, difficulty=difficulty)
        code = _code(out)
        r = {"ok": False, "out": "", "err": "no code"}
        for attempt in range(3):
            if code:
                r = pyexec(sk_code + code, q)
                self._note_skill_use(S, code)
                S["tools"].append("python")
                if r["ok"] and answer_line(r["out"]) is not None:
                    break
            if attempt == 2 or S["stopped"]:
                break
            if not code:
                out = self.llm(S, "program", prompt + "\nReturn ONLY a ```python code block.", max_tokens=800, temperature=0.5, difficulty=difficulty)
            else:
                err = r["err"][-600:] if not r["ok"] else "it printed no line starting with 'ANSWER:'. Output was:\n" + r["out"][-300:]
                out = self.llm(S, "program", "This program failed: %s\n\n%sProgram:\n```python\n%s\n```\n\nTASK it must solve:\n%s\n\nReturn the "
                                             "corrected full program in a ```python block." % (err, sk_doc, code, q if not data else q[:1500]),
                               max_tokens=800, difficulty=difficulty)
            code = _code(out) or code
        raw = answer_line(r["out"])
        return {"answer": raw, "raw": raw, "key": _key(raw), "code": code, "tool_ok": r["ok"] and raw is not None,
                "evidence": "تنفيذ بايثون: %s" % ("نجح" if r["ok"] and raw is not None else (r["err"] or "ما طبع ANSWER")[-120:])}

    def m_program_alt(self, S, q, P, lessons, sub, critique="", difficulty=1):
        """مسار مستقل: بدون خطة التفكيك، حرارة أعلى، وتلميح يجبر على نهج مختلف."""
        return self.m_program(S, q, P, lessons, (), critique or "Solve it step by step with explicit intermediate variables.", difficulty,
                              temperature=0.7)

    def m_direct(self, S, q, P, lessons, sub, critique="", difficulty=1):
        out = self.llm(S, "direct", "%s%s\n\n%sThink briefly, then give the final answer on the last line as: ANSWER: <answer>" % (
            self._lesson_txt(lessons), q, ("Note: a previous answer was rejected because: %s\n" % critique) if critique else ""),
            max_tokens=900, difficulty=difficulty)
        raw = answer_line(out) or (out.strip().splitlines()[-1] if isinstance(out, str) and out.strip() else None)
        return {"answer": raw, "raw": raw, "key": _key(raw), "evidence": "إجابة النموذج مباشرة (بدون أداة)"}

    def m_relations(self, S, q, P, lessons, sub, critique="", difficulty=1):
        out = self.llm(S, "extract", ('Extract every comparison from the text as ordered pairs. Use "A > B" meaning A has MORE of the property than B '
                                      '(e.g. taller, older). "X is shorter than Y" means Y > X. Return JSON {"items": [names], "pairs": [["A", "B"], ...], '
                                      '"question_rank": k} where k is the 1-based rank asked (1 = most).\n\nTEXT:\n%s') % q,
                       js=True, max_tokens=400, difficulty=difficulty)
        if not isinstance(out, dict):
            return {"evidence": "الاستخراج فشل"}
        pairs = [(str(a), str(b)) for a, b in (x for x in out.get("pairs", []) if isinstance(x, list) and len(x) == 2)]
        names = set(re.findall(r"\b[A-Z][a-z]+\b", q))
        quote_fail = any(a not in names or b not in names for a, b in pairs)
        # تحقق ضد النص (عام): الاسمين لازم بنفس الجملة، والاتجاه من ترتيبهم + نوع صيغة المقارنة (أكثر/أقل)
        LESS = r"\b(shorter|younger|slower|lighter|smaller|less|lower|fewer|weaker|cheaper|poorer|later)\b"
        sents = re.split(r"(?<=[.!?\n])\s*", q)
        checked = []
        for a, b in pairs:
            ok = False
            for sn in sents:
                ia, ib = sn.find(a), sn.find(b)
                if ia < 0 or ib < 0 or " than " not in sn:
                    continue
                first_more = (ia < ib) != bool(re.search(LESS, sn))
                ok = first_more
                break
            if ok:
                checked.append((a, b))
            else:                                                   # الاتجاه معكوس بالاستخراج ← نصححه من النص
                for sn in sents:
                    if a in sn and b in sn and " than " in sn:
                        checked.append((b, a))
                        break
        items = list(dict.fromkeys([x for p in checked for x in p]))
        orders = order_solver(items, checked)
        S["tools"].append("order_solver")
        k = out.get("question_rank")
        mk = re.search(r"(\d)(?:st|nd|rd|th) (?:tallest|oldest|fastest|heaviest)", q)
        k = int(mk.group(1)) if mk else k
        if not orders or not isinstance(k, int) or not 1 <= k <= len(items):
            return {"evidence": "%d علاقة متحقق منها من %d، ترتيبات %d" % (len(checked), len(pairs), len(orders)), "quote_fail": quote_fail}
        vals = {o[k - 1] for o in orders}
        raw = orders[0][k - 1]
        return {"answer": raw, "raw": raw, "key": _key(raw), "tool_ok": len(vals) == 1, "unique": len(vals) == 1, "quote_fail": quote_fail,
                "evidence": "حلّال الترتيب: %d علاقة متحقق منها بالنص، %d ترتيب متسق، الموقع %d = %s" % (len(checked), len(orders), k, "/".join(sorted(vals)))}

    def m_dag(self, S, q, P, lessons, sub, critique="", difficulty=1):
        out = self.llm(S, "extract", ('Extract the tasks. Return JSON {"tasks": {"ID": {"d": duration_number, "deps": ["ID", ...]}}}. '
                                      'Use [] when a task depends on nothing.\n\nTEXT:\n%s') % q, js=True, max_tokens=500, difficulty=difficulty)
        T = (out or {}).get("tasks") if isinstance(out, dict) else None
        if not isinstance(T, dict) or not T:
            return {"evidence": "الاستخراج فشل"}
        # تحقق ضد النص (عام): سطر المهمة لازم يحتوي مدتها، واعتمادياتها لازم تكون مهام مذكورة بنفس السطر
        bad = 0
        ids = set(map(str, T))
        for tid, v in T.items():
            line = next((ln for ln in q.splitlines() if re.match(r"^\s*%s\b" % re.escape(str(tid)), ln)), None)
            if not line:
                continue
            nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", line)]
            ment = [x for x in re.findall(r"\b\w+\b", line.split(":", 1)[-1]) if x in ids and x != str(tid)]
            try:
                d_ok = float(v.get("d", -1)) in nums
            except (TypeError, ValueError):
                d_ok = False
            if not d_ok and nums:
                v["d"], bad = nums[0], bad + 1
            if sorted(map(str, v.get("deps") or [])) != sorted(ment):
                v["deps"], bad = ment, bad + 1
        fin = dag_finish(T)
        S["tools"].append("dag_finish")
        if fin is None:
            return {"evidence": "الرسم فيه دورة أو اعتماد مفقود"}
        raw = str(int(fin)) if float(fin).is_integer() else str(fin)
        return {"answer": raw, "raw": raw, "key": _key(raw), "tool_ok": True,
                "evidence": "المسار الحرج من %d مهمة (%d سطر صُحّح من النص)" % (len(T), bad)}

    def m_triples(self, S, q, P, lessons, sub, critique="", difficulty=1):
        out = self.llm(S, "extract", ('For each numbered statement extract (entity, attribute, value). Use the SAME canonical entity name when two '
                                      'statements talk about the same thing (e.g. "the company X" and "X" are both "X"). Return JSON '
                                      '{"facts": [{"n": statement_number, "entity": "...", "attribute": "...", "value": "..."}]}\n\nTEXT:\n%s') % q,
                       js=True, max_tokens=700, difficulty=difficulty)
        F = (out or {}).get("facts") if isinstance(out, dict) else None
        if not isinstance(F, list):
            return {"evidence": "الاستخراج فشل"}
        trip = []
        lines = dict(re.findall(r"^\((\d+)\) (.+)$", q, re.M))
        got = {str(f.get("n")) for f in F if isinstance(f, dict)}
        miss = [n for n in lines if n not in got]
        if miss and not S["stopped"]:                               # تمريرة ثانية للعبارات اللي فاتته (تغطية كاملة قبل الحكم)
            more = self.llm(S, "extract", ('Extract (entity, attribute, value) for these statements. Canonical entity names: %s. Return JSON '
                                           '{"facts": [{"n": number, "entity": "...", "attribute": "...", "value": "..."}]}\n\n%s') % (
                ", ".join(sorted({str(f.get("entity")) for f in F if isinstance(f, dict)})), "\n".join("(%s) %s" % (n, lines[n]) for n in miss)),
                js=True, max_tokens=500, difficulty=difficulty)
            F = F + [f for f in ((more or {}).get("facts") or [] if isinstance(more, dict) else []) if isinstance(f, dict)]
        for f in F:
            try:
                n = str(int(f["n"]))
                v = str(f["value"])
                if n in lines and re.search(r"\d+", v) and re.findall(r"\d+", v)[0] in lines[n]:
                    num = re.findall(r"\d+", v)[0]
                    attr = lines[n].replace(num, "#")                  # الصفة من النص نفسه (بدون الكيان والرقم)
                    for nm in (str(f["entity"]), _canon(f["entity"])):
                        attr = re.sub(re.escape(nm), "", attr, flags=re.I)
                    attr = re.sub(r"\b(the|company|firm)\b", "", attr, flags=re.I)
                    trip.append((f["entity"], attr, num, n))
            except (KeyError, TypeError, ValueError, IndexError):
                continue
        pairs = triple_conflicts(trip)
        cov = len({x[3] for x in trip}) / float(max(1, len(lines)))
        S["tools"].append("triple_conflicts")
        if len(pairs) != 1:
            return {"evidence": "%d حقيقة، %d تعارض (المطلوب واحد)" % (len(trip), len(pairs)), "key": None}
        raw = "%d,%d" % pairs[0]
        return {"answer": raw, "raw": raw, "key": raw, "tool_ok": True, "coverage": round(cov, 2),
                "evidence": "%d حقيقة مستخرجة ومتحقق منها بالنص (تغطية %.0f%%) ← تعارض وحيد" % (len(trip), 100 * cov)}

    def m_source_audit(self, S, q, P, lessons, sub, critique="", difficulty=1):
        out = self.llm(S, "extract", ('For each source give the value it states, whether it is a reliable kind of source (official records, surveys, '
                                      'peer-reviewed reports = reliable; blogs, forums, anonymous posts = unreliable), and which other source it '
                                      'merely repeats (if it says "citing"/"as reported by"). Return JSON {"sources": [{"id": "S1", "value": "...", '
                                      '"reliable": true|false, "repeats": "S3" or null}]}\n\n%s') % q, js=True, max_tokens=600, difficulty=difficulty)
        L = (out or {}).get("sources") if isinstance(out, dict) else None
        if not isinstance(L, list):
            return {"evidence": "الاستخراج فشل"}
        text = dict(re.findall(r"^\[(S\d+)\] (.+)$", q, re.M))
        votes = Counter()
        backers = {}
        for x in L:
            sid = str(x.get("id"))
            v = re.findall(r"\d+", str(x.get("value")))
            if sid not in text or not v or v[0] not in text[sid]:                  # القيمة لازم تكون فعلًا بنص المصدر
                continue
            rep = x.get("repeats")
            if rep or re.search(r"citing|as reported by|according to the \w+ blog", text[sid], re.I):
                continue                                               # إعادة نشر ← مو مستقل
            if not x.get("reliable") or re.search(r"blog|forum|anonymous|lol", text[sid], re.I):
                continue
            votes[v[0]] += 1
            backers.setdefault(v[0], []).append(sid)
        S["tools"].append("source_audit")
        if not votes:
            return {"evidence": "ما فيه مصدر موثوق مستقل"}
        (val, n), = votes.most_common(1)
        ok = n >= 2 and (len(votes) == 1 or votes.most_common(2)[1][1] < n)
        raw = "%s; sources: %s" % (val, ", ".join(sorted(backers[val])))
        return {"answer": raw, "raw": raw, "key": val, "tool_ok": ok, "evidence": "%d مصدر مستقل موثوق يدعم %s (أصوات %s)" % (n, val, dict(votes))}

    def _spec_tests(self, S, src_fn, name, difficulty=1):
        """المنتقد يكتب اختبارات من **الوصف فقط** (بدون جسم الدالة) — مستقل عن الكود المفحوص."""
        sig = re.search(r"(def %s\([^)]*\):\s*\n\s*\"\"\"(.*?)\"\"\")" % re.escape(name), src_fn, re.S)
        spec = sig.group(1) if sig else src_fn.splitlines()[0]
        out = self.llm(S, "program", ("Write 4 Python assert statements that test this function against its docstring only (you do not see the body). "
                                      "Use simple, unambiguous inputs. Return only the asserts in a ```python block.\n\n%s\n    ...") % spec,
                       max_tokens=300, difficulty=difficulty)
        return [ln.strip() for ln in (_code(out) or "").splitlines() if ln.strip().startswith("assert")][:6]

    def m_spec_tests(self, S, q, P, lessons, sub, critique="", difficulty=1):
        funcs = re.findall(r"(def (\w+)\(.*?)(?=\ndef |\n\n\S|\Z)", q, re.S)
        res = {}
        for src, name in funcs:
            tests = self._spec_tests(S, src, name, difficulty)
            fails = 0
            for a in tests:
                r = pyexec(src + "\n" + a + "\n", "")
                fails += not r["ok"]
            res[name] = (fails, len(tests))
        S["tools"].append("spec_tests")
        if not res:
            return {"evidence": "ما لقيت دوال"}
        worst = sorted(res, key=lambda n: -res[n][0] / max(1, res[n][1]))
        top, second = worst[0], worst[1] if len(worst) > 1 else None
        clear = res[top][0] > 0 and (second is None or res[second][0] == 0)
        return {"answer": top, "raw": top, "key": top, "tool_ok": clear, "tests_failed": 0,
                "evidence": "اختبارات من الوصف: " + ", ".join("%s فشل %d/%d" % (n, f, t) for n, (f, t) in res.items())}

    def m_review(self, S, q, P, lessons, sub, critique="", difficulty=1):
        out = self.llm(S, "review", "%s\nFor each function, compare the body with the docstring line by line. Give the buggy function name on the last "
                                    "line as: ANSWER: <name>" % q, max_tokens=700, difficulty=2)
        raw = answer_line(out)
        raw = re.sub(r"[^\w]", "", raw or "") or None
        return {"answer": raw, "raw": raw, "key": raw, "evidence": "مراجعة النموذج الأقوى"}

    def m_fix_tests(self, S, q, P, lessons, sub, critique="", difficulty=1):
        name = (P["parse"]["defs"] or [None])[0]
        src = re.search(r"(def %s\(.*?)(?=\n\S|\nReturn|\Z)" % re.escape(name), q, re.S).group(1) if name else ""
        tests = self._spec_tests(S, src, name, difficulty)
        best = None
        for attempt in range(2):
            out = self.llm(S, "program", ("%sFix the bug so the function matches its docstring. %sReturn only the corrected function in a ```python block.\n\n%s") % (
                self._lesson_txt(lessons), ("These tests fail on your last version:\n%s\n" % best[2]) if best and best[2] else "", src),
                max_tokens=400, difficulty=difficulty + attempt)
            code = _code(out)
            if not code or "def %s" % name not in code:
                continue
            fails = [a for a in tests if not pyexec(code + "\n" + a + "\n", "")["ok"]]
            if best is None or len(fails) < best[1]:
                best = (code, len(fails), "\n".join(fails))
            if not fails:
                break
        S["tools"].append("spec_tests")
        if best is None:
            return {"evidence": "ما طلع إصلاح"}
        orig_fail = sum(1 for a in tests if not pyexec(src + "\n" + a + "\n", "")["ok"])
        return {"answer": "```python\n%s\n```" % best[0], "raw": None, "key": None, "tests_passed": len(tests) - best[1] if tests and not best[1] else 0,
                "tests_failed": best[1], "tool_ok": bool(tests) and not best[1] and orig_fail > 0,
                "evidence": "%d اختبار من الوصف: الأصل فشل %d، الإصلاح فشل %d" % (len(tests), orig_fail, best[1])}

    # ---------- 11) الصيغة ----------
    def format(self, S, q, P, c):
        a = c.get("answer")
        if a is None:
            return None
        if c.get("insufficient") or P["type"] == "code_fix" or c["method"] in ("source_audit", "triples"):
            return a
        f = P["fmt"]
        if re.search(r"\bnumber\b", f) and not re.search(r",|REGION|NAME", f):
            n = re.findall(r"-?\d+(?:\.\d+)?(?:/\d+)?", str(a).replace(",", ""))
            return n[-1] if n else a
        if re.search(r"name only|function name", f, re.I):
            return re.sub(r"[^\w]", "", str(a).split()[0]) if str(a).split() else a
        if f and re.search(r"[A-Z]{3,}", f):                       # قالب مثل «REGION, NUMBER»: النموذج يعبّيه من النتيجة المتحقق منها
            out = self.llm(S, "format", "Result: %s\nRewrite the result exactly in this format: %s\nReturn only the formatted answer." % (a, f),
                           max_tokens=60)
            if isinstance(out, str) and all(x in out for x in re.findall(r"\d+", str(a))[:2]):
                return re.sub(r"^\s*(answer(\s+(as|with))?|result)\s*:\s*", "", out.strip(), flags=re.I)
        return a

    # ---------- 12) التعلّم المثبت ----------
    def feedback(self, fb):
        """تغذية راجعة حقيقية بعد الحل (الحقيقة + السبب). الغلط ← درس «مرشح». الدرس ما يتعتمد إلا لو رفع النجاح على مسائل **ثانية**
        (أرقامها مختلفة) من التغذيات السابقة — تخزين الجواب نفسه ما يُحسب تعلّم."""
        last = getattr(self, "_last", None) or {}
        typ = last.get("type", "other")
        if hasattr(self.core, "brain"):
            for m in last.get("methods", []):
                if m in METHODS.get(typ, []):
                    self.core.brain.reward("reason:" + typ, m, fb["ok"])
        st = self.core.st
        # جودة النموذج لكل دور تنحسب من **الحقيقة** (صح/غلط)، مو من «المخرج انقرا» — والموجّه يقراها بعد ≥3 مسائل
        Q = st.kv_get("model_quality", {}) or {}
        for role, d in (last.get("roles") or {}).items():
            e = Q.setdefault(role, {}).setdefault(d["model"], {"acc": 0.5, "sec": d["sec"], "n": 0})
            e["n"] = e.get("n", 0) + 1
            e["acc"] = round(e["acc"] + (float(bool(fb["ok"])) - e["acc"]) / min(e["n"], 20), 3)
            e["sec"] = round(0.8 * e.get("sec", d["sec"]) + 0.2 * d["sec"], 1)
        st.kv_set("model_quality", Q)
        L = st.kv_get("reason_lessons", {}) or {}
        for lid in last.get("lessons", []):                       # تتبّع: هل الدرس المستخدم ساعد؟ (ينعرض بالتقرير)
            d = L.setdefault(str(lid), {"used": 0, "ok": 0})
            d["used"] += 1
            d["ok"] += bool(fb["ok"])
        st.kv_set("reason_lessons", L)
        FB = st.kv_get("reason_feedback", []) or []
        FB.append({"id": fb["id"], "question": fb["question"], "truth": str(fb["truth"]), "type": typ, "ok": bool(fb["ok"])})
        st.kv_set("reason_feedback", FB[-60:])
        if fb["ok"] or not fb.get("lesson") or not hasattr(self.core, "mem2"):
            return None
        r = self.core.mem2.put("procedural", fb["lesson"][:280], "من خطأ: %s ← الصحيح %s" % (str(fb.get("answer"))[:120], fb.get("truth")),
                               source="feedback", reliability=0.9, kind="experimental", tags=["rtype:" + typ, "lesson:candidate", "src:" + fb["id"]],
                               agent="reasoner")
        tags = self.core.st.val("SELECT tags FROM knowledge WHERE id=?", (r.get("id"),)) or ""
        if r.get("id") and '"lesson:candidate"' in tags:                # جديد، أو مكرر لسا ما انحسم ← نختبره الحين (فيه مسائل أكثر)
            return self.validate_lesson(r["id"], fb["id"], typ)
        return r

    def validate_lesson(self, kid, src_id, typ, max_probe=4):
        """A/B على مسائل التغذية الراجعة السابقة من نفس النوع **غير مصدر الدرس**: بدون الدرس ← معه. يعتمد لو تحسّن ≥1 وبدون خسارة."""
        st = self.core.st
        probes = [f for f in (st.kv_get("reason_feedback", []) or []) if f["type"] == typ and f["id"] != src_id][-max_probe:]
        if self.cfg.get("learn2"):                                 # 5.9: نختبر الدرس على مسائل **ينطبق عليها** (فيها صلة بنص الدرس)، مو أي مسألة من النوع
            src = next((f["question"] for f in (st.kv_get("reason_feedback", []) or []) if f["id"] == src_id), "")
            probes = [f for f in (st.kv_get("reason_feedback", []) or [])
                      if f["id"] != src_id and jaccard(src, f["question"]) >= 0.5][-max_probe:]
        if len(probes) < 2:
            return {"lesson": kid, "state": "candidate", "why": "مسائل تحقق قليلة (%d)" % len(probes)}

        def run():
            res = []
            for f in probes:
                out = self.solve({"id": "probe-" + f["id"], "kind": "probe", "question": f["question"]})
                res.append(_key(out["answer"]) == _key(f["truth"]))
            return res
        saved = getattr(self, "_last", None)
        base = run()
        st.exec("UPDATE knowledge SET tags=REPLACE(tags, '\"lesson:candidate\"', '\"lesson:proven\"') WHERE id=?", (kid,))
        withl = run()
        self._last = saved
        gain = sum(withl) - sum(base)
        loss = sum(1 for a, b in zip(base, withl) if a and not b)
        keep = gain >= 1 and loss == 0
        if not keep:
            st.exec("UPDATE knowledge SET tags=REPLACE(tags, '\"lesson:proven\"', '\"lesson:rejected\"') WHERE id=?", (kid,))
        H = st.kv_get("lesson_trials", []) or []
        H.append({"ts": time.time(), "lesson": kid, "type": typ, "probes": len(probes), "base": sum(base), "with": sum(withl), "adopted": keep})
        st.kv_set("lesson_trials", H[-100:])
        st.log("learning", "🎓 درس #%d على %d مسألة ثانية: بدونه %d ← معه %d ← %s" % (kid, len(probes), sum(base), sum(withl),
                                                                                  "اعتُمد ✅" if keep else "انرفض"), agent="reasoner")
        return {"lesson": kid, "state": "proven" if keep else "rejected", "base": sum(base), "with": sum(withl)}


def _code(out):
    if not isinstance(out, str):
        return None
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", out, re.S)
    code = (m[-1] if m else (out if "def " in out or "print(" in out else "")).strip()
    return code or None


def _key(raw):
    """مفتاح مقارنة بين المسارات: الرقم الأخير، أو الكلمة."""
    if raw is None:
        return None
    n = re.findall(r"-?\d+(?:\.\d+)?(?:/\d+)?", str(raw).replace(",", ""))
    if n:
        try:
            from fractions import Fraction
            f = Fraction(n[-1])
            return str(int(f)) if f.denominator == 1 else str(round(float(f), 4))
        except (ValueError, ZeroDivisionError):
            return n[-1]
    return str(raw).strip().lower()[:40] or None
