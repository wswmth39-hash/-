# -*- coding: utf-8 -*-
"""ZINTCHI EVOLUTION MATRIX (5.6) — تطوّر متعدد النسخ يحكم عليه **المقياس المستقل** (bench.py المحمي)، مو تقييم النظام لنفسه.

  النسخة الحالية + عدة نسخ مرشّحة (كل وحدة تغيّر شي واحد: إعداد بحث، أو تشغيل/إيقاف مكوّن مثل الاكتشاف المشروط ووضع المكافأة)
  ← كلها تنقاس بنفس العوالم ونفس البذور ونفس الميزانية (عملية منفصلة بأولوية منخفضة)
  ← الأفضل يتبنّى **بس** لو: Z-IQ أعلى بهامش واضح، وما زادت الاكتشافات الكاذبة، وصفر كاذب بالعالم العشوائي
  ← نسخة احتياطية + سبب الاختيار مكتوب + كل النسخ محفوظة + رجوع بضغطة (أو تلقائي لو القياس التالي ساء).
السبب: `evolution.py` يقارن على بيانات النظام نفسها (معدّل نجاح البحث) — وهذا ممكن يكافئ الإفراط بالتحسين. هنا الحكم من عوالم حقيقتها معروفة."""
import json
import random
import time

from . import bench
from .evolution import Evolution, WHITELIST

MARGIN = 2.0                 # أقل تحسّن بـ Z-IQ عشان نتبنّى (أقل من كذا = ضوضاء)
COMPONENTS = {"conditional": (True, False), "freq_fit": (True, False), "reward_mode": ("search", "survival")}


def _key(cfg):
    return json.dumps({k: v for k, v in cfg.items() if k != "limits"}, sort_keys=True)


class Matrix:
    def __init__(s, core, runner=None):
        s.core = core
        s.runner = runner or bench.run_subprocess

    def candidates(s, rng, k=2):
        """نسخ مرشّحة — كل وحدة تغيّر متغيّر واحد بس (عشان نعرف سبب أي فرق)."""
        c = s.core
        base = json.loads(json.dumps(c.cfg))
        out, seen = [], {_key(base)}
        keys = sorted(WHITELIST)
        rng.shuffle(keys)
        evo = Evolution(c)
        for key in keys:
            if len(out) >= k:
                break
            cand, key, ch = evo.propose(rng, key)
            if cand is not None and _key(cand) not in seen:
                seen.add(_key(cand))
                out.append({"cfg": cand, "change": "%s: %s → %s" % (key, ch[0], ch[1])})
        comp = rng.choice(sorted(COMPONENTS))
        cur = base.get(comp, COMPONENTS[comp][0])
        alt = [v for v in COMPONENTS[comp] if v != cur][0]
        cand = dict(base, **{comp: alt})
        if _key(cand) not in seen:
            out.append({"cfg": cand, "change": "مكوّن %s: %s → %s" % (comp, cur, alt)})
        return out

    def run(s, seed=None, budget=80, k=2, n_bars=150_000):
        c = s.core
        rng = random.Random(seed)
        seed = seed if seed is not None else rng.randrange(1, 997)
        cands = s.candidates(rng, k)
        t0 = time.time()
        base = s.runner(seeds=(seed,), budget=budget, cfg=c.cfg, n_bars=n_bars)["score"]
        res = []
        for cd in cands:
            sc = s.runner(seeds=(seed,), budget=budget, cfg=cd["cfg"], n_bars=n_bars)["score"]
            ok = sc["ziq"] >= base["ziq"] + MARGIN and sc["fp"] <= base["fp"] and sc["null_fp"] == 0
            res.append({"change": cd["change"], "cfg": cd["cfg"], "score": sc, "eligible": ok})
        best = max([r for r in res if r["eligible"]] or [None], key=lambda r: r["score"]["ziq"] if r else -1)
        entry = {"ts": time.time(), "seed": seed, "budget": budget, "code": bench.code_hash(), "sec": round(time.time() - t0, 1),
                 "base": {"cfg": c.cfg, "score": base}, "variants": res, "adopted": None}
        if best:
            prev = json.loads(json.dumps(c.cfg))
            bk = c.backup("pre-matrix")
            c.set_cfg(best["cfg"])
            entry["adopted"] = {"change": best["change"], "prev": prev, "backup": bk,
                                "why": "Z-IQ %.1f مقابل %.1f للحالية (+%.1f ≥ %.1f)، كاذب %d ≤ %d، صفر كاذب بالعالم العشوائي" % (
                                    best["score"]["ziq"], base["ziq"], best["score"]["ziq"] - base["ziq"], MARGIN, best["score"]["fp"], base["fp"])}
            c.st.log("matrix", "🧬✅ مصفوفة التطور تبنّت «%s»: %s" % (best["change"], entry["adopted"]["why"]), agent="evaluator")
        else:
            c.st.log("matrix", "🧬 مصفوفة التطور: الحالية بقت الأفضل (Z-IQ %.1f) — المرشحين: %s" % (
                base["ziq"], " · ".join("%s=%.1f" % (r["change"], r["score"]["ziq"]) for r in res)), agent="evaluator")
        hist = c.st.kv_get("matrix_history", []) or []
        hist.append(entry)
        c.st.kv_set("matrix_history", hist[-50:])
        return entry

    def rollback(s, by="admin"):
        """يرجع الإعداد اللي كان قبل آخر تبنّي (السجل ما ينحذف — ينضاف له سطر الرجوع)."""
        c = s.core
        hist = c.st.kv_get("matrix_history", []) or []
        last = next((h for h in reversed(hist) if h.get("adopted") and not h["adopted"].get("rolled_back")), None)
        if not last:
            return {"ok": False, "why": "ما فيه تبنّي نرجع عنه"}
        c.set_cfg(last["adopted"]["prev"])
        last["adopted"]["rolled_back"] = {"ts": time.time(), "by": by}
        c.st.kv_set("matrix_history", hist)
        c.st.log("matrix", "↩️ رجوع عن «%s» (%s)" % (last["adopted"]["change"], by), agent="evaluator")
        return {"ok": True, "change": last["adopted"]["change"]}

    def history(s):
        return s.core.st.kv_get("matrix_history", []) or []
