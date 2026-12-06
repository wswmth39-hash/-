# -*- coding: utf-8 -*-
"""MODEL ROUTER — يختار النموذج المناسب لكل مهمة.
• نماذج محلية مجانية عبر Ollama (لو مثبّت). النموذج الأساسي: Qwen 3.5 (qwen3.5:9b ~6.6GB يناسب RTX 5060 8GB، و qwen3.5:4b للمهام السريعة).
• لو Ollama شغّال وما فيه Qwen 3.5: ينزّله بنفسه بالخلفية مرة وحدة (auto_pull) — البوت ما ينتظره.
• Qwen 3.5 «يفكّر» قبل ما يرد افتراضيًا — نطفي التفكير (think=false) عشان الرد يكون سريع و JSON نظيف.
• لو ما فيه نموذج (أو بدون إنترنت/Ollama): بديل محلي بدون نموذج لغوي (قواعد + إحصاء) — النظام يشتغل كامل بدونه.
• ما يفترض إن الأكبر أفضل: يقيس نجاح وسرعة كل نموذج لكل نوع مهمة ويفضّل الأنجح.
• محلي فقط (5.8): كل طلب يمر من _http، واللي يرفض أي عنوان مو على نفس الجهاز. نماذج Ollama السحابية (-cloud) تنستبعد ولا تنزل.
  ما فيه أي مزوّد مدفوع بالكود ← رموز API المدفوعة = 0 دائمًا. الرموز المحلية تنعد فعليًا من رد Ollama (prompt_eval_count/eval_count)."""
import collections
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request

# نوع المهمة ← (الحد الأقصى لحجم النموذج بالمليار، يحتاج JSON؟)
TASKS = {"classify": (4, True), "extract": (8, True), "summarize": (4, False), "plan": (9, True), "code": (9, False), "critique": (9, True)}
ROLE_OF = {"classify": "understand", "extract": "extract", "summarize": "format", "plan": "direct", "code": "program", "critique": "review"}
RECOMMENDED = [("qwen3.5:9b", "Qwen 3.5 — التحليل والتخطيط وكتابة الكود (الأساسي) — ~6.6GB"),
               ("qwen3.5:4b", "Qwen 3.5 — المهام السريعة والتصنيف — ~3.4GB"),
               ("nomic-embed-text", "Embedding للبحث الدلالي — ~0.3GB")]
PREFERRED_FAMILY = "qwen3.5"
EMBED_MODEL = "nomic-embed-text"
DEFAULT_URL = "http://127.0.0.1:11434"
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


class LocalOnlyError(PermissionError):
    """طلب لنموذج على عنوان مو محلي ← مرفوض (ما نرسل ولا بايت)."""


def is_local_url(url):
    try:
        u = urllib.parse.urlsplit(str(url or ""))
        return u.scheme == "http" and (u.hostname or "") in LOCAL_HOSTS
    except ValueError:
        return False


def ollama_url():
    """عنوان Ollama: الافتراضي 127.0.0.1:11434. ZINTCHI_OLLAMA_URL يُقبل **بس** لو محلي (منفذ ثاني) — أي عنوان خارجي يتجاهل."""
    u = (os.environ.get("ZINTCHI_OLLAMA_URL") or "").strip().rstrip("/")
    return u if u and is_local_url(u) else DEFAULT_URL


def is_cloud_model(m):
    """نموذج Ollama سحابي (يشتغل على سيرفرات ollama.com): الوسم فيه cloud (مثل gpt-oss:120b-cloud) أو Ollama يرجّعه كبعيد."""
    name = (m.get("name") or m.get("model") or "") if isinstance(m, dict) else str(m or "")
    n = name.lower()
    tag = n.split(":", 1)[1] if ":" in n else ""
    if "cloud" in tag or n.endswith("-cloud"):
        return True
    return bool(isinstance(m, dict) and (m.get("remote_host") or m.get("remote_model")))


def hw_vram_gb():
    """ذاكرة كرت الشاشة الفعلية (NVIDIA عبر nvidia-smi). ما فيه كرت/ما انعرف ← 0."""
    try:
        from .monitor import gpu
        g = gpu()
        return round(g["total"] / 1024.0, 1) if g else 0.0
    except Exception:                                       # noqa: BLE001
        return 0.0


def required_models(vram_gb=None):
    """النماذج المطلوبة فعلًا (ما ننزّل غيرها): الأساسي حسب كرت الشاشة الحقيقي + نموذج البحث الدلالي."""
    return [default_model(hw_vram_gb() if vram_gb is None else vram_gb), EMBED_MODEL]


AGENT_NAMES = {"SkillCreator": "صانع المهارات", "Research": "الباحث", "Learner": "المتعلّم", "CodeEvolution": "تطوير الكود الذاتي",
               "ToolForge": "مصنع الأدوات", "Forge": "مصنع الأدوات", "Orchestrator": "منسّق التفكير", "ResourceIntel": "مراقب الموارد",
               "Benchmark": "مقياس التفكير"}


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
    def __init__(s, store, url=None, enabled=True, vram_gb=None):
        # vram_gb: لو انعطى صراحة نستخدمه؛ وإلا فلتر الحجم يبقى 8 (زي قبل) والنموذج اللي ينزّل يتحدد من كرت الشاشة الحقيقي
        s.store, s.url, s.enabled, s.vram_gb = store, (url or ollama_url()).rstrip("/"), enabled, 8 if vram_gb is None else vram_gb
        s._vram_given = vram_gb is not None
        s.models, s.embed_model, s.t_probe, s.err = [], None, 0.0, ""
        s.excluded = []                       # نماذج سحابية انستبعدت
        if not is_local_url(s.url):           # محلي فقط: عنوان خارجي ← الموجّه يتعطّل بدل ما يرسل لبرا
            s.enabled, s.err = False, "عنوان النموذج مو محلي (%s) — مرفوض، النماذج محلية فقط" % s.url
        s.stats = store.kv_get("model_stats", {}) or {}
        s.lk = threading.Lock()
        s.pull = {"state": "", "model": "", "err": "", "t": 0.0}
        s.sem = threading.Semaphore(1)       # نموذج ثقيل واحد بنفس الوقت (16GB RAM)
        # عدّاد الرموز المحلي (من رد Ollama نفسه) — يبقى بعد إعادة التشغيل
        u = store.kv_get("token_usage") or {}
        s.usage = {"since": u.get("since") or time.time(), "models": u.get("models") or {}, "agents": u.get("agents") or {}, "days": u.get("days") or {},
                   "blocked_remote": u.get("blocked_remote", 0)}
        s.recent = collections.deque(maxlen=40)
        s.inflight = {}
        s.picks = {}                          # آخر اختيار لكل مهمة/دور: النموذج + السبب
        s._tl = threading.local()
        s._t_save = 0.0

    # ---------------- كل طلب لـ Ollama يمر من هنا ----------------
    def _http(s, path, body=None, timeout=60):
        if not is_local_url(s.url):
            with s.lk:
                s.usage["blocked_remote"] = s.usage.get("blocked_remote", 0) + 1
            raise LocalOnlyError("النماذج محلية فقط — رفضت الطلب لـ %s" % s.url)
        gen = path == "/api/generate" and isinstance(body, dict) and body.get("prompt") is not None
        emb = path == "/api/embeddings"
        if path in ("/api/pull", "/api/generate", "/api/chat", "/api/embeddings", "/api/embed") and isinstance(body, dict) and \
                is_cloud_model(body.get("model") or body.get("name") or ""):
            with s.lk:
                s.usage["blocked_remote"] = s.usage.get("blocked_remote", 0) + 1
            raise LocalOnlyError("نموذج سحابي ممنوع (يشتغل على سيرفر خارجي): %s" % (body.get("model") or body.get("name")))
        key = None
        if gen or emb:
            who = s._caller()
            key = object()
            with s.lk:
                s.inflight[key] = {"model": body.get("model"), "agent": who["agent"], "task": who["task"], "since": time.time(), "kind": "embed" if emb else "generate"}
        t0, res, err = time.time(), None, None
        try:
            req = urllib.request.Request(s.url + path, data=json.dumps(body).encode() if body is not None else None,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                res = json.loads(r.read().decode())
            return res
        except Exception as e:                              # noqa: BLE001 — ينسجل ويرجع يطيح للمستدعي كالعادة
            err = "%s: %s" % (type(e).__name__, str(e)[:120])
            raise
        finally:
            if key is not None:
                with s.lk:
                    info = s.inflight.pop(key, None) or {}
                s._account(info, res, err, int(1000 * (time.time() - t0)))

    def _caller(s):
        """مين طلب النموذج (الوكيل والمهمة) — من مكدس الاستدعاء، بدون ما نغيّر واجهة أي وكيل.
        الأولوية: وكيل فعلي (كائن عنده id/kind/goal) ← المنسّق ← أول كلاس طلب."""
        task = getattr(s._tl, "task", None)
        f, first, depth = sys._getframe(2), None, 0
        while f is not None and depth < 40:
            depth += 1
            fn = f.f_code.co_filename.replace("\\", "/")
            base = fn.rsplit("/", 1)[-1]
            if base == "models.py" or (base == "rbench.py" and f.f_code.co_name in ("http", "tool")):
                f = f.f_back
                continue
            obj = f.f_locals.get("s", f.f_locals.get("self"))
            if obj is not None and all(hasattr(obj, k) for k in ("id", "kind", "goal")):
                return {"agent": "%s" % (getattr(obj, "name", None) or obj.id), "task": task}
            if base == "reason.py" and first is None:
                first = "Orchestrator"
                task = f.f_locals.get("role") or task
            elif base == "rbench.py":
                return {"agent": "Benchmark", "task": task}
            elif first is None:
                first = type(obj).__name__ if obj is not None and not isinstance(obj, (dict, list, tuple, str, int, float)) else base[:-3]
            f = f.f_back
        return {"agent": first or "?", "task": task}

    def _account(s, info, res, err, ms):
        """يسجّل الاستدعاء: رموز الإدخال والإخراج **من رد Ollama** (مو تقدير)، لكل نموذج ولكل وكيل ولكل يوم."""
        res = res if isinstance(res, dict) else {}
        tin, tout = int(res.get("prompt_eval_count") or 0), int(res.get("eval_count") or 0)
        model, agent = info.get("model") or "?", info.get("agent") or "?"
        day = time.strftime("%Y-%m-%d")
        with s.lk:
            m = s.usage["models"].setdefault(model, {"calls": 0, "in": 0, "out": 0, "ms": 0, "errors": 0, "last": 0})
            m["calls"] += 1
            m["in"] += tin
            m["out"] += tout
            m["ms"] += ms
            m["errors"] += bool(err)
            m["last"] = time.time()
            a = s.usage["agents"].setdefault(agent, {"calls": 0, "in": 0, "out": 0, "models": {}, "last_model": None, "last": 0})
            a["calls"] += 1
            a["in"] += tin
            a["out"] += tout
            a["models"][model] = a["models"].get(model, 0) + 1
            a["last_model"], a["last"] = model, time.time()
            d = s.usage["days"].setdefault(day, {"calls": 0, "in": 0, "out": 0})
            d["calls"] += 1
            d["in"] += tin
            d["out"] += tout
            for k in sorted(s.usage["days"])[:-30]:
                s.usage["days"].pop(k, None)
            s.recent.append({"ts": time.time(), "model": model, "agent": agent, "task": info.get("task"), "kind": info.get("kind"), "in": tin, "out": tout,
                             "ms": ms, "ok": err is None, "err": err})
            snap = json.loads(json.dumps(s.usage))
        if time.time() - s._t_save > 5 or err:
            s._t_save = time.time()
            try:
                s.store.kv_set("token_usage", snap)
            except Exception:                               # noqa: BLE001 — العدّاد ما يطيّح الاستدعاء
                pass

    def usage_summary(s):
        with s.lk:
            u = json.loads(json.dumps(s.usage))
            recent = list(s.recent)
        tot = {"calls": sum(m["calls"] for m in u["models"].values()), "in": sum(m["in"] for m in u["models"].values()),
               "out": sum(m["out"] for m in u["models"].values())}
        tot["total"] = tot["in"] + tot["out"]
        today = u["days"].get(time.strftime("%Y-%m-%d"), {"calls": 0, "in": 0, "out": 0})
        # المدفوع: ما فيه أي مسار لمزوّد مدفوع، وأي طلب لعنوان غير محلي ينرفض قبل ما يطلع (blocked_remote يعدّ المحاولات)
        return {"since": u["since"], "total": tot, "today": dict(today, total=today["in"] + today["out"]), "models": u["models"], "agents": u["agents"],
                "paid": {"tokens": 0, "calls": 0, "providers": [], "blocked_remote_attempts": u.get("blocked_remote", 0)}, "recent": recent[-15:]}

    def note_pick(s, task, model, reason):
        s.picks[task] = {"model": model, "reason": reason, "ts": time.time()}
        s.last_model = model                  # «المختار» حاليًا (مو بالضرورة محمّل أو شغّال)

    def probe(s, force=False):
        if not s.enabled:
            s.models = []
            return []
        if not force and time.time() - s.t_probe < 300:
            return s.models
        s.t_probe = time.time()
        try:
            tags = s._http("/api/tags", timeout=3).get("models", [])
            ms, excl = [], []
            for m in tags:
                nm = m.get("name", "")
                if is_cloud_model(m):            # سحابي ← مستبعد (ما يشتغل محليًا)
                    excl.append(nm)
                    continue
                sz = _size_b(nm, m.get("size"))
                if "embed" in nm:
                    s.embed_model = nm
                    continue
                if sz <= s.vram_gb + 1:          # ما نحمّل نموذج أكبر من كرت الشاشة
                    ms.append({"name": nm, "b": sz})
            s.models, s.err, s.excluded = sorted(ms, key=lambda x: x["b"]), "", excl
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
            pick = min(good, key=lambda m: Q[m["name"]].get("sec", 1e9))["name"]
            s.note_pick(task, pick, "دقة مقاسة %.0f%% — الأسرع بين الأدق (ضمن 5 نقاط)" % (100 * Q[pick]["acc"]))
            return pick

        def score(m):                      # بدون قياس: الحجم المناسب للمهمة (المهام الخفيفة ← الأصغر، التخطيط والكود ← الأكبر المسموح)
            fam = 0.15 if m["name"].startswith(PREFERRED_FAMILY) else 0.0
            light = task in ("classify", "summarize")
            return fam + (-m["b"] if light else m["b"])
        pick = max(cands, key=score)["name"]
        light = task in ("classify", "summarize")
        s.note_pick(task, pick, "بدون قياس: %s (حد المهمة %sB، %d نموذج مناسب)" % ("مهمة خفيفة ← الأصغر" if light else "الأكبر المسموح", cap, len(cands)))
        return pick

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
        s._tl.task = task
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
        s._tl.task = None
        s.last_model = model
        t0 = time.time()
        try:
            body = {"model": model, "prompt": prompt, "system": system, "stream": False, "think": bool(think),
                    "options": {"temperature": temperature, "num_ctx": 8192, "num_predict": max_tokens, "seed": seed}}
            if want_json:
                body["format"] = "json"
            r = s._http("/api/generate", body, timeout)
            out = strip_think(r.get("response", ""))
            meta["tokens"] = int(r.get("eval_count") or 0) + int(r.get("prompt_eval_count") or 0)
            meta["out_tokens"] = int(r.get("eval_count") or 0)
            meta["truncated"] = meta["out_tokens"] >= max_tokens - 2          # انقطع عند حد الإخراج (المستدعي يقرر يمدّد)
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
        model = model or default_model(s.vram_gb if s._vram_given else hw_vram_gb())   # قبل: 8 ثابت ← كان ينزّل 9B حتى بدون كرت شاشة
        if is_cloud_model(model):
            s.pull.update(state="failed", model=model, err="نموذج سحابي — ممنوع")
            return s.pull
        s.pull.update(state="pulling", model=model, err="", t=time.time())

        def run():
            try:
                r = s._http("/api/pull", {"model": model, "stream": False}, timeout=6 * 3600)
                ok = (r or {}).get("status") == "success"
                s.pull.update(state="done" if ok else "failed", err="" if ok else str(r)[:200])
                if ok and s.embed_model is None:
                    try:
                        s._http("/api/pull", {"model": EMBED_MODEL, "stream": False}, timeout=3600)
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
        return {"enabled": s.enabled, "models": s.models, "embed": s.embed_model, "err": s.err, "fallback": not s.models, "url": s.url,
                "excluded_cloud": list(s.excluded), "local_only": is_local_url(s.url),
                "stats": s.stats, "recommended": RECOMMENDED, "pull": dict(s.pull), "preferred": PREFERRED_FAMILY}
