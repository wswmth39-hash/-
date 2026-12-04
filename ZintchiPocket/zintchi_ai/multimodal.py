# -*- coding: utf-8 -*-
"""🖼 ZINTCHI MULTIMODAL — تحليل وسائط متعددة بمكتبات بايثون القياسية فقط (بدون تثبيت). كل نوع هنا **مختبر فعلًا** بـ tests_v58.

| النوع | المدعوم فعلًا | غير المدعوم (ويحتاج شي إضافي) |
|---|---|---|
| نص/Markdown | إحصاءات، عناوين، ملخص استخراجي (أهم الجمل) | — |
| CSV/TSV | الأعمدة وأنواعها، إحصاءات رقمية، قيم ناقصة | — |
| JSON | البنية والمفاتيح والعمق | — |
| كود بايثون | فهرس AST + مراجعة (من engineering) | لغات ثانية: إحصاء أسطر بس |
| PDF | النص من التيارات (FlateDecode/غير مضغوط) + عدد الصفحات | صفحات ممسوحة كصور (OCR) — غير مدعوم |
| PNG | الأبعاد + فك البكسلات (8-بت، بدون interlace) ← متوسط اللون والسطوع | فهم المحتوى: يحتاج نموذج رؤية محلي (Ollama) لو موجود |
| JPEG/GIF/BMP | الأبعاد والنوع | البكسلات (JPEG) |
| WAV | المدة، القنوات، التردد، الطاقة RMS، نسبة الصمت | تحويل الكلام لنص (Whisper) — غير مدعوم |
| MP4/MOV | المدة والأبعاد من بيانات الملف | تحليل الإطارات — غير مدعوم |
المخرجات: رسم SVG من عمود جدول، وتقرير Markdown."""
import ast
import csv
import io
import json
import re
import statistics
import struct
import wave
import zlib

SUPPORT = {"text": "full", "csv": "full", "json": "full", "code": "full", "pdf": "text-only", "png": "pixels", "jpeg": "metadata",
           "gif": "metadata", "bmp": "metadata", "wav": "signal", "mp4": "metadata", "audio_speech": "unsupported", "video_frames": "unsupported",
           "image_semantics": "needs-local-vision-model"}


def detect(data, name=""):
    b = data[:16]
    if b.startswith(b"%PDF"):
        return "pdf"
    if b.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if b.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if b.startswith(b"BM"):
        return "bmp"
    if b.startswith(b"RIFF") and data[8:12] == b"WAVE":
        return "wav"
    if data[4:8] == b"ftyp":
        return "mp4"
    n = name.lower()
    try:
        txt = data.decode("utf-8")
    except UnicodeDecodeError:
        return "binary"
    if n.endswith(".py"):
        return "code"
    s = txt.lstrip()
    if s[:1] in "[{":
        try:
            json.loads(txt)
            return "json"
        except ValueError:
            pass
    if n.endswith((".csv", ".tsv")) or (txt.count("\n") >= 2 and len({ln.count(",") for ln in txt.splitlines()[:20] if ln}) == 1
                                        and txt.splitlines()[0].count(",") >= 1):
        return "csv"
    return "text"


def a_text(txt, k=3):
    sents = [x.strip() for x in re.split(r"(?<=[.!?؟])\s+|\n+", txt) if len(x.strip()) > 20]
    words = re.findall(r"[\w']+", txt.lower())
    freq = {}
    for w in words:
        if len(w) > 3:
            freq[w] = freq.get(w, 0) + 1
    scored = sorted(sents, key=lambda s_: -sum(freq.get(w, 0) for w in re.findall(r"[\w']+", s_.lower())) / (1 + len(s_.split()) ** 0.5))
    return {"chars": len(txt), "words": len(words), "lines": txt.count("\n") + 1, "headings": re.findall(r"^#+\s*(.+)$", txt, re.M)[:10],
            "summary": [x for x in sents if x in scored[:k]], "top_words": sorted(freq, key=lambda w: -freq[w])[:8]}


def a_csv(txt):
    dl = "\t" if txt.split("\n", 1)[0].count("\t") > txt.split("\n", 1)[0].count(",") else ","
    rows = list(csv.reader(io.StringIO(txt), delimiter=dl))
    head, body = rows[0], [r for r in rows[1:] if r]
    cols = {}
    for j, h in enumerate(head):
        vals = [r[j].strip() if j < len(r) else "" for r in body]
        nums = []
        for v in vals:
            try:
                nums.append(float(v))
            except ValueError:
                pass
        miss = sum(1 for v in vals if v == "")
        if nums and len(nums) >= 0.8 * (len(vals) - miss):
            cols[h] = {"type": "number", "n": len(nums), "missing": miss, "mean": round(statistics.mean(nums), 6), "min": min(nums), "max": max(nums)}
        else:
            cols[h] = {"type": "text", "n": len(vals), "missing": miss, "unique": len(set(vals))}
    return {"rows": len(body), "columns": cols, "delimiter": dl}


def a_json(txt):
    obj = json.loads(txt)

    def depth(o):
        if isinstance(o, dict):
            return 1 + max((depth(v) for v in o.values()), default=0)
        if isinstance(o, list):
            return 1 + max((depth(v) for v in o[:50]), default=0)
        return 0
    keys = sorted(obj)[:30] if isinstance(obj, dict) else sorted({k for x in obj[:50] if isinstance(x, dict) for k in x})[:30] if isinstance(obj, list) else []
    return {"type": type(obj).__name__, "depth": depth(obj), "keys": keys, "items": len(obj) if isinstance(obj, (list, dict)) else 1}


def a_code(txt, name="x.py"):
    from .engineering import index_source, review_source
    try:
        idx = index_source(txt, name)
        return {"lines": idx["lines"], "functions": len(idx["functions"]), "classes": len(idx["classes"]), "imports": len(idx["imports"]),
                "review": review_source(txt, name)[:10]}
    except SyntaxError as e:
        return {"error": "خطأ صياغة: %s" % e}


def a_pdf(data):
    pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
    texts = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        raw = m.group(1)
        head = data[max(0, m.start() - 300):m.start()]
        if b"FlateDecode" in head:
            try:
                raw = zlib.decompress(raw)
            except zlib.error:
                continue
        for t in re.findall(rb"\((.*?)(?<!\\)\)\s*Tj|\[(.*?)\]\s*TJ", raw, re.S):
            seg = t[0] or b"".join(re.findall(rb"\((.*?)(?<!\\)\)", t[1]))
            texts.append(seg.replace(rb"\(", b"(").replace(rb"\)", b")").decode("latin-1"))
    txt = " ".join(texts).strip()
    return {"pages": pages, "text": txt[:5000], "has_text": bool(txt), "note": "" if txt else "ما فيه نص قابل للاستخراج (غالبًا صفحات ممسوحة — OCR غير مدعوم)"}


def a_png(data):
    w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", data[16:29])
    out = {"width": w, "height": h, "bit_depth": depth, "color_type": ctype}
    ch = {0: 1, 2: 3, 4: 2, 6: 4}.get(ctype)
    if depth != 8 or interlace or ch is None:
        out["pixels"] = "غير مفكوكة (عمق/نوع غير مدعوم)"
        return out
    idat, i = b"", 8
    while i < len(data):
        ln, typ = struct.unpack(">I4s", data[i:i + 8])
        if typ == b"IDAT":
            idat += data[i + 8:i + 8 + ln]
        i += 12 + ln
    raw = zlib.decompress(idat)
    stride = w * ch
    prev = bytearray(stride)
    sums = [0] * ch
    pos = 0
    for _ in range(h):
        f = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        for x in range(stride):
            a = line[x - ch] if x >= ch else 0
            b = prev[x]
            c = prev[x - ch] if x >= ch else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        for x in range(stride):
            sums[x % ch] += line[x]
        prev = line
    n = float(w * h)
    mean = [round(v / n, 1) for v in sums]
    out["mean_channels"] = mean
    out["brightness"] = round(statistics.mean(mean[:3] if ch >= 3 else mean[:1]), 1)
    return out


def a_jpeg(data):
    i = 2
    while i < len(data) - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        mk = data[i + 1]
        if mk in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return {"width": w, "height": h, "progressive": mk == 0xC2}
        ln = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + ln
    return {"error": "ما لقيت أبعاد"}


def a_wav(data):
    with wave.open(io.BytesIO(data)) as w:
        ch, sw, fr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    out = {"channels": ch, "rate": fr, "seconds": round(n / float(fr), 3), "sample_bits": 8 * sw}
    if sw == 2:
        vals = struct.unpack("<%dh" % (len(raw) // 2), raw)
        if vals:
            rms = (sum(v * v for v in vals) / len(vals)) ** 0.5
            out["rms"] = round(rms / 32768.0, 4)
            out["silence"] = round(sum(1 for v in vals if abs(v) < 328) / float(len(vals)), 3)
    out["speech_to_text"] = "غير مدعوم (يحتاج Whisper)"
    return out


def a_mp4(data):
    out = {}
    m = data.find(b"mvhd")
    if m > 0:
        ver = data[m + 4]
        if ver == 0:
            ts, dur = struct.unpack(">II", data[m + 16:m + 24])
        else:
            ts, dur = struct.unpack(">IQ", data[m + 24:m + 36])
        out["seconds"] = round(dur / float(ts), 3) if ts else None
    t = data.find(b"tkhd")
    if t > 0:
        ver = data[t + 4]
        off = t + 4 + (84 if ver == 0 else 96) - 8
        w, h = struct.unpack(">II", data[off:off + 8])
        out["width"], out["height"] = w >> 16, h >> 16
    out["frames_analysis"] = "غير مدعوم"
    return out


def analyze(data, name="", core=None):
    kind = detect(data, name)
    try:
        if kind == "text":
            r = a_text(data.decode("utf-8"))
        elif kind == "csv":
            r = a_csv(data.decode("utf-8"))
        elif kind == "json":
            r = a_json(data.decode("utf-8"))
        elif kind == "code":
            r = a_code(data.decode("utf-8"), name)
        elif kind == "pdf":
            r = a_pdf(data)
        elif kind == "png":
            r = a_png(data)
        elif kind == "jpeg":
            r = a_jpeg(data)
        elif kind in ("gif", "bmp"):
            w, h = struct.unpack("<HH", data[6:10]) if kind == "gif" else struct.unpack("<ii", data[18:26])
            r = {"width": w, "height": abs(h)}
        elif kind == "wav":
            r = a_wav(data)
        elif kind == "mp4":
            r = a_mp4(data)
        else:
            r = {"error": "نوع غير مدعوم"}
    except Exception as e:                       # noqa: BLE001 — ملف تالف ما يطيّح النظام
        r = {"error": "%s: %s" % (type(e).__name__, e)}
    if kind in ("png", "jpeg") and core is not None and getattr(core, "router", None) is not None and core.router.enabled:
        r["vision"] = "نموذج رؤية محلي: غير مفعّل بهالإصدار (يحتاج نموذج مثل qwen2.5vl عبر Ollama)"
    return {"kind": kind, "support": SUPPORT.get(kind, "unsupported"), "result": r}


def svg_chart(values, title="", w=480, h=200):
    """رسم خطي SVG من قائمة أرقام (مخرج جديد من بيانات جدول)."""
    vals = [float(v) for v in values if v is not None]
    if len(vals) < 2:
        return None
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    pts = " ".join("%.1f,%.1f" % (10 + i * (w - 20) / (len(vals) - 1), h - 20 - (v - lo) / span * (h - 40)) for i, v in enumerate(vals))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><text x="10" y="14" font-size="12">%s</text>'
            '<polyline fill="none" stroke="#2b6cb0" stroke-width="1.5" points="%s"/></svg>') % (w, h, title.replace("<", ""), pts)


def report(name, res):
    r = res["result"]
    L = ["# تحليل %s" % name, "- النوع: **%s** · الدعم: %s" % (res["kind"], res["support"])]
    for k, v in r.items():
        L.append("- %s: %s" % (k, json.dumps(v, ensure_ascii=False)[:300]))
    return "\n".join(L)


# ---------- مولّدات ملفات اختبار حقيقية (تستخدمها الاختبارات) ----------
def make_png(w, h, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def make_wav(seconds=1.0, rate=8000, freq=440, amp=0.5, silent_tail=0.0):
    import math
    n = int(seconds * rate)
    vals = [int(amp * 32767 * math.sin(2 * math.pi * freq * i / rate)) if i < n * (1 - silent_tail) else 0 for i in range(n)]
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<%dh" % n, *vals))
    return b.getvalue()


def make_pdf(text):
    content = zlib.compress(("BT /F1 12 Tf 72 720 Td (%s) Tj ET" % text).encode("latin-1"))
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>",
            b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(content) + content + b"\nendstream"]
    out = b"%PDF-1.4\n"
    for i, o in enumerate(objs, 1):
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    return out + b"trailer << /Root 1 0 R >>\n%%EOF"


def make_mp4(seconds=3.5, w=640, h=360):
    mvhd = b"mvhd" + b"\x00" * 4 + struct.pack(">IIII", 0, 0, 1000, int(seconds * 1000)) + b"\x00" * 80
    tkhd = b"tkhd" + b"\x00" * 4 + b"\x00" * 72 + struct.pack(">II", w << 16, h << 16)
    return b"\x00\x00\x00\x18ftypisom" + b"\x00" * 12 + struct.pack(">I", len(mvhd) + 4) + mvhd + struct.pack(">I", len(tkhd) + 4) + tkhd


def _ast_ok(src):
    try:
        ast.parse(src)
        return True
    except SyntaxError:
        return False
