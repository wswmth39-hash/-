"""جدول مقارنة من نتائج rbench_results (markdown)."""
import json, os, sys
D = "/home/user/-/ZintchiPocket/rbench_results"
labels = sys.argv[1:] or ["baseline_current", "baseline_2b", "baseline_4b", "dro"]
R = {}
for l in labels:
    p = os.path.join(D, "%s_test.json" % l)
    if os.path.exists(p):
        R[l] = json.load(open(p))
if not R:
    sys.exit("no results")
kinds = ["logic", "math", "data", "bug_find", "bug_fix", "research", "ambiguous", "planning", "contradiction", "learn"]
L = list(R)
print("| النوع | " + " | ".join(L) + " |")
print("|---|" + "---|" * len(L))
for k in kinds:
    row = []
    for l in L:
        d = R[l]["summary"]["by_kind"].get(k)
        row.append("%d/%d" % (d["ok"], d["n"]) if d else "-")
    print("| %s | %s |" % (k, " | ".join(row)))


def recs(l):
    return [r for r in R[l]["records"] if not (r["kind"] == "learn" and r["phase"] == "a")]


def agg(l):
    rs = recs(l)
    n = len(rs)
    ok = sum(r["ok"] for r in rs)
    byk = R[l]["summary"]["by_kind"]
    macro = sum(byk[k]["ok"] / byk[k]["n"] for k in byk) / len(byk)
    tool = sum(bool(r["tools"]) for r in rs) / n
    ver = [r for r in rs if r.get("verified") is not None]
    vagree = sum(bool(r["verified"]) == bool(r["ok"]) for r in ver) / len(ver) if ver else None
    vprec = [r["ok"] for r in ver if r["verified"]]
    errs = sum(1 for r in rs if r.get("error"))
    sec = sum(r["sec"] for r in rs) / n
    calls = sum(r["llm_calls"] or 0 for r in rs) / n
    tok = sum(r["tokens"] or 0 for r in rs) / n
    a = [r["ok"] for r in R[l]["records"] if r["kind"] == "learn" and r["phase"] == "a"]
    b = [r["ok"] for r in R[l]["records"] if r["kind"] == "learn" and r["phase"] == "b"]
    return {"الدقة الكلية": "%d/%d (%.0f%%)" % (ok, n, 100 * ok / n), "متوسط الأنواع": "%.0f%%" % (100 * macro),
            "نسبة الغلط": "%.0f%%" % (100 * (1 - ok / n)), "استخدام أداة": "%.0f%%" % (100 * tool),
            "دقة حكم التحقق (يطابق الحقيقة)": ("%.0f%%" % (100 * vagree)) if vagree is not None else "ما فيه تحقق",
            "صحة الأجوبة اللي قال «متحقق»": ("%d/%d" % (sum(vprec), len(vprec))) if vprec else "-",
            "التعلّم (أ ← ب)": "%d/%d ← %d/%d" % (sum(a), len(a), sum(b), len(b)),
            "أخطاء تنفيذ": str(errs), "زمن/مسألة (ث)": "%.0f" % sec, "استدعاءات/مسألة": "%.1f" % calls, "رموز/مسألة": "%.0f" % tok}


print()
A = {l: agg(l) for l in L}
print("| المقياس | " + " | ".join(L) + " |")
print("|---|" + "---|" * len(L))
for k in A[L[0]]:
    print("| %s | %s |" % (k, " | ".join(A[l][k] for l in L)))
