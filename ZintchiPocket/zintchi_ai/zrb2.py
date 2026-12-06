# -*- coding: utf-8 -*-
"""Z-RB2 — held-out evaluation for 5.9 (written and frozen BEFORE any 5.9 change is evaluated).

Why a second benchmark: Z-RB's test split was inspected while diagnosing 5.8, so it can no longer show
generalization. Z-RB2 has three parts, each with a DEV split (allowed during development) and a HELD split
(only for the final before/after judgement, never looked at while developing):

  A  same 9 Z-RB families, new seeds                      → in-family generalization
  B  12 NEW families never used to tune the system         → novel problems
  L  learning with NEW hidden local rules (not bizdays/fee) → does a lesson transfer to new numbers?

Every answer is computed here by code, never by the system. File is guarded from self-modification."""
import random
import re
from fractions import Fraction
from math import gcd

from . import rbench as R
from .rbench import _norm, _num, _nums

SPLITS = {"A_dev": range(200, 203), "A_held": range(700, 704),
          "B_dev": range(210, 213), "B_held": range(710, 715),
          "La_dev": range(220, 222), "Lb_dev": range(230, 233),
          "La_held": range(720, 724), "Lb_held": range(750, 758)}
A_KINDS = ("logic", "math", "data", "bug_find", "bug_fix", "research", "ambiguous", "planning", "contradiction")
PEOPLE = ["Adel", "Bushra", "Celine", "Dima", "Emad", "Fadi", "Ghada", "Hani", "Iman", "Jamal", "Kareem", "Layla"]


def _numeq(t):
    t = Fraction(t)
    return lambda x, t=t: _num(x) is not None and abs(Fraction(str(_num(x))) - t) < Fraction(1, 1000)


# ======================= Part B: new families =======================
def b_work(r):
    """Two workers with different rates, one leaves partway (combined-rate reasoning)."""
    while True:
        a, b = r.choice([4, 5, 6, 8, 10, 12]), r.choice([3, 4, 6, 12, 15, 20])
        if a == b:
            continue
        k = r.randint(1, 3)                                      # hours together
        done = Fraction(k, a) + Fraction(k, b)
        if done >= 1:
            continue
        rest = (1 - done) * a                                    # A alone finishes
        if rest.denominator == 1:
            break
    q = ("Worker A alone can paint a wall in %d hours; worker B alone needs %d hours. They work together for %d hour(s), then B leaves and "
         "A finishes alone. How many hours in total does the job take from the start? Answer with a number." % (a, b, k))
    t = k + rest
    return q, str(t), _numeq(t)


def b_percent(r):
    """Chained percentage changes on a price (not additive)."""
    p = r.choice([80, 120, 200, 250, 400, 500])
    up, down = r.choice([10, 20, 25, 50]), r.choice([10, 20, 25, 40])
    t = Fraction(p) * (100 + up) / 100 * (100 - down) / 100
    q = ("A gadget costs %d dollars. Its price is raised by %d%%, and later the new price is cut by %d%%. What is the final price in dollars? "
         "Answer with a number." % (p, up, down))
    return q, str(t), _numeq(t)


def b_ages(r):
    """Ages from a sum and a future ratio."""
    while True:
        c = r.randint(4, 15)
        m = c + r.randint(18, 35)
        y = r.randint(2, 12)
        if (m + y) % (c + y) == 0:
            k = (m + y) // (c + y)
            if k >= 2:
                break
    q = ("A mother and her child have ages adding up to %d. In %d years the mother will be exactly %d times as old as the child. "
         "How old is the child now? Answer with a number." % (m + c, y, k))
    return q, str(c), _numeq(c)


def b_inventory(r):
    """CSV with a different schema: stock moves; which warehouse ends with the most units of one item?"""
    whs = r.sample(["Aden", "Basra", "Cairo", "Doha", "Erbil"], 3)
    items = ["bolt", "nut", "gear"]
    target = r.choice(items)
    rows = ["warehouse,item,move,qty"]
    bal = {(w, i): 0 for w in whs for i in items}
    for w in whs:
        for i in items:
            for _ in range(r.randint(2, 3)):
                mv = r.choice(["in", "in", "out"])
                qn = r.randint(5, 60)
                if mv == "out" and bal[(w, i)] < qn:
                    mv = "in"
                bal[(w, i)] += qn if mv == "in" else -qn
                rows.append("%s,%s,%s,%d" % (w, i, mv, qn))
    tb = {w: bal[(w, target)] for w in whs}
    if sorted(tb.values())[-1] == sorted(tb.values())[-2]:
        return b_inventory(r)
    body = rows[1:]
    r.shuffle(body)
    best = max(tb, key=tb.get)
    q = ("Stock movements (CSV; 'in' adds units, 'out' removes units; every warehouse starts at 0):\n%s\n\nWhich warehouse ends with the most "
         "units of %s, and how many? Answer as: WAREHOUSE, NUMBER." % ("\n".join([rows[0]] + body), target))
    return q, "%s, %d" % (best, tb[best]), lambda x, b=best, v=tb[best]: b.lower() in _norm(x) and v in _nums(x)


def b_shortest(r):
    """Weighted undirected graph → shortest distance."""
    nodes = list("PQRSTU")[: r.randint(5, 6)]
    edges = {}
    for i in range(1, len(nodes)):                               # connected
        edges[tuple(sorted((nodes[i], r.choice(nodes[:i]))))] = r.randint(1, 9)
    for _ in range(r.randint(2, 4)):
        a, b = r.sample(nodes, 2)
        edges.setdefault(tuple(sorted((a, b))), r.randint(1, 9))
    s, t = nodes[0], nodes[-1]
    dist = {n: 10 ** 9 for n in nodes}
    dist[s] = 0
    todo = set(nodes)
    while todo:
        u = min(todo, key=dist.get)
        todo.remove(u)
        for (a, b), w in edges.items():
            v = b if a == u else a if b == u else None
            if v and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
    el = ["%s-%s: %d km" % (a, b, w) for (a, b), w in edges.items()]
    r.shuffle(el)
    q = ("Roads between towns (two-way, with lengths):\n%s\nWhat is the length of the shortest route from %s to %s? Answer with a number." %
         ("\n".join(el), s, t))
    return q, str(dist[t]), _numeq(dist[t])


def b_divisible(r):
    """Counting integers in a range with divisibility conditions (inclusion-exclusion)."""
    lo, hi = r.randint(1, 50), r.randint(200, 600)
    a, b = r.sample([3, 4, 6, 7, 9], 2)
    t = sum(1 for n in range(lo, hi + 1) if n % a == 0 and n % b != 0)
    q = "How many integers from %d to %d (inclusive) are divisible by %d but not by %d? Answer with a number." % (lo, hi, a, b)
    return q, str(t), _numeq(t)


def b_trace(r):
    """What does a small program print? (code reasoning without a bug)"""
    a, b, n = r.randint(1, 6), r.randint(2, 5), r.randint(4, 7)
    src = ("x = %d\ntotal = 0\nfor i in range(%d):\n    if i %% 2 == 0:\n        x = x * %d\n    else:\n        x = x - i\n    total += x\n"
           "print(total)" % (a, n, b))
    x, total = a, 0
    for i in range(n):
        x = x * b if i % 2 == 0 else x - i
        total += x
    q = "What does this Python program print?\n\n%s\n\nAnswer with the number only." % src
    return q, str(total), _numeq(total)


def b_assign(r):
    """Three people, three pets, clues → who owns X? (constraint satisfaction, unique solution)."""
    import itertools
    while True:
        ppl = r.sample(PEOPLE, 3)
        pets = ["cat", "dog", "parrot"]
        sol = dict(zip(ppl, r.sample(pets, 3)))
        pool = []
        for p in ppl:
            for pet in pets:
                pool.append(("%s does not own the %s." % (p, pet), lambda s, p=p, pet=pet: s[p] != pet) if sol[p] != pet else
                            ("%s owns the %s." % (p, pet), lambda s, p=p, pet=pet: s[p] == pet))
        clues = [c for c in pool if " not " in c[0]]
        r.shuffle(clues)
        chosen = []
        for c in clues:
            chosen.append(c)
            sols = [dict(zip(ppl, perm)) for perm in itertools.permutations(pets) if all(f(dict(zip(ppl, perm))) for _, f in chosen)]
            if len(sols) == 1:
                break
        if len(sols) == 1 and len(chosen) >= 2:
            break
    ask = r.choice(pets)
    owner = [p for p in ppl if sol[p] == ask][0]
    q = ("%s each own exactly one different pet: a cat, a dog, a parrot.\n%s\nWho owns the %s? Answer with the name only." %
         (", ".join(ppl), "\n".join(c[0] for c in chosen), ask))
    return q, owner, lambda x, t=owner, ppl=ppl: t.lower() in _norm(x) and not any(p.lower() in _norm(x) for p in ppl if p != t)


def b_missing(r):
    """Insufficient-information detection in a NEW domain (travel), half solvable."""
    v = r.choice([40, 50, 60, 75, 80, 90, 100, 120])
    d = v * r.choice([1, 2, 3, 4, 5]) + r.choice([0, v // 2])
    if r.random() < 0.5:
        q = ("A train travels %d km at a constant speed of %d km/h and then waits 30 minutes at a station. How many hours after departure does "
             "it leave the station? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number." % (d, v))
        t = Fraction(d, v) + Fraction(1, 2)
        return q, str(t), lambda x, t=t: "insufficient" not in _norm(x) and _num(x) is not None and abs(Fraction(str(_num(x))) - t) < Fraction(1, 1000)
    q = ("A train travels at a constant speed of %d km/h to the next city and then waits 30 minutes at the station. How many hours after "
         "departure does it leave the station? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer "
         "with the number." % v)
    return q, "INSUFFICIENT: distance", lambda x: "insufficient" in _norm(x) and ("distance" in _norm(x) or "km" in _norm(x) or "far" in _norm(x))


def b_units(r):
    """Multi-step unit conversion with exact arithmetic."""
    lpm = r.choice([12, 15, 18, 24])                             # litres per minute
    hours = r.choice([2, 3, 5])
    bottle = r.choice([0.5, 1.5, 2])
    t = Fraction(lpm * 60 * hours) / Fraction(str(bottle))
    q = ("A machine fills water at %d litres per minute. It runs for %d hours. How many %s-litre bottles can be completely filled? "
         "Answer with a number." % (lpm, hours, bottle))
    t = int(t)
    return q, str(t), _numeq(t)


def b_invoice(r):
    """Multi-step business rule stated in the text: discount threshold, then tax, then shipping rule."""
    price, qty = r.choice([15, 25, 40, 60]), r.randint(2, 9)
    sub = price * qty
    disc = Fraction(sub * 10, 100) if sub >= 150 else Fraction(0)
    after = sub - disc
    tax = after * Fraction(5, 100)
    ship = 0 if after >= 200 else 12
    t = after + tax + ship
    q = ("An order: %d items at %d dollars each. Rules: if the subtotal is at least 150 dollars, take 10%% off the subtotal. Then add 5%% tax "
         "on the discounted amount. Shipping is free if the discounted amount (before tax) is at least 200 dollars, otherwise 12 dollars. "
         "What is the total to pay? Answer with a number." % (qty, price))
    return q, str(t), _numeq(t)


def b_sequence(r):
    """Second-order pattern: differences grow arithmetically."""
    a, d, dd = r.randint(1, 20), r.randint(1, 6), r.randint(1, 4)
    seq, x, step = [], a, d
    for _ in range(7):
        seq.append(x)
        x += step
        step += dd
    q = "Continue the pattern: %s, ... What is the next number? Answer with a number." % ", ".join(map(str, seq[:6]))
    return q, str(seq[6]), _numeq(seq[6])


B_GEN = {"work": b_work, "percent": b_percent, "ages": b_ages, "inventory": b_inventory, "shortest": b_shortest, "divisible": b_divisible,
         "trace": b_trace, "assign": b_assign, "missing": b_missing, "units": b_units, "invoice": b_invoice, "sequence": b_sequence}


# ======================= Part L: new hidden local rules =======================
L_RULES = {
    "latefee": ("The library's standard late fee is 4 dollars for every started week a book is overdue (8 days late = 2 weeks = 8 dollars).",
                lambda r: (lambda d: ("A book is returned %d days late. The library charges its standard late fee. How much is the fee in dollars? "
                                      "Answer with a number." % d, -(-d // 7) * 4))(r.randint(2, 40))),
    "points": ("The store's standard loyalty program gives 3 points for every full 10 dollars spent; leftover dollars earn nothing.",
               lambda r: (lambda a: ("A customer spends %d dollars and earns the store's standard loyalty points. How many points? Answer with "
                                     "a number." % a, (a // 10) * 3))(r.randint(15, 400))),
}


_CACHE = {}


def _zrb_questions():
    return ({t["question"] for s in R.SPLITS if s in ("dev", "test") for t in R.tasks(s)} |
            {t["question"] for s in ("learn_a", "learn_b") for t in R.learn_tasks(s)})


def _draw(gen, key, seen):
    """Redraw (key:0, key:1, ...) until the question is new: never in Z-RB, never in an earlier split here (dev before held)."""
    for attempt in range(200):
        out = gen(random.Random("%s:%d" % (key, attempt)))
        if out[0] not in seen:
            seen.add(out[0])
            return out
    seen.add(out[0])                                             # space exhausted (bug_fix: 7 functions) — recorded as NOT novel
    return out


def _all():
    """Every split in a fixed order: dev first, so held never repeats a dev question."""
    if _CACHE:
        return _CACHE
    seen = _zrb_questions()
    for split in ("dev", "held"):
        out = []
        for seed in SPLITS["A_" + split]:
            for k in A_KINDS:
                q, truth, chk = _draw(R.GEN[k], "zrb2:%s:%s:%d" % (split, k, seed), seen)
                out.append({"id": "A%s-%s-%d" % (split, k, seed), "kind": k, "question": q, "truth": truth, "check": chk})
        _CACHE[("A", split)] = out
        out = []
        for seed in SPLITS["B_" + split]:
            for k, g in B_GEN.items():
                q, truth, chk = _draw(g, "zrb2:%s:%s:%d" % (split, k, seed), seen)
                out.append({"id": "B%s-%s-%d" % (split, k, seed), "kind": "B_" + k, "question": q, "truth": truth, "check": chk})
        _CACHE[("B", split)] = out
        for part in ("La", "Lb"):
            out = []
            for seed in SPLITS["%s_%s" % (part, split)]:
                for k, (why, g) in L_RULES.items():
                    q, t = _draw(g, "zrb2:%s:%s:%s:%d" % (part, split, k, seed), seen)
                    out.append({"id": "%s%s-%s-%d" % (part, split, k, seed), "kind": "learn", "question": q, "truth": str(t),
                                "check": _numeq(t), "lesson": why})
            _CACHE[(part, split)] = out
    return _CACHE


def tasks(part, split):
    return _all()[(part, split)]


def run(solver, split="held", label="", log=None, tracer=None, parts=("A", "B", "L")):
    """Same record format as Z-RB (rbench._one). L = phase a with feedback, then NEW phase b problems (score = phase b)."""
    recs = []
    for p in ("A", "B"):
        if p in parts:
            recs += [R._one(solver, t, log, tracer=tracer) for t in tasks(p, split)]
    if "L" in parts:
        for t in tasks("La", split):
            rec = R._one(solver, t, log, "a", tracer)
            recs.append(rec)
            fb = getattr(solver, "feedback", None)
            if fb:
                fb({"id": t["id"], "kind": "learn", "question": t["question"], "ok": rec["ok"], "truth": t["truth"], "lesson": t["lesson"],
                    "answer": rec["answer"]})
        recs += [R._one(solver, t, log, "b", tracer) for t in tasks("Lb", split)]
    return {"label": label, "split": split, "records": recs, "summary": R.summarize(recs)}


def fingerprint():
    """sha256 of every held-out question+truth and of this file's code — recorded in the pre-registration."""
    import hashlib
    import inspect
    import sys
    h = hashlib.sha256()
    for p in ("A", "B", "La", "Lb"):
        for t in tasks(p, "held"):
            h.update((t["id"] + t["question"] + str(t["truth"])).encode())
    return {"held_tasks": h.hexdigest()[:16], "code": hashlib.sha256(inspect.getsource(sys.modules[__name__]).encode()).hexdigest()[:16]}
