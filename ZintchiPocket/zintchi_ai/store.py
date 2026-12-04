# -*- coding: utf-8 -*-
"""قاعدة بيانات النظام (SQLite محلي) + سجل النشاط INTELLIGENCE ACTIVITY LOG + النسخ الاحتياطي."""
import json
import os
import sqlite3
import threading
import time
import zipfile

SCHEMA = """
CREATE TABLE IF NOT EXISTS activity (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT, agent TEXT, ref TEXT, msg TEXT, data TEXT);
CREATE INDEX IF NOT EXISTS ix_act_ts ON activity(ts);
CREATE TABLE IF NOT EXISTS agents (id TEXT PRIMARY KEY, name TEXT, kind TEXT, role TEXT, goal TEXT, instructions TEXT, perms TEXT,
    skills TEXT, params TEXT, status TEXT, version INTEGER, parent TEXT, created REAL, updated REAL, stats TEXT, private TEXT, core INTEGER);
CREATE TABLE IF NOT EXISTS agent_versions (agent_id TEXT, version INTEGER, ts REAL, spec TEXT, note TEXT, PRIMARY KEY(agent_id, version));
CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, kind TEXT, agent TEXT, payload TEXT, priority REAL,
    status TEXT, created REAL, started REAL, finished REAL, result TEXT, err TEXT, parent INTEGER, origin TEXT, heavy INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_tasks_st ON tasks(status, priority);
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, frm TEXT, to_ TEXT, kind TEXT, ref TEXT, content TEXT);
CREATE TABLE IF NOT EXISTS knowledge (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT, title TEXT, body TEXT, source TEXT,
    source_type TEXT, url TEXT, confidence REAL, status TEXT, version INTEGER, parent INTEGER, vec TEXT, evec TEXT, tags TEXT, hash TEXT, evidence TEXT);
CREATE INDEX IF NOT EXISTS ix_kn_hash ON knowledge(hash);
CREATE TABLE IF NOT EXISTS sources (url TEXT PRIMARY KEY, title TEXT, type TEXT, reliability REAL, fetched REAL, n_ideas INTEGER);
CREATE TABLE IF NOT EXISTS hypotheses (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, text TEXT, origin TEXT, knowledge_id INTEGER,
    spec TEXT, spec_hash TEXT UNIQUE, status TEXT, agent TEXT);
CREATE TABLE IF NOT EXISTS strategies (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, name TEXT, spec TEXT, spec_hash TEXT UNIQUE, parent INTEGER,
    origin TEXT, agent TEXT, status TEXT, generation INTEGER, hypothesis_id INTEGER, metrics TEXT, live TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS experiments (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, strategy_id INTEGER, stage TEXT, design TEXT,
    status TEXT, result TEXT, verdict TEXT, notes TEXT, agent TEXT, sandbox INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS skills (id TEXT, version INTEGER, name TEXT, descr TEXT, goal TEXT, usage TEXT, reqs TEXT, inputs TEXT, outputs TEXT,
    tests TEXT, code TEXT, kind TEXT, source TEXT, confidence REAL, status TEXT, perf TEXT, ts REAL, author TEXT, PRIMARY KEY(id, version));
CREATE TABLE IF NOT EXISTS stm (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, agent TEXT, key TEXT, value TEXT, expires REAL);
CREATE TABLE IF NOT EXISTS config_versions (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, config TEXT, change TEXT, score_old REAL,
    score_new REAL, status TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS live_signals (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, strategy_id INTEGER, sym TEXT, dir TEXT, h INTEGER,
    p0 REAL, p1 REAL, result TEXT, mode TEXT, uid TEXT, trade_id TEXT);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS mem_links (a INTEGER, b INTEGER, rel TEXT, w REAL, ts REAL, agent TEXT, PRIMARY KEY(a, b, rel));
CREATE TABLE IF NOT EXISTS limit_changes (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, key TEXT, old TEXT, new TEXT, by TEXT, why TEXT,
    status TEXT);
CREATE TABLE IF NOT EXISTS debates (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, strategy_id INTEGER, sym TEXT, dir TEXT, signal_id INTEGER,
    rounds INTEGER, opinions TEXT, extra TEXT, p_final REAL, breakeven REAL, decision TEXT, confidence REAL, reasons TEXT, outcome TEXT, brier TEXT);
CREATE INDEX IF NOT EXISTS ix_deb_sig ON debates(signal_id);
CREATE TABLE IF NOT EXISTS improvements (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, cycle_id INTEGER, problem TEXT, hypothesis TEXT,
    method TEXT, data TEXT, metric TEXT, better TEXT, arms TEXT, baseline REAL, result REAL, wins INTEGER, seeds INTEGER, decision TEXT,
    note TEXT, applied TEXT, finished REAL, status TEXT);
CREATE TABLE IF NOT EXISTS dev_cycles (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, key TEXT, problem TEXT, metric TEXT, value0 REAL,
    stages TEXT, status TEXT, updated REAL);
CREATE TABLE IF NOT EXISTS diagnostics (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, metric TEXT, value REAL, threshold REAL, n INTEGER,
    weak INTEGER, cause TEXT, detail TEXT);
CREATE INDEX IF NOT EXISTS ix_diag ON diagnostics(metric, ts);
"""
# سجلات التطور «للإضافة بس»: ما ينحذف منها شي — ولا حتى تعديل كود ناجح بالاختبارات يقدر يمسحها عشان يخفي فشل.
HISTORY_TABLES = ("config_versions", "limit_changes", "improvements", "dev_cycles", "diagnostics", "debates")
GUARD_SQL = "".join(
    "CREATE TRIGGER IF NOT EXISTS keep_%s BEFORE DELETE ON %s BEGIN SELECT RAISE(ABORT, 'سجل التطور للإضافة بس (%s)'); END;\n" % (t, t, t)
    for t in HISTORY_TABLES) + (
    "CREATE TRIGGER IF NOT EXISTS keep_limit_changes_u BEFORE UPDATE ON limit_changes BEGIN SELECT RAISE(ABORT, 'سجل الحدود ما يتعدّل'); END;\n")
MIGRATIONS = ("ALTER TABLE hypotheses ADD COLUMN sources INTEGER DEFAULT 1", "ALTER TABLE hypotheses ADD COLUMN topic TEXT",
              "ALTER TABLE strategies ADD COLUMN regimes TEXT")


def jd(v):
    return json.dumps(v, ensure_ascii=False, default=str)


def jl(v, default=None):
    if v is None or v == "":
        return default
    try:
        return json.loads(v)
    except (ValueError, TypeError):
        return default


class Store:
    def __init__(s, path):
        s.path = path
        s.lk = threading.RLock()
        s.c = sqlite3.connect(path, check_same_thread=False, timeout=30)
        s.c.execute("PRAGMA journal_mode=WAL")
        s._ensure()
        s.listeners = []

    def _ensure(s):
        with s.lk:
            s.c.executescript(SCHEMA)
            for m in MIGRATIONS:
                try:
                    s.c.execute(m)
                except sqlite3.OperationalError:
                    pass                      # العمود موجود من قبل
            s.c.executescript(GUARD_SQL)
            s.c.commit()

    def exec(s, sql, args=()):
        with s.lk:
            cur = s.c.execute(sql, args)
            s.c.commit()
            return cur

    def many(s, sql, rows):
        with s.lk:
            s.c.executemany(sql, rows)
            s.c.commit()

    def rows(s, sql, args=()):
        with s.lk:
            return s.c.execute(sql, args).fetchall()

    def one(s, sql, args=()):
        r = s.rows(sql, args)
        return r[0] if r else None

    def val(s, sql, args=(), default=None):
        r = s.one(sql, args)
        return r[0] if r and r[0] is not None else default

    def kv_get(s, k, default=None):
        return jl(s.val("SELECT v FROM kv WHERE k=?", (k,)), default)

    def kv_set(s, k, v):
        s.exec("INSERT OR REPLACE INTO kv (k, v) VALUES (?,?)", (k, jd(v)))

    # ---------- INTELLIGENCE ACTIVITY LOG ----------
    def log(s, kind, msg, agent="", ref="", data=None):
        cur = s.exec("INSERT INTO activity (ts, kind, agent, ref, msg, data) VALUES (?,?,?,?,?,?)",
                     (time.time(), kind, agent, str(ref), str(msg)[:1000], jd(data) if data is not None else None))
        for f in list(s.listeners):
            try:
                f(kind, msg, agent, ref)
            except Exception:
                pass
        return cur.lastrowid

    def activity(s, limit=30, kind=None, agent=None):
        q, a = "SELECT id, ts, kind, agent, ref, msg FROM activity WHERE 1=1", []
        if kind:
            q += " AND kind=?"
            a.append(kind)
        if agent:
            q += " AND agent=?"
            a.append(agent)
        return s.rows(q + " ORDER BY id DESC LIMIT ?", a + [limit])

    def trim_activity(s, keep_days=60):
        s.exec("DELETE FROM activity WHERE ts < ? AND kind NOT IN ('agent_created','agent_stopped','skill_created','version_change','evolution')",
               (time.time() - keep_days * 86400,))

    # ---------- النسخ الاحتياطي ----------
    def backup(s, dest_dir):
        """نسخة كاملة متسقة (SQLite backup API) داخل ملف zip مع تصدير JSON للمعرفة والتجارب."""
        os.makedirs(dest_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S") + "_%03d" % (int(time.time() * 1000) % 1000)
        tmp = os.path.join(dest_dir, "ai_%s.db" % stamp)
        with s.lk:
            dst = sqlite3.connect(tmp)
            s.c.backup(dst)
            dst.close()
        zp = os.path.join(dest_dir, "zintchi_ai_backup_%s.zip" % stamp)
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(tmp, "zintchi_ai.db")
            for t in ("knowledge", "experiments", "strategies", "skills", "agents"):
                cols = [r[1] for r in s.rows("PRAGMA table_info(%s)" % t)]
                data = [dict(zip(cols, r)) for r in s.rows("SELECT * FROM %s" % t)]
                for d in data:
                    d.pop("vec", None)
                    d.pop("evec", None)
                z.writestr("%s.json" % t, jd(data))
        os.remove(tmp)
        s.log("backup", "نسخة احتياطية: %s" % os.path.basename(zp), ref=zp)
        return zp

    def restore(s, zp):
        """يرجّع من نسخة احتياطية (يحفظ نسخة من الحالي قبل)."""
        with zipfile.ZipFile(zp) as z:
            raw = z.read("zintchi_ai.db")
        tmp = s.path + ".restore"
        with open(tmp, "wb") as f:
            f.write(raw)
        src = sqlite3.connect(tmp)
        with s.lk:
            src.backup(s.c)
        src.close()
        os.remove(tmp)
        s._ensure()                       # نسخة قديمة؟ الجداول الجديدة وحماية السجلات ترجع
        s.log("restore", "رجعت من نسخة احتياطية: %s" % os.path.basename(zp), ref=zp)

    def close(s):
        with s.lk:
            s.c.close()
