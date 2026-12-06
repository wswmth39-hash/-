# -*- coding: utf-8 -*-
"""CODE EVOLUTION — النظام يعدّل كوده هو (البوت + نظام الذكاء)، بأمان:
  اقتراح تعديل (من النموذج اللغوي المحلي، أو ملف تعديل تحطه أنت بمجلد inbox/patches)
  ← فحص (الملف مسموح، النص القديم موجود مرة وحدة، الكود يترجم، الاختبارات نفسها ما تتغيّر، ما فيه مفاتيح)
  ← نسخة معزولة من المشروع كامل + تطبيق التعديل عليها ← تشغيل كل اختبارات البوت عليها (python pocket_bot.py --test)
  ← لو نجحت كلها: نسخة احتياطية من الملف الأصلي ← تطبيق ← ينتظر إعادة تشغيل
  ← بعد التشغيل: لو البوت طاح بأول دقايق أو زادت الأخطاء ← رجوع تلقائي للنسخة السابقة.

الحارس (ما يتعدّل أبدًا — عشان دايمًا نقدر نرجع لو صار شي غلط):
  هذا الملف (محرك التعديل والرجوع)، guardian.py (المشغّل اللي يرجّع لو البوت طاح)، الاختبارات (zintchi_ai/tests.py
  ودوال الاختبار داخل pocket_bot.py — عشان ما «ينجّح» تعديل بإضعاف الاختبار)، و settings.json (التوكن والمفاتيح).
ما فيه نموذج لغوي ← ما فيه توليد كود تلقائي (ما نسوي بديل وهمي)، بس تقدر تحط تعديلات جاهزة بـ inbox/patches."""
import ast
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

GUARDIAN = {"zintchi_ai/codevo.py", "guardian.py", "zintchi_ai/tests.py", "zintchi_ai/tests_intel.py", "zintchi_ai/tests_web.py", "zintchi_ai/bench.py", "zintchi_ai/tests_lab.py", "zintchi_ai/matrix.py",
            "zintchi_ai/tests_v56.py", "zintchi_ai/bench2.py", "zintchi_ai/tests_v58.py", "zintchi_ai/rbench.py", "zintchi_ai/zrb2.py", "zintchi_ai/rbench_report.py", "zintchi_ai/tests_reason.py", "zintchi_ai/tests_v59.py", "zintchi_ai/skill_tasks.py", "zintchi_ai/skillfactory.py", "zintchi_ai/tests_v60.py", "zintchi_ai/devteam.py", "zintchi_ai/tests_v61.py", "zintchi_ai/tests_v62.py", "zintchi_ai/triage.py", "zintchi_ai/agentnet.py", "zintchi_ai/agentmgr.py", "zintchi_ai/tests_v63.py", "settings.json",
            "zintchi_ai/models.py", "zintchi_ai/aimon.py", "zintchi_ai/tests_local.py", "zintchi_launcher.py"}   # 5.8: حارس «محلي فقط» ما يعدّله التطوير الذاتي
# تعديل يضيف حذف لسجلات التطور (عشان يخفي فشل) = مرفوض. ومحرك حماية السجلات بـ store.py ما ينشال.
HISTORY_RE = re.compile(r"(?i)\bdrop\s+(table|trigger)\b|\bdelete\s+from\s+(code_versions|config_versions|limit_changes|improvements|dev_cycles|"
                        r"diagnostics|debates)\b|trim_activity\s*\(\s*0|PRAGMA\s+writable_schema|\brecursive_triggers\b")
NEW_FILE_RE = re.compile(r"^zintchi_ai/[a-z][a-z0-9_]{1,40}\.py$")
COUNT_RE = re.compile(r"\((\d+) فحص\)")
FROZEN_FUNCS = ("run_tests", "_test")          # دوال داخل pocket_bot.py ما تتغيّر (الاختبارات)
SECRET_RE = re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b|\"session\"\s*:\s*\"[^\"]{12,}\"")
BOOT_GRACE = 180         # لو البوت طاح خلال هالثواني بعد تعديل جديد = التعديل هو السبب ← رجوع
MAX_PER_DAY = 6


def _rel(root, p):
    return os.path.relpath(p, root).replace(os.sep, "/")


def _frozen_dump(src):
    """بصمة دوال الاختبار — لازم تبقى نفسها بعد أي تعديل."""
    out = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.FunctionDef) and n.name.startswith(FROZEN_FUNCS):
            out[n.name] = ast.dump(n)
    return out


def project_files(root):
    fs = [f for f in os.listdir(root) if f.endswith(".py")]
    pk = os.path.join(root, "zintchi_ai")
    if os.path.isdir(pk):
        fs += ["zintchi_ai/" + f for f in os.listdir(pk) if f.endswith(".py")]
    return sorted(fs)


class CodeEvolution:
    def __init__(s, core, root=None, backup_dir=None, timeout=900, python=None):
        s.core = core
        s.root = os.path.abspath(root or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        s.backup_dir = os.path.abspath(backup_dir or os.path.join(s.root, "ai_backups", "code"))
        s.inbox = os.path.join(s.root, "inbox", "patches")
        s.timeout, s.python = timeout, python or sys.executable
        s.st = core.st
        s.st.exec("""CREATE TABLE IF NOT EXISTS code_versions (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, file TEXT, why TEXT, source TEXT,
                     status TEXT, backup TEXT, old_hash TEXT, new_hash TEXT, diff TEXT, test_out TEXT, err_before REAL, applied REAL)""")
        s.st.exec("CREATE TRIGGER IF NOT EXISTS keep_code_versions BEFORE DELETE ON code_versions BEGIN "
                  "SELECT RAISE(ABORT, 'سجل تطوير الكود للإضافة بس'); END")
        s.smoke_enabled = True

    # ---------- الملفات ----------
    def targets(s):
        return [f for f in project_files(s.root) if f not in GUARDIAN]

    def read(s, rel):
        with open(os.path.join(s.root, rel), encoding="utf-8") as f:
            return f.read()

    # ---------- الفحص ----------
    def validate(s, patch):
        """يرجع (المحتوى الجديد، None) أو (None، سبب الرفض)."""
        if not isinstance(patch, dict):
            return None, "صيغة غلط"
        rel = str(patch.get("file", "")).replace("\\", "/").lstrip("./")
        old, new = patch.get("old"), patch.get("new")
        if rel in GUARDIAN or rel.split("/")[-1] in ("codevo.py", "guardian.py", "settings.json", "tests.py", "tests_intel.py", "tests_web.py", "bench.py", "tests_lab.py", "matrix.py", "tests_v56.py", "bench2.py", "tests_v58.py", "rbench.py", "zrb2.py", "rbench_report.py", "tests_reason.py", "tests_v59.py", "tests_local.py", "aimon.py", "zintchi_launcher.py", "skill_tasks.py", "skillfactory.py", "tests_v60.py", "devteam.py", "tests_v61.py", "tests_v62.py", "triage.py", "agentnet.py", "agentmgr.py", "tests_v63.py"):
            return None, "🔒 «%s» من الحارس — ما يتعدّل (عشان الرجوع يبقى ممكن دايمًا)" % rel
        if patch.get("create"):                      # ملف جديد (وحدة/أداة جديدة) داخل zintchi_ai بس
            if not NEW_FILE_RE.match(rel):
                return None, "ملف جديد لازم يكون zintchi_ai/<اسم>.py"
            if os.path.exists(os.path.join(s.root, rel)):
                return None, "الملف موجود — استخدم تعديل مو إنشاء"
            if not isinstance(new, str) or not new.strip() or len(new) > 20000:
                return None, "محتوى الملف الجديد فاضي أو كبير زيادة"
            if SECRET_RE.search(new):
                return None, "🔒 التعديل فيه شي يشبه توكن/مفتاح"
            if HISTORY_RE.search(new):
                return None, "🔒 التعديل يحذف من سجل التطور — ممنوع"
            try:
                ast.parse(new)
            except SyntaxError as e:
                return None, "الكود الجديد ما يترجم: %s (سطر %s)" % (e.msg, e.lineno)
            return new, None
        if rel not in s.targets():
            return None, "ملف مو من المشروع: %s" % rel
        if not isinstance(old, str) or not isinstance(new, str) or not old.strip() or old == new:
            return None, "لازم old و new نصوص ومختلفة"
        if len(new) > 20000:
            return None, "التعديل كبير زيادة (أقصى 20 ألف حرف بالمرة)"
        src = s.read(rel)
        if src.count(old) != 1:
            return None, "النص القديم موجود %d مرة (لازم مرة وحدة بالضبط)" % src.count(old)
        if SECRET_RE.search(new):
            return None, "🔒 التعديل فيه شي يشبه توكن/مفتاح"
        out = src.replace(old, new)
        try:
            ast.parse(out)
        except SyntaxError as e:
            return None, "الكود الجديد ما يترجم: %s (سطر %s)" % (e.msg, e.lineno)
        if rel == "pocket_bot.py" and _frozen_dump(src) != _frozen_dump(out):
            return None, "🔒 التعديل يغيّر دوال الاختبار — ممنوع"
        if len(HISTORY_RE.findall(out)) > len(HISTORY_RE.findall(src)):
            return None, "🔒 التعديل يحذف من سجل التطور — ممنوع (السجلات للإضافة بس)"
        if rel == "zintchi_ai/store.py":
            bad = _history_guard_weakened(src, out)
            if bad:
                return None, "🔒 " + bad
        return out, None

    # ---------- التجربة المعزولة ----------
    def stage(s, rel, content):
        d = tempfile.mkdtemp(prefix="zintchi_codevo_")
        for f in project_files(s.root):
            dst = os.path.join(d, f)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(s.root, f), dst)
        with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
            f.write(content)
        return d

    def _env(s):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PO_", "TG_", "ZINTCHI_"))}
        env["PYTHONIOENCODING"] = "utf-8"
        return env

    def run_tests(s, d):
        """الاختبارات تنادى مباشرة (run_tests المجمّدة) — مو عن طريق main — عشان تعديل على طريقة التشغيل ما يقدر يتخطاها.
        وبعدها: عدد الفحوص ما ينقص عن أعلى عدد شفناه، والوقت ما يتضاعف بشكل غريب (مقارنة بالإصدار السابق)."""
        t0 = time.time()
        try:
            p = subprocess.run([s.python, "-E", "-s", "-c", "import pocket_bot; pocket_bot.run_tests()"], cwd=d, env=s._env(), capture_output=True,
                               timeout=s.timeout, stdin=subprocess.DEVNULL)
            out = (p.stdout + p.stderr).decode("utf-8", "replace")
            ok = p.returncode == 0 and "كل الاختبارات نجحت" in out
        except subprocess.TimeoutExpired:
            ok, out = False, "الاختبارات طولت أكثر من %d ثانية" % s.timeout
        secs = round(time.time() - t0, 1)
        m = COUNT_RE.findall(out)
        n = int(m[-1]) if m else None
        base = s.st.kv_get("codevo_baseline") or {}
        if ok and n is not None and base.get("checks") and n < base["checks"]:
            ok, out = False, out + "\n❌ عدد الفحوص نقص: %d مقابل %d بالإصدار السابق" % (n, base["checks"])
        if ok and n is not None and base.get("secs") and secs > 2.5 * base["secs"] + 60:
            ok, out = False, out + "\n❌ الاختبارات صارت أبطأ بكثير: %.0fث مقابل %.0fث" % (secs, base["secs"])
        if ok and n is not None:
            s.st.kv_set("codevo_baseline", {"checks": max(n, base.get("checks") or 0), "secs": secs, "ts": time.time()})
        return ok, out[-1500:], secs

    def smoke(s, d, wait=40):
        """تشغيل فعلي للنسخة المعدّلة (محاكاة، منفذ خاص، بدون إنترنت/نموذج/تطوير كود): لازم الصفحة ترد /ping ويشتغل الذكاء بدون أخطاء."""
        if "def serve(" not in open(os.path.join(d, "pocket_bot.py"), encoding="utf-8").read():
            return True, "تخطّي (المشروع بدون خادم)"
        import socket
        import urllib.request
        so = socket.socket()
        so.bind(("127.0.0.1", 0))
        port = so.getsockname()[1]
        so.close()
        logf = os.path.join(d, "smoke.log")
        env = dict(s._env(), PYTHONUNBUFFERED="1")
        with open(logf, "wb") as lf:
            p = subprocess.Popen([s.python, "-u", "-E", "-s", "pocket_bot.py", "--sim", "--smoke", "--no-browser", "--port", str(port)], cwd=d, env=env,
                                 stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            ok, why, t0 = False, "ما ردت الصفحة خلال %d ث" % wait, time.time()
            try:
                while time.time() - t0 < wait:
                    if p.poll() is not None:
                        why = "البوت طلع بنفسه (رمز %s)" % p.returncode
                        break
                    try:
                        with urllib.request.urlopen("http://127.0.0.1:%d/ping" % port, timeout=1) as r:
                            if b"zintchi" in r.read(200):
                                ok = True
                                break
                    except Exception:
                        time.sleep(0.5)
                if ok:                                    # نخلي الذكاء يحمّل ويشتغل شوي (لين يطبع إنه اشتغل، أو تخلص المهلة)
                    t1 = time.time()
                    while time.time() - t1 < wait and "نظام الذكاء:" not in open(logf, encoding="utf-8", errors="replace").read():
                        time.sleep(0.5)
                    time.sleep(5)
                    if p.poll() is not None:
                        ok, why = False, "طاح بعد التشغيل (رمز %s)" % p.returncode
            finally:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(10)
                    except subprocess.TimeoutExpired:
                        p.kill()
        out = open(logf, encoding="utf-8", errors="replace").read()
        if ok and "Traceback" in out:
            ok, why = False, "فيه Traceback بالتشغيل"
        if ok and "نظام الذكاء: شغّال" not in out:
            ok, why = False, "نظام الذكاء ما اشتغل بالتشغيل التجريبي"
        return ok, ("✅ اشتغل فعلاً (منفذ %d) والذكاء حمّل" % port) if ok else (why + "\n" + out[-800:])

    def import_graph(s):
        """ملف ← الوحدات اللي يستوردها (بأسمائها الكاملة: pocket_bot / zintchi_ai.x)."""
        g = {}
        for f in project_files(s.root):
            try:
                tree = ast.parse(s.read(f))
            except (SyntaxError, OSError, UnicodeDecodeError):
                continue
            imps = set()
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    imps |= {a.name for a in n.names}
                elif isinstance(n, ast.ImportFrom):
                    base = ("zintchi_ai" + ("." + n.module if n.module else "")) if n.level and f.startswith("zintchi_ai/") else (n.module or "")
                    imps.add(base)
                    imps |= {base + "." + a.name for a in n.names}
            g[f] = imps
        return g

    def dependents(s, rel):
        """مين يستورد هالملف (مباشر أو غير مباشر) — يعني وش ممكن يتأثر بالتعديل."""
        g = s.import_graph()
        out, frontier = set(), {rel[:-3].replace("/", ".")}
        while frontier:
            nxt = set()
            for f, imps in g.items():
                if f != rel and f not in out and imps & frontier:
                    out.add(f)
                    nxt.add(f[:-3].replace("/", "."))
            frontier = nxt
        return sorted(out)

    # ---------- التطبيق ----------
    def err_rate(s, t0, t1):
        n = s.st.val("SELECT COUNT(*) FROM activity WHERE kind='error' AND ts BETWEEN ? AND ?", (t0, t1), 0)
        return n / max(1.0, (t1 - t0) / 3600.0)

    def applied_today(s):
        return s.st.val("SELECT COUNT(*) FROM code_versions WHERE status IN ('applied','active','rolled_back','auto_rollback') AND ts > ?",
                        (time.time() - 86400,), 0)

    def apply(s, patch, source="llm"):
        """التطوير الكامل لتعديل واحد. يرجع dict بالنتيجة (وكل شي ينسجل بالسجل وجدول code_versions)."""
        rel = str((patch or {}).get("file", "")).replace("\\", "/").lstrip("./")
        why = str((patch or {}).get("why", ""))[:300]
        if s.applied_today() >= MAX_PER_DAY:
            return {"ok": False, "why": "وصل حد التعديلات اليومية (%d)" % MAX_PER_DAY}
        content, bad = s.validate(patch)
        if bad:
            s._record(rel, why, source, "refused", test_out=bad)
            s.st.log("code_evolution", "🔒 رفض تعديل كود (%s): %s" % (rel or "?", bad), agent="codevo")
            return {"ok": False, "why": bad}
        create = bool(patch.get("create"))
        deps = [] if create else s.dependents(rel)
        d = s.stage(rel, content)
        smoke_ok, smoke_msg = None, ""
        try:
            ok, out, secs = s.run_tests(d)
            if ok and s.smoke_enabled:
                smoke_ok, smoke_msg = s.smoke(d)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        diff = json.dumps({"old": (patch.get("old") or "")[:3000], "new": patch["new"][:3000], "create": create, "affects": deps},
                          ensure_ascii=False)
        if not ok:
            vid = s._record(rel, why, source, "failed_tests", diff=diff, test_out=out)
            s.st.log("code_evolution", "❌ تعديل كود على %s فشل بالاختبارات (%.0f ث) — ما انطبق" % (rel, secs), agent="codevo", ref=vid)
            return {"ok": False, "why": "فشل بالاختبارات", "out": out, "id": vid}
        if smoke_ok is False:
            vid = s._record(rel, why, source, "failed_smoke", diff=diff, test_out=(out + "\n--- التشغيل الفعلي ---\n" + smoke_msg)[-2500:])
            s.st.log("code_evolution", "❌ تعديل كود على %s نجح بالاختبارات بس فشل بالتشغيل الفعلي: %s — ما انطبق" % (rel, smoke_msg[:120]),
                     agent="codevo", ref=vid)
            return {"ok": False, "why": "فشل بالتشغيل الفعلي", "out": smoke_msg, "id": vid}
        out = out + ("\n--- التشغيل الفعلي ---\n" + smoke_msg if smoke_msg else "") + ("\nيتأثر: " + "، ".join(deps) if deps else "")
        os.makedirs(s.backup_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S") + "_%03d" % (int(time.time() * 1000) % 1000)
        if create:
            bk, src = NEW_MARK, ""
        else:
            bk = os.path.join(s.backup_dir, "%s__%s" % (stamp, rel.replace("/", "__")))
            shutil.copy2(os.path.join(s.root, rel), bk)
            src = s.read(rel)
        now = time.time()
        tmp = os.path.join(s.root, rel + ".codevo_tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp, os.path.join(s.root, rel))
        vid = s._record(rel, why, source, "applied", backup=bk, old_hash=_h(src), new_hash=_h(content), diff=diff, test_out=out,
                        err_before=s.err_rate(now - 6 * 3600, now), applied=now)
        s.st.kv_set("code_pending", {"id": vid, "ts": now})
        s.st.log("code_evolution", "🧬 تعديل كود انطبق على %s (نجح بكل الاختبارات بـ %.0f ث) — يشتغل بعد إعادة التشغيل. السبب: %s" % (rel, secs, why),
                 agent="codevo", ref=vid)
        return {"ok": True, "id": vid, "backup": bk, "secs": secs}

    def _record(s, rel, why, source, status, backup=None, old_hash=None, new_hash=None, diff=None, test_out=None, err_before=None, applied=None):
        return s.st.exec("INSERT INTO code_versions (ts, file, why, source, status, backup, old_hash, new_hash, diff, test_out, err_before, applied) "
                         "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                         (time.time(), rel, why, source, status, backup, old_hash, new_hash, diff, test_out, err_before, applied)).lastrowid

    # ---------- الرجوع ----------
    def rollback(s, vid=None, why="يدوي", status="rolled_back"):
        """يرجّع آخر تعديل منطبق (أو المحدد). الرجوع بالترتيب: لو فيه تعديلات أحدث على نفس الملف ترجع قبله."""
        q = "SELECT id, file, backup, new_hash FROM code_versions WHERE status IN ('applied','active')"
        r = s.st.one(q + (" AND id=?" if vid else "") + " ORDER BY id DESC LIMIT 1", (vid,) if vid else ())
        if not r:
            return False, "ما فيه تعديل كود منطبق نرجع عنه"
        vid, rel, bk, nh = r
        newer = s.st.val("SELECT COUNT(*) FROM code_versions WHERE status IN ('applied','active') AND file=? AND id>?", (rel, vid), 0)
        if newer:
            return False, "فيه %d تعديل أحدث على نفس الملف — ارجع عنها أول" % newer
        cur = os.path.join(s.root, rel)
        if bk == NEW_MARK:                    # ملف جديد ← الرجوع = نشيله (ونحفظ نسخة منه)
            if os.path.exists(cur):
                os.makedirs(s.backup_dir, exist_ok=True)
                shutil.move(cur, os.path.join(s.backup_dir, "removed_%d__%s" % (int(time.time()), rel.replace("/", "__"))))
        elif not bk or not os.path.exists(bk):
            return False, "النسخة الاحتياطية مفقودة"
        else:
            if os.path.exists(cur) and _h(s.read(rel)) != nh:
                keep = cur + ".manual_%d" % int(time.time())
                shutil.copy2(cur, keep)        # الملف تغيّر يدويًا بعد التعديل — نحفظ نسخته قبل ما نرجّع
            shutil.copy2(bk, cur)
        s.st.exec("UPDATE code_versions SET status=? WHERE id=?", (status, vid))
        p = s.st.kv_get("code_pending")
        if p and p.get("id") == vid:
            s.st.kv_set("code_pending", None)
        s.st.log("code_evolution", "↩️ رجوع عن تعديل الكود #%d (%s): %s — يشتغل بعد إعادة التشغيل" % (vid, rel, why), agent="codevo", ref=vid)
        return True, "رجع عن تعديل #%d على %s" % (vid, rel)

    # ---------- بعد التشغيل ----------
    def on_boot(s):
        """يتنادى أول ما يشتغل البوت: التعديل المنتظر صار «شغّال تحت المراقبة»."""
        p = s.st.kv_get("code_pending")
        if p:
            s.st.kv_set("code_watch", {"id": p["id"], "boot": time.time()})
            s.st.kv_set("code_pending", None)
            s.st.log("code_evolution", "🧬 تعديل الكود #%d شغّال الحين — تحت المراقبة" % p["id"], agent="codevo", ref=p["id"])

    def post_check(s, min_hours=1.0):
        """بعد ساعة من التشغيل: لو الأخطاء زادت كثير عن قبل التعديل ← رجوع تلقائي. وإلا يصير التعديل «معتمد»."""
        w = s.st.kv_get("code_watch")
        if not w:
            return None
        now = time.time()
        if now - w["boot"] < min_hours * 3600:
            return None
        r = s.st.one("SELECT err_before FROM code_versions WHERE id=?", (w["id"],))
        before = (r[0] if r else 0) or 0
        after = s.err_rate(w["boot"], now)
        s.st.kv_set("code_watch", None)
        if after > max(3.0, 3 * before):
            ok, msg = s.rollback(w["id"], "الأخطاء زادت (%.1f/ساعة بعد مقابل %.1f قبل)" % (after, before), status="auto_rollback")
            return {"auto_rollback": w["id"], "ok": ok, "msg": msg}
        s.st.exec("UPDATE code_versions SET status='active' WHERE id=? AND status='applied'", (w["id"],))
        s.st.log("code_evolution", "✅ تعديل الكود #%d اعتُمد (الأخطاء %.1f/ساعة مقابل %.1f قبل)" % (w["id"], after, before), agent="codevo")
        return {"kept": w["id"]}

    # ---------- مصادر التعديلات ----------
    def inbox_patches(s):
        if not os.path.isdir(s.inbox):
            return []
        out = []
        done = os.path.join(s.inbox, "done")
        for f in sorted(os.listdir(s.inbox)):
            p = os.path.join(s.inbox, f)
            if not f.endswith(".json") or not os.path.isfile(p):
                continue
            try:
                with open(p, encoding="utf-8") as fh:
                    d = json.load(fh)
                for x in (d if isinstance(d, list) else [d]):
                    if isinstance(x, dict):
                        x.setdefault("why", "تعديل من inbox/patches/%s" % f)
                        out.append(x)
            except (OSError, ValueError) as e:
                s.st.log("code_evolution", "ملف تعديل غلط %s: %s" % (f, e), agent="codevo")
            os.makedirs(done, exist_ok=True)
            os.replace(p, os.path.join(done, "%d_%s" % (int(time.time()), f)))
        return out

    def recent_errors(s, n=5):
        return s.st.rows("SELECT err, kind FROM tasks WHERE status='failed' AND err IS NOT NULL AND finished > ? ORDER BY id DESC LIMIT ?",
                         (time.time() - 3 * 86400, n))

    def context_for(s, err):
        """من الـ traceback: الملف والسطر ← مقطع الكود حوله."""
        best = None
        for m in re.finditer(r'File "([^"]+)", line (\d+)', err or ""):
            path = m.group(1).replace("\\", "/")
            for t in s.targets():
                if path.endswith("/" + t) or path == t:
                    best = (t, int(m.group(2)))
        if not best:
            return None
        rel, ln = best
        lines = s.read(rel).splitlines()
        a, b = max(0, ln - 25), min(len(lines), ln + 15)
        return rel, "\n".join(lines[a:b])

    def propose_llm(s, rng):
        """النموذج اللغوي المحلي يقترح تعديل: يصلّح خطأ صار فعلاً، وإلا يحسّن دالة بالذكاء (متانة/سرعة) بدون تغيير سلوكها."""
        router = s.core.router
        if not router.enabled or not router.probe():
            return None, "ما فيه نموذج لغوي محلي (Ollama) — توليد الكود التلقائي يحتاجه. تقدر تحط تعديلات جاهزة بـ inbox/patches"
        goal, ctx = None, None
        goals = s.st.kv_get("codevo_goals") or []
        while goals and ctx is None:                 # أهداف من التشخيص الذاتي أول (خطأ متكرر حقيقي بوكيل)
            g = goals.pop(0)
            cx = s.context_for(g.get("err", ""))
            if cx:
                goal, ctx = "التشخيص الذاتي لقى إن الوكيل %s يفشل كثير (%s). صلّح سبب هذا الخطأ:\n%s" % (g["agent"], g.get("why", ""), g["err"][-1200:]), cx
        s.st.kv_set("codevo_goals", goals)
        for err, kind in ([] if ctx else s.recent_errors()):
            c = s.context_for(err)
            if c:
                goal = "صلّح هذا الخطأ اللي صار فعلاً بمهمة %s:\n%s" % (kind, err[-1200:])
                ctx = c
                break
        if ctx is None:
            fs = [f for f in s.targets() if f.startswith("zintchi_ai/") and f not in ("zintchi_ai/__init__.py",)]
            rel = rng.choice(fs)
            src = s.read(rel)
            funcs = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and 6 < (n.end_lineno - n.lineno) < 60]
            if not funcs:
                return None, "ما لقيت دالة مناسبة"
            fn = rng.choice(funcs)
            lines = src.splitlines()
            ctx = (rel, "\n".join(lines[fn.lineno - 1:fn.end_lineno]))
            goal = "حسّن الدالة %s (متانة ضد مدخلات غريبة أو سرعة) بدون ما تغيّر سلوكها أو واجهتها." % fn.name
        rel, snippet = ctx
        deps = s.dependents(rel)
        if deps:
            goal += "\nانتبه: هالملفات تستورد منه (لا تغيّر أسماء الدوال أو معاملاتها): %s" % "، ".join(deps[:8])
        prompt = ("أنت تعدّل كود بايثون لنظام تداول. %s\n\nالملف: %s\nالمقطع:\n```python\n%s\n```\n\n"
                  "رد JSON فقط: {\"old\": نص موجود حرفيًا بالمقطع (سطور كاملة، يكفي يكون فريد)، \"new\": البديل، \"why\": السبب بجملة}. "
                  "تعديل صغير ومحدد. لا تضيف استيراد مكتبات خارجية. لا تلمس توكنات أو كلمات سر." % (goal, rel, snippet))
        res = router.generate("code", prompt, want_json=True, timeout=300)
        if not isinstance(res, dict) or not res.get("old") or not res.get("new"):
            return None, "النموذج ما رجّع تعديل صالح"
        return {"file": rel, "old": res["old"], "new": res["new"], "why": str(res.get("why", goal))[:300]}, None

    def cycle(s, seed=None, use_llm=True):
        """دورة: مراقبة آخر تعديل ← تعديلات inbox ← اقتراح واحد من النموذج اللغوي."""
        out = {"post": s.post_check(), "applied": [], "skipped": None}
        if s.st.kv_get("code_pending"):
            out["skipped"] = "فيه تعديل ينتظر إعادة التشغيل"
            return out
        for p in s.inbox_patches():
            r = s.apply(p, source="inbox")
            out["applied"].append(r)
            if r.get("ok"):
                return out
        if use_llm:
            p, why = s.propose_llm(random.Random(seed))
            if p is None:
                out["skipped"] = why
                s.st.kv_set("codevo_last_skip", {"ts": time.time(), "why": why})
            else:
                out["applied"].append(s.apply(p, source="llm"))
        return out

    def history(s, limit=15):
        return s.st.rows("SELECT id, ts, file, why, source, status FROM code_versions ORDER BY id DESC LIMIT ?", (limit,))

    def status(s):
        return {"pending": s.st.kv_get("code_pending"), "watch": s.st.kv_get("code_watch"), "last_skip": s.st.kv_get("codevo_last_skip"),
                "today": s.applied_today(), "max_day": MAX_PER_DAY, "guardian": sorted(GUARDIAN)}


NEW_MARK = "__new_file__"


def _history_guard_weakened(src, out):
    """store.py: جداول السجلات المحمية لازم تبقى نفسها أو أكثر، وتعليمة المنع (RAISE) لازم تبقى."""
    def tables(code):
        try:
            for n in ast.parse(code).body:
                if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "HISTORY_TABLES" for t in n.targets):
                    return set(ast.literal_eval(n.value))
        except (SyntaxError, ValueError):
            return None
        return None
    a, b = tables(src), tables(out)
    if a is not None and (b is None or not a <= b):
        return "التعديل يشيل حماية سجلات التطور (HISTORY_TABLES)"
    if "RAISE(ABORT" in src and "RAISE(ABORT" not in out:
        return "التعديل يشيل منع الحذف من السجلات"
    return None


def _h(t):
    import hashlib
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]


def boot_guard(root, db_path, code=None, uptime=None):
    """للمشغّل guardian.py (بدون استيراد باقي النظام): لو البوت طاح بسرعة بعد تعديل كود جديد ← يرجّع آخر تعديل بنفسه."""
    import sqlite3
    if not os.path.exists(db_path):
        return None
    c = sqlite3.connect(db_path, timeout=10)
    try:
        def kv(k):
            r = c.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
            return json.loads(r[0]) if r and r[0] else None
        w = kv("code_watch") or kv("code_pending")
        if not w or uptime is None or uptime > BOOT_GRACE or code in (0, None):
            return None
        r = c.execute("SELECT id, file, backup FROM code_versions WHERE id=?", (w["id"],)).fetchone()
        if not r or not r[2]:
            return None
        if r[2] == NEW_MARK:
            p = os.path.join(root, r[1])
            if os.path.exists(p):
                os.remove(p)
        elif not os.path.exists(r[2]):
            return None
        else:
            shutil.copy2(r[2], os.path.join(root, r[1]))
        c.execute("UPDATE code_versions SET status='auto_rollback' WHERE id=?", (r[0],))
        for k in ("code_watch", "code_pending"):
            c.execute("INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)", (k, "null"))
        c.execute("INSERT INTO activity (ts, kind, agent, ref, msg, data) VALUES (?,?,?,?,?,?)",
                  (time.time(), "code_evolution", "guardian", str(r[0]),
                   "↩️ الحارس رجّع تعديل الكود #%d (%s): البوت طاح بعد %.0f ثانية من التشغيل (رمز %s)" % (r[0], r[1], uptime, code), "{}"))
        c.commit()
        return {"rolled_back": r[0], "file": r[1]}
    finally:
        c.close()
