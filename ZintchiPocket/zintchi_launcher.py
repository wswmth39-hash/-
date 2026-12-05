# -*- coding: utf-8 -*-
"""ZintchiBot 5.8 — local-first auto launcher (called by RUN_ZINTCHI.bat / RUN_ZINTCHI.sh).

Runs every step by itself, without questions:
  1 OS check · 2 Python · 3 Ollama (install if missing) · 4 packages · 5 project files · 6 start Ollama (127.0.0.1 only)
  7 required models (pull if missing) · 8 block Ollama Cloud models · 9 verify Ollama really answers · 10 databases
  11 start ZintchiBot (guardian → bot → web → Telegram → AI core → agents) · 12 verify everything · 13 open the web page
Rules: nothing is deleted, no file of the project is replaced, secrets are never printed or logged, only one copy runs.
Stdlib only (no pip packages).

  python zintchi_launcher.py [bot options e.g. --sim]     start everything
  python zintchi_launcher.py --stop                       orderly stop (saves everything)
  python zintchi_launcher.py --status                     print health
"""
import json
import os
import platform
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(ROOT, "run")
LOGS = os.path.join(ROOT, "logs")
DL = os.path.join(ROOT, "downloads")
WIN = os.name == "nt"
MAC = sys.platform == "darwin"
NOWIN = 0x08000000 if WIN else 0                    # CREATE_NO_WINDOW
DETACH = (0x00000200 | 0x08000000) if WIN else 0    # CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW (survives closing this window → we stop it cleanly)
STEPS = 13
OLLAMA_WIN_URL = "https://ollama.com/download/OllamaSetup.exe"
OLLAMA_LINUX_URL = "https://ollama.com/download/ollama-linux-%s.tar.zst"
OLLAMA_MAC_URL = "https://ollama.com/download/Ollama-darwin.zip"
REQUIRED_FILES = ["pocket_bot.py", "guardian.py", "candle_ai.py", "zintchi_ai/__init__.py", "zintchi_ai/core.py", "zintchi_ai/models.py",
                  "zintchi_ai/aimon.py", "zintchi_ai/aimon_page.py", "zintchi_ai/store.py"]
SECRET_RX = [re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b"),                     # Telegram bot token
             re.compile(r"(?i)(token|password|passwd|secret|ssid|api[_-]?key)(\"?\s*[:=]\s*\"?)[^\s\",}]{6,}")]
LOG = [None]
ANSI = (not WIN) or os.environ.get("WT_SESSION") or os.environ.get("TERM")


def redact(t):
    t = SECRET_RX[0].sub("[hidden]", str(t))
    return SECRET_RX[1].sub(lambda m: m.group(1) + m.group(2) + "[hidden]", t)


def log(msg):
    msg = redact(msg)
    try:
        if LOG[0] is None:
            os.makedirs(LOGS, exist_ok=True)
            LOG[0] = open(os.path.join(LOGS, "launcher.log"), "a", encoding="utf-8")
        LOG[0].write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
        LOG[0].flush()
    except OSError:
        pass


def say(msg, end="\n"):
    msg = redact(msg)
    try:
        sys.stdout.write(msg + end)
    except UnicodeEncodeError:
        sys.stdout.write(msg.encode("ascii", "replace").decode() + end)
    sys.stdout.flush()


def col(t, c):
    return ("\033[%sm%s\033[0m" % (c, t)) if ANSI else t


class StepError(Exception):
    pass


def step(n, title):
    say("\n" + col("[%d/%d] %s" % (n, STEPS, title), "1;36"))
    log("STEP %d/%d %s" % (n, STEPS, title))


def ok(msg):
    say("   " + col("OK ", "32") + msg)
    log("  ok   " + msg)


def info(msg):
    say("   .. " + msg)
    log("  info " + msg)


def warn(msg):
    say("   " + col("WARN ", "33") + msg)
    log("  warn " + msg)


def fail(msg):
    say("   " + col("FAIL ", "31") + msg)
    log("  FAIL " + msg)


def retry(fn, what, tries=4, base=3):
    """Retries a network/install action; on the last failure raises with the real reason."""
    last = None
    for i in range(tries):
        try:
            return fn()
        except Exception as e:                                         # noqa: BLE001
            last = e
            if i < tries - 1:
                wait = base * (2 ** i)
                warn("%s failed (%s) — retry %d/%d in %ds" % (what, _why(e), i + 1, tries - 1, wait))
                time.sleep(wait)
    raise StepError("%s failed after %d tries: %s" % (what, tries, _why(last)))


def _why(e):
    if isinstance(e, urllib.error.HTTPError):
        return "HTTP %s %s" % (e.code, e.reason)
    if isinstance(e, urllib.error.URLError):
        return "network: %s" % (e.reason,)
    return "%s: %s" % (type(e).__name__, str(e)[:200])


def bar(done, total, label, t0):
    if not total:
        say("\r   %s %.1f MB" % (label, done / 1e6), end="")
        return
    p = done / total
    sp = done / max(time.time() - t0, 0.1)
    eta = (total - done) / sp if sp > 0 else 0
    say("\r   %s [%-30s] %5.1f%%  %.0f/%.0f MB  %.1f MB/s  ~%ds   " % (label, "#" * int(30 * p), 100 * p, done / 1e6, total / 1e6, sp / 1e6, eta), end="")


# ======================= download (resume, no re-download of a valid file) =======================
def download(url, dest, label):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    total = None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            total = int(r.headers.get("Content-Length") or 0) or None
    except Exception:                                                  # noqa: BLE001 — HEAD optional
        pass
    if os.path.exists(dest) and total and os.path.getsize(dest) == total:
        ok("%s already downloaded and complete (%.0f MB) — not downloading again" % (label, total / 1e6))
        return dest
    part = dest + ".part"

    def once():
        have = os.path.getsize(part) if os.path.exists(part) else 0
        req = urllib.request.Request(url, headers={"Range": "bytes=%d-" % have} if have else {})
        with urllib.request.urlopen(req, timeout=60) as r:
            if have and r.status != 206:
                have = 0
            size = have + int(r.headers.get("Content-Length") or 0)
            t0 = shown = time.time()
            with open(part, "ab" if have else "wb") as f:
                done = have
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
                    done += len(b)
                    if time.time() - shown > 0.5 or done >= size:
                        bar(done, size, label, t0)
                        shown = time.time()
        say("")
        got = os.path.getsize(part)
        if (total and got != total) or (size and got != size):
            raise IOError("incomplete download %d of %d bytes" % (got, total or size))
        os.replace(part, dest)
        return dest
    return retry(once, "download " + label)


# ======================= helpers =======================
def http_json(url, body=None, timeout=10):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def ollama_base():
    sys.path.insert(0, ROOT)
    from zintchi_ai.models import ollama_url
    return ollama_url()


def ollama_up(base, timeout=2):
    try:
        return http_json(base + "/api/version", timeout=timeout).get("version")
    except Exception:                                                  # noqa: BLE001
        return None


def pid_alive(pid):
    if not pid:
        return False
    if WIN:
        out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"], capture_output=True, text=True, creationflags=NOWIN).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def read_json(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:                                                  # noqa: BLE001
        return None


class Lock:
    """One launcher at a time (OS lock: released automatically if the process dies)."""

    def __init__(s):
        os.makedirs(RUN, exist_ok=True)
        s.f = open(os.path.join(RUN, "launcher.lock"), "a+")

    def take(s):
        try:
            if WIN:
                import msvcrt
                s.f.seek(0)
                msvcrt.locking(s.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(s.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False


def bot_running():
    """The bot already runs? (ctl file with a live pid, or a Zintchi page answering on 8000-8003)."""
    c = read_json(os.path.join(RUN, "ctl.json"))
    ports = ([c["port"]] if c and pid_alive(c.get("pid")) else []) + [8000, 8001, 8002, 8003]
    for p in ports:
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/ping" % p, timeout=0.8) as r:
                if b"zintchi" in r.read(200):
                    return p
        except Exception:                                              # noqa: BLE001
            continue
    return None


# ======================= steps =======================
def s1_os():
    step(1, "Operating system")
    arch = platform.machine().lower()
    ok("%s %s (%s), %d CPU cores" % (platform.system(), platform.release(), arch or "?", os.cpu_count() or 0))
    if WIN and sys.getwindowsversion().major < 10:
        raise StepError("Windows 10 or newer is required (Ollama needs it)")
    if arch not in ("amd64", "x86_64", "arm64", "aarch64"):
        raise StepError("unsupported CPU architecture: %s" % arch)
    free = shutil.disk_usage(ROOT).free / 1e9
    (ok if free >= 8 else warn)("free disk: %.1f GB%s" % (free, "" if free >= 8 else " (models need ~4 GB, recommended 8+ GB)"))
    try:
        sys.path.insert(0, ROOT)
        from zintchi_ai.monitor import gpu, ram
        tot, av = ram()
        if tot:
            ok("RAM: %.1f GB total, %.1f GB free" % (tot / 1024, (av or 0) / 1024))
        g = gpu()
        ok("GPU: %s" % ("%s %d MB" % (g["name"], g["total"]) if g else "no NVIDIA GPU — models run on the CPU"))
    except Exception as e:                                             # noqa: BLE001
        warn("hardware probe: %s" % e)


def s2_python():
    step(2, "Python")
    v = sys.version_info
    if v < (3, 8):
        raise StepError("Python 3.8+ is required, found %d.%d" % (v[0], v[1]))
    ok("Python %d.%d.%d at %s" % (v[0], v[1], v[2], sys.executable))
    for m in ("sqlite3", "ssl", "json", "http.server", "urllib.request"):
        __import__(m)
    ok("standard modules present (sqlite3, ssl, http.server)")


def find_ollama():
    env = os.environ.get("ZINTCHI_OLLAMA_BIN")
    if env and os.path.isfile(env):
        return env
    cands = [shutil.which("ollama")]
    if WIN:
        la = os.environ.get("LOCALAPPDATA", "")
        cands += [os.path.join(la, "Programs", "Ollama", "ollama.exe"), os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Ollama", "ollama.exe")]
    elif MAC:
        cands += ["/Applications/Ollama.app/Contents/Resources/ollama", os.path.expanduser("~/Applications/Ollama.app/Contents/Resources/ollama"),
                  "/usr/local/bin/ollama", "/opt/homebrew/bin/ollama"]
    else:
        cands += [os.path.join(ollama_home(), "bin", "ollama"), "/usr/local/bin/ollama", "/usr/bin/ollama"]
    return next((c for c in cands if c and os.path.isfile(c)), None)


def ollama_home():
    return os.environ.get("ZINTCHI_OLLAMA_HOME") or os.path.join(ROOT, "runtime", "ollama")


def s3_ollama():
    step(3, "Ollama (local model server)")
    exe = find_ollama()
    if exe:
        ok("Ollama found: %s" % exe)
        return exe
    base = ollama_base()
    if ollama_up(base):
        ok("Ollama is not on PATH but a local Ollama already answers at %s — using it" % base)
        return None
    info("Ollama is not installed — installing it automatically (official ollama.com build)")
    if WIN:
        if shutil.which("winget"):
            info("trying winget (per-user, no admin)…")
            try:
                r = subprocess.run(["winget", "install", "-e", "--id", "Ollama.Ollama", "--silent", "--accept-package-agreements",
                                    "--accept-source-agreements", "--disable-interactivity"], capture_output=True, text=True, timeout=1800, creationflags=NOWIN)
                log("winget rc=%s %s" % (r.returncode, (r.stdout or "")[-400:]))
            except Exception as e:                                     # noqa: BLE001
                warn("winget: %s" % e)
            exe = find_ollama()
        if not exe:
            setup = download(OLLAMA_WIN_URL, os.path.join(DL, "OllamaSetup.exe"), "OllamaSetup.exe")
            info("running the Ollama installer silently (per-user)…")
            retry(lambda: _run_ok([setup, "/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES", "/SP-"], 1800), "Ollama installer", tries=2)
            exe = find_ollama()
    elif MAC:
        z = download(OLLAMA_MAC_URL, os.path.join(DL, "Ollama-darwin.zip"), "Ollama-darwin.zip")
        dest = os.path.expanduser("~/Applications")
        os.makedirs(dest, exist_ok=True)
        _run_ok(["ditto", "-x", "-k", z, dest], 600)
        exe = find_ollama()
    else:
        arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "amd64"
        tz = download(OLLAMA_LINUX_URL % arch, os.path.join(DL, "ollama-linux-%s.tar.zst" % arch), "ollama-linux-%s.tar.zst" % arch)
        home = ollama_home()
        os.makedirs(home, exist_ok=True)
        info("extracting to %s (user-local, no root)…" % home)
        _extract_zst(tz, home)
        exe = find_ollama()
    if not exe:
        raise StepError("Ollama install finished but ollama was not found. Install it from https://ollama.com/download and run again.")
    ok("Ollama installed: %s" % exe)
    return exe


def _run_ok(cmd, timeout):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN)
    if r.returncode != 0:
        raise RuntimeError("exit %s: %s" % (r.returncode, ((r.stderr or r.stdout or "").strip()[-300:])))
    return r


def _extract_zst(src, dest):
    if subprocess.run(["tar", "--help"], capture_output=True, text=True).stdout.find("zstd") >= 0 and shutil.which("zstd"):
        return _run_ok(["tar", "--zstd", "-xf", src, "-C", dest], 1800)
    if shutil.which("zstd"):
        return _run_ok(["sh", "-c", 'zstd -dc "$0" | tar -xf - -C "$1"', src, dest], 1800)
    try:
        import tarfile
        from compression import zstd                                   # Python 3.14+
        with zstd.open(src) as z, tarfile.open(fileobj=z, mode="r|") as t:
            t.extractall(dest, filter="data")
        return None
    except ImportError:
        raise StepError("cannot unpack .tar.zst: install 'zstd' (e.g. sudo apt install zstd) or use https://ollama.com/install.sh")


def s4_packages():
    step(4, "Python packages")
    import ast
    std = set(getattr(sys, "stdlib_module_names", ())) | {"__future__"}
    local = {"zintchi_ai", "candle_ai", "pocket_bot", "guardian", "po_setup", "tg_setup", "zintchi_launcher"} | \
        {f[:-3] for f in os.listdir(ROOT) if f.endswith(".py")}
    ext = set()
    files = [os.path.join(ROOT, f) for f in os.listdir(ROOT) if f.endswith(".py")] + \
        [os.path.join(ROOT, "zintchi_ai", f) for f in os.listdir(os.path.join(ROOT, "zintchi_ai")) if f.endswith(".py")]
    for p in files:
        try:
            tree = ast.parse(open(p, encoding="utf-8").read())
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                names = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom) and not n.level:
                names = [n.module or ""]
            else:
                continue
            for nm in names:
                top = nm.split(".")[0]
                if top and top not in local and (std and top not in std) and top not in ("msvcrt", "winreg", "fcntl", "compression", "_winapi"):
                    ext.add(top)
    if not std:
        ok("Python < 3.10: skipped the stdlib scan (the bot uses only the standard library)")
        return
    if ext:
        # البوت مبني على المكتبة القياسية فقط؛ أي استيراد خارجي اختياري ومحمي بـ try — نبلّغ بدون ما نثبّت شي ما له داعي
        warn("optional non-standard imports found (guarded, not required): %s" % ", ".join(sorted(ext)))
    else:
        ok("no external packages needed — ZintchiBot uses only the Python standard library")


def s5_files():
    step(5, "Project files")
    miss = [f for f in REQUIRED_FILES if not os.path.isfile(os.path.join(ROOT, f))]
    if miss:
        raise StepError("missing files: %s — extract the WHOLE zip and run RUN_ZINTCHI again" % ", ".join(miss))
    bad = []
    files = [f for f in os.listdir(ROOT) if f.endswith(".py")] + ["zintchi_ai/" + f for f in os.listdir(os.path.join(ROOT, "zintchi_ai")) if f.endswith(".py")]
    for f in files:
        try:
            compile(open(os.path.join(ROOT, f), encoding="utf-8").read(), f, "exec")
        except (SyntaxError, UnicodeDecodeError) as e:
            bad.append("%s (%s)" % (f, e))
    if bad:
        raise StepError("broken source files: %s" % "; ".join(bad))
    ok("%d source files present and compile cleanly" % len(files))
    for d in ("logs", "run", "downloads"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)


def s8_start_ollama(exe):
    step(6, "Start Ollama (127.0.0.1 only)")
    base = ollama_base()
    v = ollama_up(base)
    if v:
        ok("Ollama already running at %s (v%s) — not starting a second copy" % (base, v))
        return base, None
    if not exe:
        raise StepError("Ollama is not running and the executable was not found")
    host = urllib.parse.urlsplit(base).netloc
    env = dict(os.environ, OLLAMA_HOST=host, OLLAMA_NO_CLOUD="1")       # loopback only — never 0.0.0.0; Ollama's own cloud switch off
    if os.environ.get("ZINTCHI_OLLAMA_MODELS"):
        env["OLLAMA_MODELS"] = os.environ["ZINTCHI_OLLAMA_MODELS"]
    os.makedirs(LOGS, exist_ok=True)
    lf = open(os.path.join(LOGS, "ollama.log"), "ab")
    kw = {"creationflags": DETACH} if WIN else {"start_new_session": True}
    p = subprocess.Popen([exe, "serve"], env=env, stdout=lf, stderr=lf, stdin=subprocess.DEVNULL, cwd=os.path.dirname(exe), **kw)
    with open(os.path.join(RUN, "ollama.json"), "w") as f:
        json.dump({"pid": p.pid, "url": base, "started_by": "zintchi_launcher", "t": time.time()}, f)
    info("started `ollama serve` (pid %d, hidden, log: logs/ollama.log) — waiting for it…" % p.pid)
    for _ in range(60):
        v = ollama_up(base)
        if v:
            ok("Ollama is up at %s (v%s)" % (base, v))
            return base, p.pid
        if p.poll() is not None:
            break
        time.sleep(1)
    tail = _tail(os.path.join(LOGS, "ollama.log"), 8)
    raise StepError("Ollama did not start (%s). Last log lines:\n%s" % ("exited %s" % p.returncode if p.poll() is not None else "no answer in 60 s", tail))


def _tail(p, n):
    try:
        with open(p, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 8000))
            return redact("\n".join(f.read().decode("utf-8", "replace").splitlines()[-n:]))
    except OSError:
        return ""


def s6_models(base):
    step(7, "Required local models")
    from zintchi_ai.models import hw_vram_gb, is_cloud_model, required_models
    vram = hw_vram_gb()
    req = required_models(vram)
    info("required for this PC (%s): %s" % ("GPU %.1f GB" % vram if vram else "no GPU → CPU-sized model", ", ".join(req)))
    tags = http_json(base + "/api/tags").get("models", [])
    have = {m["name"] for m in tags if not is_cloud_model(m)}
    norm = lambda n: n if ":" in n else n + ":latest"                    # noqa: E731
    missing = [m for m in req if norm(m) not in {norm(h) for h in have}]
    for m in sorted(have):
        info("installed: %s" % m)
    pulled = []
    for m in missing:
        info("pulling %s from the official Ollama registry (resumes if interrupted)…" % m)
        retry(lambda m=m: _pull(base, m), "pull " + m, tries=4, base=5)
        pulled.append(m)
        ok("%s downloaded" % m)
    have = {x["name"] for x in http_json(base + "/api/tags").get("models", [])}
    still = [m for m in req if norm(m) not in {norm(h) for h in have}]
    if still:
        raise StepError("models still missing after pull: %s" % ", ".join(still))
    ok("all required models are installed: %s" % ", ".join(req))
    with open(os.path.join(RUN, "models.json"), "w") as f:
        json.dump({"required": req, "pulled_now": pulled, "t": time.time()}, f)
    return req, pulled


def _pull(base, model):
    req = urllib.request.Request(base + "/api/pull", data=json.dumps({"model": model, "stream": True}).encode(), headers={"Content-Type": "application/json"})
    t0, last, status = time.time(), 0, ""
    with urllib.request.urlopen(req, timeout=7200) as r:
        for line in r:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("error"):
                raise RuntimeError(d["error"])
            status = d.get("status", "")
            if d.get("total") and time.time() - last > 0.3:
                bar(d.get("completed") or 0, d["total"], model, t0)
                last = time.time()
    say("")
    if status != "success":
        raise RuntimeError("pull ended with status %r" % status)


def s7_cloud(base):
    step(8, "Block Ollama Cloud models")
    from zintchi_ai.models import is_cloud_model, is_local_url
    if not is_local_url(base):
        raise StepError("model URL is not local: %s" % base)
    cloud = [m["name"] for m in http_json(base + "/api/tags").get("models", []) if is_cloud_model(m)]
    if cloud:
        warn("cloud models found and EXCLUDED (never used, not deleted): %s" % ", ".join(cloud))
    else:
        ok("no Ollama Cloud models installed")
    ok("ModelRouter accepts only 127.0.0.1/localhost and refuses every *-cloud model (paid API tokens = 0)")
    return cloud


def s9_verify_ollama(base, req):
    step(9, "Verify Ollama really answers")
    from zintchi_ai.models import EMBED_MODEL
    gen = next((m for m in req if m != EMBED_MODEL), req[0])
    t0 = time.time()
    body = {"model": gen, "prompt": "Reply with: OK", "stream": False, "think": False, "options": {"num_predict": 4, "temperature": 0}, "keep_alive": "10m"}
    try:
        try:
            r = http_json(base + "/api/generate", body, timeout=600)
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            body.pop("think")                                          # model without a thinking switch
            r = http_json(base + "/api/generate", body, timeout=600)
    except Exception as e:                                             # noqa: BLE001
        raise StepError("test generation with %s failed: %s" % (gen, _why(e)))
    ok("%s generated %s tokens in %.1f s (prompt %s tokens) — local, no API cost" % (gen, r.get("eval_count"), time.time() - t0, r.get("prompt_eval_count")))
    try:
        ps = http_json(base + "/api/ps").get("models", [])
        from zintchi_ai.aimon import compute_devices
        devs = compute_devices(os.path.join(LOGS, "ollama.log"))
        cpu_only = devs is not None and all(d == "cpu" for d in devs)
        if devs:
            ok("Ollama compute devices: %s" % ", ".join(devs))
        for m in ps:
            sz, vr = m.get("size") or 0, m.get("size_vram") or 0
            ok("loaded in memory: %s (%s)" % (m["name"], "CPU" if cpu_only or not vr else "GPU" if sz and vr >= sz else "%d%% GPU" % (100 * vr / sz)))
    except Exception:                                                  # noqa: BLE001
        pass


def s10_data():
    step(10, "Databases and local data (read-only check)")
    dbs = [f for f in os.listdir(ROOT) if f.endswith(".db")]
    if not dbs:
        ok("no databases yet — the bot creates them on first start")
    for f in sorted(dbs):
        p = os.path.join(ROOT, f)
        mb = os.path.getsize(p) / 1e6
        try:
            con = sqlite3.connect("file:%s?mode=ro" % urllib.request.pathname2url(p), uri=True, timeout=5)
            res = con.execute("PRAGMA quick_check(1)").fetchone()[0] if mb < 800 else "ok (large file: integrity scan skipped)"
            n = con.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            con.close()
            (ok if str(res).startswith("ok") else warn)("%s: %.1f MB, %d tables, check: %s" % (f, mb, n, res))
        except sqlite3.Error as e:
            warn("%s: could not open read-only (%s) — left untouched" % (f, e))
    for d in ("ai_backups", "inbox"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    ok("SQLite is built into Python — no separate database server to start")


def s11_start_bot(args):
    step(11, "Start ZintchiBot (guardian → bot → web → Telegram → AI core → agents)")
    os.makedirs(LOGS, exist_ok=True)
    lf = open(os.path.join(LOGS, "bot.log"), "ab")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", ZINTCHI_LAUNCHER="1", ZINTCHI_OLLAMA_URL=ollama_base())
    kw = {"creationflags": DETACH} if WIN else {"start_new_session": True}
    try:
        os.remove(os.path.join(RUN, "ctl.json"))                       # stale file from a crash (the pid there is dead: checked before)
    except OSError:
        pass
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "guardian.py"), "--no-browser"] + args, cwd=ROOT, env=env,
                         stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)
    with open(os.path.join(RUN, "guardian.json"), "w") as f:
        json.dump({"pid": p.pid, "args": args, "t": time.time()}, f)
    info("guardian started (pid %d, log: logs/bot.log)" % p.pid)
    port = None
    for _ in range(120):
        c = read_json(os.path.join(RUN, "ctl.json"))
        if c and c.get("port"):
            port = c["port"]
            break
        if p.poll() is not None:
            raise StepError("the bot stopped while starting (exit %s). Last log lines:\n%s" % (p.returncode, _tail(os.path.join(LOGS, "bot.log"), 15)))
        time.sleep(0.5)
    if not port:
        raise StepError("the web server did not come up in 60 s. Last log lines:\n%s" % _tail(os.path.join(LOGS, "bot.log"), 15))
    ok("web server up on http://localhost:%d" % port)
    return p, port


def health(port, timeout=3):
    return http_json("http://127.0.0.1:%d/health" % port, timeout=timeout)


def s13_verify(p, port, args):
    step(12, "Verify all services")
    want_ai = "--no-ai" not in args
    h, t0 = {}, time.time()
    while time.time() - t0 < 240:
        if p is not None and p.poll() is not None:
            raise StepError("the bot exited (code %s). Last log lines:\n%s" % (p.returncode, _tail(os.path.join(LOGS, "bot.log"), 15)))
        try:
            h = health(port)
        except Exception:                                              # noqa: BLE001
            h = {}
        if h and (not want_ai or h.get("ai") in ("running", "error", "off")):
            break
        time.sleep(1)
    if not h:
        raise StepError("the bot does not answer /health")
    ok("web page: http://localhost:%d (pid %s, version %s%s)" % (port, h.get("pid"), h.get("v"), ", SIMULATION" if h.get("sim") else ""))
    probs = []
    if want_ai:
        if h.get("ai") == "running":
            ok("AI core running — %d agents" % h.get("agents", 0))
        else:
            probs.append("AI core: %s" % h.get("ai"))
            fail("AI core is %s — see logs/bot.log" % h.get("ai"))
    if h.get("ollama"):
        ok("bot ↔ Ollama connection works")
    else:
        probs.append("bot cannot reach Ollama")
        fail("the bot cannot reach Ollama")
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/ai-monitor" % port, timeout=5) as r:
            (ok if b"AI SYSTEM MONITOR" in r.read() else fail)("AI System Monitor page: http://localhost:%d/ai-monitor" % port)
    except Exception as e:                                             # noqa: BLE001
        probs.append("monitor page")
        fail("monitor page: %s" % _why(e))
    (ok if h.get("telegram") else info)("Telegram: %s" % ("configured (token kept in settings, not shown)" if h.get("telegram")
                                                        else "not linked yet (link it from the web page → Settings)"))
    return probs


def s12_browser(port):
    step(13, "Open the web page")
    url = "http://localhost:%d" % port
    if os.environ.get("ZINTCHI_NO_BROWSER") == "1" or "--no-browser" in sys.argv:
        info("browser disabled (--no-browser) — open %s yourself" % url)
        return url
    try:
        webbrowser.open(url)
        ok("opened %s (AI monitor: %s/ai-monitor)" % (url, url))
    except Exception as e:                                             # noqa: BLE001
        warn("could not open the browser (%s) — open %s yourself" % (e, url))
    return url


# ======================= stop / status =======================
def stop(stop_ollama=True, quiet=False):
    c = read_json(os.path.join(RUN, "ctl.json"))
    g = read_json(os.path.join(RUN, "guardian.json")) or {}
    done = False
    if c and pid_alive(c.get("pid")):
        say("Stopping ZintchiBot (saving everything)…")
        try:
            req = urllib.request.Request("http://127.0.0.1:%d/shutdown" % c["port"], data=b"{}", headers={"X-Ctl": c["key"], "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).read()
        except Exception as e:                                         # noqa: BLE001
            say("  shutdown request failed: %s" % _why(e))
        for _ in range(90):
            if not pid_alive(c.get("pid")) and not pid_alive(g.get("pid")):
                done = True
                break
            time.sleep(1)
        say("  bot stopped cleanly" if done else "  bot did not stop in 90 s — left running (nothing was killed)")
    elif not quiet:
        say("ZintchiBot is not running.")
        done = True
    o = read_json(os.path.join(RUN, "ollama.json"))
    if stop_ollama and o and o.get("started_by") == "zintchi_launcher" and pid_alive(o.get("pid")):
        try:
            if WIN:
                subprocess.run(["taskkill", "/PID", str(o["pid"]), "/T"], capture_output=True, creationflags=NOWIN)
            else:
                os.kill(o["pid"], signal.SIGTERM)
            for _ in range(20):
                if not pid_alive(o["pid"]):
                    break
                time.sleep(0.5)
            say("  Ollama (started by the launcher) stopped")
            os.remove(os.path.join(RUN, "ollama.json"))
        except Exception as e:                                         # noqa: BLE001
            say("  could not stop Ollama: %s" % e)
    log("stop: bot_stopped=%s" % done)
    return done


def _looks_like_bot(pid):
    """pid reuse guard: the pid in run/ctl.json still belongs to python (not some other program after a reboot)."""
    try:
        if WIN:
            out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True, text=True, creationflags=NOWIN).stdout.lower()
            return "python" in out
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            return b"pocket_bot" in f.read()
    except Exception:                                                  # noqa: BLE001
        return not os.path.exists("/proc")


def status():
    p = bot_running()
    if not p:
        say("ZintchiBot is not running.")
        return 1
    say(json.dumps(health(p), ensure_ascii=False, indent=1))
    return 0


# ======================= main =======================
def main(argv):
    if "--stop" in argv:
        return 0 if stop(stop_ollama="--keep-ollama" not in argv) else 1
    if "--status" in argv:
        return status()
    args = [a for a in argv if a not in ("--no-browser", "--keep-ollama", "--detach")]
    os.makedirs(RUN, exist_ok=True)
    say(col("=" * 62, "36"))
    say(col("  ZINTCHIBOT 5.8 — local-first launcher (no questions asked)", "1;36"))
    say(col("=" * 62, "36"))
    log("=== launcher start argv=%s ===" % redact(" ".join(argv)))
    lock = Lock()
    if not lock.take():
        say("Another RUN_ZINTCHI is already starting/running. Not starting a second copy.")
        p = bot_running()
        if p and "--no-browser" not in argv:
            webbrowser.open("http://localhost:%d" % p)
        return 0
    old = bot_running()
    c = read_json(os.path.join(RUN, "ctl.json"))
    if not old and c and pid_alive(c.get("pid")) and _looks_like_bot(c.get("pid")):
        say("A ZintchiBot process (pid %s) exists but its page does not answer. Not starting a second copy — run STOP_ZINTCHI first." % c["pid"])
        return 4
    if old:
        say("ZintchiBot is already running on http://localhost:%d — not starting a second copy." % old)
        base = ollama_base()
        if not ollama_up(base):                                        # البوت شغّال لكن Ollama طاح ← نرجّعه بس
            say("Ollama is not answering — starting it again (the bot reconnects by itself).")
            try:
                s8_start_ollama(find_ollama())
            except StepError as e:
                fail(str(e))
                return 2
        if "--no-browser" not in argv:
            webbrowser.open("http://localhost:%d" % old)
        log("already running on %d" % old)
        return 0
    t0 = time.time()
    proc = None
    try:
        s1_os()
        s2_python()
        exe = s3_ollama()
        s4_packages()
        s5_files()
        base, _ = s8_start_ollama(exe)        # Ollama has to answer before the model steps
        req, pulled = s6_models(base)
        s7_cloud(base)
        s9_verify_ollama(base, req)
        s10_data()
        proc, port = s11_start_bot(args)
        url = "http://localhost:%d" % port
        probs = s13_verify(proc, port, args)
        s12_browser(port)
    except StepError as e:
        fail(str(e))
        say("\n" + col("ZintchiBot did NOT start completely.", "1;31") + " Full log: logs/launcher.log")
        if proc is not None and proc.poll() is None:
            say("(the bot process keeps running; stop it with STOP_ZINTCHI)")
        return 2
    except KeyboardInterrupt:
        say("\ncancelled.")
        if proc is not None:
            stop(stop_ollama=False, quiet=True)
        return 130
    say("")
    if probs:
        say(col("Started with problems: %s" % "; ".join(probs), "1;33"))
    else:
        say(col("READY ✓  everything started and verified in %.0f s" % (time.time() - t0), "1;32"))
    say("  page: %s   ·   AI monitor: %s/ai-monitor" % (url, url))
    say("  models: local only (%s)   ·   paid API tokens: 0" % ", ".join(req))
    if pulled:
        say("  downloaded now: %s" % ", ".join(pulled))
    say("  stop safely: STOP_ZINTCHI (or close this window — the bot saves and stops)")
    log("READY port=%d probs=%s" % (port, probs))
    if "--detach" in argv:
        return 0 if not probs else 3
    return follow(proc, port)


def follow(proc, port):
    """Keeps this single window as the bot console: shows the bot log (secrets hidden). Ctrl+C / closing → orderly stop."""
    stop_ev = threading.Event()

    def on_close(*_):
        if not stop_ev.is_set():
            stop_ev.set()
            say("\nstopping (saving data)…")
            stop(stop_ollama=False, quiet=True)
    for sig in ("SIGINT", "SIGTERM", "SIGBREAK", "SIGHUP"):
        if hasattr(signal, sig):
            try:
                signal.signal(getattr(signal, sig), on_close)
            except (ValueError, OSError):
                pass
    say(col("\n---- bot output (logs/bot.log) ----", "36"))
    p = os.path.join(LOGS, "bot.log")
    with open(p, "rb") as f:
        f.seek(max(0, os.path.getsize(p) - 3000))
        while not stop_ev.is_set():
            ln = f.readline()
            if ln:
                say(ln.decode("utf-8", "replace").rstrip("\r\n"))
                continue
            if proc.poll() is not None:
                say("\nZintchiBot stopped (exit %s)." % proc.returncode)
                break
            time.sleep(0.4)
    try:
        proc.wait(timeout=95)
    except Exception:                                                  # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    try:
        if WIN:
            os.system("")                                              # enables ANSI colours in cmd.exe
        sys.exit(main(sys.argv[1:]))
    except StepError as e:
        fail(str(e))
        sys.exit(2)
