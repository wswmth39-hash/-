"""مراقب أنظمة الذكاء (5.8) — بيانات حقيقية فقط من Ollama المحلي ومن موجّه النماذج.

• حالة Ollama: متصل؟ العنوان المحلي، آخر فحص، زمن الاستجابة، الإصدار.
• النماذج المثبتة (/api/tags) + المحمّلة بالذاكرة فعليًا (/api/ps: GPU/CPU من size_vram مقابل size).
• الفرق واضح بين: «مختار» (آخر ما اختاره الموجّه) ← «محمّل بالذاكرة» (/api/ps) ← «يشتغل الحين» (طلب مفتوح فعلًا).
• عدّاد الرموز من رد Ollama نفسه (prompt_eval_count/eval_count) — مو تقدير. المدفوع = 0 (ما فيه أي مسار مدفوع).
ما فيه أي رقم وهمي: لو Ollama طافي، كل شي يبين «غير متصل» بدل قيم قديمة.
"""
import os
import re
import threading
import time

from .models import (EMBED_MODEL, ModelRouter, hw_vram_gb, is_cloud_model, is_local_url, ollama_url, required_models)

AGENT_STATES = {"active": "شغّال", "paused": "موقوف", "retired": "متقاعد", "testing": "تحت الاختبار"}


class _MemStore:
    """مخزن بالذاكرة لمّا نظام الذكاء مو شغّال (--no-ai): نراقب Ollama بدون قاعدة بيانات."""

    def __init__(s):
        s.d = {}

    def kv_get(s, k, default=None):
        return s.d.get(k, default)

    def kv_set(s, k, v):
        s.d[k] = v


class AIMonitor:
    def __init__(s, core_getter=lambda: None, router=None, ollama_log=None):
        s.core_getter = core_getter
        s.ollama_log = ollama_log
        s._own = router
        s.lk = threading.Lock()
        s.last = {"connected": None, "t": 0.0}
        s.events = []                     # انقطاع/رجوع (آخر 20)
        s._tags = {"t": 0.0, "v": None}

    def router(s):
        c = s.core_getter()
        if c is not None and getattr(c, "router", None) is not None:
            return c.router
        if s._own is None:
            s._own = ModelRouter(_MemStore(), url=ollama_url())
        return s._own

    # ---------------- Ollama ----------------
    def _ollama(s, r):
        out = {"url": r.url, "local": is_local_url(r.url), "connected": False, "latency_ms": None, "version": None, "err": "", "checked": time.time()}
        t0 = time.time()
        try:
            v = r._http("/api/version", timeout=2)
            out["latency_ms"] = int(1000 * (time.time() - t0))
            out["version"], out["connected"] = v.get("version"), True
        except Exception as e:                                   # noqa: BLE001
            out["err"] = "%s: %s" % (type(e).__name__, str(e)[:140])
        with s.lk:
            prev = s.last["connected"]
            if prev is not None and prev != out["connected"]:
                s.events.append({"ts": out["checked"], "ev": "reconnected" if out["connected"] else "disconnected", "err": out["err"]})
                s.events = s.events[-20:]
            s.last = {"connected": out["connected"], "t": out["checked"]}
        out["events"] = list(s.events)
        return out

    def _lists(s, r):
        tags = r._http("/api/tags", timeout=3).get("models", [])
        try:
            ps = r._http("/api/ps", timeout=3).get("models", [])
        except Exception:                                         # noqa: BLE001 — إصدار قديم بدون /api/ps
            ps = None
        return tags, ps

    # ---------------- اللقطة الكاملة ----------------
    def snapshot(s):
        r = s.router()
        core = s.core_getter()
        ol = s._ollama(r)
        usage = r.usage_summary() if hasattr(r, "usage_summary") else {}
        vram = hw_vram_gb()
        req = required_models(vram)
        snap = {"ts": time.time(), "ollama": ol, "hardware": {"vram_gb": vram, "gpu": vram > 0}, "required": req, "missing": [],
                "installed": [], "loaded": [], "excluded_cloud": [], "active": None, "selected": getattr(r, "last_model", None),
                "picks": {}, "router": {}, "agents": [], "tokens": usage, "pull": dict(getattr(r, "pull", {}) or {}),
                "ps_supported": True, "core": core is not None, "llm_enabled": bool(getattr(r, "enabled", False))}
        with r.lk:
            inflight = [dict(v) for v in r.inflight.values()]
            recent = list(r.recent)
        picks = dict(getattr(r, "picks", {}) or {})
        snap["picks"] = {k: dict(v) for k, v in sorted(picks.items(), key=lambda kv: -kv[1]["ts"])}
        last_err = {}
        for c in recent:
            if not c["ok"]:
                last_err[c["model"]] = c
        if ol["connected"]:
            try:
                tags, ps = s._lists(r)
            except Exception as e:                                # noqa: BLE001
                tags, ps = [], []
                ol["err"] = "tags: %s" % e
            if ps is None:
                snap["ps_supported"], ps = False, []
            loaded = {}
            devs = compute_devices(s.ollama_log)
            snap["compute_devices"] = devs
            cpu_only = devs is not None and all(d == "cpu" for d in devs)
            for m in ps:
                size, vr = int(m.get("size") or 0), int(m.get("size_vram") or 0)
                gpu_pct = 0 if cpu_only else (round(100.0 * vr / size) if size else 0)
                # بعض إصدارات Ollama ترجّع size_vram > 0 حتى لو جهاز الحساب الوحيد هو المعالج ← نصدّق قائمة أجهزة Ollama نفسها
                loaded[m.get("name")] = {"name": m.get("name"), "size": size, "size_vram": vr, "gpu_pct": gpu_pct,
                                         "processor": ("CPU" + (" (Ollama: جهاز الحساب الوحيد = المعالج)" if vr else "")) if cpu_only else
                                         "GPU" if gpu_pct >= 99 else "CPU" if gpu_pct <= 0 else "%d%% GPU / %d%% CPU" % (gpu_pct, 100 - gpu_pct),
                                         "expires_at": m.get("expires_at"), "context": m.get("context_length")}
            snap["loaded"] = list(loaded.values())
            names = set()
            for m in tags:
                nm = m.get("name", "")
                names.add(nm)
                d = m.get("details") or {}
                cloud = is_cloud_model(m)
                busy = [i for i in inflight if i.get("model") == nm]
                err = last_err.get(nm)
                if cloud:
                    state = "excluded"
                elif busy and nm in loaded:
                    state = "running"
                elif busy:
                    state = "loading"
                elif err and time.time() - err["ts"] < 120 and not any(c["ok"] and c["model"] == nm and c["ts"] > err["ts"] for c in recent):
                    state = "error"
                elif nm in loaded:
                    state = "idle"
                else:
                    state = "not_loaded"
                row = {"name": nm, "size": int(m.get("size") or 0), "params": d.get("parameter_size"), "quant": d.get("quantization_level"),
                       "family": d.get("family"), "format": d.get("format"), "digest": (m.get("digest") or "")[:12], "modified": m.get("modified_at"),
                       "cloud": cloud, "location": "Cloud (مستبعد)" if cloud else "Local", "loaded": nm in loaded,
                       "processor": loaded.get(nm, {}).get("processor"), "state": state, "selected": nm == snap["selected"],
                       "required": any(_same(nm, q) for q in req),
                       "calls": (usage.get("models", {}).get(nm) or {}).get("calls", 0)}
                if err and state == "error":
                    row["err"] = err.get("err")
                (snap["excluded_cloud"] if cloud else snap["installed"]).append(row)
            snap["missing"] = [q for q in req if not any(_same(n, q) for n in names)]
        # النموذج النشط = اللي عليه طلب مفتوح الحين؛ لو ما فيه ← المختار (مع توضيح إنه مو شغّال)
        if inflight:
            a = max(inflight, key=lambda i: i["since"])
            row = next((m for m in snap["installed"] if m["name"] == a["model"]), {})
            snap["active"] = {"name": a["model"], "agent": a["agent"], "task": a["task"], "since": a["since"], "kind": a.get("kind"),
                              "state": row.get("state") or ("running" if ol["connected"] else "error"), "loaded": row.get("loaded", False),
                              "processor": row.get("processor"), "size": row.get("size"), "params": row.get("params"), "quant": row.get("quant"),
                              "digest": row.get("digest"), "location": "Local"}
        elif snap["selected"]:
            row = next((m for m in snap["installed"] if m["name"] == snap["selected"]), {})
            snap["active"] = {"name": snap["selected"], "agent": None, "task": None, "since": None,
                              "state": "error" if not ol["connected"] else row.get("state", "not_loaded"),
                              "loaded": row.get("loaded", False), "processor": row.get("processor"), "size": row.get("size"),
                              "params": row.get("params"), "quant": row.get("quant"), "digest": row.get("digest"), "location": "Local"}
        last_call = recent[-1] if recent else None
        snap["router"] = {"selected": snap["selected"], "last_call": last_call, "inflight": inflight,
                          "calls_per_model": {k: v.get("calls", 0) for k, v in (usage.get("models") or {}).items()},
                          "embed_model": getattr(r, "embed_model", None) or EMBED_MODEL}
        # الوكلاء: حالتهم من النظام + آخر نموذج استخدموه من العدّاد
        ua = usage.get("agents") or {}
        if core is not None:
            try:
                for a in sorted(core.agent_objs(), key=lambda a: (a.status != "active", a.name)):
                    u = ua.get(a.name) or {}
                    snap["agents"].append({"name": a.name, "kind": a.kind, "status": a.status, "status_ar": AGENT_STATES.get(a.status, a.status),
                                           "last_model": u.get("last_model"), "calls": u.get("calls", 0), "tokens": u.get("in", 0) + u.get("out", 0),
                                           "last": u.get("last")})
            except Exception:                                     # noqa: BLE001
                pass
        names = {a["name"] for a in snap["agents"]}
        for k, u in ua.items():                                   # أنظمة مو وكلاء (المنسّق، الذاكرة، البحث…)
            if k not in names:
                snap["agents"].append({"name": k, "kind": "system", "status": "system", "status_ar": "نظام", "last_model": u.get("last_model"),
                                       "calls": u.get("calls", 0), "tokens": u.get("in", 0) + u.get("out", 0), "last": u.get("last")})
        snap["intel"] = intel_view(core)
        snap["overall"] = s._overall(snap)
        return snap

    def _overall(s, snap):
        if not snap["ollama"]["local"]:
            return {"level": "error", "msg": "عنوان Ollama مو محلي — مرفوض"}
        if not snap["ollama"]["connected"]:
            return {"level": "error", "msg": "Ollama غير متصل — البوت يكمل بدون نماذج لغوية"}
        if snap["missing"]:
            return {"level": "warn", "msg": "نماذج مطلوبة ناقصة: %s" % "، ".join(snap["missing"])}
        if not snap["installed"]:
            return {"level": "warn", "msg": "ما فيه نموذج محلي مثبت"}
        return {"level": "ok", "msg": "كل شي محلي وشغّال"}


EVAL_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "eval_results", "latest.json")


def intel_view(core):
    """مركز التحكم (5.9): كل قيمة من سجل حقيقي كتبه النظام — آخر عمليات التفكير (المرشحين، أدلتهم، حكم التحقق، القرار)،
    الدروس واختباراتها، نقاط الضعف المحسوبة من النتائج الفعلية، آخر تقييم مستقل، والموارد. لو ما فيه سجل ← قائمة فاضية، مو قيم وهمية."""
    out = {"recent": [], "lessons": {"candidate": 0, "proven": 0, "rejected": 0}, "trials": [], "weak": [], "eval": None, "res": None}
    try:
        if os.path.exists(EVAL_FILE):
            import json
            out["eval"] = json.load(open(EVAL_FILE, encoding="utf-8"))
    except Exception:                                             # noqa: BLE001
        pass
    if core is None:
        return out
    st = core.st
    try:
        R = st.kv_get("reason_recent", []) or []
        out["recent"] = list(reversed(R[-12:]))
        by = {}
        for r in R:
            d = by.setdefault(r["type"], {"type": r["type"], "n": 0, "verified": 0, "calls": 0, "stopped": 0, "why": {}})
            d["n"] += 1
            d["verified"] += bool(r["verified"])
            d["calls"] += r.get("calls", 0)
            d["stopped"] += bool(r.get("stopped"))
            for c in r.get("cands", []):
                if not c.get("ok"):
                    for w in str(c.get("why", "")).split("؛ "):
                        if w.strip():
                            d["why"][w.strip()[:60]] = d["why"].get(w.strip()[:60], 0) + 1
        for d in by.values():
            d["top_why"] = sorted(d.pop("why").items(), key=lambda kv: -kv[1])[:2]
        out["weak"] = sorted(by.values(), key=lambda d: d["verified"] / float(d["n"]))
        for state in ("candidate", "proven", "rejected"):
            out["lessons"][state] = st.val("SELECT COUNT(*) FROM knowledge WHERE tags LIKE ?", ('%%"lesson:%s"%%' % state,)) or 0
        out["trials"] = list(reversed((st.kv_get("lesson_trials", []) or [])[-8:]))
        out["trial_text"] = {str(t["lesson"]): (st.val("SELECT title FROM knowledge WHERE id=?", (t["lesson"],)) or "")[:120] for t in out["trials"]}
    except Exception:                                             # noqa: BLE001
        pass
    try:
        out["res"] = core.res.snapshot()
    except Exception:                                             # noqa: BLE001
        pass
    out.update(evolution_view(core))
    return out


def evolution_view(core):
    """نظام التطوّر الذاتي (6.0): الأدوار والتسلسل، مسار المهارات، فريق المطوّرين، الأولويات، الطابور، النشاط الذاتي، نمو المعرفة.
    كل رقم من جدول حقيقي؛ لو الجدول فاضي ← قائمة فاضية."""
    out = {"roles": [], "skills": None, "dev": None, "priorities": [], "queue": [], "auto": [], "growth": [], "cycle": None, "agents": [],
           "findings": [], "agent_perf": None}
    st = core.st
    for k, fn in (("roles", lambda: __import__("zintchi_ai.roles", fromlist=["x"]).tree(__import__("zintchi_ai.roles", fromlist=["x"]).report(core))),
                  ("skills", lambda: core.skillf.view() if getattr(core, "skillf", None) else None),
                  ("dev", lambda: core.devteam.view() if getattr(core, "devteam", None) else None),
                  ("priorities", lambda: (st.kv_get("priorities") or {}).get("items", [])),
                  ("queue", lambda: [dict(zip(("kind", "agent", "status", "priority", "created"), r)) for r in st.rows(
                      "SELECT kind, agent, status, priority, created FROM tasks WHERE status IN ('running','queued') ORDER BY status DESC, priority DESC "
                      "LIMIT 12")]),
                  ("auto", lambda: [dict(zip(("ts", "kind", "agent", "msg"), r)) for r in st.rows(
                      "SELECT ts, kind, agent, msg FROM activity WHERE kind IN ('skills','code_evolution','learning','forge','research','knowledge','discovery') "
                      "ORDER BY id DESC LIMIT 15")]),
                  ("growth", lambda: [{"day": int(d), "n": n} for d, n in st.rows(
                      "SELECT CAST(ts/86400 AS INTEGER) AS d, COUNT(*) FROM knowledge WHERE ts>? GROUP BY d ORDER BY d", (time.time() - 7 * 86400,))]),
                  ("cycle", lambda: st.kv_get("daily")),
                  ("agents", lambda: __import__("zintchi_ai.agentnet", fromlist=["x"]).view(core)),
                  ("findings", lambda: __import__("zintchi_ai.triage", fromlist=["x"]).Triage(core).view()),
                  ("agent_perf", lambda: st.kv_get("agent_perf"))):
        try:
            out[k] = fn()
        except Exception:                                         # noqa: BLE001 — قسم ما يقدر يقرأ ← يبقى فاضي (مو رقم وهمي)
            pass
    return out


LOG_OLLAMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs", "ollama.log")


def compute_devices(path=None):
    """أجهزة الحساب اللي Ollama نفسه أعلنها بسجله («inference compute … library=cpu|cuda|rocm|vulkan»).
    متاح لما المشغّل هو اللي شغّل Ollama (السجل عندنا). None = ما نعرف ← نعتمد size_vram."""
    p = path or LOG_OLLAMA
    try:
        with open(p, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None
    start = max((i for i, ln in enumerate(lines) if "discovering available GPUs" in ln), default=-1)   # آخر تشغيل بس
    devs = [m.group(1) for ln in lines[start + 1:] if "inference compute" in ln for m in [re.search(r"library=(\w+)", ln)] if m]
    return devs or None


def short_text(snap):
    """سطر مختصر لتيليجرام/السجل — بدون أسرار."""
    ol, tok = snap["ollama"], (snap.get("tokens") or {})
    a = snap.get("active") or {}
    st = {"running": "يشتغل", "loading": "يتحمّل", "idle": "محمّل بالذاكرة (خامل)", "not_loaded": "مختار — مو محمّل", "error": "خطأ"}
    t, d = tok.get("total") or {}, tok.get("today") or {}
    lines = ["🔌 Ollama: %s%s" % ("متصل ✅ (%s ms)" % ol["latency_ms"] if ol["connected"] else "غير متصل ❌", " · v%s" % ol["version"] if ol.get("version") else ""),
             "🧠 النموذج: %s" % ("%s — %s%s" % (a["name"], st.get(a.get("state"), a.get("state")), " · %s" % a["processor"] if a.get("processor") else "")
                               if a.get("name") else "ما انختار نموذج بعد"),
             "📦 مثبت: %d محلي%s%s" % (len(snap["installed"]), " · مستبعد سحابي: %d" % len(snap["excluded_cloud"]) if snap["excluded_cloud"] else "",
                                       " · ناقص: %s" % "، ".join(snap["missing"]) if snap["missing"] else ""),
             "🔢 رموز محلية: اليوم %s · الكل %s (%s استدعاء) · المدفوعة: 0" % (_n(d.get("total", 0)), _n(t.get("total", 0)), _n(t.get("calls", 0))),
             "%s %s" % ({"ok": "🟢", "warn": "🟡", "error": "🔴"}[snap["overall"]["level"]], snap["overall"]["msg"])]
    return "\n".join(lines)


def _same(name, want):
    """«nomic-embed-text» = «nomic-embed-text:latest»."""
    a, b = name if ":" in name else name + ":latest", want if ":" in want else want + ":latest"
    return a == b


def _n(x):
    x = int(x or 0)
    return "%.1fM" % (x / 1e6) if x >= 1e6 else "%.1fK" % (x / 1e3) if x >= 1e4 else str(x)
