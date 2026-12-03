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

GUARDIAN = {"zintchi_ai/codevo.py", "guardian.py", "zintchi_ai/tests.py", "settings.json"}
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
        if rel in GUARDIAN or rel.split("/")[-1] in ("codevo.py", "guardian.py", "settings.json"):
            return None, "🔒 «%s» من الحارس — ما يتعدّل (عشان الرجوع يبقى ممكن دايمًا)" % rel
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

    def run_tests(s, d):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PO_", "TG_", "ZINTCHI_"))}
        env["PYTHONIOENCODING"] = "utf-8"
        t0 = time.time()
        try:
            p = subprocess.run([s.python, "-E", "-s", "pocket_bot.py", "--test"], cwd=d, env=env, capture_output=True,
                               timeout=s.timeout, stdin=subprocess.DEVNULL)
            out = (p.stdout + p.stderr).decode("utf-8", "replace")
            ok = p.returncode == 0 and "كل الاختبارات نجحت" in out
        except subprocess.TimeoutExpired:
            ok, out = False, "الاختبارات طولت أكثر من %d ثانية" % s.timeout
        return ok, out[-1500:], round(time.time() - t0, 1)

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
        d = s.stage(rel, content)
        try:
            ok, out, secs = s.run_tests(d)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        diff = json.dumps({"old": patch["old"][:3000], "new": patch["new"][:3000]}, ensure_ascii=False)
        if not ok:
            vid = s._record(rel, why, source, "failed_tests", diff=diff, test_out=out)
            s.st.log("code_evolution", "❌ تعديل كود على %s فشل بالاختبارات (%.0f ث) — ما انطبق" % (rel, secs), agent="codevo", ref=vid)
            return {"ok": False, "why": "فشل بالاختبارات", "out": out, "id": vid}
        os.makedirs(s.backup_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S") + "_%03d" % (int(time.time() * 1000) % 1000)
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
        if not bk or not os.path.exists(bk):
            return False, "النسخة الاحتياطية مفقودة"
        cur = os.path.join(s.root, rel)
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
        for err, kind in s.recent_errors():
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
        if not r or not r[2] or not os.path.exists(r[2]):
            return None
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
