# -*- coding: utf-8 -*-
"""MODEL ROUTER — يختار النموذج المناسب لكل مهمة.
• نماذج محلية مجانية عبر Ollama (لو مثبّت) — مناسبة لـ RTX 5060 (8GB): نماذج 1.5B–8B بضغط q4.
• لو ما فيه نموذج (أو بدون إنترنت/Ollama): بديل محلي بدون نموذج لغوي (قواعد + إحصاء) — النظام يشتغل كامل بدونه.
• ما يفترض إن الأكبر أفضل: يقيس نجاح وسرعة كل نموذج لكل نوع مهمة ويفضّل الأنجح."""
import json
import re
import threading
import time
import urllib.request

# نوع المهمة ← (الحد الأقصى لحجم النموذج بالمليار، يحتاج JSON؟)
TASKS = {"classify": (4, True), "extract": (8, True), "summarize": (4, False), "plan": (9, True), "code": (9, False), "critique": (9, True)}
RECOMMENDED = [("qwen2.5:7b-instruct", "تحليل وتخطيط وكتابة كود — ~4.7GB VRAM"), ("llama3.2:3b", "مهام سريعة وتصنيف — ~2GB"),
               ("qwen2.5:1.5b-instruct", "تصنيف خفيف — ~1GB"), ("nomic-embed-text", "Embedding للبحث الدلالي — ~0.3GB")]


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

        def score(m):
            st = s.stats.get("%s|%s" % (m["name"], task), {"ok": 1, "n": 2, "ms": 3000})
            return (st["ok"] + 1) / (st["n"] + 2) - 0.00002 * st["ms"] - (0.02 * m["b"] if task in ("classify", "summarize") else 0)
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
        want_json = TASKS.get(task, (0, False))[1] if want_json is None else want_json
        if not s.sem.acquire(timeout=timeout):
            return None
        t0 = time.time()
        try:
            body = {"model": model, "prompt": prompt, "system": system, "stream": False, "options": {"temperature": 0.2, "num_ctx": 4096}}
            if want_json:
                body["format"] = "json"
            out = s._http("/api/generate", body, timeout).get("response", "")
            res = json.loads(out) if want_json else out
            s._record(model, task, True, int(1000 * (time.time() - t0)))
            return res
        except Exception as e:
            s._record(model, task, False, int(1000 * (time.time() - t0)))
            s.err = "%s: %s" % (model, type(e).__name__)
            return None
        finally:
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

    def status(s):
        s.probe()
        return {"enabled": s.enabled, "models": s.models, "embed": s.embed_model, "err": s.err, "fallback": not s.models,
                "stats": s.stats, "recommended": RECOMMENDED}
