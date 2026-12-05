# -*- coding: utf-8 -*-
"""MODEL ROUTER — يختار النموذج المناسب لكل مهمة.
• نماذج محلية مجانية عبر Ollama (لو مثبّت). النموذج الأساسي: Qwen 3.5 (qwen3.5:9b ~6.6GB يناسب RTX 5060 8GB، و qwen3.5:4b للمهام السريعة).
• لو Ollama شغّال وما فيه Qwen 3.5: ينزّله بنفسه بالخلفية مرة وحدة (auto_pull) — البوت ما ينتظره.
• Qwen 3.5 «يفكّر» قبل ما يرد افتراضيًا — نطفي التفكير (think=false) عشان الرد يكون سريع و JSON نظيف.
• لو ما فيه نموذج (أو بدون إنترنت/Ollama): بديل محلي بدون نموذج لغوي (قواعد + إحصاء) — النظام يشتغل كامل بدونه.
• ما يفترض إن الأكبر أفضل: يقيس نجاح وسرعة كل نموذج لكل نوع مهمة ويفضّل الأنجح."""
import json
import re
import threading
import time
import urllib.request

# نوع المهمة ← (الحد الأقصى لحجم النموذج بالمليار، يحتاج JSON؟)
TASKS = {"classify": (4, True), "extract": (8, True), "summarize": (4, False), "plan": (9, True), "code": (9, False), "critique": (9, True)}
ROLE_OF = {"classify": "understand", "extract": "extract", "summarize": "format", "plan": "direct", "code": "program", "critique": "review"}
RECOMMENDED = [("qwen3.5:9b", "Qwen 3.5 — التحليل والتخطيط وكتابة الكود (الأساسي) — ~6.6GB"),
               ("qwen3.5:4b", "Qwen 3.5 — المهام السريعة والتصنيف — ~3.4GB"),
               ("nomic-embed-text", "Embedding للبحث الدلالي — ~0.3GB")]
PREFERRED_FAMILY = "qwen3.5"


def default_model(vram_gb):
    """النموذج اللي ينزّله تلقائيًا: 9B لو كرت الشاشة 7GB+ وإلا 4B."""
    return "qwen3.5:9b" if (vram_gb or 0) >= 7 else "qwen3.5:4b"


def strip_think(t):
    return re.sub(r"<think>.*?</think>", "", t or "", flags=re.S).strip()


def _size_b(name, size_bytes):
    m = re.search(r"(\d+(?:\.\d+)?)b\b", name.lower())
    if m:
        return float(m.group(1))
    return round((size_bytes or 0) / 0.6e9, 1) if size_bytes else 7.0   # تقدير من حجم الملف (q4 ≈ 0.6GB لكل مليار)


class ModelRouter:
    def __init__(s, store, url="http://127.0.0.1:11434", enabled=True, vram_gb=8):
        s.store, s.url, s.enabled, s.vram_gb = store, url.rstrip("/"), enabled, vram_gb
        s.models, s.embed_model, s.t_probe, s.err = [], None, 0.0, ""
        s.stats = store.kv_get("model_stats", {}) or {}
        s.lk = threading.Lock()
        s.pull = {"state": "", "model": "", "err": "", "t": 0.0}
        s.sem = threading.Semaphore(1)       # نموذج ثقيل واحد بنفس الوقت (16GB RAM)

    def _http(s, path, body=None, timeout=60):
        req = urllib.request.Request(s.url + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def probe(s, force=False):
        if not s.enabled:
            s.models = []
            return []
        if not force and time.time() - s.t_probe < 300:
            return s.models
        s.t_probe = time.time()
        try:
            tags = s._http("/api/tags", timeout=3).get("models", [])
            ms = []
            for m in tags:
                nm = m.get("name", "")
                sz = _size_b(nm, m.get("size"))
                if "embed" in nm:
                    s.embed_model = nm
                    continue
                if sz <= s.vram_gb + 1:          # ما نحمّل نموذج أكبر من كرت الشاشة
                    ms.append({"name": nm, "b": sz})
            s.models, s.err = sorted(ms, key=lambda x: x["b"]), ""
        except Exception as e:
            s.models, s.embed_model, s.err = [], None, "Ollama غير متاح (%s)" % type(e).__name__
        return s.models

    def pick(s, task):
        """أصغر نموذج يكفي المهمة، مع تفضيل اللي نجح أكثر فعليًا (نسبة المخرجات الصالحة) — مو الأكبر تلقائيًا."""
        ms = s.probe()
        if not ms:
            return None
        cap, _ = TASKS.get(task, (9, False))
        cands = [m for m in ms if m["b"] <= cap] or ms[:1]
        try:                         # ذاكرة كرت الشاشة الفاضية الحين: نموذج ما يركب = يقلب على المعالج ويبطّئ كل شي
            from .monitor import gpu
            g = gpu()
            if g and len(cands) > 1:
                free = g["total"] - g["used"]
                fits = [m for m in cands if m["name"] == getattr(s, "last_model", None) or m["b"] * 700 + 600 <= free]
                cands = fits or [min(cands, key=lambda m: m["b"])]
        except Exception:
            pass

        # 5.8 (تشخيص): قبل كان «النجاح» = المخرج انقرا (مو صحيح)، ومع التعادل max يرجع أصغر نموذج ← 0.8B لكل شي حتى التخطيط والكود.
        # الحين: الجودة من **دقة مقاسة** (kv model_quality من مقياس التفكير/المعايرة)، والسرعة تكسر التعادل بين المتقاربين بس.
        Q = (s.store.kv_get("model_quality", {}) or {}).get(ROLE_OF.get(task, "program")) or {}
        measured = [m for m in cands if m["name"] in Q]
        if measured:
            best = max(Q[m["name"]]["acc"] for m in measured)
            good = [m for m in measured if Q[m["name"]]["acc"] >= best - 0.05]
            return min(good, key=lambda m: Q[m["name"]].get("sec", 1e9))["name"]

        def score(m):                      # بدون قياس: الحجم المناسب للمهمة (المهام الخفيفة ← الأصغر، التخطيط والكود ← الأكبر المسموح)
            fam = 0.15 if m["name"].startswith(PREFERRED_FAMILY) else 0.0
            light = task in ("classify", "summarize")
            return fam + (-m["b"] if light else m["b"])
        return max(cands, key=score)["name"]

    def _record(s, model, task, ok, ms):
        with s.lk:
            k = "%s|%s" % (model, task)
            st = s.stats.setdefault(k, {"ok": 0, "n": 0, "ms": ms})
            st["n"] += 1
            st["ok"] += 1 if ok else 0
            st["ms"] = round(0.8 * st["ms"] + 0.2 * ms)
            s.store.kv_set("model_stats", s.stats)

    def generate(s, task, prompt, system="", want_json=None, timeout=120):
        """يرجع نص (أو dict لو JSON) — أو None لو ما فيه نموذج (والمستدعي يستخدم البديل بدون نموذج)."""
        model = s.pick(task)
        if model is None:
            return None
        s.last_model = model
        want_json = TASKS.get(task, (0, False))[1] if want_json is None else want_json
        if not s.sem.acquire(timeout=timeout):
            return None
        t0 = time.time()
        try:
            body = {"model": model, "prompt": prompt, "system": system, "stream": False, "think": False,
                    "options": {"temperature": 0.2, "num_ctx": 8192 if task in ("code", "plan") else 4096}}
            if want_json:
                body["format"] = "json"
            out = strip_think(s._http("/api/generate", body, timeout).get("response", ""))
            res = json.loads(out) if want_json else out
            s._record(model, task, True, int(1000 * (time.time() - t0)))
            return res
        except Exception as e:
            s._record(model, task, False, int(1000 * (time.time() - t0)))
            s.err = "%s: %s" % (model, type(e).__name__)
            return None
        finally:
            s.sem.release()

    def call(s, model, prompt, system="", want_json=False, max_tokens=700, temperature=0.2, think=False, timeout=600, seed=0):
        """استدعاء بنموذج محدد (للمنسّق: كل مرحلة تختار نموذجها). يرجع (المخرج أو None، {model, tokens, ms, err})."""
        meta = {"model": model, "tokens": 0, "ms": 0, "err": None}
        if not s.enabled or not model:
            meta["err"] = "no_model"
            return None, meta
        if not s.sem.acquire(timeout=timeout):
            meta["err"] = "busy"
            return None, meta
        t0 = time.time()
        try:
            body = {"model": model, "prompt": prompt, "system": system, "stream": False, "think": bool(think),
                    "options": {"temperature": temperature, "num_ctx": 8192, "num_predict": max_tokens, "seed": seed}}
            if want_json:
                body["format"] = "json"
            r = s._http("/api/generate", body, timeout)
            out = strip_think(r.get("response", ""))
            meta["tokens"] = int(r.get("eval_count") or 0) + int(r.get("prompt_eval_count") or 0)
            if want_json:
                out = json.loads(out)
            return out, meta
        except Exception as e:                                  # noqa: BLE001 — المستدعي يقرر البديل
            meta["err"] = "%s: %s" % (type(e).__name__, str(e)[:120])
            return None, meta
        finally:
            meta["ms"] = int(1000 * (time.time() - t0))
            s.sem.release()

    def embed(s, text):
        s.probe()
        if not s.embed_model:
            return None
        try:
            v = s._http("/api/embeddings", {"model": s.embed_model, "prompt": text[:2000]}, 30).get("embedding")
            return v if v else None
        except Exception:
            return None

    def has_preferred(s):
        return any(m["name"].startswith(PREFERRED_FAMILY) for m in s.models)

    def auto_pull(s, model=None, block=False):
        """لو Ollama شغّال وما فيه Qwen 3.5 ← ينزّله بالخلفية (مرة وحدة لكل تشغيل). يرجع حالة التنزيل."""
        if not s.enabled or s.pull["state"] in ("pulling", "done"):
            return s.pull
        s.probe(force=True)
        if s.err and not s.models and "غير متاح" in s.err:
            s.pull.update(state="no_ollama", err=s.err)
            return s.pull
        if s.has_preferred():
            s.pull.update(state="done", model=next(m["name"] for m in s.models if m["name"].startswith(PREFERRED_FAMILY)))
            return s.pull
        model = model or default_model(s.vram_gb)
        s.pull.update(state="pulling", model=model, err="", t=time.time())

        def run():
            try:
                r = s._http("/api/pull", {"model": model, "stream": False}, timeout=6 * 3600)
                ok = (r or {}).get("status") == "success"
                s.pull.update(state="done" if ok else "failed", err="" if ok else str(r)[:200])
                if ok and s.embed_model is None:
                    try:
                        s._http("/api/pull", {"model": "nomic-embed-text", "stream": False}, timeout=3600)
                    except Exception:
                        pass
            except Exception as e:
                s.pull.update(state="failed", err="%s: %s" % (type(e).__name__, e))
            s.t_probe = 0
            s.store.log("system", "🤖 تنزيل %s: %s" % (model, "تم ✅" if s.pull["state"] == "done" else "فشل — " + s.pull["err"]))
        if block:
            run()
        else:
            threading.Thread(target=run, name="ollama-pull", daemon=True).start()
        return s.pull

    def status(s):
        s.probe()
        return {"enabled": s.enabled, "models": s.models, "embed": s.embed_model, "err": s.err, "fallback": not s.models,
                "stats": s.stats, "recommended": RECOMMENDED, "pull": dict(s.pull), "preferred": PREFERRED_FAMILY}
