# -*- coding: utf-8 -*-
"""🏭 ZINTCHI INNOVATION FACTORY — يحوّل هدف لمشروع **يشتغل**: كود + اختبارات + وثائق + ملف تشغيل، والتسليم بس لو الاختبارات نجحت فعلًا.

الأنواع (كلها بايثون قياسي — تشتغل على ويندوز بدون تثبيت):
  tool        أداة سطر أوامر تغلّف أداة معتمدة من مصنع الأدوات
  website     موقع ثابت متعدد الصفحات (روابط داخلية متحقق منها)
  app         تطبيق ويب محلي: واجهة JSON + قاعدة SQLite (إضافة/عرض/حذف)
  analysis    أداة تحليل جداول CSV ← تقرير Markdown + رسم SVG
  automation  منظّم ملفات حسب النوع (تشغيل تجريبي أول + سجل)
  game        لعبة نصية أصلية «Vault Runner»: متاهة مولّدة يتحقق إنها قابلة للحل
  ai_system   مصنّف نصوص (Naive Bayes) يتدرّب ويتقيّم مقابل خط أساس
  research    أداة تجارب A/B بفترة ثقة Bootstrap
**حدود صريحة**: الكود من قوالب مجرّبة بمواصفات يحددها النظام (اسم، حقول، صفحات، فئات…). النموذج اللغوي المحلي صغير، فما نعتمد عليه
لكتابة تطبيقات كاملة. أي ناتج لازم ينجح باختباراته بعملية منفصلة قبل ما ينحسب «تسليم»."""
import json
import os
import re
import subprocess
import sys
import zipfile

KINDS = ("tool", "website", "app", "analysis", "automation", "game", "ai_system", "research")


def _ident(x, default="item"):
    x = re.sub(r"[^a-zA-Z0-9_]", "_", str(x or default)).strip("_").lower() or default
    return ("p_" + x) if x[0].isdigit() else x


def t_tool(spec):
    code = spec.get("tool_code") or "def tool(data):\n    return {'echo': data}\n"
    case = spec.get("example") or {"x": 1}
    return {"tool_impl.py": "import math, statistics\n\n" + code,
            "main.py": "import json, sys\nfrom tool_impl import tool\n\n\ndef main(argv):\n    data = json.load(open(argv[1], encoding='utf-8')) if len(argv) > 1 else json.load(sys.stdin)\n"
                       "    print(json.dumps(tool(data), ensure_ascii=False, indent=1))\n\n\nif __name__ == '__main__':\n    main(sys.argv)\n",
            "test_tool.py": "import json, subprocess, sys, tempfile, unittest, os\nfrom tool_impl import tool\nCASE = json.loads(%r)\n\n\n"
                            "class T(unittest.TestCase):\n    def test_runs(self):\n        out = tool(CASE)\n        self.assertIsNotNone(out)\n"
                            "        json.dumps(out)\n\n    def test_cli(self):\n        p = os.path.join(tempfile.mkdtemp(), 'in.json')\n"
                            "        json.dump(CASE, open(p, 'w'))\n        r = subprocess.run([sys.executable, 'main.py', p], capture_output=True, text=True,"
                            " cwd=os.path.dirname(os.path.abspath(__file__)))\n        self.assertEqual(r.returncode, 0, r.stderr)\n"
                            "        self.assertEqual(json.loads(r.stdout), json.loads(json.dumps(tool(CASE))))\n" % json.dumps(case)}


def t_website(spec):
    pages = spec.get("pages") or [{"slug": "index", "title": spec.get("title", "الرئيسية"), "body": spec.get("goal", "")}]
    if not any(p["slug"] == "index" for p in pages):
        pages = [{"slug": "index", "title": spec.get("title", "الرئيسية"), "body": spec.get("goal", "")}] + pages
    nav = " | ".join('<a href="%s.html">%s</a>' % (p["slug"], p["title"]) for p in pages)
    files = {}
    for p in pages:
        files["site/%s.html" % _ident(p["slug"])] = ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>%s</title>'
                                                     '<link rel="stylesheet" href="style.css"></head><body><nav>%s</nav><main><h1>%s</h1><p>%s</p></main>'
                                                     '</body></html>\n') % (p["title"], nav, p["title"], p.get("body", ""))
    files["site/style.css"] = "body{font-family:sans-serif;max-width:760px;margin:auto;padding:16px}nav a{margin:0 6px}\n"
    files["build.py"] = "import http.server, os, socketserver\nos.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site'))\n" \
                        "print('http://127.0.0.1:8765')\nsocketserver.TCPServer(('127.0.0.1', 8765), http.server.SimpleHTTPRequestHandler).serve_forever()\n"
    files["test_site.py"] = '''import os, re, unittest
from html.parser import HTMLParser
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")


class P(HTMLParser):
    VOID = {"meta", "link", "br", "img", "hr", "input"}

    def __init__(self):
        super().__init__()
        self.stack, self.bad, self.links = [], 0, []

    def handle_starttag(self, t, a):
        if t == "a":
            self.links += [v for k, v in a if k == "href"]
        if t not in self.VOID:
            self.stack.append(t)

    def handle_endtag(self, t):
        if self.stack and self.stack[-1] == t:
            self.stack.pop()
        else:
            self.bad += 1


class T(unittest.TestCase):
    def test_pages_valid_and_links_resolve(self):
        pages = [f for f in os.listdir(D) if f.endswith(".html")]
        self.assertIn("index.html", pages)
        for f in pages:
            p = P()
            p.feed(open(os.path.join(D, f), encoding="utf-8").read())
            self.assertEqual((p.bad, p.stack), (0, []), f)
            for l in p.links:
                self.assertTrue(os.path.exists(os.path.join(D, l)), l)
'''
    return files


def t_app(spec):
    ent = _ident(spec.get("entity", "note"))
    fields = [_ident(f) for f in (spec.get("fields") or ["title", "body"])]
    return {"app.py": '''import json, sqlite3, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
FIELDS = %r
DB = sys.argv[1] if len(sys.argv) > 1 else "app.db"


def db():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.execute("CREATE TABLE IF NOT EXISTS %s (id INTEGER PRIMARY KEY, %%s)" %% ", ".join(f + " TEXT" for f in FIELDS))
    return c


class H(BaseHTTPRequestHandler):
    conn, lock = None, threading.Lock()

    def _send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass

    def do_GET(self):
        with self.lock:
            rows = self.conn.execute("SELECT id, %%s FROM %s" %% ", ".join(FIELDS)).fetchall()
        self._send(200, [dict(zip(["id"] + FIELDS, r)) for r in rows])

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "json"})
        if not all(f in d for f in FIELDS):
            return self._send(400, {"error": "missing", "need": FIELDS})
        with self.lock:
            cur = self.conn.execute("INSERT INTO %s (%%s) VALUES (%%s)" %% (", ".join(FIELDS), ",".join("?" * len(FIELDS))), [str(d[f]) for f in FIELDS])
            self.conn.commit()
        self._send(201, {"id": cur.lastrowid})

    def do_DELETE(self):
        try:
            i = int(self.path.rstrip("/").split("/")[-1])
        except ValueError:
            return self._send(400, {"error": "id"})
        with self.lock:
            n = self.conn.execute("DELETE FROM %s WHERE id=?", (i,)).rowcount
            self.conn.commit()
        self._send(200 if n else 404, {"deleted": n})


def serve(port=8770, path=None):
    global DB
    DB = path or DB
    H.conn = db()
    s = ThreadingHTTPServer(("127.0.0.1", port), H)
    return s


if __name__ == "__main__":
    s = serve()
    print("http://127.0.0.1:%%d" %% s.server_address[1])
    s.serve_forever()
''' % (fields, ent, ent, ent, ent),
            "test_app.py": '''import json, os, tempfile, threading, unittest, urllib.request
import app


class T(unittest.TestCase):
    def test_crud(self):
        s = app.serve(0, os.path.join(tempfile.mkdtemp(), "t.db"))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        u = "http://127.0.0.1:%%d/" %% s.server_address[1]
        rec = {f: "v_" + f for f in app.FIELDS}
        r = urllib.request.urlopen(urllib.request.Request(u, json.dumps(rec).encode(), method="POST"))
        self.assertEqual(r.status, 201)
        i = json.loads(r.read())["id"]
        got = json.loads(urllib.request.urlopen(u).read())
        self.assertEqual(got[0]["%s"], "v_%s")
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(urllib.request.Request(u, b"{}", method="POST"))
        urllib.request.urlopen(urllib.request.Request(u + str(i), method="DELETE"))
        self.assertEqual(json.loads(urllib.request.urlopen(u).read()), [])
        s.shutdown()
''' % (fields[0], fields[0])}


def t_analysis(spec):
    sample = spec.get("sample_csv") or "day,value\n1,10\n2,12\n3,9\n4,15\n5,14\n"
    return {"analyze.py": '''import csv, io, statistics, sys


def analyze(text):
    rows = list(csv.DictReader(io.StringIO(text)))
    cols = {}
    for k in rows[0]:
        try:
            v = [float(r[k]) for r in rows]
            cols[k] = {"n": len(v), "mean": statistics.mean(v), "min": min(v), "max": max(v), "values": v}
        except ValueError:
            pass
    return {"rows": len(rows), "numeric": cols}


def svg(values, w=400, h=160):
    lo, hi = min(values), max(values)
    sp = (hi - lo) or 1
    pts = " ".join("%.1f,%.1f" % (10 + i * (w - 20) / max(1, len(values) - 1), h - 10 - (v - lo) / sp * (h - 20)) for i, v in enumerate(values))
    return '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><polyline fill="none" stroke="black" points="%s"/></svg>' % (w, h, pts)


def report(res):
    L = ["# تقرير التحليل", "- الصفوف: %d" % res["rows"]]
    for k, c in res["numeric"].items():
        L.append("- %s: متوسط %.4g · أقل %.4g · أعلى %.4g" % (k, c["mean"], c["min"], c["max"]))
    return "\\n".join(L)


if __name__ == "__main__":
    r = analyze(open(sys.argv[1], encoding="utf-8").read())
    open("report.md", "w", encoding="utf-8").write(report(r))
    last = list(r["numeric"])[-1]
    open("chart.svg", "w").write(svg(r["numeric"][last]["values"]))
    print(report(r))
''', "sample.csv": sample, "test_analyze.py": '''import os, statistics, unittest, csv
import analyze as A
D = os.path.dirname(os.path.abspath(__file__))


class T(unittest.TestCase):
    def test_matches_reference(self):
        text = open(os.path.join(D, "sample.csv"), encoding="utf-8").read()
        r = A.analyze(text)
        rows = list(csv.reader(text.splitlines()))
        self.assertEqual(r["rows"], len(rows) - 1)
        for k, c in r["numeric"].items():
            j = rows[0].index(k)
            self.assertAlmostEqual(c["mean"], statistics.mean(float(x[j]) for x in rows[1:]))
        self.assertTrue(A.svg(list(r["numeric"].values())[0]["values"]).startswith("<svg"))
'''}


def t_automation(spec):
    groups = spec.get("groups") or {"images": [".png", ".jpg", ".gif"], "docs": [".pdf", ".txt", ".md", ".docx"], "data": [".csv", ".json", ".xlsx"]}
    return {"organize.py": '''import json, os, shutil, sys
GROUPS = %s


def plan(folder):
    moves = []
    for f in sorted(os.listdir(folder)):
        p = os.path.join(folder, f)
        if not os.path.isfile(p):
            continue
        ext = os.path.splitext(f)[1].lower()
        g = next((k for k, v in GROUPS.items() if ext in v), None)
        if g:
            moves.append((f, g))
    return moves


def run(folder, dry=True):
    log = []
    for f, g in plan(folder):
        log.append("%%s -> %%s/" %% (f, g))
        if not dry:
            os.makedirs(os.path.join(folder, g), exist_ok=True)
            shutil.move(os.path.join(folder, f), os.path.join(folder, g, f))
    return log


if __name__ == "__main__":
    d = sys.argv[1]
    real = "--apply" in sys.argv
    for line in run(d, dry=not real):
        print(("نقل: " if real else "تجربة: ") + line)
''' % json.dumps(groups), "test_organize.py": '''import os, tempfile, unittest
import organize as O


class T(unittest.TestCase):
    def test_dry_then_apply(self):
        d = tempfile.mkdtemp()
        for f in ("a.png", "b.txt", "c.csv", "keep.xyz"):
            open(os.path.join(d, f), "w").write("x")
        log = O.run(d, dry=True)
        self.assertEqual(len(log), 3)
        self.assertTrue(os.path.exists(os.path.join(d, "a.png")))
        O.run(d, dry=False)
        self.assertTrue(os.path.exists(os.path.join(d, "images", "a.png")))
        self.assertTrue(os.path.exists(os.path.join(d, "keep.xyz")))
'''}


def t_game(spec):
    return {"vault_runner.py": '''"""Vault Runner — لعبة نصية أصلية: اهرب من الخزنة (S) للمخرج (E). W/A/S/D للحركة."""
import random
from collections import deque


def make_maze(w=%d, h=%d, seed=None):
    r = random.Random(seed)
    W, H = 2 * w + 1, 2 * h + 1
    g = [["#"] * W for _ in range(H)]
    st = [(0, 0)]
    seen = {(0, 0)}
    g[1][1] = "."
    while st:
        x, y = st[-1]
        nb = [(x + dx, y + dy, dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + dx < w and 0 <= y + dy < h and (x + dx, y + dy) not in seen]
        if not nb:
            st.pop()
            continue
        nx, ny, dx, dy = r.choice(nb)
        g[2 * y + 1 + dy][2 * x + 1 + dx] = "."
        g[2 * ny + 1][2 * nx + 1] = "."
        seen.add((nx, ny))
        st.append((nx, ny))
    g[1][1], g[H - 2][W - 2] = "S", "E"
    return g


def solve(g):
    H, W = len(g), len(g[0])
    q, prev = deque([(1, 1)]), {(1, 1): None}
    while q:
        x, y = q.popleft()
        if g[y][x] == "E":
            path = []
            while (x, y) != (1, 1):
                path.append((x, y))
                x, y = prev[(x, y)]
            return path[::-1]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and g[ny][nx] != "#" and (nx, ny) not in prev:
                prev[(nx, ny)] = (x, y)
                q.append((nx, ny))
    return None


def move(g, pos, key):
    dx, dy = {"w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0)}.get(key.lower(), (0, 0))
    x, y = pos[0] + dx, pos[1] + dy
    return (x, y) if g[y][x] != "#" else pos


def play(seed=None):
    g = make_maze(seed=seed)
    pos, steps = (1, 1), 0
    best = len(solve(g))
    while g[pos[1]][pos[0]] != "E":
        print("\\n".join("".join("@" if (x, y) == pos else c for x, c in enumerate(row)) for y, row in enumerate(g)))
        pos = move(g, pos, (input("WASD> ") or " ")[0])
        steps += 1
    print("هربت بـ %%d خطوة (أقصر طريق %%d)" %% (steps, best))


if __name__ == "__main__":
    play()
''' % (int(spec.get("w", 8)), int(spec.get("h", 6))), "test_game.py": '''import unittest
import vault_runner as V


class T(unittest.TestCase):
    def test_every_maze_solvable_and_moves_respect_walls(self):
        for seed in range(25):
            g = V.make_maze(seed=seed)
            p = V.solve(g)
            self.assertTrue(p)
            pos = (1, 1)
            for (x, y) in p:
                key = {(1, 0): "d", (-1, 0): "a", (0, 1): "s", (0, -1): "w"}[(x - pos[0], y - pos[1])]
                pos = V.move(g, pos, key)
            self.assertEqual(g[pos[1]][pos[0]], "E")
        g = V.make_maze(seed=1)
        self.assertEqual(V.move(g, (1, 1), "w"), (1, 1))
'''}


def t_ai(spec):
    data = spec.get("samples") or [["great profit strong trend", "pos"], ["loss weak crash", "neg"], ["strong gains up", "pos"],
                                   ["weak market down loss", "neg"], ["profit up gains", "pos"], ["crash down weak", "neg"]] * 4
    return {"classifier.py": '''import math, re
from collections import Counter, defaultdict


def tok(t):
    return re.findall(r"[\\w']+", t.lower())


class NB:
    def fit(self, X, y):
        self.cls = Counter(y)
        self.w = defaultdict(Counter)
        for t, c in zip(X, y):
            self.w[c].update(tok(t))
        self.V = {w for c in self.w for w in self.w[c]}
        return self

    def predict(self, t):
        best, bs = None, -1e18
        for c, n in self.cls.items():
            tot = sum(self.w[c].values())
            s = math.log(n / sum(self.cls.values())) + sum(math.log((self.w[c][w] + 1) / (tot + len(self.V))) for w in tok(t))
            if s > bs:
                best, bs = c, s
        return best


def evaluate(train, test):
    m = NB().fit([t for t, _ in train], [c for _, c in train])
    acc = sum(m.predict(t) == c for t, c in test) / len(test)
    base = Counter(c for _, c in train).most_common(1)[0][0]
    return acc, sum(c == base for _, c in test) / len(test)
''', "data.json": json.dumps(data, ensure_ascii=False), "test_classifier.py": '''import json, os, random, unittest
import classifier as C


class T(unittest.TestCase):
    def test_beats_majority_baseline_on_held_out(self):
        d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json"), encoding="utf-8"))
        random.Random(3).shuffle(d)
        k = int(len(d) * 0.7)
        acc, base = C.evaluate(d[:k], d[k:])
        self.assertGreater(acc, base)
'''}


def t_research(spec):
    return {"abtest.py": '''import random, statistics


def compare(a, b, n_boot=2000, seed=1):
    r = random.Random(seed)
    diff = statistics.mean(b) - statistics.mean(a)
    bs = sorted(statistics.mean([r.choice(b) for _ in b]) - statistics.mean([r.choice(a) for _ in a]) for _ in range(n_boot))
    lo, hi = bs[int(0.025 * n_boot)], bs[int(0.975 * n_boot)]
    return {"diff": diff, "ci": [lo, hi], "significant": lo > 0 or hi < 0}
''', "test_abtest.py": '''import random, unittest
import abtest


class T(unittest.TestCase):
    def test_detects_real_difference_and_not_null(self):
        r = random.Random(5)
        a = [r.gauss(0, 1) for _ in range(300)]
        b = [r.gauss(0.5, 1) for _ in range(300)]
        self.assertTrue(abtest.compare(a, b)["significant"])
        c = [r.gauss(0, 1) for _ in range(300)]
        self.assertFalse(abtest.compare(a, c)["significant"])
'''}


TEMPLATES = {"tool": t_tool, "website": t_website, "app": t_app, "analysis": t_analysis, "automation": t_automation, "game": t_game,
             "ai_system": t_ai, "research": t_research}
RUN = {"tool": "main.py example.json", "website": "build.py", "app": "app.py", "analysis": "analyze.py sample.csv", "automation": "organize.py .",
       "game": "vault_runner.py", "ai_system": "-c \"import classifier,json;print(classifier.evaluate(*[json.load(open('data.json'))]*2))\"",
       "research": "-c \"import abtest;print(abtest.compare([1,2,3,4],[3,4,5,6]))\""}


def build(kind, spec, out_dir):
    """يكتب ملفات المشروع (داخل مجلده بس) + README + run.bat. يرجع قائمة الملفات."""
    files = TEMPLATES[kind](spec)
    if kind == "tool":
        files["example.json"] = json.dumps(spec.get("example") or {"x": 1}, ensure_ascii=False)
    files["README.md"] = "# %s\n\n%s\n\nالنوع: %s\n\nالتشغيل: `python %s`\n\nالاختبارات: `python -m unittest`\n\nبُني تلقائيًا بمصنع الابتكار (ZintchiBot 5.8) من قالب مجرّب، " \
                         "وما يتسلّم إلا بعد ما تنجح اختباراته.\n" % (spec.get("title", kind), spec.get("goal", ""), kind, RUN[kind])
    files["run.bat"] = "@echo off\r\ncd /d %%~dp0\r\npython %s\r\npause\r\n" % RUN[kind]
    root = os.path.abspath(out_dir)
    for rel, content in files.items():
        p = os.path.abspath(os.path.join(root, rel))
        if not p.startswith(root + os.sep):
            raise ValueError("مسار خارج مجلد المشروع: %s" % rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(content)
    return sorted(files)


def run_tests(out_dir, timeout=180):
    """الاختبارات بعملية منفصلة (مستقلة عن اللي بنى)."""
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
    try:
        p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", ".", "-p", "test_*.py"], cwd=out_dir, capture_output=True,
                           text=True, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        return {"ok": False, "n": 0, "out": "تجاوز الوقت"}
    m = re.search(r"Ran (\d+) test", p.stderr)
    return {"ok": p.returncode == 0 and bool(m) and int(m.group(1)) > 0, "n": int(m.group(1)) if m else 0, "out": p.stderr[-1500:]}


def package(out_dir, name):
    zp = os.path.join(out_dir, "%s.zip" % _ident(name, "project"))
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, fs in os.walk(out_dir):
            for f in fs:
                if f.endswith((".zip", ".db", ".pyc")) or "__pycache__" in base:
                    continue
                p = os.path.join(base, f)
                z.write(p, os.path.relpath(p, out_dir))
    return zp
