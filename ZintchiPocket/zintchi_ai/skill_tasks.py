# -*- coding: utf-8 -*-
"""Oracle problem families for the skill factory: every answer is computed here by code, never by the system.

Why: a skill written by a local model can only count as "acquired" if something it did not write says it works.
These families are that independent judge. They are deliberately DISJOINT from the Z-RB2 families (no work-rate,
percent chains, ages, units, divisibility counting, sequences, shortest paths ...), so a later gain on Z-RB2 held
is transfer, not training on the test. Every drawn question is also checked against all Z-RB and Z-RB2 questions
and redrawn on a match (questions are only compared, never shown or stored).

Splits per family (fixed seeds):  train (examples/tests the factory may show the model) · probe (A/B decision) ·
confirm (second A/B on fresh problems, so a lucky probe cannot get a skill accepted).
File is guarded from self-modification."""
import datetime as _dt
import random
from fractions import Fraction
from math import comb, gcd

from .rbench import _norm, _num

SPLITS = {"train": range(0, 4), "probe": range(100, 106), "confirm": range(200, 206)}
WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def _numeq(t):
    t = Fraction(t)
    return lambda x, t=t: _num(x) is not None and abs(Fraction(str(_num(x))) - t) < Fraction(1, 1000)


def _texteq(t):
    t = _norm(str(t))
    return lambda x, t=t: x is not None and (_norm(str(x)) == t or _norm(str(x)).endswith(" " + t))


def _d(day):
    return "%s %d, %d" % (MONTHS[day.month - 1], day.day, day.year)


def _rand_date(r, y0=1990, y1=2035):
    return _dt.date(r.randint(y0, y1), r.randint(1, 12), r.randint(1, 28))


# ------------------------------ families ------------------------------
def f_weekday(r):
    a = _rand_date(r)
    b = a + _dt.timedelta(days=r.randint(-4000, 4000))
    return ("%s was a %s. What day of the week is %s? Answer with the weekday name." % (_d(a), WEEK[a.weekday()], _d(b)),
            WEEK[b.weekday()], _texteq(WEEK[b.weekday()]))


def f_date_diff(r):
    a = _rand_date(r)
    b = a + _dt.timedelta(days=r.randint(30, 3000))
    incl = r.random() < 0.5
    n = (b - a).days + (1 if incl else 0)
    return ("How many days are there from %s to %s, %s? Answer with a number." % (
        _d(a), _d(b), "counting both the first and the last day" if incl else "not counting the first day"), n, _numeq(n))


def f_clock(r):
    h, m = r.randint(0, 23), r.choice(range(0, 60, 5))
    dur = r.randint(35, 900)
    t = (h * 60 + m + dur) % 1440
    ans = "%02d:%02d" % (t // 60, t % 60)
    return ("A job starts at %02d:%02d (24-hour clock) and runs for %d minutes. At what time does it finish? Answer as HH:MM." % (h, m, dur),
            ans, _texteq(ans))


def f_lcm_meet(r):
    a, b = r.sample([6, 8, 9, 10, 12, 14, 15, 16, 18, 20, 24, 25, 30, 35, 40, 45], 2)
    h, m = r.randint(5, 9), r.choice([0, 10, 15, 20, 30, 40])
    L = a * b // gcd(a, b)
    t = h * 60 + m + L
    ans = "%02d:%02d" % ((t // 60) % 24, t % 60)
    return ("Shuttle X leaves the depot every %d minutes and shuttle Y every %d minutes. Both leave together at %02d:%02d. "
            "At what time do they next leave together? Answer as HH:MM." % (a, b, h, m), ans, _texteq(ans))


def f_compound(r):
    p, rate, n = r.choice([500, 800, 1000, 1200, 2500, 4000]), r.choice([2, 3, 4, 5, 6, 8]), r.randint(2, 6)
    v = Fraction(p) * (Fraction(100 + rate, 100) ** n)
    cents = round(v * 100)
    ans = Fraction(cents, 100)
    return ("%d dollars are deposited at %d%% interest per year, compounded yearly, with no withdrawals. What is the balance after %d years, "
            "rounded to the cent? Answer with a number." % (p, rate, n), float(ans), _numeq(ans))


def f_avg_speed(r):
    while True:
        a, b = r.sample([20, 30, 40, 45, 50, 60, 72, 75, 80, 90, 100, 120], 2)
        v = Fraction(2 * a * b, a + b)
        if v.denominator in (1, 2, 4, 5):
            break
    d = r.choice([60, 90, 120, 150, 180])
    return ("A van drives %d km from the warehouse to a store at %d km/h and returns the same way at %d km/h. What is its average speed "
            "for the round trip in km/h? Answer with a number." % (d, a, b), float(v), _numeq(v))


def f_mixture(r):
    while True:                                                  # exact to 2 decimals, so an honest rounded answer is not marked wrong
        x, y = r.choice([2, 3, 4, 5, 6, 8, 10]), r.choice([2, 3, 4, 5, 6, 8, 10])
        a, b = r.choice([5, 10, 12, 15, 20, 25]), r.choice([30, 35, 40, 50, 60, 70])
        c = Fraction(x * a + y * b, x + y)
        if (c * 100).denominator == 1:
            break
    return ("%d litres of a %d%% salt solution are mixed with %d litres of a %d%% salt solution. What is the salt percentage of the mixture? "
            "Answer with a number (percent)." % (x, a, y, b), float(c), _numeq(c))


def _to_base(n, b):
    s = ""
    while n:
        s, n = "0123456789"[n % b] + s, n // b
    return s or "0"


def f_base(r):
    b = r.choice([2, 3, 5, 7, 8])
    n = r.randint(40, 2000)
    if r.random() < 0.5:
        ans = _to_base(n, b)
        return ("Write the decimal number %d in base %d. Answer with the digits only." % (n, b), ans, _texteq(ans))
    return ("The base-%d numeral %s equals which decimal number? Answer with a number." % (b, _to_base(n, b)), n, _numeq(n))


def _roman(n):
    out = ""
    for v, s in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
                 (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out, n = out + s, n - v
    return out


def f_roman(r):
    a, b = r.randint(40, 1999), r.randint(4, 1500)
    ans = _roman(a + b)
    return ("Add the Roman numerals %s and %s. Answer with a Roman numeral." % (_roman(a), _roman(b)), ans, _texteq(ans))


def f_committee(r):
    n, k = r.randint(7, 14), r.randint(3, 5)
    rule = r.choice(["apart", "together"])
    if rule == "apart":
        v = comb(n, k) - comb(n - 2, k - 2)
        txt = "two of them, Rana and Samir, refuse to serve together"
    else:
        v = comb(n - 2, k - 2) + comb(n - 2, k)
        txt = "Rana and Samir must either both serve or both stay out"
    return ("A club has %d members. In how many ways can a committee of %d be chosen if %s? Answer with a number." % (n, k, txt), v, _numeq(v))


def f_overlap(r):
    def iv():
        s = r.randint(8 * 60, 15 * 60) // 5 * 5
        return s, s + r.choice([30, 45, 60, 75, 90, 120])
    A, B = sorted(iv() for _ in range(2)), sorted(iv() for _ in range(2))

    def merge(L):
        out = []
        for s, e in L:
            if out and s <= out[-1][1]:
                out[-1] = (out[-1][0], max(out[-1][1], e))
            else:
                out.append((s, e))
        return out
    A, B = merge(A), merge(B)
    ov = sum(max(0, min(e1, e2) - max(s1, s2)) for s1, e1 in A for s2, e2 in B)
    f = lambda L: ", ".join("%02d:%02d-%02d:%02d" % (s // 60, s % 60, e // 60, e % 60) for s, e in L)
    return ("Nadia is busy %s. Omar is busy %s (24-hour clock). For how many minutes in total are both of them busy at the same time? "
            "Answer with a number." % (f(A), f(B)), ov, _numeq(ov))


def f_median(r):
    xs = [r.randint(1, 99) for _ in range(r.randint(9, 15))]
    cut = r.randint(20, 60)
    sel = sorted(x for x in xs if x > cut)
    if not sel:
        sel = [xs[0]]
        cut = min(xs) - 1
    m = len(sel)
    med = Fraction(sel[m // 2]) if m % 2 else Fraction(sel[m // 2 - 1] + sel[m // 2], 2)
    return ("Scores: %s. What is the median of the scores strictly greater than %d? Answer with a number." % (", ".join(map(str, xs)), cut),
            float(med), _numeq(med))


FAMILIES = {
    "weekday": ("day of the week of a date, given a reference date and its weekday", f_weekday),
    "date_diff": ("number of days between two calendar dates (inclusive or exclusive)", f_date_diff),
    "clock": ("clock time after adding minutes, wrapping past midnight", f_clock),
    "lcm_meet": ("next simultaneous departure of two periodic events (least common multiple of intervals)", f_lcm_meet),
    "compound": ("compound interest balance, rounded to cents", f_compound),
    "avg_speed": ("average speed of a round trip with two speeds (harmonic mean)", f_avg_speed),
    "mixture": ("concentration of a mixture of two solutions (weighted average)", f_mixture),
    "base": ("conversion between decimal and another number base", f_base),
    "roman": ("arithmetic with Roman numerals", f_roman),
    "committee": ("counting committees with a pair constraint (combinations)", f_committee),
    "overlap": ("total overlap in minutes between two sets of time intervals", f_overlap),
    "median": ("median of a filtered list of numbers", f_median),
}
_CACHE = {}


def _foreign_questions():
    """All Z-RB and Z-RB2 questions, only to refuse an identical draw (never shown to any model, never stored)."""
    from . import rbench as R
    from . import zrb2 as Z
    qs = {t["question"] for s in R.SPLITS for t in R.tasks(s)} | {t["question"] for s in ("learn_a", "learn_b") for t in R.learn_tasks(s)}
    for (_p, _s), ts in Z._all().items():
        qs |= {t["question"] for t in ts}
    return qs


def tasks(family, split):
    """Fixed, reproducible problems: [{id, kind, question, truth, check}]. Order: train, probe, confirm (no repeats across splits)."""
    if not _CACHE:
        seen = _foreign_questions()
        for fam, (_why, gen) in FAMILIES.items():
            for sp in ("train", "probe", "confirm"):
                out = []
                for seed in SPLITS[sp]:
                    for attempt in range(200):
                        q, truth, chk = gen(random.Random("skill:%s:%s:%d:%d" % (fam, sp, seed, attempt)))
                        if q not in seen:
                            break
                    seen.add(q)
                    out.append({"id": "S-%s-%s-%d" % (fam, sp, seed), "kind": "skill:" + fam, "question": q, "truth": str(truth), "check": chk})
                _CACHE[(fam, sp)] = out
    return _CACHE[(family, split)]


def describe(family):
    return FAMILIES[family][0]
