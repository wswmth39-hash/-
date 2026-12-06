# -*- coding: utf-8 -*-
"""Z-RB2 analysis from raw files (<label>_<split>.json + .trace.jsonl). Same statistics as the pre-registered Z-RB plan:
paired bootstrap 95% CI (10,000 resamples), exact McNemar, Holm, Cohen's h, Wilson. Seed 59 (registered for Z-RB2).

  python -m zintchi_ai.zrb2_report dev  DIR  BASE  RUN [RUN ...]   development A/B (each RUN against BASE)
  python -m zintchi_ai.zrb2_report held DIR                          the pre-registered P1-P4 (S0, S1, S1_nofb)

Every number comes from the files; nothing is typed in by hand. The file is guarded from self-modification."""
import json
import os
import sys

from .rbench_report import boot_diff, cohen_h, holm, mcnemar, wilson

SEED = 59


def load(D, label, split):
    p = os.path.join(D, "%s_%s.json" % (label, split))
    if not os.path.exists(p):
        return None
    R = json.load(open(p, encoding="utf-8"))
    R["by"] = {"%s|%s" % (r["id"], r["phase"]): r for r in R["records"]}
    return R


def part(k):
    i = k.split("|")[0]
    return i[0] if i[0] in "AB" else ("Lb" if i.startswith("Lb") else "La")


def keys(R, which):
    """which: AB (P1) · B (P2) · A_nobf (P3) · Lb (P4) · A · all_scored."""
    ks = sorted(R["by"])
    if which == "AB":
        return [k for k in ks if part(k) in "AB"]
    if which == "B":
        return [k for k in ks if part(k) == "B"]
    if which == "A":
        return [k for k in ks if part(k) == "A"]
    if which == "A_nobf":
        return [k for k in ks if part(k) == "A" and R["by"][k]["kind"] != "bug_fix"]
    if which == "Lb":
        return [k for k in ks if part(k) == "Lb"]
    return [k for k in ks if part(k) != "La"]


def ok(R):
    return {k: bool(r["ok"]) for k, r in R["by"].items()}


def cost(R, ks):
    rs = [R["by"][k] for k in ks]
    n = float(max(1, len(rs)))
    tok = [((r.get("trace") or {}).get("prompt_tokens") or 0) + ((r.get("trace") or {}).get("completion_tokens") or 0) for r in rs]
    return {"n": len(rs), "acc": sum(r["ok"] for r in rs), "calls": sum(r["llm_calls"] for r in rs) / n, "tokens": sum(tok) / n,
            "sec": sum(r["sec"] for r in rs) / n,
            "crash": sum(1 for r in rs if r.get("error")),                                   # the solver raised
            "no_answer": sum(1 for r in rs if r["answer"] in (None, "None", "")),
            "verified_wrong": sum(1 for r in rs if r.get("verified") and not r["ok"]),       # verifier fooled
            "unverified": sum(1 for r in rs if not r.get("verified")),
            "llm_err": sum(((r.get("trace") or {}).get("llm_errors") or 0) for r in rs)}


def compare(A, B, ks):
    a, b = ok(A), ok(B)
    d, ci = boot_diff(a, b, ks, seed=SEED)
    nb, nc, p = mcnemar(a, b, ks)
    pa = sum(a.get(k, False) for k in ks) / float(max(1, len(ks)))
    pb = sum(b.get(k, False) for k in ks) / float(max(1, len(ks)))
    return {"n": len(ks), "a": sum(a.get(k, False) for k in ks), "b": sum(b.get(k, False) for k in ks), "diff": d, "ci": ci,
            "h": cohen_h(pa, pb), "worse": nb, "better": nc, "p": p}


def both_solved_calls(A, B, ks):
    both = [k for k in ks if A["by"][k]["ok"] and B["by"][k]["ok"]]
    if not both:
        return None
    return (sum(A["by"][k]["llm_calls"] for k in both) / float(len(both)), sum(B["by"][k]["llm_calls"] for k in both) / float(len(both)), len(both))


def fmt_cmp(c):
    lo, hi = wilson(c["a"], c["n"]), wilson(c["b"], c["n"])
    return "| %d | %d/%d [%.0f–%.0f] | %d/%d [%.0f–%.0f] | %+.1f [%+.1f, %+.1f] | %+.2f | %d/%d | %.3g |" % (
        c["n"], c["a"], c["n"], 100 * lo[0], 100 * lo[1], c["b"], c["n"], 100 * hi[0], 100 * hi[1], c["diff"], c["ci"][0], c["ci"][1], c["h"],
        c["better"], c["worse"], c["p"])


def cost_table(runs, split, which):
    out = ["| run | correct | calls/problem | tokens/problem | sec/problem | tokens per correct | crash | no answer | verified but wrong | unverified | model-call errors |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for lab, R in runs:
        c = cost(R, keys(R, which))
        out.append("| %s | %d/%d | %.1f | %.0f | %.0f | %s | %d | %d | %d | %d | %d |" % (
            lab, c["acc"], c["n"], c["calls"], c["tokens"], c["sec"], ("%.0f" % (c["tokens"] * c["n"] / c["acc"])) if c["acc"] else "—",
            c["crash"], c["no_answer"], c["verified_wrong"], c["unverified"], c["llm_err"]))
    return "\n".join(out)


def by_kind(runs):
    kinds = sorted({r["kind"] for _, R in runs for r in R["records"] if part("%s|%s" % (r["id"], r["phase"])) != "La"})
    out = ["| kind | " + " | ".join(l for l, _ in runs) + " |", "|---|" + "---|" * len(runs)]
    for k in kinds:
        row = []
        for _, R in runs:
            rs = [r for kk, r in R["by"].items() if r["kind"] == k and part(kk) != "La"]
            row.append("%d/%d" % (sum(r["ok"] for r in rs), len(rs)))
        out.append("| %s | %s |" % (k, " | ".join(row)))
    return "\n".join(out)


HEAD = "| n | first [95% Wilson] | second [95% Wilson] | diff pp [95% CI] | Cohen's h | better/worse | p (McNemar) |"


def dev(D, base, labels):
    B0 = load(D, base, "dev")
    runs = [(base, B0)] + [(l, load(D, l, "dev")) for l in labels]
    missing = [l for l, R in runs if R is None]
    if missing:
        return "missing runs: %s" % ", ".join(missing)
    w = ["# Z-RB2 development A/B (dev split only)\n", "Each run is compared with `%s` on the same dev problems. "
         "Dev results guide decisions only; the final judgement is the held-out evaluation.\n" % base]
    for which, title in (("all_scored", "All scored dev problems (A + B + Lb)"), ("B", "Part B: new problem families"), ("Lb", "Learning, phase b")):
        w.append("\n## %s\n\n| comparison %s" % (title, HEAD[1:]))
        w.append("|---|---|---|---|---|---|---|---|")
        for l, R in runs[1:]:
            w.append("| %s → %s %s" % (base, l, fmt_cmp(compare(B0, R, keys(B0, which)))[1:]))
    w.append("\n## Cost and error rates (all scored dev problems)\n")
    w.append(cost_table(runs, "dev", "all_scored"))
    w.append("\n## Calls on problems both runs solved (unnecessary calls)\n")
    for l, R in runs[1:]:
        x = both_solved_calls(B0, R, keys(B0, "all_scored"))
        w.append("- %s → %s: %s" % (base, l, "%.1f → %.1f calls (%d problems)" % x if x else "no common solved problems"))
    w.append("\n## By kind\n")
    w.append(by_kind(runs))
    return "\n".join(w)


def held(D):
    S0, S1, NF = load(D, "S0", "held"), load(D, "S1", "held"), load(D, "S1_nofb", "held")
    if not (S0 and S1):
        return "missing S0 or S1 held runs"
    w = ["# Z-RB2 held-out evaluation (pre-registered P1–P4)\n"]
    rows = [("P1", "5.8 → 5.9, unseen problems A+B", S0, S1, "AB"), ("P2", "5.8 → 5.9, new families only (B)", S0, S1, "B"),
            ("P3", "5.8 → 5.9, Z-RB families, new seeds, without bug_fix", S0, S1, "A_nobf")]
    if NF:
        rows.append(("P4", "learning: without feedback → with feedback (phase b)", NF, S1, "Lb"))
    C = [(h, t, compare(a, b, keys(a, k))) for h, t, a, b, k in rows]
    adj = holm([c["p"] for _, _, c in C[1:]])
    w.append("| # | question | %s p (Holm) | verdict |" % HEAD[1:])
    w.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for i, (h, t, c) in enumerate(C):
        ph = c["p"] if i == 0 else adj[i - 1]
        win = c["ci"][0] > 0 and ph < 0.05
        verdict = "improved (meets the pre-registered criterion)" if win else (
            "not shown (CI includes 0)" if c["ci"][0] <= 0 <= c["ci"][1] else "worse" if c["ci"][1] < 0 else "not shown (p ≥ 0.05)")
        w.append("| %s | %s %s %.3g | %s |" % (h, t, fmt_cmp(c), ph, verdict))
    runs = [("S0 (5.8)", S0), ("S1 (5.9)", S1)] + ([("S1_nofb", NF)] if NF else [])
    w.append("\n## Cost and error rates (A + B held)\n")
    w.append(cost_table(runs, "held", "AB"))
    x = both_solved_calls(S0, S1, keys(S0, "AB"))
    w.append("\nCalls on problems both solved: %s" % ("%.1f → %.1f (%d problems)" % x if x else "—"))
    w.append("\n## By kind\n")
    w.append(by_kind(runs))
    return "\n".join(w)


if __name__ == "__main__":
    if sys.argv[1] == "dev":
        print(dev(sys.argv[2], sys.argv[3], sys.argv[4:]))
    else:
        print(held(sys.argv[2]))
