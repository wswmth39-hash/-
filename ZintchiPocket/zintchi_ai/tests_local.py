# -*- coding: utf-8 -*-
"""اختبارات «محلي فقط» الدائمة (5.8) — تفشل لو ظهر أي مسار سحابي أو مدفوع.
• فحص الكود: ما فيه أي مزوّد ذكاء مدفوع/مفاتيح API، وكل طلب لنموذج يمر من ModelRouter._http.
• الحارس: عنوان غير محلي ← مرفوض بدون ما يطلع ولا بايت. نماذج -cloud ← مستبعدة ولا تنزل ولا تُستدعى.
• عدّاد الرموز: الأرقام = اللي رجّعه Ollama بالضبط، لكل نموذج ولكل وكيل، وتبقى بعد إعادة التشغيل، والمدفوع = 0.
• المراقب: يفرّق بين «مختار» و«محمّل بالذاكرة» و«يشتغل الحين»، ويبين الانقطاع والرجوع.
كل هذا على سيرفر Ollama وهمي محلي (منفذ عشوائي) — ما يلمس Ollama الحقيقي."""
import json
import os
import re
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAID_HOSTS = r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis|api\.groq\.com|openrouter\.ai|api\.together\.|api\.mistral\.ai|" \
             r"api\.cohere\.|api\.deepseek\.com|api\.x\.ai|api\.perplexity\.ai|api-inference\.huggingface|bedrock-runtime|openai\.azure\.com|ollama\.com/api"
PAID_KEYS = r"OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|GOOGLE_API_KEY|GROQ_API_KEY|OPENROUTER_API_KEY|MISTRAL_API_KEY|OLLAMA_API_KEY|\bsk-[A-Za-z0-9]{20,}"
AI_PATHS = r"/api/(generate|chat|embeddings|embed|pull)\b|/v1/(chat/)?completions"


class FakeOllama:
    """Ollama وهمي: tags/ps/version/generate/pull/embeddings. generate يحمّل النموذج بـ ps ويرجّع عدّادات رموز معروفة."""

    def __init__(s, models=("qwen3.5:4b", "qwen3.5:2b", "gpt-oss:120b-cloud", "nomic-embed-text:latest"), delay=0.0):
        s.models, s.loaded, s.delay, s.seen, s.down = list(models), {}, delay, [], False
        s.gate = threading.Event()
        s.gate.set()
        me = s

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _j(self, code, d):
                b = json.dumps(d).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                me.seen.append(("GET", self.path, None))
                if self.path == "/api/version":
                    return self._j(200, {"version": "0.0-fake"})
                if self.path == "/api/tags":
                    return self._j(200, {"models": [{"name": m, "size": 3_400_000_000 if "4b" in m else 2_000_000_000, "digest": "abc123def4567890",
                                                     "details": {"parameter_size": "4B" if "4b" in m else "?", "quantization_level": "Q4_K_M",
                                                                 "family": "qwen"}} for m in me.models]})
                if self.path == "/api/ps":
                    return self._j(200, {"models": [{"name": m, "size": 3_000_000_000, "size_vram": v} for m, v in me.loaded.items()]})
                self._j(404, {})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                me.seen.append(("POST", self.path, body))
                if self.path == "/api/generate":
                    if body.get("prompt") is None:
                        me.loaded.pop(body.get("model"), None)
                        return self._j(200, {"done": True})
                    me.gate.wait(10)
                    time.sleep(me.delay)
                    me.loaded[body["model"]] = 0
                    return self._j(200, {"response": '{"ok": true}', "prompt_eval_count": 17, "eval_count": 5, "done": True})
                if self.path == "/api/embeddings":
                    return self._j(200, {"embedding": [0.1] * 8})
                if self.path == "/api/pull":
                    me.models.append(body.get("model"))
                    return self._j(200, {"status": "success"})
                self._j(404, {})
        s.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        s.srv.daemon_threads = True
        s.port = s.srv.server_address[1]
        s.url = "http://127.0.0.1:%d" % s.port
        threading.Thread(target=s.srv.serve_forever, daemon=True).start()

    def stop(s):
        s.srv.shutdown()
        s.srv.server_close()


class MemStore:
    def __init__(s):
        s.d = {}

    def kv_get(s, k, default=None):
        return json.loads(json.dumps(s.d[k])) if k in s.d else default

    def kv_set(s, k, v):
        s.d[k] = json.loads(json.dumps(v))

    def log(s, *a, **k):
        pass


def _src_files():
    out = []
    for d, _, fs in os.walk(ROOT):
        if any(x in d for x in ("__pycache__", "rbench_results", "runtime", "downloads", ".git", "bench_snapshot")):
            continue
        out += [os.path.join(d, f) for f in fs if f.endswith((".py", ".bat", ".sh", ".command", ".json")) and f != "tests_local.py"]
    return out


def run(verbose=True):
    res = []

    def check(c, name):
        res.append((bool(c), name))
        if verbose:
            print(("  ✓ " if c else "  ✗ ") + name)
    _run(check)
    return res


def _run(check):
    from . import models as M
    from .aimon import AIMonitor, short_text

    # ---------- 1) فحص الكود: ما فيه مسار مدفوع ----------
    files = _src_files()
    paid, keys, ai_calls = [], [], []
    for p in files:
        try:
            t = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        rel = os.path.relpath(p, ROOT)
        if re.search(PAID_HOSTS, t):
            paid.append(rel)
        if re.search(PAID_KEYS, t):
            keys.append(rel)
        if p.endswith(".py") and not os.path.basename(p).startswith("tests") and re.search(AI_PATHS, t) and rel.replace("\\", "/") not in (
                "zintchi_ai/models.py", "zintchi_ai/universe.py", "zintchi_launcher.py", "zintchi_ai/rbench.py"):
            ai_calls.append(rel)
    check(len(files) > 50 and not paid, "ما فيه أي عنوان مزوّد ذكاء مدفوع بالكود (%d ملف)%s" % (len(files), ": " + ", ".join(paid) if paid else ""))
    check(not keys, "ما فيه مفاتيح API مدفوعة بالكود%s" % (": " + ", ".join(keys) if keys else ""))
    check(not ai_calls, "كل طلبات النماذج من ModelRouter (أو المشغّل/المقياس المحليين)%s" % (": " + ", ".join(ai_calls) if ai_calls else ""))
    import ast
    tree = ast.parse(open(os.path.join(ROOT, "zintchi_ai", "universe.py"), encoding="utf-8").read())
    check(not any(isinstance(n, ast.Attribute) and n.attr == "urlopen" for n in ast.walk(tree)), "universe.py ما يتصل بـ Ollama مباشرة (عبر الموجّه)")
    src = open(os.path.join(ROOT, "zintchi_launcher.py"), encoding="utf-8").read()
    check('OLLAMA_HOST=host' in src and "0.0.0.0" not in src.replace("never 0.0.0.0", ""), "المشغّل يشغّل Ollama على 127.0.0.1 بس")

    # ---------- 2) الحارس المحلي ----------
    check(all(M.is_local_url(u) for u in ("http://127.0.0.1:11434", "http://localhost:1", "http://[::1]:5")) and
          not any(M.is_local_url(u) for u in ("https://ollama.com", "http://127.0.0.1.evil.com:1", "http://10.0.0.5:11434", "http://192.168.1.2:11434",
                                              "https://127.0.0.1:1", "ftp://127.0.0.1", "")), "تمييز العنوان المحلي (بدون خدع مثل 127.0.0.1.evil.com)")
    old = os.environ.get("ZINTCHI_OLLAMA_URL")
    try:
        os.environ["ZINTCHI_OLLAMA_URL"] = "http://api.example.com:11434"
        a = M.ollama_url()
        os.environ["ZINTCHI_OLLAMA_URL"] = "http://127.0.0.1:11500"
        b = M.ollama_url()
    finally:
        if old is None:
            os.environ.pop("ZINTCHI_OLLAMA_URL", None)
        else:
            os.environ["ZINTCHI_OLLAMA_URL"] = old
    check(a == M.DEFAULT_URL and b == "http://127.0.0.1:11500", "متغير البيئة يقبل منفذ محلي ثاني بس، والعنوان الخارجي يتجاهل")
    r = M.ModelRouter(MemStore(), url="http://203.0.113.9:11434")
    try:
        r._http("/api/tags", timeout=1)
        blocked = False
    except M.LocalOnlyError:
        blocked = True
    check(not r.enabled and blocked and r.usage_summary()["paid"]["blocked_remote_attempts"] == 1, "موجّه بعنوان خارجي ← معطّل ويرفض الطلب قبل ما يطلع")
    check(r.generate("classify", "hi") is None, "توليد بموجّه خارجي ← ما فيه (يرجع None بدل ما يرسل)")
    check(all(M.is_cloud_model(n) for n in ("gpt-oss:120b-cloud", "qwen3-coder:480b-cloud", "deepseek-v3.1:671b-cloud", "kimi-k2:1t-cloud", "x:cloud")) and
          not any(M.is_cloud_model(n) for n in ("qwen3.5:4b", "cloudy:1b", "nomic-embed-text:latest")) and
          M.is_cloud_model({"name": "foo:1b", "remote_host": "https://ollama.com:443"}), "كشف نماذج Ollama السحابية (الاسم أو remote_host)")

    # ---------- 3) على Ollama وهمي ----------
    fo = FakeOllama()
    try:
        st = MemStore()
        r = M.ModelRouter(st, url=fo.url)
        names = [m["name"] for m in r.probe(force=True)]
        check("gpt-oss:120b-cloud" not in names and "gpt-oss:120b-cloud" in r.excluded and "qwen3.5:4b" in names,
              "probe يستبعد النموذج السحابي ويسجّله كمستبعد")
        for path, body in (("/api/generate", {"model": "gpt-oss:120b-cloud", "prompt": "x"}), ("/api/pull", {"model": "gpt-oss:120b-cloud"}),
                           ("/api/chat", {"model": "kimi-k2:1t-cloud"})):
            try:
                r._http(path, body, timeout=2)
                ok = False
            except M.LocalOnlyError:
                ok = True
            check(ok and not any(x[1] == path and (x[2] or {}).get("model", "").endswith("cloud") for x in fo.seen),
                  "طلب %s لنموذج سحابي ← مرفوض وما وصل السيرفر" % path)
        check(all(not m["name"].endswith("cloud") for t in ("plan", "code", "classify", "summarize") for m in [{"name": r.pick(t)}]),
              "الموجّه ما يختار نموذج سحابي لأي مهمة")
        check(r.picks and all(v["reason"] for v in r.picks.values()), "كل اختيار للموجّه له سبب مسجّل")
        # عدّاد الرموز
        out = r.generate("classify", "hello")
        txt, meta = r.call("qwen3.5:2b", "hi")
        u = r.usage_summary()
        check(u["total"]["calls"] == 2 and u["total"]["in"] == 34 and u["total"]["out"] == 10 and u["total"]["total"] == 44,
              "الرموز = أرقام Ollama بالضبط (2 استدعاء: 34 إدخال + 10 إخراج)")
        check(meta.get("tokens") == 22 and set(u["models"]) == {r.last_model, "qwen3.5:2b"} | ({r.picks["classify"]["model"]} if "classify" in r.picks else set()),
              "العدّاد لكل نموذج")
        check(u["paid"]["tokens"] == 0 and u["paid"]["calls"] == 0, "Paid API Tokens = 0")
        check(any(k == "tests_local" or k == "?" or k for k in u["agents"]) and sum(a["calls"] for a in u["agents"].values()) == 2, "العدّاد لكل وكيل/نظام")
        check(u["today"]["total"] == 44, "عدّاد اليوم")
        r.store.kv_set("token_usage", r.usage)     # حفظ فوري (الطبيعي كل 5 ثواني)
        r2 = M.ModelRouter(st, url=fo.url)
        check(r2.usage_summary()["total"]["total"] == 44, "العدّاد يبقى بعد إعادة التشغيل (محفوظ بالقاعدة)")
        r.embed("x") if r.embed_model else None

        # ---------- 4) المراقب ----------
        fo.loaded.clear()
        r3 = M.ModelRouter(MemStore(), url=fo.url)
        mon = AIMonitor(lambda: None, router=r3, ollama_log=os.path.join(tempfile.gettempdir(), "no_such_ollama.log"))
        s0 = mon.snapshot()
        check(s0["ollama"]["connected"] and s0["ollama"]["latency_ms"] is not None and s0["active"] is None and not s0["loaded"],
              "قبل أي استدعاء: متصل، وما فيه نموذج نشط ولا محمّل (ما نتظاهر)")
        r3.pick("plan")
        s1 = mon.snapshot()
        check(s1["active"] and s1["active"]["state"] == "not_loaded" and not s1["active"]["loaded"],
              "نموذج «مختار» بس ← يبين «مو محمّل» (مو شغّال)")
        fo.gate.clear()
        th = threading.Thread(target=lambda: r3.call("qwen3.5:4b", "slow"), daemon=True)
        th.start()
        for _ in range(50):
            if r3.inflight:
                break
            time.sleep(0.05)
        s2 = mon.snapshot()
        check(s2["active"] and s2["active"]["name"] == "qwen3.5:4b" and s2["active"]["state"] == "loading" and s2["router"]["inflight"],
              "طلب مفتوح ونموذج مو بالذاكرة ← «Loading»")
        fo.loaded["qwen3.5:4b"] = 0
        s3 = mon.snapshot()
        check(s3["active"]["state"] == "running" and s3["active"]["processor"] == "CPU", "طلب مفتوح والنموذج بالذاكرة ← «Running» على CPU (من size_vram)")
        fo.gate.set()
        th.join(5)
        s4 = mon.snapshot()
        m4 = next(m for m in s4["installed"] if m["name"] == "qwen3.5:4b")
        check(m4["state"] == "idle" and m4["loaded"] and s4["tokens"]["total"]["calls"] == 1 and not s4["router"]["inflight"],
              "بعد ما خلص ← «Idle — محمّل بالذاكرة» والعدّاد زاد")
        check([m["name"] for m in s4["excluded_cloud"]] == ["gpt-oss:120b-cloud"] and all(m["location"] == "Local" for m in s4["installed"]),
              "قائمة النماذج: السحابي مستبعد بجدول منفصل والباقي Local")
        fo.loaded["qwen3.5:4b"] = 3_000_000_000
        check(next(m for m in mon.snapshot()["installed"] if m["name"] == "qwen3.5:4b")["processor"] == "GPU", "تحديد GPU من size_vram")
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as lf:
            lf.write('msg="discovering available GPUs..."\nmsg="inference compute" id=cpu library=cpu name=cpu\n')
        mon_cpu = AIMonitor(lambda: None, router=r3, ollama_log=lf.name)
        pc = next(m for m in mon_cpu.snapshot()["installed"] if m["name"] == "qwen3.5:4b")["processor"]
        os.remove(lf.name)
        check(pc.startswith("CPU"), "Ollama يقول size_vram>0 لكن جهاز الحساب الوحيد المعالج ← نعرض CPU (مو GPU وهمي)")
        txt = short_text(s4)
        check("Ollama" in txt and "المدفوعة: 0" in txt and "qwen3.5:4b" in txt, "السطر المختصر لتيليجرام")
    finally:
        fo.stop()
    s5 = mon.snapshot()
    check(not s5["ollama"]["connected"] and s5["overall"]["level"] == "error" and s5["installed"] == [] and s5["active"]["state"] == "error",
          "Ollama طافي ← «غير متصل» فورًا بدون قوائم قديمة")
    fo2 = FakeOllama()
    try:
        r3.url = fo2.url
        s6 = mon.snapshot()
        ev = [e["ev"] for e in s6["ollama"]["events"]]
        check(s6["ollama"]["connected"] and ev[-2:] == ["disconnected", "reconnected"], "الانقطاع ثم الرجوع ينسجلون")
    finally:
        fo2.stop()

    # ---------- 5) النماذج المطلوبة ----------
    check(M.required_models(0) == ["qwen3.5:4b", "nomic-embed-text"] and M.required_models(8)[0] == "qwen3.5:9b",
          "النماذج المطلوبة حسب كرت الشاشة الحقيقي (بدون كرت ← 4B، مو 9B)")

    # ---------- 6) صفحة الويب وتيليجرام ----------
    from .aimon_page import PAGE
    check("__TOKEN__" in PAGE and "/api/ai-monitor" in PAGE and "Paid API Tokens" in PAGE and "setTimeout(tick" in PAGE,
          "صفحة المراقبة: بيانات من الـAPI وتتحدّث تلقائيًا")
    check(not re.search(r"\b(qwen|llama|gpt)[\w.:-]*\b", re.sub(r"<script>.*</script>", "", PAGE, flags=re.S), re.I),
          "صفحة المراقبة ما فيها أسماء نماذج ثابتة (كلها من البيانات)")
    with tempfile.TemporaryDirectory():
        pass
