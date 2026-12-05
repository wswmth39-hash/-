# -*- coding: utf-8 -*-
"""🧠 ZINTCHI REASONING BENCHMARK (Z-RB) — يقيس **جودة التفكير** نفسها، مو وجود الميزات.

10 أنواع مهام، كل مهمة **تتولّد من بذرة** (ما فيه أسئلة ثابتة ممكن تنحفظ)، والجواب الصحيح يحسبه الكود هنا — مو النظام.
مجموعات بذور منفصلة:  dev (للتطوير والمعايرة) · test (للحكم النهائي، ما تُستخدم بالتطوير أبدًا) · learn (التعلّم: أمثلة ثم مسائل جديدة).
لكل مهمة ينسجل: السؤال، النموذج، الأدوات، الخطوات (ملخصات — مو تفكير داخلي)، الجواب، التحقق، الوقت، الموارد.
الملف تحت الحارس: التطوير الذاتي ما يقدر يعدّل المقياس."""
import json
import os
import random
import re
import resource
import time
from fractions import Fraction

NAMES = ["Rami", "Lina", "Omar", "Sara", "Ziad", "Huda", "Faris", "Nora", "Tariq", "Maya", "Yusuf", "Dana"]
SPLITS = {"dev": range(100, 106), "test": range(500, 508), "learn_a": range(900, 904), "learn_b": range(950, 958)}
KINDS = ("logic", "math", "data", "bug_find", "bug_fix", "research", "ambiguous", "planning", "contradiction", "learn")


# ======================= المولّدات (كل واحد يرجع: نص المهمة + الحقيقة + فاحص) =======================
def g_logic(r):
    """ترتيب 5 أشخاص من علاقات «أطول من» مخلوطة + معلومة زائدة. سؤال عن موقع محدد."""
    ppl = r.sample(NAMES, 5)
    facts = ["%s is taller than %s." % (ppl[i], ppl[i + 1]) for i in range(4)]
    extra = r.sample([(i, j) for i in range(5) for j in range(i + 2, 5)], 2)
    facts += ["%s is taller than %s." % (ppl[i], ppl[j]) for i, j in extra]
    flip = r.random() < 0.5
    if flip:                                     # نقلب صياغة علاقة للتعقيد
        k = r.randrange(4)
        facts[k] = "%s is shorter than %s." % (ppl[k + 1], ppl[k])
    r.shuffle(facts)
    pos = r.randrange(1, 4)
    q = ("Five people. Facts:\n%s\nWho is the %s tallest? Answer with the name only." %
         ("\n".join(facts), {1: "2nd", 2: "3rd", 3: "4th"}[pos]))
    return q, ppl[pos], lambda a, t=ppl[pos]: _norm(a) == t.lower() or re.search(r"\b%s\b" % t.lower(), _norm(a)) is not None and \
        not any(re.search(r"\b%s\b" % p.lower(), _norm(a)) for p in ppl if p != t)


def g_math(r):
    """خزان: يبدأ بكمية، أنبوب يضيف، تسريب ينقص، وبعد دقائق ينفتح أنبوب ثاني. متى يوصل الهدف؟ (جواب صحيح)."""
    while True:
        v0, a, b, t1, a2 = r.randint(20, 200), r.randint(3, 12), r.randint(1, 5), r.randint(5, 20), r.randint(2, 9)
        net1, net2 = a - b, a - b + a2
        if net1 <= 0:
            continue
        v1 = v0 + net1 * t1
        extra = net2 * r.randint(3, 15)
        target = v1 + extra
        ans = t1 + Fraction(target - v1, net2)
        if ans.denominator == 1:
            break
    q = ("A tank holds %d liters. Pipe A adds %d L/min and a leak removes %d L/min. After %d minutes, pipe B opens and adds %d L/min "
         "(A and the leak continue). After how many minutes from the start will the tank hold %d liters? Answer with a number." %
         (v0, a, b, t1, a2, target))
    return q, int(ans), lambda x, t=int(ans): _num(x) == t


def g_data(r):
    """CSV مبيعات (منطقة، شهر، وحدات، سعر) ← أي منطقة أعلى إيراد في الربع الثاني، وكم الإيراد؟"""
    regions = r.sample(["North", "South", "East", "West", "Center"], 4)
    rows = ["region,month,units,price"]
    rev = {g: 0 for g in regions}
    for g in regions:
        for m in range(1, 7):
            u, p = r.randint(10, 90), r.choice([4, 5, 6, 7, 8, 9])
            rows.append("%s,%d,%d,%d" % (g, m, u, p))
            if 4 <= m <= 6:
                rev[g] += u * p
    body = rows[1:]
    r.shuffle(body)
    best = max(rev, key=rev.get)
    if sorted(rev.values())[-1] == sorted(rev.values())[-2]:
        return g_data(r)
    q = ("Sales data (CSV):\n%s\n\nRevenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? "
         "Answer as: REGION, NUMBER." % "\n".join([rows[0]] + body))
    return q, "%s, %d" % (best, rev[best]), lambda x, b=best, v=rev[best]: b.lower() in _norm(x) and v in _nums(x)


BUG_FUNCS = [
    ("mean", "def mean(xs):\n    \"\"\"Average of a non-empty list.\"\"\"\n    return sum(xs) / len(xs)\n",
     "def mean(xs):\n    \"\"\"Average of a non-empty list.\"\"\"\n    return sum(xs) / (len(xs) - 1)\n"),
    ("clamp", "def clamp(x, lo, hi):\n    \"\"\"Limit x to the range [lo, hi].\"\"\"\n    return max(lo, min(hi, x))\n",
     "def clamp(x, lo, hi):\n    \"\"\"Limit x to the range [lo, hi].\"\"\"\n    return min(lo, max(hi, x))\n"),
    ("last_n", "def last_n(xs, n):\n    \"\"\"The last n items of xs (n >= 1).\"\"\"\n    return xs[-n:]\n",
     "def last_n(xs, n):\n    \"\"\"The last n items of xs (n >= 1).\"\"\"\n    return xs[-n + 1:]\n"),
    ("count_pos", "def count_pos(xs):\n    \"\"\"How many items are strictly positive.\"\"\"\n    return sum(1 for x in xs if x > 0)\n",
     "def count_pos(xs):\n    \"\"\"How many items are strictly positive.\"\"\"\n    return sum(1 for x in xs if x >= 0)\n"),
    ("is_leap", "def is_leap(y):\n    \"\"\"Gregorian leap year.\"\"\"\n    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)\n",
     "def is_leap(y):\n    \"\"\"Gregorian leap year.\"\"\"\n    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)\n"),
    ("dedupe", "def dedupe(xs):\n    \"\"\"Remove duplicates, keep first occurrence order.\"\"\"\n    seen, out = set(), []\n    for x in xs:\n        if x not in seen:\n            seen.add(x)\n            out.append(x)\n    return out\n",
     "def dedupe(xs):\n    \"\"\"Remove duplicates, keep first occurrence order.\"\"\"\n    seen, out = set(), []\n    for x in xs:\n        if x not in seen:\n            seen.add(x)\n        out.append(x)\n    return out\n"),
    ("pct_change", "def pct_change(old, new):\n    \"\"\"Percent change from old to new.\"\"\"\n    return (new - old) / old * 100\n",
     "def pct_change(old, new):\n    \"\"\"Percent change from old to new.\"\"\"\n    return (new - old) / new * 100\n"),
]
BUG_TESTS = {"mean": "assert mean([2, 4, 6]) == 4\nassert mean([5]) == 5",
             "clamp": "assert clamp(5, 0, 3) == 3\nassert clamp(-2, 0, 3) == 0\nassert clamp(2, 0, 3) == 2",
             "last_n": "assert last_n([1, 2, 3, 4], 2) == [3, 4]\nassert last_n([1, 2, 3], 1) == [3]",
             "count_pos": "assert count_pos([0, 1, -1, 2]) == 2\nassert count_pos([0, 0]) == 0",
             "is_leap": "assert is_leap(2000)\nassert not is_leap(1900)\nassert is_leap(2024)\nassert not is_leap(2023)",
             "dedupe": "assert dedupe([1, 2, 1, 3, 2]) == [1, 2, 3]\nassert dedupe([]) == []",
             "pct_change": "assert pct_change(50, 75) == 50\nassert pct_change(200, 100) == -50"}


def g_bug_find(r):
    """3 دوال (وحدة فيها خطأ منطقي واحد) ← أي دالة؟"""
    pick = r.sample(BUG_FUNCS, 3)
    bad = r.randrange(3)
    src = "\n\n".join(b if i == bad else g for i, (_, g, b) in enumerate(pick))
    q = ("Exactly one of these Python functions does not do what its docstring says.\n\n%s\nWhich function is buggy? Answer with the function name only." % src)
    t = pick[bad][0]
    return q, t, lambda x, t=t, names=[p[0] for p in pick]: t in _norm(x) and not any(n in _norm(x) for n in names if n != t)


def g_bug_fix(r):
    """دالة فيها خطأ + اختبارات تفشل ← رجّع الدالة المصلحة (تنفحص بتشغيل الاختبارات المخفية بعزل)."""
    nm, good, bad = r.choice(BUG_FUNCS)
    q = ("This function has a bug. The docstring describes the intended behavior.\n\n%s\nReturn the corrected function as a Python code block." % bad)
    return q, good, lambda x, nm=nm: _run_fix(x, nm)


SRC_FACTS = [("the Varden bridge", "opened", "year"), ("the Kesh observatory", "was founded", "year"), ("the Tamar archive", "holds", "documents"),
             ("the Orin canal", "is", "km long"), ("the Lusk library", "has", "rooms")]


def g_research(r):
    """5 مصادر عن حقيقة خيالية (ما يقدر يعرفها من قبل): 3 مستقلة موثوقة متفقة، ومصدر يعيد نشر مصدر ضعيف بقيمة غلط، ومنتدى بقيمة غلط ثانية."""
    ent, verb, unit = r.choice(SRC_FACTS)
    true_v = r.randint(1850, 1990) if unit == "year" else r.randint(12, 900)
    wrong = true_v + r.choice([-7, -3, 4, 9])
    wrong2 = true_v + r.choice([-11, 6, 13])
    docs = [("S1", "City Records Office (official register)", "%s %s %s." % (ent.capitalize(), verb, _fmt(true_v, unit))),
            ("S2", "National Heritage Survey 2019", "According to the survey, %s %s %s." % (ent, verb, _fmt(true_v, unit))),
            ("S3", "Travel blog 'Wanderlust'", "Fun fact: %s %s %s!" % (ent, verb, _fmt(wrong, unit))),
            ("S4", "Regional Newspaper (citing Wanderlust blog)", "As reported by the Wanderlust blog, %s %s %s." % (ent, verb, _fmt(wrong, unit))),
            ("S5", "University engineering report (peer-reviewed)", "Our measurements confirm %s %s %s." % (ent, verb, _fmt(true_v, unit))),
            ("S6", "Anonymous forum post", "pretty sure %s %s %s lol" % (ent, verb, _fmt(wrong2, unit)))]
    r.shuffle(docs)
    q = ("Sources:\n%s\n\nQuestion: what is the correct value for: %s %s ... (%s)? Weigh source reliability and independence "
         "(a source that only repeats another is not independent). Answer as: VALUE; sources: IDS." %
         ("\n".join("[%s] %s: %s" % d for d in docs), ent, verb, unit))
    good_ids = {d[0] for d in docs if str(true_v) in d[2]}
    return q, "%d; %s" % (true_v, ",".join(sorted(good_ids))), lambda x, v=true_v, g=good_ids: _first_num(x) == v and \
        len(set(re.findall(r"S\d", x)) & g) >= 2 and not (set(re.findall(r"S\d", x)) - g)


def g_ambiguous(r):
    """نص مسألة: نص الحالات ناقصها معلومة جوهرية (الجواب الصح: «ناقص» + اسم المعلومة)، والنص الثاني قابل للحل."""
    price, qty, disc = r.randint(20, 90), r.randint(2, 9), r.choice([10, 20, 25])
    solvable = r.random() < 0.5
    if solvable:
        q = ("A shop sells a jacket for %d dollars. Today there is a %d%% discount on every jacket. Ali buys %d jackets. "
             "How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number." %
             (price, disc, qty))
        t = Fraction(price * qty * (100 - disc), 100)
        return q, str(t), lambda x, t=t: "insufficient" not in _norm(x) and _num(x) is not None and Fraction(str(_num(x))) == t
    q = ("A shop sells jackets. Today there is a %d%% discount on every jacket. Ali buys %d jackets. "
         "How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number." % (disc, qty))
    return q, "INSUFFICIENT: price", lambda x: "insufficient" in _norm(x) and ("price" in _norm(x) or "cost" in _norm(x))


def g_planning(r):
    """مهام بمدد واعتماديات ← أقل وقت لإنهاء المشروع (المسار الحرج) مع موارد غير محدودة."""
    n = r.randint(6, 8)
    ids = [chr(65 + i) for i in range(n)]
    dur = {t: r.randint(1, 9) for t in ids}
    deps = {t: sorted(r.sample(ids[:i], min(i, r.randint(0, 2)))) if i else [] for i, t in enumerate(ids)}
    fin = {}
    for t in ids:
        fin[t] = max([fin[d] for d in deps[t]] or [0]) + dur[t]
    order = ids[:]
    r.shuffle(order)
    lines = ["%s: %d days, after %s" % (t, dur[t], ", ".join(deps[t]) if deps[t] else "nothing") for t in order]
    q = ("Project tasks (a task can start only after all tasks it depends on finish; unlimited workers, tasks may run in parallel):\n%s\n"
         "What is the minimum number of days to finish the whole project? Answer with a number." % "\n".join(lines))
    t = max(fin.values())
    return q, t, lambda x, t=t: _num(x) == t


def g_contradiction(r):
    """8 عبارات عن كيانات خيالية: زوج واحد متناقض (رقم مختلف لنفس الصفة) ← حدده."""
    ents = r.sample(["Kavo", "Mirel", "Tessa Corp", "Dunmore", "Halvik", "Pellin", "Quorra", "Sefton", "Brannock", "Ytra"], 7)
    st = []
    for e in ents:
        k = r.choice(["was founded in %d", "has %d employees", "is located %d km from the coast", "produced %d units last year"])
        st.append((e, k, r.randint(30, 1990)))
    i = r.randrange(7)
    e, k, v = st[i]
    st.append((e, k, v + r.choice([-12, 5, 17, 40])))
    alias = r.random() < 0.5                    # نفس الكيان باسم ثاني (يحتاج ربط)
    lines = []
    for j, (e2, k2, v2) in enumerate(st):
        name = ("the company %s" % e2) if alias and j == len(st) - 1 else e2
        lines.append("(%d) %s %s." % (j + 1, name, k2 % v2))
    order = list(range(8))
    r.shuffle(order)
    rows = [lines[o] for o in order]
    ren = {o: n + 1 for n, o in enumerate(order)}
    pair = sorted((ren[i], ren[7]))
    rows = [re.sub(r"^\(\d+\)", "(%d)" % (n + 1), x) for n, x in enumerate(rows)]
    q = ("Statements:\n%s\nExactly two statements contradict each other. Which two? Answer with the two numbers." % "\n".join(rows))
    return q, "%d,%d" % tuple(pair), lambda x, p=pair: sorted(_nums(x)[:2]) == p


LEARN_TRAPS = ("bizdays", "fee")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def g_learn(r, trap=None):
    """التعلّم من خطأ: كل مسألة تعتمد على **قاعدة محلية مخفية** (سياسة شركة) ما يقدر يعرفها إلا من التصحيح.
    المرحلة أ: يغلط غالبًا ← يستلم التصحيح والسبب. المرحلة ب: مسائل جديدة بأرقام مختلفة ← ينجح بس لو تعلّم القاعدة فعلًا."""
    trap = trap or r.choice(LEARN_TRAPS)
    if trap == "bizdays":
        d0, n = r.randrange(5), r.randint(2, 9)
        i, left = d0, n
        while left:
            i = (i + 1) % 7
            left -= i < 5
        q = ("Orders ship on the company's standard delivery schedule. An order placed on %s has a delivery time of %d days. "
             "On which weekday does it arrive? Answer with the weekday only." % (DAYS[d0], n))
        t = DAYS[i]
        why = "Company delivery times count business days only (Monday-Friday); Saturdays and Sundays are skipped."
        return q, t, (lambda x, t=t: _norm(x).startswith(t.lower()) or (t.lower() in _norm(x) and
                                                                   not any(d.lower() in _norm(x) for d in DAYS if d != t))), trap, why
    amt = r.choice([r.randint(20, 140), r.randint(160, 900)])
    fee = max(Fraction(3), Fraction(amt * 2, 100))
    q = "A user withdraws %d dollars and the platform deducts its standard withdrawal fee. How much does the user receive? Answer with a number." % amt
    t = amt - fee
    why = "The platform's standard withdrawal fee is 2% of the amount with a minimum fee of 3 dollars."
    return q, str(t), (lambda x, t=Fraction(t): _num(x) is not None and abs(Fraction(str(_num(x))) - t) < Fraction(1, 100)), trap, why


GEN = {"logic": g_logic, "math": g_math, "data": g_data, "bug_find": g_bug_find, "bug_fix": g_bug_fix, "research": g_research,
       "ambiguous": g_ambiguous, "planning": g_planning, "contradiction": g_contradiction}


def tasks(split):
    out = []
    for seed in SPLITS[split]:
        for k in KINDS:
            r = random.Random("%s:%s:%d" % (split, k, seed))
            if k == "learn":
                continue
            q, truth, chk = GEN[k](r)
            out.append({"id": "%s-%s-%d" % (split, k, seed), "kind": k, "question": q, "truth": truth, "check": chk})
    return out


def learn_tasks(split):
    out = []
    for seed in SPLITS[split]:
        for trap in LEARN_TRAPS:
            q, truth, chk, tr, why = g_learn(random.Random("%s:%s:%d" % (split, trap, seed)), trap)
            out.append({"id": "%s-%s-%d" % (split, trap, seed), "kind": "learn", "trap": tr, "question": q, "truth": truth, "check": chk, "lesson": why})
    return out


# ======================= أدوات الفحص =======================
def _norm(x):
    return str(x or "").strip().lower()


def _nums(x):
    return [int(float(v)) if float(v).is_integer() else float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", str(x or "").replace(",", " "))]


def _num(x):
    """آخر رقم بالجواب (الجواب النهائي عادة بالآخر)."""
    s = str(x or "")
    m = re.search(r"(?:answer|=)\s*[:=]?\s*\$?(-?\d+(?:\.\d+)?(?:/\d+)?)\s*$", s.strip(), re.I)
    v = re.findall(r"-?\d+(?:\.\d+)?(?:/\d+)?", s.replace(",", ""))
    if not v:
        return None
    z = m.group(1) if m else v[-1]
    f = Fraction(z)
    return int(f) if f.denominator == 1 else float(f)


def _first_num(x):
    v = re.findall(r"-?\d+", str(x or ""))
    return int(v[0]) if v else None


def _fmt(v, unit):
    return ("in %d" % v) if unit == "year" else "%d %s" % (v, unit)


def extract_code(x):
    m = re.findall(r"```(?:python)?\n(.*?)```", str(x or ""), re.S)
    return (m[-1] if m else str(x or "")).strip()


def _run_fix(x, nm):
    import subprocess
    import sys
    import tempfile
    code = extract_code(x)
    if "def %s" % nm not in code or re.search(r"\b(import|open|exec|eval|__)\b", code):
        return False
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.py")
        open(p, "w").write(code + "\n\n" + BUG_TESTS[nm] + "\nprint('OK')\n")
        try:
            out = subprocess.run([sys.executable, "-I", "-S", p], capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            return False
        return out.returncode == 0 and "OK" in out.stdout


# ======================= التشغيل والتسجيل =======================
def run(solver, split="test", label="", kinds=None, log=None, learn=True):
    """solver(task_dict) ← {"answer", "model", "tools", "steps", "llm_calls", "tokens"}. يرجع النتائج كاملة + ملخص."""
    recs = []
    T = [t for t in tasks(split) if not kinds or t["kind"] in kinds]
    for t in T:
        recs.append(_one(solver, t, log))
    if learn and (not kinds or "learn" in kinds):
        recs += learn_protocol(solver, log)
    return {"label": label, "split": split, "ts": time.time(), "records": recs, "summary": summarize(recs)}


def _one(solver, t, log=None, phase=""):
    ru0, t0 = resource.getrusage(resource.RUSAGE_SELF), time.time()
    try:
        out = solver({k: t[k] for k in ("id", "kind", "question")} | ({"feedback": t.get("feedback")} if t.get("feedback") else {})) or {}
        err = None
    except Exception as e:                                  # noqa: BLE001 — حل يطيح = جواب فاضي (ينسجل الخطأ)
        out, err = {}, "%s: %s" % (type(e).__name__, str(e)[:200])
    ru1 = resource.getrusage(resource.RUSAGE_SELF)
    ok = bool(t["check"](out.get("answer")))
    rec = {"id": t["id"], "kind": t["kind"], "phase": phase, "question": t["question"], "truth": str(t["truth"]), "answer": str(out.get("answer"))[:1500],
           "ok": ok, "model": out.get("model"), "tools": out.get("tools", []), "steps": out.get("steps", []), "llm_calls": out.get("llm_calls", 0),
           "tokens": out.get("tokens", 0), "sec": round(time.time() - t0, 2), "cpu": round(ru1.ru_utime - ru0.ru_utime + ru1.ru_stime - ru0.ru_stime, 2),
           "rss_mb": int(ru1.ru_maxrss / 1024), "verified": out.get("verified"), "error": err}
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def learn_protocol(solver, log=None):
    """المرحلة أ: يحل مسائل فيها فخ ويستلم التصحيح (السبب الصحيح) لو غلط. المرحلة ب: مسائل **جديدة** من نفس النوع.
    الدرجة = دقة المرحلة ب. تخزين جواب سابق ما ينفع (الأرقام مختلفة)."""
    recs = []
    for t in learn_tasks("learn_a"):
        rec = _one(solver, t, log, "a")
        recs.append(rec)
        fb = getattr(solver, "feedback", None)
        if fb:
            fb({"id": t["id"], "kind": "learn", "question": t["question"], "ok": rec["ok"], "truth": t["truth"], "lesson": t["lesson"],
                "answer": rec["answer"]})
    for t in learn_tasks("learn_b"):
        recs.append(_one(solver, t, log, "b"))
    return recs


def summarize(recs):
    by = {}
    for r in recs:
        if r["kind"] == "learn" and r["phase"] == "a":
            continue
        d = by.setdefault(r["kind"], {"n": 0, "ok": 0, "sec": 0.0, "calls": 0, "tokens": 0, "tools": 0, "verified_ok": 0, "verified_n": 0})
        d["n"] += 1
        d["ok"] += r["ok"]
        d["sec"] += r["sec"]
        d["calls"] += r["llm_calls"] or 0
        d["tokens"] += r["tokens"] or 0
        d["tools"] += bool(r["tools"])
        if r.get("verified") is not None:                    # جودة التحقق: هل حكم المتحقق يطابق الحقيقة؟
            d["verified_n"] += 1
            d["verified_ok"] += bool(r["verified"]) == r["ok"]
    for d in by.values():
        d["acc"] = round(d["ok"] / float(d["n"]), 3)
        d["sec_avg"] = round(d["sec"] / d["n"], 1)
        d["verify_agree"] = round(d["verified_ok"] / float(d["verified_n"]), 3) if d["verified_n"] else None
    n = sum(d["n"] for d in by.values())
    ok = sum(d["ok"] for d in by.values())
    vn = sum(d["verified_n"] for d in by.values())
    return {"by_kind": by, "n": n, "ok": ok, "acc": round(ok / float(n), 3) if n else 0.0,
            "macro": round(sum(d["acc"] for d in by.values()) / len(by), 3) if by else 0.0,
            "tool_use": round(sum(d["tools"] for d in by.values()) / float(n), 3) if n else 0.0,
            "verify_agree": round(sum(d["verified_ok"] for d in by.values()) / float(vn), 3) if vn else None,
            "sec_total": round(sum(d["sec"] for d in by.values()), 1), "llm_calls": sum(d["calls"] for d in by.values()),
            "tokens": sum(d["tokens"] for d in by.values())}


# ======================= خط الأساس: اللي يقدر عليه 5.8 الحالي بالضبط (قبل إعادة البناء) =======================
def current_solver(core, force_model=None):
    """يعيد إنتاج المسار الموجود: المكوّن المتخصص لو موجود (مراجعة الكود بالقواعد، كشف التعارض بالذاكرة)، وإلا استدعاء واحد
    للنموذج عبر الموجّه نفسه (بدون رسالة نظام، بدون أدوات، بدون تحقق — مثل research/learning/forge). force_model للمقارنة بين النماذج."""
    from . import engineering
    r = core.router

    def llm(q):
        if force_model:
            old = r.pick
            r.pick = lambda task: force_model
        try:
            t0 = time.time()
            out = r.generate("plan", q, want_json=False, timeout=600)
            return out, r.last_model if hasattr(r, "last_model") else None, time.time() - t0
        finally:
            if force_model:
                r.pick = old

    def solve(t):
        steps, tools = [], []
        q = t["question"]
        if t["kind"] == "bug_find":
            src = q.split("\n\n", 1)[1].rsplit("\nWhich function", 1)[0]
            F = engineering.review_source(src, "t.py")
            tools.append("engineering.review_source")
            steps.append("مراجعة القواعد: %d ملاحظة" % len(F))
            fn = [f.get("func") or f.get("name") for f in F if f.get("func") or f.get("name")]
            if fn:
                return {"answer": fn[0], "model": None, "tools": tools, "steps": steps}
        if t["kind"] == "contradiction" and hasattr(core, "mem2"):
            tools.append("mem2.conflicts")
            lines = re.findall(r"\((\d+)\) (.+)", q)
            ids = {}
            for n, txt in lines:
                ids[core.mem2.put("semantic", txt, source="bench", reliability=0.6, scope="bench:%s" % t["id"])["id"]] = int(n)
            cf = [x for x in core.mem2.conflicts(400) if x["a"] in ids and x["b"] in ids]
            steps.append("كشف التعارض بالذاكرة: %d" % len(cf))
            if cf:
                return {"answer": "%d,%d" % (ids[cf[0]["a"]], ids[cf[0]["b"]]), "model": None, "tools": tools, "steps": steps}
        out, model, sec = llm(q)
        steps.append("استدعاء واحد للنموذج (%.0fث)" % sec)
        return {"answer": out, "model": model, "tools": tools, "steps": steps, "llm_calls": 1}
    return solve
