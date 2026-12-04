# -*- coding: utf-8 -*-
"""📋 ZINTCHI AUTONOMOUS PROJECT MANAGER — مشاريع طويلة: هدف ← مراحل/مهام بأدوار واعتماديات ← تنفيذ على دفعات (ميزانية وقت)
← متابعة الوقت (التقدير مقابل الفعلي) ← كشف التأخير ← إعادة التوزيع عند الفشل ← نسبة الإنجاز ← اختبار قبول ← تسليم.

الفصل بين المشاريع:
  • ملفات: كل مشروع بمجلد projects/p<ID> — الكتابة خارج المجلد ممنوعة بالكود.
  • ذاكرة: نطاق project:<ID> — مشروع ما يشوف ذاكرة مشروع ثاني (المشتركة بس).
  • صلاحيات: قائمة الأدوار المسموحة لكل مشروع — دور خارجها ← المهمة ترفض."""
import json
import os
import time

from .store import jd, jl
from .teams import topo

SCHEMA = """CREATE TABLE IF NOT EXISTS projects (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, name TEXT, goal TEXT, kind TEXT, spec TEXT,
    status TEXT, priority REAL, roles TEXT, dir TEXT, deadline REAL, progress REAL, report TEXT, accepted INTEGER DEFAULT 0, origin TEXT);
CREATE TABLE IF NOT EXISTS ptasks (id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER, key TEXT, op TEXT, args TEXT, deps TEXT, role TEXT,
    status TEXT, est REAL, started REAL, finished REAL, attempts INTEGER DEFAULT 0, result TEXT, why TEXT, delayed INTEGER DEFAULT 0)"""
ACTIVE = ("active", "blocked")


class ProjectManager:
    def __init__(s, core, root=None):
        s.core = core
        s.st = core.st
        s.root = root or os.getcwd()
        for stmt in SCHEMA.split(";"):
            if stmt.strip():
                s.st.exec(stmt)

    def dir(s, pid):
        p = os.path.abspath(os.path.join(s.root, "projects", "p%d" % pid))
        os.makedirs(p, exist_ok=True)
        return p

    def write(s, pid, rel, content):
        base = s.dir(pid)
        p = os.path.abspath(os.path.join(base, rel))
        if not p.startswith(base + os.sep):
            raise PermissionError("ممنوع: كتابة خارج مجلد المشروع (%s)" % rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        return p

    def create(s, goal, kind="software", spec=None, deadline_h=24, roles=None, priority=5, name=None, origin="user"):
        civ = s.core.civ
        spec = dict(spec or {})
        steps = civ.plan(goal, kind, spec)
        if topo(steps) is None:
            raise ValueError("الخطة فيها دورة")
        allowed = sorted(set(roles or [civ.ops[x["op"]][0] for x in steps]))
        pid = s.st.exec("INSERT INTO projects (ts, name, goal, kind, spec, status, priority, roles, deadline, progress, origin) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (time.time(), (name or goal)[:80], goal, kind, jd(spec), "active", float(priority), jd(allowed),
                         time.time() + deadline_h * 3600, 0.0, origin)).lastrowid
        d = s.dir(pid)
        s.st.exec("UPDATE projects SET dir=? WHERE id=?", (d, pid))
        for st in steps:
            args = dict(st["args"])
            if st["op"] == "project.build":
                args["dir"] = os.path.join(d, "build")
            if st["op"] in ("memory.put", "research.recall", "science.study"):
                args["scope"] = "project:%d" % pid
            s.st.exec("INSERT INTO ptasks (project_id, key, op, args, deps, role, status, est) VALUES (?,?,?,?,?,?,?,?)",
                      (pid, st["id"], st["op"], jd(args), jd(st.get("deps", [])), civ.ops[st["op"]][0], "queued", float(st.get("est", 10))))
        s.st.log("project", "📋 مشروع #%d «%s» (%s): %d مهمة · أدوار %s" % (pid, goal[:60], kind, len(steps), "، ".join(allowed)), agent="role_planner")
        return pid

    def tasks(s, pid):
        return [dict(zip(("id", "key", "op", "args", "deps", "role", "status", "est", "started", "finished", "attempts", "why", "delayed"), r))
                for r in s.st.rows("SELECT id, key, op, args, deps, role, status, est, started, finished, attempts, why, delayed FROM ptasks "
                                   "WHERE project_id=? ORDER BY id", (pid,))]

    def tick(s, pid, budget_s=60.0):
        """ينفّذ المهام الجاهزة لين تخلص الميزانية. يرجع ملخص."""
        P = s.get(pid)
        if not P or P["status"] not in ACTIVE:
            return {"pid": pid, "skipped": True}
        t0, ran = time.time(), 0
        while time.time() - t0 < budget_s:
            T = s.tasks(pid)
            st_by = {t["key"]: t["status"] for t in T}
            ready = [t for t in T if t["status"] == "queued" and all(st_by.get(d) == "done" for d in jl(t["deps"], []))]
            if not ready:
                break
            t = ready[0]
            if t["role"] not in P["roles"]:
                s.st.exec("UPDATE ptasks SET status='failed', why=? WHERE id=?", ("صلاحية: الدور %s مو مسموح بهالمشروع" % t["role"], t["id"]))
                continue
            s.st.exec("UPDATE ptasks SET status='running', started=?, attempts=attempts+1 WHERE id=?", (time.time(), t["id"]))
            r = s.core.civ.step(t["op"], jl(t["args"], {}), team="p%d" % pid, scope="project:%d" % pid)
            dur = time.time() - (s.st.val("SELECT started FROM ptasks WHERE id=?", (t["id"],)) or time.time())
            late = dur > 3 * max(1.0, t["est"]) or time.time() > P["deadline"]
            res = r.get("result")
            slim = jd(res) if res is not None else None
            if slim and len(slim) > 200_000:                    # نتيجة ضخمة ← ملخص صالح (مو نص مقطوع)
                slim = jd({"truncated": True, "report": res.get("report") if isinstance(res, dict) else None,
                           "results": res.get("results") if isinstance(res, dict) else None})
            if r["ok"]:
                s.st.exec("UPDATE ptasks SET status='done', finished=?, result=?, why=?, delayed=? WHERE id=?", (time.time(), slim, r["why"], int(late), t["id"]))
            elif t["attempts"] + 1 < 2:
                s.st.exec("UPDATE ptasks SET status='queued', why=? WHERE id=?", ("إعادة توزيع بعد فشل: " + (r["why"] or "")[:200], t["id"]))
            else:
                s.st.exec("UPDATE ptasks SET status='failed', finished=?, why=?, delayed=? WHERE id=?", (time.time(), (r["why"] or "")[:300], int(late), t["id"]))
            ran += 1
        return s.update(pid, ran)

    def update(s, pid, ran=0):
        T = s.tasks(pid)
        done = sum(1 for t in T if t["status"] == "done")
        failed = [t for t in T if t["status"] == "failed"]
        prog = round(done / float(len(T)), 3) if T else 0.0
        status = s.get(pid)["status"]
        if failed:
            status = "blocked"
        elif done == len(T) and status in ACTIVE:
            acc, why = s.accept(pid)
            status = "delivered" if acc else "failed"
            s.st.exec("UPDATE projects SET accepted=?, report=? WHERE id=?", (int(acc), s.report(pid, why), pid))
            s.st.log("project", "%s مشروع #%d: %s" % ("📦✅" if acc else "❌", pid, why), agent="role_verifier")
        s.st.exec("UPDATE projects SET progress=?, status=? WHERE id=?", (prog, status, pid))
        return {"pid": pid, "ran": ran, "progress": prog, "status": status, "delayed": sum(t["delayed"] or 0 for t in T),
                "failed": [t["key"] for t in failed]}

    def accept(s, pid):
        """اختبار القبول (مستقل عن التنفيذ): المشروع البرمجي ← اختباراته بعملية جديدة + حزمة؛ البحث ← تقرير؛ الأداة ← بالمكتبة."""
        P = s.get(pid)
        if P["kind"] in ("software", "tool_project"):
            from . import innovation as I
            b = os.path.join(P["dir"], "build")
            t = I.run_tests(b)
            if not t["ok"]:
                return False, "اختبارات التسليم فشلت"
            I.package(b, P["name"])
            return True, "اختبارات التسليم نجحت (%d) + حزمة ZIP" % t["n"]
        if P["kind"] == "research":
            r = s.st.val("SELECT result FROM ptasks WHERE project_id=? AND op='science.study'", (pid,))
            ok = bool(r) and "results" in r
            if ok:
                s.write(pid, "report.md", json.loads(r).get("report", ""))
            return ok, "تقرير علمي محفوظ" if ok else "ما فيه نتائج بحث"
        if P["kind"] == "tool":
            r = jl(s.st.val("SELECT result FROM ptasks WHERE project_id=? AND op='forge.build'", (pid,)), {})
            return bool(r.get("ok")) and s.core.forge.get(r.get("name")) is not None, "الأداة بالمكتبة" if r.get("ok") else "الأداة ما انعتمدت"
        return True, "كل المهام تحقّقت"

    def report(s, pid, why=""):
        P, T = s.get(pid), s.tasks(pid)
        L = ["# مشروع #%d: %s" % (pid, P["name"]), "- النوع: %s · الحالة: %s · الإنجاز %.0f%%" % (P["kind"], P["status"], 100 * P["progress"]),
             "- القبول: %s" % why, "", "| المهمة | الدور | الحالة | تقدير/فعلي (ث) | محاولات | ملاحظة |", "|---|---|---|---|---|---|"]
        for t in T:
            act = (t["finished"] - t["started"]) if t["finished"] and t["started"] else None
            L.append("| %s | %s | %s%s | %.0f / %s | %d | %s |" % (t["key"], t["role"], t["status"], " ⏰" if t["delayed"] else "", t["est"],
                                                                 "%.1f" % act if act is not None else "-", t["attempts"], (t["why"] or "")[:80]))
        txt = "\n".join(L)
        s.write(pid, "PROJECT_REPORT.md", txt)
        return txt

    def get(s, pid):
        r = s.st.one("SELECT id, ts, name, goal, kind, spec, status, priority, roles, dir, deadline, progress, accepted FROM projects WHERE id=?", (pid,))
        if not r:
            return None
        return {"id": r[0], "ts": r[1], "name": r[2], "goal": r[3], "kind": r[4], "spec": jl(r[5], {}), "status": r[6], "priority": r[7],
                "roles": jl(r[8], []), "dir": r[9], "deadline": r[10], "progress": r[11] or 0.0, "accepted": bool(r[12])}

    def list(s, limit=20):
        return [s.get(r[0]) for r in s.st.rows("SELECT id FROM projects ORDER BY id DESC LIMIT ?", (limit,))]

    def tick_all(s, budget_s=120.0):
        act = [r[0] for r in s.st.rows("SELECT id FROM projects WHERE status='active' ORDER BY priority DESC, id")]
        out = []
        for pid in act:
            share = budget_s / max(1, len(act))
            out.append(s.tick(pid, share))
        return out
