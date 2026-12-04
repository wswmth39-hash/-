# -*- coding: utf-8 -*-
"""🪞 ZINTCHI DIGITAL TWIN — نسخة محاكاة من تشغيل ZintchiBot نفسه، نجرّب فيها قبل ما نغيّر الحقيقي.

  • الملف الشخصي من **السجل الحقيقي** (جدول المهام): معدّل وصول كل نوع مهمة، توزيع مدة التنفيذ الفعلية، نسبة الفشل، ثقيلة؟، أولويتها.
  • محاكاة أحداث متقطعة: عمّال (N)، خانة ثقيلة وحدة، ميزانية ذاكرة للمهام الثقيلة، أولويات، أعطال.
  • تصميمين ← نفس البذور ← فرق الانتظار والإنجاز والاختناقات.
  • سيناريوهات فشل: عامل يطيح، مهمة ثقيلة تعلق، عاصفة أخطاء.
  • معايرة التوأم: يتنبأ بانتظار آخر فترة ← نقارنه بالانتظار الحقيقي المقاس ← خطأ التوأم ينعرض مع كل توقع.
**كل مخرجات التوأم فيها "simulated": True** — ما تنخلط بالقياسات الحقيقية."""
import heapq
import random
import statistics
import time

DEFAULT = {"workers": 2, "heavy_slots": 1, "ram_budget_mb": 6000, "heavy_ram_mb": 1500, "rate_mult": {}, "speed": {}, "fail_mult": 1.0}


def profile_from_rows(rows, hours):
    """rows: (kind, priority, heavy, created, started, finished, status). ← {kind: {rate/h, durs, fail, heavy, prio}}"""
    P = {}
    for kind, pr, heavy, cr, st, fi, status in rows:
        d = P.setdefault(kind, {"n": 0, "durs": [], "fail": 0, "heavy": 0, "prio": []})
        d["n"] += 1
        d["fail"] += status == "failed"
        d["heavy"] = max(d["heavy"], int(heavy or 0))
        d["prio"].append(pr or 5)
        if st and fi and fi >= st:
            d["durs"].append(fi - st)
    out = {}
    for k, d in P.items():
        out[k] = {"rate": d["n"] / max(hours, 1e-6), "durs": d["durs"][-500:] or [1.0], "fail": d["fail"] / float(d["n"]), "heavy": d["heavy"],
                  "prio": statistics.mean(d["prio"])}
    return out


def simulate(profile, design=None, hours=6.0, seed=1, events=()):
    """يرجع مقاييس المحاكاة. events: [(وقت بالثواني، "worker_down"|"hang"|"error_storm", قيمة)]."""
    D = dict(DEFAULT, **(design or {}))
    rng = random.Random(seed)
    T = hours * 3600.0
    q = []                                    # (وقت، نوع الحدث، بيانات)
    for k, p in profile.items():
        r = p["rate"] * D["rate_mult"].get(k, 1.0) / 3600.0
        t = rng.expovariate(r) if r > 0 else T + 1
        while t < T:
            heapq.heappush(q, (t, 0, "arrive", k))
            t += rng.expovariate(r)
    for t, ev, val in events:
        heapq.heappush(q, (t, 1, ev, val))
    workers, heavy_busy, ram = D["workers"], 0, 0
    busy = 0
    hang, storm = 1.0, 1.0
    waiting = []                               # (-prio, وصول، نوع)
    stats = {k: {"done": 0, "failed": 0, "wait": [], "deferred": 0} for k in profile}
    seq = 0

    def try_start(now):
        nonlocal busy, heavy_busy, ram, seq
        waiting.sort()
        i = 0
        while i < len(waiting) and busy < workers:
            _, arr, k = waiting[i]
            p = profile[k]
            if p["heavy"] and (heavy_busy >= D["heavy_slots"] or ram + D["heavy_ram_mb"] > D["ram_budget_mb"]):
                stats[k]["deferred"] += 1
                i += 1
                continue
            waiting.pop(i)
            dur = rng.choice(p["durs"]) * D["speed"].get(k, 1.0) * (hang if p["heavy"] else 1.0)
            busy += 1
            if p["heavy"]:
                heavy_busy += 1
                ram += D["heavy_ram_mb"]
            stats[k]["wait"].append(now - arr)
            seq += 1
            heapq.heappush(q, (now + dur, 2, "finish", (k, seq)))

    while q:
        now, _, ev, val = heapq.heappop(q)
        if now > T * 1.5:
            break
        if ev == "arrive":
            if now <= T:
                waiting.append((-profile[val]["prio"], now, val))
        elif ev == "finish":
            k = val[0]
            busy -= 1
            if profile[k]["heavy"]:
                heavy_busy -= 1
                ram -= D["heavy_ram_mb"]
            if rng.random() < min(1.0, profile[k]["fail"] * D["fail_mult"] * storm):
                stats[k]["failed"] += 1
            else:
                stats[k]["done"] += 1
        elif ev == "worker_down":
            workers = max(1, workers - int(val or 1))
        elif ev == "hang":
            hang = float(val or 10)
        elif ev == "error_storm":
            storm = float(val or 5)
        try_start(now)
    per = {}
    for k, s_ in stats.items():
        w = sorted(s_["wait"])
        per[k] = {"done": s_["done"], "failed": s_["failed"], "wait_mean": round(statistics.mean(w), 2) if w else None,
                  "wait_p95": round(w[int(0.95 * (len(w) - 1))], 2) if w else None, "deferred": s_["deferred"]}
    all_w = [x for s_ in stats.values() for x in s_["wait"]]
    bott = max(per, key=lambda k: (per[k]["wait_mean"] or 0) * (per[k]["done"] + per[k]["failed"]), default=None)
    return {"simulated": True, "design": D, "hours": hours, "per_kind": per, "wait_mean": round(statistics.mean(all_w), 2) if all_w else 0.0,
            "done": sum(p["done"] for p in per.values()), "failed": sum(p["failed"] for p in per.values()), "backlog": len(waiting),
            "bottleneck": bott}


class Twin:
    def __init__(s, core):
        s.core = core

    def profile(s, hours=24, until=None):
        until = until or time.time()
        rows = s.core.st.rows("SELECT kind, priority, heavy, created, started, finished, status FROM tasks WHERE created BETWEEN ? AND ? "
                              "AND status IN ('done','failed')", (until - hours * 3600, until))
        return profile_from_rows(rows, hours)

    def design_now(s):
        return {"workers": s.core.res.max_workers}

    def compare(s, a, b, hours=6, seeds=(1, 2, 3), profile=None):
        P = profile or s.profile()
        ra = [simulate(P, a, hours, sd) for sd in seeds]
        rb = [simulate(P, b, hours, sd) for sd in seeds]
        m = lambda rs, k: statistics.mean(r[k] for r in rs)          # noqa: E731
        out = {"simulated": True, "a": a, "b": b, "wait_a": round(m(ra, "wait_mean"), 2), "wait_b": round(m(rb, "wait_mean"), 2),
               "done_a": m(ra, "done"), "done_b": m(rb, "done"), "backlog_a": m(ra, "backlog"), "backlog_b": m(rb, "backlog"),
               "bottleneck_a": ra[0]["bottleneck"], "bottleneck_b": rb[0]["bottleneck"]}
        out["better"] = "b" if out["wait_b"] < out["wait_a"] * 0.95 and out["done_b"] >= out["done_a"] * 0.98 else \
            "a" if out["wait_a"] < out["wait_b"] * 0.95 and out["done_a"] >= out["done_b"] * 0.98 else "same"
        return out

    def failure_scenarios(s, hours=6, profile=None):
        P = profile or s.profile()
        base = simulate(P, s.design_now(), hours, 1)
        out = {"base": {"wait": base["wait_mean"], "done": base["done"], "backlog": base["backlog"]}}
        for name, ev in (("عامل يطيح بالنص", [(hours * 1800, "worker_down", 1)]), ("مهمة ثقيلة تعلق ×10", [(600, "hang", 10)]),
                         ("عاصفة أخطاء ×5", [(600, "error_storm", 5)])):
            r = simulate(P, s.design_now(), hours, 1, ev)
            out[name] = {"wait": r["wait_mean"], "done": r["done"], "failed": r["failed"], "backlog": r["backlog"]}
        out["simulated"] = True
        return out

    def calibrate(s, hours=24):
        """التوأم مقابل الواقع: ملف شخصي من الفترة السابقة ← توقع انتظار الفترة الأخيرة ← مقارنة بالمقاس."""
        now = time.time()
        P = s.profile(hours, now - hours * 3600)
        actual = [st - cr for st, cr in s.core.st.rows("SELECT started, created FROM tasks WHERE created > ? AND started IS NOT NULL",
                                                         (now - hours * 3600,)) if st and cr]
        if not P or len(actual) < 20:
            return {"ok": False, "why": "سجل قليل للمعايرة (%d)" % len(actual)}
        sim = simulate(P, s.design_now(), hours, 1)
        real = statistics.mean(actual)
        err = abs(sim["wait_mean"] - real) / max(real, 1.0)
        out = {"ok": True, "predicted_wait": sim["wait_mean"], "actual_wait": round(real, 2), "rel_error": round(err, 3), "ts": now,
               "trust": "جيدة" if err < 0.5 else "ضعيفة — توقعاته للمقارنة النسبية بس"}
        s.core.st.kv_set("twin_calib", out)
        return out
