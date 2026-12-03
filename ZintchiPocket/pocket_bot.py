#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zintchi Pocket — بوت تداول لحساب الديمو في Pocket Option (الإصدار 2، مبني من جديد).

• يتصل بسيرفر الديمو فقط، وكل صفقة تنرسل بـ isDemo=1 (ما يلمس الحساب الحقيقي أبدًا).
• 12 بوت تحليل (منها محرك شموع يابانية مخصص لبوكت) ← نظام استنتاج يتعلم لكل مدة صفقة.
• يتعلم بنفسه من كل حركة سعر (كل 5 ثواني عينة، وبعد ما تنتهي المدة يعرف هل صح أو غلط).
• التداول التلقائي: هو اللي يضغط شراء/بيع، وهو اللي يختار مدة الصفقة الأنسب.
• يشتغل بمكتبات بايثون الأساسية فقط.

التشغيل:  python pocket_bot.py            (الصفحة: http://localhost:8000)
          python pocket_bot.py --learn 60  (يتعلم من آخر 60 يوم)
          python pocket_bot.py --sim       (تجربة بأسعار وهمية بدون منصة)
          python pocket_bot.py --test      (اختبارات)
"""
import base64
import bisect
import hashlib
import json
import math
import os
import random
import re
import secrets
import socket
import sqlite3
import ssl
import struct
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zlib
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import candle_ai  # noqa: E402  (محرك الشموع — بنفس المجلد)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

VERSION = "3.1"

# ============ الإعدادات (تتغير من الصفحة، وتنحفظ في settings.json) ============
PORT = 8000
SETTINGS_FILE = "settings.json"
DB_PATH = "zintchi_pocket.db"
AUTO = False             # التداول التلقائي (هو يضغط شراء/بيع ويختار المدة)
AMOUNT = 10              # مبلغ الصفقة بالدولار (ديمو)
HORIZONS = (15, 30, 60, 120, 180, 300)   # مدد الصفقة اللي يختار منها (ثواني)
WATCH_N = 6              # كم سوق يراقب ويتعلم منه بنفس الوقت
MIN_PAYOUT = 0.80        # ما يدخل سوق عائده أقل من هذا
MIN_CONF = 0.57          # أقل نسبة نجاح متوقعة (بعد المعايرة) عشان يدخل
MIN_EVAL = 250           # أقل عدد تقييمات حقيقية للمدة قبل ما يعتمد عليها
MAX_OPEN = 1             # أقصى صفقات مفتوحة بنفس الوقت
MAX_PER_HOUR = 12        # أقصى صفقات تلقائية بالساعة
DAILY_STOP_LOSS = 50.0   # يوقف التلقائي لو خسارة اليوم وصلت هذا المبلغ ($)
DAILY_TAKE_PROFIT = 100.0  # ويوقف لو ربح اليوم وصل هذا
LOSS_STREAK_PAUSE = 3    # بعد هالعدد من الخسائر ورا بعض يرتاح
PAUSE_MIN = 10           # دقايق الراحة
TG_TOKEN = os.environ.get("TG_TOKEN", "")
TG_CHAT = os.environ.get("TG_CHAT", "")
TG_SIGNALS = True        # يرسل لتيليجرام كل صفقة ونتيجتها
MIN_AGREE = 0.58         # الحكم: أقل نسبة اتفاق (بين المحللين الموثوقين) عشان يدخل
ENTRY_SMART = True       # توقيت الدخول الذكي: البوت يتعلم بنفسه أفضل لحظة دخول (فوري / ارتداد / بداية شمعة)
DEEP_HOURS = 6           # كم ساعة تاريخ قديم يجيب من بوكت لكل سوق ويحفظه بالأرشيف (0 = لا)
ARCHIVE_DAYS = 120       # كم يوم يحتفظ بأرشيف شموع بوكت
MIN_EXP = 0.45           # دفتر الخبرة: لو المواقف المشابهة كان القرار فيها صح أقل من هذا ← ما يدخل

SETTINGS = {   # الاسم: (النوع، أقل، أعلى، الوصف)
    "AUTO": (bool, None, None, "التداول التلقائي"),
    "AMOUNT": (float, 1, 5000, "مبلغ الصفقة"),
    "WATCH_N": (int, 1, 12, "عدد الأسواق المراقبة"),
    "MIN_PAYOUT": (float, 0.5, 0.99, "أقل عائد"),
    "MIN_CONF": (float, 0.52, 0.80, "أقل ثقة للدخول"),
    "MIN_EVAL": (int, 50, 5000, "أقل تقييمات قبل الاعتماد"),
    "MAX_OPEN": (int, 1, 5, "أقصى صفقات مفتوحة"),
    "MAX_PER_HOUR": (int, 1, 60, "أقصى صفقات بالساعة"),
    "DAILY_STOP_LOSS": (float, 1, 100000, "حد الخسارة اليومي"),
    "DAILY_TAKE_PROFIT": (float, 1, 100000, "هدف الربح اليومي"),
    "LOSS_STREAK_PAUSE": (int, 1, 20, "خسائر متتالية قبل الراحة"),
    "PAUSE_MIN": (int, 1, 240, "دقايق الراحة"),
    "TG_SIGNALS": (bool, None, None, "رسائل تيليجرام"),
    "MIN_AGREE": (float, 0.5, 0.9, "أقل اتفاق بين المحللين"),
    "ENTRY_SMART": (bool, None, None, "توقيت الدخول الذكي"),
    "DEEP_HOURS": (int, 0, 48, "ساعات التاريخ العميق"),
    "ARCHIVE_DAYS": (int, 0, 3650, "أيام الأرشيف"),
    "MIN_EXP": (float, 0.0, 0.6, "أقل نجاح بالمواقف المشابهة"),
}

SIM = "--sim" in sys.argv
if SIM:
    DB_PATH = "zintchi_sim.db"


def _num(v, default=None):
    try:
        if isinstance(v, bool):
            return default
        f = float(v)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def clamp(v, a=-1.0, b=1.0):
    return a if v < a else b if v > b else v


def hms(ts):
    return time.strftime("%H:%M:%S", time.localtime(ts))


def dur_ar(sec):
    sec = int(sec)
    if sec < 60:
        return "%d ثانية" % sec
    m = sec // 60
    return {1: "دقيقة", 2: "دقيقتين"}.get(m, "%d دقايق" % m) + ("" if sec % 60 == 0 else " و%dث" % (sec % 60))


def dur_short(sec):
    return "%dث" % sec if sec < 60 else "%dد" % (sec // 60)


def wilson_lo(w, n, z=1.64):
    if n <= 0:
        return 0.0
    p = w / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - r) / d


class Clock:
    """ساعة المنصة: الفرق بين وقت المنصة (من أوقات التيكات) ووقت جهازك."""

    def __init__(s):
        s.off, s.ests, s.lk = 0.0, deque(maxlen=60), threading.Lock()

    def now(s):
        return time.time() + s.off

    def observe(s, t_srv, t_local):
        e = t_srv - t_local
        with s.lk:
            if s.ests and abs(e - s.off) > 3.0 and len(s.ests) >= 5:
                s.jump = getattr(s, "jump", 0) + 1
                if s.jump >= 5:
                    s.ests.clear()
            else:
                s.jump = 0
            s.ests.append(e)
            v = sorted(s.ests)
            med = v[len(v) // 2]
            ok = [z for z in v if z <= med + 0.8]
            s.off = ok[-1] if len(ok) >= 3 else med


CLOCK = Clock()


def srv():
    return CLOCK.now()


# ============ الاتصال بـ Pocket Option (ديمو فقط) ============
PO_SSID = os.environ.get("PO_SSID", "")
PO_URLS = ["wss://demo-api-eu.po.market/socket.io/?EIO=4&transport=websocket",
           "wss://try-demo-eu.po.market/socket.io/?EIO=4&transport=websocket"]   # سيرفرات الديمو فقط
PO_ORIGIN = "https://pocketoption.com"
PO_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
PO_DEFAULT_ASSETS = ["EURUSD_otc", "GBPUSD_otc", "AUDCAD_otc", "EURJPY_otc", "USDJPY_otc", "AUDUSD_otc"]
PO_RECONNECT = [False]
PO_PREF = {}
PO_LOGINS = deque(maxlen=20)
PO_LOGIN_GAP = [4.0]
KEEPALIVE = [20.0, 90.0]   # كل كم ثانية ping، وبعد كم ثانية سكوت نعتبر الاتصال ميت
FEED_GEN = 0
FEED_REF = [None]
WAKE = threading.Event()


def po_url_ok(url):
    """حماية: البوت يتصل بسيرفر ديمو فقط (أو سيرفر محلي للاختبار)."""
    h = (urllib.parse.urlsplit(url).hostname or "").lower()
    return "demo" in h or h in ("127.0.0.1", "localhost")


def redact(t):
    t = re.sub(r'("session"\s*:\s*")[^"]+(")', r"\1***\2", str(t))
    for sec in (PO_SSID, TG_TOKEN):
        if sec and len(sec) > 8:
            t = t.replace(sec, "***")
    try:
        ss = po_auth(PO_SSID)["session"] if PO_SSID else ""
        if len(ss) > 8:
            t = t.replace(ss, "***")
    except ValueError:
        pass
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "***@***", t)
    return re.sub(r"\b[0-9a-fA-F]{24,}\b", "***", t)


def po_auth(ssid):
    """يقرأ أي شي تلصقه: رسالة auth كاملة، أو التوكن (session) بس. يجبر isDemo=1 دايمًا."""
    t = (ssid or "").strip()
    if not t:
        raise ValueError("ما فيه رمز دخول — الصق رسالة auth أو التوكن")
    d = None
    m_ = re.search(r"\{.*\}", t, re.S)
    if m_:
        try:
            d = json.loads(m_.group(0))
        except ValueError:
            d = None
    if not isinstance(d, dict) or not d.get("session"):
        ms = re.search(r'"?session"?\s*[:=]\s*"((?:[^"\\]|\\.)+)"', t)
        tok = t.strip().strip("'\"` ")
        if ms:
            try:
                sess = json.loads('"%s"' % ms.group(1))
            except ValueError:
                sess = ms.group(1)
        elif re.fullmatch(r"[A-Za-z0-9_\-.]{10,300}", tok):
            sess = tok
        elif tok.startswith("a:") and "session_id" in tok:
            sess = tok
        else:
            raise ValueError("ما لقيت التوكن بالنص اللي لصقته — الصق رسالة auth كاملة أو التوكن بس")
        mu = re.search(r'"?uid"?\s*[:=]\s*"?(\d+)', t)
        d = {"session": sess, "uid": int(mu.group(1)) if mu else 0, "platform": 2}
    if d.get("uid") in (None, ""):
        d["uid"] = 0
    d["isDemo"] = 1
    d.setdefault("platform", 2)
    return d


def po_real_fmt(d):
    return str((d or {}).get("session", "")).startswith("a:")


def po_variants(d):
    base = {"session": d["session"], "isDemo": 1, "uid": d.get("uid", 0)}
    out = [dict(d)]
    for pf in (d.get("platform", 2), 2, 1, 3):
        out.append(dict(base, platform=pf))
    out.append(dict(base, platform=2, isFastHistory=True, isOptimized=True))
    seen, res = set(), []
    for v in out:
        v["isDemo"] = 1
        k = json.dumps(v, sort_keys=True)
        if k not in seen:
            seen.add(k)
            res.append(v)
    return res


def po_login_gate():
    """حماية من الدخول المتكرر (يخلي المنصة تقفل الجلسة)."""
    now = time.time()
    if len([t for t in PO_LOGINS if now - t < 600]) >= 10:
        return False
    if PO_LOGINS and now - PO_LOGINS[-1] < PO_LOGIN_GAP[0]:
        time.sleep(PO_LOGIN_GAP[0] - (now - PO_LOGINS[-1]))
    PO_LOGINS.append(time.time())
    return True


class WSClient:
    """عميل WebSocket بمكتبات بايثون الأساسية."""

    def __init__(s, url, headers=None, on_text=None, on_binary=None, on_close=None, timeout=15):
        s.url, s.headers, s.on_text, s.on_binary, s.on_close, s.timeout = url, headers or {}, on_text, on_binary, on_close, timeout
        s.sock, s.buf, s.alive, s.err = None, b"", False, ""
        s.lk = threading.Lock()
        s.last_rx = time.time()

    def connect(s):
        u = urllib.parse.urlsplit(s.url)
        sec = u.scheme == "wss"
        host, port = u.hostname, u.port or (443 if sec else 80)
        raw = socket.create_connection((host, port), timeout=s.timeout)
        if sec:
            raw = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
        key = base64.b64encode(os.urandom(16)).decode()
        path = (u.path or "/") + ("?" + u.query if u.query else "")
        hostv = host if port in (80, 443) else "%s:%d" % (host, port)
        req = ["GET %s HTTP/1.1" % path, "Host: " + hostv, "Upgrade: websocket", "Connection: Upgrade",
               "Sec-WebSocket-Key: " + key, "Sec-WebSocket-Version: 13"] + ["%s: %s" % kv for kv in s.headers.items()]
        raw.sendall(("\r\n".join(req) + "\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            c = raw.recv(4096)
            if not c:
                raise ConnectionError("السيرفر قفل الاتصال أثناء المصافحة")
            buf += c
            if len(buf) > 65536:
                raise ConnectionError("رد مصافحة غير متوقع")
        head, rest = buf.split(b"\r\n\r\n", 1)
        status = head.split(b"\r\n", 1)[0].decode("latin1")
        if " 101" not in status:
            raise ConnectionError("السيرفر رفض الاتصال: " + status)
        acc = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        if acc not in head:
            raise ConnectionError("مفتاح المصافحة غير مطابق")
        raw.settimeout(None)
        s.sock, s.buf, s.alive = raw, rest, True
        threading.Thread(target=s._reader, daemon=True).start()

    def _recv(s, n):
        while len(s.buf) < n:
            c = s.sock.recv(65536)
            if not c:
                raise ConnectionError("انقطع الاتصال")
            s.buf += c
        out, s.buf = s.buf[:n], s.buf[n:]
        return out

    def _reader(s):
        frag, fop = b"", 1
        try:
            while s.alive:
                h = s._recv(2)
                fin, op, ln, masked = h[0] & 0x80, h[0] & 0x0F, h[1] & 0x7F, h[1] & 0x80
                if ln == 126:
                    ln = struct.unpack(">H", s._recv(2))[0]
                elif ln == 127:
                    ln = struct.unpack(">Q", s._recv(8))[0]
                mk = s._recv(4) if masked else None
                data = s._recv(ln) if ln else b""
                s.last_rx = time.time()
                if mk:
                    data = bytes(b ^ mk[i % 4] for i, b in enumerate(data))
                if op == 9:
                    s._send(10, data)
                    continue
                if op == 10:
                    continue
                if op == 8:
                    break
                if op == 0:
                    frag += data
                else:
                    frag, fop = data, op
                if not fin:
                    continue
                payload, frag = frag, b""
                try:
                    if fop == 1 and s.on_text:
                        s.on_text(payload.decode("utf-8", "replace"))
                    elif fop == 2 and s.on_binary:
                        s.on_binary(payload)
                except Exception as e:
                    s.err = "معالجة: %s" % e
        except Exception as e:
            s.err = str(e)
        finally:
            s.alive = False
            try:
                s.sock.close()
            except Exception:
                pass
            if s.on_close:
                s.on_close()

    def _send(s, op, data):
        mk, ln = os.urandom(4), len(data)
        hdr = bytes([0x80 | op])
        if ln < 126:
            hdr += bytes([0x80 | ln])
        elif ln < 65536:
            hdr += bytes([0x80 | 126]) + struct.pack(">H", ln)
        else:
            hdr += bytes([0x80 | 127]) + struct.pack(">Q", ln)
        body = bytes(b ^ mk[i % 4] for i, b in enumerate(data))
        with s.lk:
            s.sock.sendall(hdr + mk + body)

    def send_text(s, t):
        if not s.alive:
            raise ConnectionError("الاتصال مقطوع")
        s._send(1, t.encode("utf-8"))

    def close(s):
        was = s.alive
        s.alive = False
        try:
            if was:
                s._send(8, b"")
        except Exception:
            pass
        try:
            s.sock.close()
        except Exception:
            pass


# ============ بيانات السوق: تيكات + شموع بكل الأطر ============
TFS = (5, 15, 30, 60, 300)   # أطر الشموع (ثواني)


class Series:
    """تيكات أصل واحد + شموعه بكل الأطر (تنبني لحظيًا من كل تيك).
    التاريخ (من المنصة) ينحفظ منفصل عن الأسعار اللحظية: لأن المنصة أحيانًا ترسل التاريخ بتوقيت UTC
    والأسعار اللحظية بتوقيت سيرفرها (فرق ساعات كاملة) — فنحاذيهم قبل ما نبني الشموع."""

    def __init__(s):
        s.tt, s.pp = deque(maxlen=6000), deque(maxlen=6000)
        s.c = {tf: deque(maxlen=400) for tf in TFS}
        s.lk = threading.RLock()
        s.hist, s.lv, s.shift = [], deque(maxlen=6000), 0.0

    def _push(s, t, p):
        if s.tt and t < s.tt[-1]:
            return False
        s.tt.append(t)
        s.pp.append(p)
        for tf, cs in s.c.items():
            k = int(t) // tf * tf
            if cs and cs[-1][0] == k:
                c = cs[-1]
                c[2], c[3], c[4] = max(c[2], p), min(c[3], p), p
            elif not cs or k > cs[-1][0]:
                cs.append([k, p, p, p, p])
        return True

    def add(s, t, p, live=True):
        with s.lk:
            ok = s._push(t, p)
            if ok and live:
                s.lv.append((t, p))
                if len(s.lv) == 1 and s.hist and s._offset():
                    s._rebuild()
            return ok

    def _offset(s):
        """فرق التوقيت بين التاريخ واللحظي لو كان مضاعفات نص ساعة (فرق منطقة زمنية)، وإلا صفر."""
        if not s.lv or not s.hist:
            return 0.0
        gap = s.lv[0][0] - s.hist[-1][0]
        if abs(gap) < 1500:
            return 0.0
        k = round(gap / 1800.0)
        return k * 1800.0 if k and abs(gap - k * 1800.0) < 300 else 0.0

    def _rebuild(s):
        s.shift = s._offset()
        allt = sorted(set([(t + s.shift, p) for t, p in s.hist] + list(s.lv)))
        s.tt, s.pp = deque(maxlen=6000), deque(maxlen=6000)
        s.c = {tf: deque(maxlen=400) for tf in TFS}
        for t, p in allt[-6000:]:
            s._push(t, p)

    def merge(s, ticks):
        """يدمج تاريخ من المنصة (يوصل قبل أو بعد الأسعار اللحظية)."""
        with s.lk:
            s.hist = sorted(set(s.hist + [(float(t), float(p)) for t, p in ticks]))[-6000:]
            s._rebuild()

    def last(s):
        return (s.tt[-1], s.pp[-1]) if s.tt else (None, None)

    def price_at(s, t):
        """آخر سعر عند أو قبل الوقت t."""
        with s.lk:
            tt, pp = list(s.tt), s.pp
            i = bisect.bisect_right(tt, t) - 1
            return pp[i] if i >= 0 else None

    def candles(s, tf, n=120, closed=True, now=None):
        with s.lk:
            cs = list(s.c[tf])
        if closed and cs:
            now = now if now is not None else (s.tt[-1] if s.tt else 0)
            if now < cs[-1][0] + tf:
                cs = cs[:-1]
        return cs[-n:]

    def closes(s, n=300):
        with s.lk:
            return list(s.pp)[-n:]

    def span(s):
        return (s.tt[-1] - s.tt[0]) if len(s.tt) > 1 else 0


class BaseFeed:
    """الواجهة المشتركة بين المنصة الحقيقية والمحاكي."""
    name = "base"

    def __init__(s):
        global FEED_GEN
        FEED_GEN += 1
        s.gen = FEED_GEN
        s.lk = threading.RLock()
        s.series, s.catalog, s.orders = {}, {}, deque(maxlen=200)
        s.watch, s.balance, s.err, s.authed, s.unauth = [], None, "", False, False
        s.real_seen, s.t0, s.last_rx = False, time.time(), 0.0
        s.n_msgs = 0

    def ser(s, sym):
        with s.lk:
            if sym not in s.series:
                s.series[sym] = Series()
            return s.series[sym]

    def tick(s, sym, t, p, live=True):
        ok = s.ser(sym).add(t, p)
        if live and ok:
            s.last_rx = time.time()
            CLOCK.observe(t, time.time())
            WAKE.set()

    def name_of(s, sym):
        c = s.catalog.get(sym)
        return c["name"] if c else sym.replace("_otc", " OTC")

    def payout(s, sym):
        c = s.catalog.get(sym)
        return c["pay"] if c and c.get("pay") else None

    def pick_watch(s):
        """أعلى الأسواق عائدًا (المفتوحة) — هذي اللي يراقبها ويتعلم منها ويتداول فيها."""
        op = [c for c in s.catalog.values() if c.get("open") is not False and (c.get("pay") or 0) >= MIN_PAYOUT]
        op.sort(key=lambda c: (-(c.get("pay") or 0), 0 if c["id"].endswith("_otc") else 1, c["id"]))
        w = [c["id"] for c in op[:WATCH_N]]
        if not w:
            w = [a for a in PO_DEFAULT_ASSETS if a not in s.catalog][:WATCH_N] if not s.catalog else []
        return w

    def fresh(s, sym, sec=20):
        t, _ = s.ser(sym).last()
        return t is not None and srv() - t < sec

    def alive(s):
        return True

    def close(s):
        pass

    def info(s):
        return {"authed": s.authed, "err": s.err, "balance": s.balance, "watch": s.watch,
                "unauth": s.unauth, "real_seen": s.real_seen, "kind": s.name}


class POFeed(BaseFeed):
    """Pocket Option عبر Socket.IO — سيرفر الديمو فقط، و isDemo=1 بالدخول وبكل صفقة."""
    name = "pocket"

    def __init__(s, ssid=None, urls=None, connect=True, wait=15):
        BaseFeed.__init__(s)
        s.auth = po_auth(ssid if ssid is not None else PO_SSID)
        s.urls = [u for u in (urls or PO_URLS) if po_url_ok(u)]
        s.ws, s.url, s.pending_bin, s.rej_txt, s.t_auth = None, None, None, "", time.time()
        s.by_action, s.samples, s.probe_done, s.subs, s.hist_req = {}, {}, False, [], {}
        s.deep = {}
        if connect:
            s.connect(wait)

    def connect(s, wait=15):
        errs, rej = [], []
        variants = po_variants(s.auth)
        plan = [(vi, ui) for vi in range(len(variants)) for ui in range(len(s.urls))]
        pv, pu = PO_PREF.get("v"), PO_PREF.get("u")
        if pv is not None and pu is not None and (pv, pu) in plan:
            plan.remove((pv, pu))
            plan.insert(0, (pv, pu))
        for vi, ui in plan[:6]:
            if not po_login_gate():
                s.err = "دخلت مرات كثيرة بوقت قصير — أنتظر دقايق عشان المنصة ما تقفل الجلسة"
                return False
            url = s.urls[ui]
            if s.ws is not None:
                s.ws.close()
            s.auth, s.unauth, s.err, s.authed, s.rej_txt = variants[vi], False, "", False, ""
            ref = [None]

            def g(f, ref=ref):
                return lambda *a: f(*a) if (ref[0] is not None and s.ws is ref[0]) else None
            try:
                ws = WSClient(url, {"Origin": PO_ORIGIN, "User-Agent": PO_UA}, g(s._on_text), g(s._on_bin), g(s._on_close))
                ref[0] = ws
                s.ws, s.url = ws, url
                ws.connect()
            except Exception as e:
                s.ws = None
                errs.append("%s: %s" % (urllib.parse.urlsplit(url).hostname, e))
                continue
            for _ in range(int(wait * 10)):
                if s.authed or s.unauth or not ws.alive:
                    break
                time.sleep(0.1)
            if s.authed:
                s.t_auth = time.time()
                if PO_PREF.get("v") != vi or PO_PREF.get("u") != ui:
                    PO_PREF.update(v=vi, u=ui)
                    save_settings()
                threading.Thread(target=s._keepalive, args=(s.gen,), daemon=True).start()
                return True
            rej.append(s.rej_txt or ("رفض" if s.unauth else "ما رد"))
            ws.close()
            s.ws = None
        s.authed = False
        if rej and any(r != "ما رد" for r in rej):
            s.unauth = True
            hint = (" — التوكن هذا من الحساب الحقيقي: افتح صفحة الديمو بالموقع وانسخ من هناك" if po_real_fmt(s.auth) else
                    " — التوكن انتهى: سجّل دخول بالموقع (على الديمو) وانسخ واحد جديد")
            s.err = "المنصة رفضت التوكن (جربت %d طرق دخول)%s" % (len(rej), hint)
        else:
            s.err = "تعذّر الاتصال بسيرفر الديمو — " + (" | ".join(errs) or "ما رد")
        return False

    def alive(s):
        return s.ws is not None and s.ws.alive

    def _keepalive(s, gen):
        """ping كل 20 ثانية. ولو السيرفر سكت 90 ثانية (اتصال ميت بدون ما ينقفل) نقفله عشان يعيد الاتصال."""
        while s.gen == gen and FEED_GEN == gen and s.alive():
            time.sleep(KEEPALIVE[0])
            ws = s.ws
            if ws is not None and time.time() - ws.last_rx > KEEPALIVE[1]:
                s.err = "السيرفر سكت أكثر من 90 ثانية — يعيد الاتصال"
                ws.close()
                break
            try:
                s._raw('42["ps"]')
            except Exception:
                pass

    def _raw(s, t):
        if s.ws is None:
            raise ConnectionError("مو متصل")
        s.ws.send_text(t)

    def send(s, action, message=None):
        s._raw("42" + json.dumps([action] if message is None else [action, message], separators=(",", ":")))

    def _on_close(s):
        s.authed = False

    def close(s):
        if s.ws is not None:
            s.ws.close()

    # ---------- الاستقبال ----------
    def _on_text(s, t):
        t_rx = time.time()
        s.n_msgs += 1
        if t == "2":
            s._raw("3")
            return
        if t.startswith("0"):
            s._raw("40")
            return
        if t.startswith("40"):
            s._raw("42" + json.dumps(["auth", s.auth], separators=(",", ":")))
            return
        if t.startswith("41") or "NotAuthorized" in t[:120]:
            if s.authed:                         # انقطاع بعد الدخول (مو رفض توكن)
                s.authed = False
                s.err = "المنصة قطعت الجلسة — يعيد الاتصال"
                if s.ws is not None:
                    s.ws.close()
                return
            s.unauth = True
            s.rej_txt = redact(t[:120])
            s.err = "المنصة رفضت التوكن — سجّل دخول بالموقع وانسخ واحد جديد"
            return
        if t.startswith("44"):
            s.err = "خطأ دخول: " + redact(t[2:200])
            return
        if t.startswith("45"):
            try:
                s.pending_bin = json.loads(t[t.index("["):])[0]
            except (ValueError, IndexError):
                pass
            return
        if t.startswith("42"):
            try:
                arr = json.loads(t[2:])
            except ValueError:
                return
            if isinstance(arr, list) and arr:
                s._event(arr[0], arr[1] if len(arr) > 1 else None, t_rx)

    def _on_bin(s, b):
        t_rx = time.time()
        if b[:1] == b"\x04":
            b = b[1:]
        try:
            data = json.loads(b.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return
        name, s.pending_bin = s.pending_bin, None
        s.n_msgs += 1
        if name is None and isinstance(data, list) and data and isinstance(data[0], list) and len(data[0]) >= 3 and isinstance(data[0][0], str):
            name = "updateStream"
        if name:
            s._event(name, data, t_rx)

    def _event(s, name, data, t_rx):
        name = str(name)
        s.by_action[name] = s.by_action.get(name, 0) + 1
        smp = s.samples.setdefault(name, [])
        if len(smp) < 2:
            smp.append(redact(json.dumps(data, default=str))[:1200])
        try:
            if name == "successauth":
                s.authed, s.err, s.t_auth = True, "", time.time()
                s.refresh_watch(force=True)
            elif name in ("successupdateBalance", "updateBalance"):
                s._balance(data)
            elif name == "updateAssets":
                s._assets(data)
            elif name == "updateStream":
                s._stream(data)
            elif name in ("updateHistoryNewFast", "updateHistoryNew", "loadHistoryPeriod", "loadHistoryPeriodFast", "history"):
                s._history(data)
            elif name == "successopenOrder":
                s._order_ok(data)
            elif name == "failopenOrder":
                s._order_fail(data)
            elif name == "successcloseOrder":
                s._order_close(data)
            elif name == "updateClosedDeals":      # قائمة الصفقات المقفلة (مصدر ثاني للنتيجة)
                s._order_close({"deals": data if isinstance(data, list) else []})
            elif name == "updateOpenedDeals":      # تأكيد إن الصفقة انفتحت (لو ضاع successopenOrder)
                for deal in data if isinstance(data, list) else []:
                    if isinstance(deal, dict):
                        s._order_ok(deal, strict=True)
        except Exception as e:
            s.err = "%s: %s" % (name, e)

    def _balance(s, d):
        if not isinstance(d, dict):
            return
        if d.get("isDemo", d.get("is_demo")) in (0, False, "0", "false"):
            s.real_seen = True
            s.err = "⛔ المنصة تقول الحساب حقيقي — أوقفت الشراء. انسخ التوكن من صفحة الديمو"
            return
        b = _num(d.get("balance"))
        if b is not None:
            s.balance = b

    def _assets(s, data):
        changed = False
        for it in data if isinstance(data, list) else []:
            if not isinstance(it, list) or len(it) < 3 or not isinstance(it[1], str):
                continue
            sym = it[1]
            nm = it[2] if isinstance(it[2], str) and it[2] else sym
            pay = it[5] if len(it) > 5 and isinstance(it[5], (int, float)) and not isinstance(it[5], bool) and 1 <= it[5] <= 100 else None
            act = it[14] if len(it) > 14 and isinstance(it[14], bool) else True
            s.catalog[sym] = {"id": sym, "name": nm.replace(" (OTC)", " OTC"), "pay": pay / 100 if pay else None, "open": bool(act)}
            changed = True
        if changed and s.authed:
            s.refresh_watch()

    def _stream(s, data):
        rows = data if isinstance(data, list) else [data]
        if rows and not isinstance(rows[0], (list, dict)):
            rows = [rows]
        for r in rows:
            sym = tt = px = None
            if isinstance(r, dict):
                sym = r.get("asset") or r.get("symbol") or r.get("a")
                tt = _num(r.get("time", r.get("t", r.get("timestamp"))))
                px = _num(r.get("price", r.get("value", r.get("close", r.get("p")))))
            elif isinstance(r, list) and len(r) >= 3 and isinstance(r[0], str):
                a_, b_ = _num(r[1]), _num(r[2])
                if a_ is None or b_ is None:
                    continue
                sym, (tt, px) = r[0], ((a_, b_) if a_ > 1e8 else (b_, a_))
            if not sym or tt is None or px is None:
                continue
            s.tick(str(sym), tt / 1000.0 if tt > 1e11 else tt, px)

    def _history(s, d):
        if not isinstance(d, dict):
            return
        sym = d.get("asset") or (s.watch[0] if s.watch else None)
        if not sym:
            return
        ticks = parse_history(d)
        deep = s.deep.get(sym)
        if deep is not None and not deep["ev"].is_set():     # رد على طلب تاريخ عميق ← للأرشيف
            deep["ticks"] = ticks
            deep["ev"].set()
            return
        if ticks:
            s.ser(sym).merge(ticks)
            HIST_ARRIVED.append(sym)

    def fetch_deep(s, sym, hours=6.0, stop=None):
        """يجيب تاريخ أقدم صفحة صفحة (مثل مكتبة BinaryOptionsTools) ويحفظه بالأرشيف. يرجع عدد التيكات."""
        t_end = int(srv())
        target = t_end - int(hours * 3600)
        got, pages = 0, 0
        while t_end > target and pages < 400 and s.alive() and not (stop and stop()):
            pages += 1
            ev = threading.Event()
            s.deep[sym] = {"ev": ev, "ticks": []}
            try:
                s.send("loadHistoryPeriod", {"asset": sym, "index": int(time.time() * 100) % 10 ** 9, "time": t_end,
                                             "offset": 1000, "period": 5})
            except Exception:
                break
            if not ev.wait(10):
                break
            ticks = [tp for tp in s.deep[sym]["ticks"] if tp[0] < t_end + 5]
            if not ticks:
                break
            archive_ticks(sym, ticks, "po")
            got += len(ticks)
            first = min(t for t, _ in ticks)
            if first >= t_end:
                break
            t_end = int(first)
            time.sleep(0.3)
        s.deep.pop(sym, None)
        return got

    # ---------- الأسواق المراقبة ----------
    def refresh_watch(s, force=False):
        w = s.pick_watch() or PO_DEFAULT_ASSETS[:WATCH_N]
        if w == s.watch and not force:
            return
        new = [a for a in w if a not in s.subs] if not force else w
        s.watch, s.subs = w, list(w)
        threading.Thread(target=s._subscribe, args=(new,), daemon=True).start()

    def _subscribe(s, assets):
        try:
            for a in assets:   # changeSymbol يجيب تاريخ كل سوق، وsubfor يخلي أسعاره توصل لحظيًا
                s.send("changeSymbol", {"asset": a, "period": 5})
                if time.time() - s.hist_req.get(a, 0) > 600:
                    s.hist_req[a] = time.time()
                    s.send("loadHistoryPeriod", {"asset": a, "index": int(srv() * 100), "time": int(srv()), "offset": 3000, "period": 5})
                s.send("subfor", a)
                time.sleep(0.4)
            if s.watch:
                s.send("changeSymbol", {"asset": s.watch[0], "period": 5})
        except Exception as e:
            s.err = "اشتراك: %s" % e

    def resubscribe(s):
        s.refresh_watch(force=True)

    # ---------- الصفقات (ديمو فقط) ----------
    def buy(s, sym, sig, amount, dur, why=""):
        rid = secrets.randbelow(10 ** 9)
        o = {"id": secrets.token_hex(4), "sym": sym, "asset": s.name_of(sym), "sig": sig, "amount": float(amount), "dur": int(dur),
             "t": srv(), "exp": srv() + dur, "status": "sent", "msg": "", "pid": None, "rid": rid, "why": why}
        msg = {"asset": sym, "amount": amount, "action": "call" if sig == "BUY" else "put", "isDemo": 1,
               "requestId": rid, "optionType": 100, "time": int(dur)}
        with s.lk:
            s.orders.appendleft(o)
        if s.real_seen:
            o.update(status="rejected", msg="حماية: المنصة قالت الحساب حقيقي — ما أرسلت")
        elif not s.authed or not s.alive():
            o.update(status="rejected", msg="مو متصل بالمنصة الحين")
        elif msg["isDemo"] != 1:
            o.update(status="rejected", msg="حماية: صفقة بدون ديمو")
        else:
            o["sent_at"] = time.time()
            try:
                s.send("openOrder", msg)
            except Exception as e:
                o.update(status="rejected", msg="تعذّر الإرسال: %s" % e)
        return o

    def _find(s, d, strict=False):
        """يلقى طلبنا من رد المنصة. strict = بالأرقام بس (قوائم الصفقات فيها صفقات ثانية مو حقتنا)."""
        with s.lk:
            rid, pid = d.get("requestId"), d.get("id")
            for o in s.orders:
                if rid is not None and str(o.get("rid")) == str(rid):
                    return o
            for o in s.orders:
                if pid is not None and o.get("pid") is not None and str(o["pid"]) == str(pid):
                    return o
            if strict:
                return None
            return next((o for o in s.orders if o["status"] == "sent" and time.time() - o.get("sent_at", 0) < 10), None)

    def _order_ok(s, d, strict=False):
        if not isinstance(d, dict):
            return
        if d.get("isDemo") in (0, False, "0"):
            s.real_seen = True
            s.err = "⛔ المنصة فتحت صفقة على الحقيقي! أوقفت الشراء"
        o = s._find(d, strict)
        if o is None or o["status"] != "sent":
            return
        o.update(status="accepted", pid=d.get("id"), open_price=_num(d.get("openPrice")))
        if _num(d.get("closeTimestamp")):
            o["exp"] = _num(d["closeTimestamp"])
        o["rtt"] = round(1000 * (time.time() - o.get("sent_at", time.time())))
        ORDER_EVENTS.append(o)

    def _order_fail(s, d):
        o = s._find(d if isinstance(d, dict) else {})
        if o is None or o["status"] != "sent":
            return
        txt = d if isinstance(d, str) else (d.get("error") or d.get("message") or json.dumps(d, default=str)) if isinstance(d, dict) else str(d)
        o.update(status="rejected", msg=redact(str(txt))[:200])
        ORDER_EVENTS.append(o)

    def _order_close(s, d):
        if not isinstance(d, dict):
            return
        for deal in d.get("deals") or [d]:
            if isinstance(deal, dict) and (deal.get("requestId") is not None or deal.get("id") is not None):
                o = s._find(deal, strict=True)
                if o is not None:
                    o.update(profit=_num(deal.get("profit")), close_price=_num(deal.get("closePrice")), closed=True)

    def write_probe(s, why=""):
        if s.probe_done:
            return
        s.probe_done = True
        L = ["Zintchi Pocket %s — تشخيص %s" % (VERSION, time.strftime("%Y-%m-%d %H:%M:%S")), "السبب: " + why,
             "السيرفر: %s · دخل: %s · رسائل: %d · مراقبة: %s" % (urllib.parse.urlsplit(s.url).hostname if s.url else None, s.authed, s.n_msgs, s.watch),
             "أسواق معروفة: %d · أسواق بأسعار: %s" % (len(s.catalog), [k for k, v in s.series.items() if v.tt]), "", "الرسائل:"]
        for k, v in sorted(s.by_action.items(), key=lambda kv: -kv[1]):
            L.append("== %s (%d) ==" % (k, v))
            L += s.samples.get(k, [])
        try:
            with open("po_probe.txt", "w", encoding="utf-8") as f:
                f.write("\n".join(L))
        except OSError:
            pass

    def info(s):
        d = BaseFeed.info(s)
        d["server"] = urllib.parse.urlsplit(s.url).hostname if s.url else None
        return d


def parse_history(d):
    """كل صيغ التاريخ اللي ترسلها بوكت ← [(وقت، سعر)]:
    history: [[وقت، سعر]] أو [[وقت، سعر، null]] · candles/data: [[وقت، فتح، إغلاق، أعلى، أدنى]] أو قواميس {time, open, close, high, low}."""
    ticks = []
    for r in d.get("history") or []:
        if isinstance(r, list) and len(r) >= 2 and _num(r[0]) is not None and _num(r[1]) is not None:
            ticks.append((_num(r[0]), _num(r[1])))
        elif isinstance(r, dict) and _num(r.get("time")) is not None and _num(r.get("price", r.get("close"))) is not None:
            ticks.append((_num(r.get("time")), _num(r.get("price", r.get("close")))))
    per = int(_num(d.get("period"), 5) or 5)
    for c in (d.get("candles") or []) + (d.get("data") if isinstance(d.get("data"), list) else []):
        o = h = l = cl = t0 = None
        if isinstance(c, list) and len(c) >= 5 and all(_num(v) is not None for v in c[:5]):
            t0, o, cl, h, l = (_num(v) for v in c[:5])
        elif isinstance(c, dict) and _num(c.get("time")) is not None:
            t0 = _num(c.get("time"))
            cl = _num(c.get("close", c.get("price")))
            o, h, l = _num(c.get("open"), cl), _num(c.get("high"), cl), _num(c.get("low"), cl)
        if t0 is None or cl is None:
            continue
        mid1, mid2 = (h, l) if cl < o else (l, h)          # ترتيب منطقي للحركة داخل الشمعة
        ticks += [(t0, o), (t0 + per * 0.33, mid1), (t0 + per * 0.66, mid2), (t0 + per * 0.99, cl)]
    return sorted((t / 1000.0 if t > 1e11 else t, p) for t, p in ticks)


HIST_ARRIVED = deque(maxlen=50)   # أسواق وصل تاريخها (يتعلم منه فورًا)
ORDER_EVENTS = deque(maxlen=100)


class SimFeed(BaseFeed):
    """محاكي: أسعار وهمية فيها أنماط حقيقية (ارتداد بعد المبالغة + زخم) عشان تجرب البوت بدون منصة."""
    name = "sim"

    def __init__(s, seed=7, speed=1.0):
        BaseFeed.__init__(s)
        s.rnd = random.Random(seed)
        names = [("EURUSD_otc", "EUR/USD OTC", 1.0850), ("GBPUSD_otc", "GBP/USD OTC", 1.2650), ("AUDCAD_otc", "AUD/CAD OTC", 0.9050),
                 ("USDJPY_otc", "USD/JPY OTC", 151.20), ("EURJPY_otc", "EUR/JPY OTC", 163.40), ("AUDUSD_otc", "AUD/USD OTC", 0.6550)]
        for sym, nm, p in names:
            s.catalog[sym] = {"id": sym, "name": nm, "pay": s.rnd.choice((0.85, 0.88, 0.92)), "open": True}
        s.px = {sym: p for sym, _, p in names}
        s.mom = {sym: 0.0 for sym, _, _ in names}
        s.authed, s.balance = True, 10000.0
        s.watch = s.pick_watch()
        t = srv() - 3600
        for _ in range(3600):   # ساعة تاريخ
            t += 1
            for sym in s.px:
                s.tick(sym, t, s._step(sym), live=False)
        HIST_ARRIVED.extend(s.px)   # يتعلم من الساعة الماضية فورًا (مثل تاريخ بوكت)
        s.run = True
        threading.Thread(target=s._loop, daemon=True).start()

    def _step(s, sym):
        p, m = s.px[sym], s.mom[sym]
        anchor = s.catalog[sym].setdefault("anchor", p)
        vol = p * 0.00012
        dev = (p - anchor) / (vol * 20)
        m = 0.6 * m + s.rnd.gauss(0, 1)
        p += vol * (0.35 * m - 0.12 * dev + s.rnd.gauss(0, 0.6))
        s.catalog[sym]["anchor"] = anchor + (p - anchor) * 0.002
        s.px[sym], s.mom[sym] = p, m
        return round(p, 6)

    def _loop(s):
        while s.run and FEED_GEN == s.gen:
            t = srv()
            for sym in s.px:
                s.tick(sym, t, s._step(sym))
            for o in list(s.orders):
                if o["status"] == "accepted" and not o.get("closed") and srv() >= o["exp"]:
                    cp = s.px[o["sym"]]
                    d = cp - o["open_price"]
                    win = (d > 0) == (o["sig"] == "BUY") and d != 0
                    o.update(closed=True, close_price=cp, profit=round(o["amount"] * s.payout(o["sym"]), 2) if win else (0.0 if d == 0 else -o["amount"]))
                    s.balance += (o["amount"] + o["profit"]) if o["profit"] >= 0 else 0
            time.sleep(1.0)

    def buy(s, sym, sig, amount, dur, why=""):
        o = {"id": secrets.token_hex(4), "sym": sym, "asset": s.name_of(sym), "sig": sig, "amount": float(amount), "dur": int(dur),
             "t": srv(), "exp": srv() + dur, "status": "accepted", "msg": "", "pid": secrets.token_hex(3), "why": why,
             "open_price": s.px.get(sym), "rtt": 5}
        s.balance -= amount
        with s.lk:
            s.orders.appendleft(o)
        ORDER_EVENTS.append(o)
        return o

    def close(s):
        s.run = False


# ============ أدوات حساب ============
def ema_last(x, n):
    if not x:
        return None
    k, e = 2.0 / (n + 1), x[0]
    for v in x[1:]:
        e += k * (v - e)
    return e


def ema_series(x, n):
    k, out = 2.0 / (n + 1), []
    e = x[0] if x else 0.0
    for v in x:
        e += k * (v - e)
        out.append(e)
    return out


def mean(x):
    return sum(x) / len(x) if x else 0.0


def std(x):
    if len(x) < 2:
        return 0.0
    m = mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def atr_of(cs, n=14):
    rs = [c[2] - c[3] for c in cs[-n:]]
    a = mean(rs)
    if a <= 0 and cs:
        a = abs(cs[-1][4]) * 1e-5 or 1e-9
    return a or 1e-9


def rsi_last(x, n=14):
    if len(x) < n + 1:
        return 50.0
    g = l = 0.0
    for a, b in zip(x[-n - 1:-1], x[-n:]):
        d = b - a
        if d > 0:
            g += d
        else:
            l -= d
    if g + l == 0:
        return 50.0
    return 100.0 * g / (g + l)


def tanh(v):
    return math.tanh(v)


def swings(cs, k=2):
    """قمم وقيعان (فراكتل): [(i, سعر)]."""
    hs, ls = [], []
    for i in range(k, len(cs) - k):
        h, l = cs[i][2], cs[i][3]
        if all(h >= cs[j][2] for j in range(i - k, i + k + 1)):
            hs.append((i, h))
        if all(l <= cs[j][3] for j in range(i - k, i + k + 1)):
            ls.append((i, l))
    return hs, ls


# ============ محرك الشموع اليابانية (مخصص لبوكت أوبشن) ============
# المحرك الكامل في candle_ai.py: سياق ← تشريح ← 46 نمط ← جودة النمط حسب مكانه ← تأكيد ← ضغط ← توافق الأطر ← استنتاج.
# البوت بعدين يتعلم نسبة نجاح كل نمط الحقيقية لكل إطار ولكل مدة.
PATTERN_AR = candle_ai.PATTERN_AR
pat_name = candle_ai.pat_name


def _cparts(c):
    return candle_ai.parts(c)


def candle_patterns(cs):
    """cs = شموع مقفلة [وقت، فتح، أعلى، أدنى، إغلاق]. يرجّع [(النمط، الاتجاه ±1، القوة 0..1)] للشمعة الأخيرة،
    والقوة معدّلة حسب جودة مكان النمط (بعد حركة معاكسة؟ عند مستوى؟ مع الترند؟)."""
    if len(cs) < 8:
        return []
    ctx = candle_ai.context(cs)
    return [(k, d, round(min(1.0, w * (0.5 + candle_ai.grade(k, d, ctx))), 3)) for k, d, w in candle_ai.detect(cs, ctx)]


def color_streak(cs):
    """عدد الشموع بنفس اللون ورا بعض (+ خضراء، − حمراء)."""
    n, sgn = 0, 0
    for c in reversed(cs):
        b = c[4] - c[1]
        if b == 0:
            break
        s_ = 1 if b > 0 else -1
        if sgn == 0:
            sgn = s_
        if s_ != sgn:
            break
        n += 1
    return n * sgn


def heikin_streak(cs):
    if len(cs) < 3:
        return 0
    ho, hc, out = (cs[0][1] + cs[0][4]) / 2, sum(cs[0][1:5]) / 4, []
    for c in cs[1:]:
        hc_n = (c[1] + c[2] + c[3] + c[4]) / 4
        ho = (ho + hc) / 2
        hc = hc_n
        out.append(1 if hc > ho else -1 if hc < ho else 0)
    n, sgn = 0, out[-1]
    for v in reversed(out):
        if v != sgn or v == 0:
            break
        n += 1
    return n * sgn


# ============ البوتات (كل بوت = محلل له نظرته) ============
# كل بوت يرجّع: ميزات (أرقام) للنموذج + رأيه هو (−1 بيع .. +1 شراء) + جملة عربية تشرح.
BOTS = [
    ("candles", "🕯 الشموع اليابانية"), ("trend", "📈 الترند"), ("revert", "↩️ الارتداد"), ("momentum", "⚡ الزخم"),
    ("levels", "🧱 الدعم والمقاومة"), ("structure", "🏗 هيكل السوق"), ("squeeze", "🎯 الانضغاط والانفجار"),
    ("ticks", "🔬 تدفق التيكات"), ("streak", "🔁 سلاسل الشموع"), ("heikin", "🟩 هيكن آشي"),
    ("osc", "🌀 المذبذبات"), ("pressure", "🕯 ضغط الشموع"), ("mtf", "🧭 توافق الأطر"),
    ("diverge", "📐 الدايفرجنس"), ("macd", "〽️ الماكد"), ("boll", "🎚 بولينجر"), ("adx", "💪 قوة الترند ADX"),
    ("fib", "🔢 فيبوناتشي"), ("memory", "🧠 ذاكرة الأنماط"),
]
BOT_AR = dict(BOTS)
BOT_IDS = [b for b, _ in BOTS]


class Ctx:
    """كل اللي تحتاجه البوتات عن سوق واحد في لحظة وحدة (يتحسب مرة وحدة)."""

    def __init__(s, ser, now):
        s.now = now
        s.p = ser.last()[1]
        s.cs = {tf: ser.candles(tf, 120, closed=True, now=now) for tf in TFS}
        s.live = {tf: ser.candles(tf, 1, closed=False, now=now) for tf in (15, 60)}
        s.ser = ser
        c5 = [c[4] for c in s.cs[5][-120:]]
        d5 = [b - a for a, b in zip(c5, c5[1:])]
        s.vol5 = std(d5[-60:]) or (abs(s.p or 1) * 2e-5)
        s.ok = s.p is not None and len(s.cs[15]) >= 25 and len(s.cs[5]) >= 40

    def ret(s, sec):
        p0 = s.ser.price_at(s.now - sec)
        if p0 is None or s.p is None:
            return 0.0
        return (s.p - p0) / (s.vol5 * math.sqrt(max(sec, 5) / 5.0))


def cread(c):
    """قراءة الشموع الشاملة (candle_ai) — تتحسب مرة وحدة لكل سوق بكل لحظة."""
    if getattr(c, "_cread", None) is None:
        c._cread = candle_ai.read_all(c.cs, c.live, c.now)
    return c._cread


def bot_candles(c):
    """محلل الشموع: الأنماط بجودتها وتأكيدها على كل الأطر، وتشريح آخر شمعة."""
    r = cread(c)
    f, notes, c.patterns = {}, [], []
    for tf in (15, 30, 60, 300):
        rd = r["reads"].get(tf)
        f["c%d" % tf] = clamp(sum(d * w for _, d, w, _q in rd["patterns"]) / 1.5) if rd else 0.0
    f.update(r["feats"])
    best = sorted(r["patterns"], key=lambda z: -z[3])
    for k, tf, d, w in best:
        c.patterns.append((k, tf, d))
        if len(notes) < 3:
            notes.append("%s %s" % (pat_name(k), dur_short(tf)))
    pv = sum(d * w * candle_ai.TF_W[tf] for k, tf, d, w in r["patterns"])
    return f, clamp(pv / 2.0), "، ".join(notes) or "ما فيه نمط واضح"


def bot_pressure(c):
    """محلل ضغط الشموع: مين مسيطر — من أماكن الإغلاق والذيول، ومن الشمعة اللي تتكوّن الحين."""
    r = cread(c)
    pr = [r["reads"][tf]["pressure"] for tf in (15, 30, 60) if tf in r["reads"]]
    v = clamp(mean(pr) * 1.3 + r.get("live", 0.0) * 0.4) if pr else 0.0
    return {}, v, "المشترين مسيطرين على الشموع" if v > 0.25 else "البايعين مسيطرين على الشموع" if v < -0.25 else "الشموع متوازنة"


def bot_mtf(c):
    """محلل توافق الأطر: يعطي رأي قوي بس لما 15ث و30ث و1د و5د متفقين."""
    r = cread(c)
    sc, cf = r["score"], r["confluence"]
    v = clamp(sc * max(0.0, cf) * 1.6)
    return {}, v, r["verdict"]


def bot_trend(c):
    f, vote = {}, 0.0
    for tf in (15, 60, 300):
        x = [k[4] for k in c.cs[tf][-60:]]
        if len(x) < 22:
            f["tr%d" % tf] = 0.0
            continue
        a = atr_of(c.cs[tf])
        e = ema_series(x, 21)
        v = tanh(((ema_last(x[-30:], 8) or x[-1]) - e[-1]) / a + (e[-1] - e[-4]) / a)
        f["tr%d" % tf] = v
        vote += v * {15: 0.5, 60: 1.0, 300: 0.8}[tf]
    vote = clamp(vote / 2.0)
    return f, vote, "صاعد" if vote > 0.25 else "نازل" if vote < -0.25 else "بدون ترند واضح"


def bot_revert(c):
    f = {}
    for tf in (15, 60):
        x = [k[4] for k in c.cs[tf][-20:]]
        sd = std(x)
        f["z%d" % tf] = clamp((x[-1] - mean(x)) / sd / 3.0) if len(x) >= 10 and sd > 0 else 0.0
    f["rsi15"] = (rsi_last([k[4] for k in c.cs[15][-40:]]) - 50) / 50.0
    vote = clamp(-(f["z15"] * 0.8 + f["z60"] * 0.6 + f["rsi15"] * 0.8))
    return f, vote, "السعر متمدد لفوق (يرجع؟)" if vote < -0.3 else "السعر متمدد لتحت (يرجع؟)" if vote > 0.3 else "السعر بالوسط"


def bot_momentum(c):
    f = {"m%d" % k: clamp(c.ret(k) / 3.0) for k in (5, 15, 30, 60)}
    vote = clamp(f["m5"] * 0.6 + f["m15"] * 0.8 + f["m30"] * 0.6 + f["m60"] * 0.4)
    return f, vote, "دفعة شرائية" if vote > 0.3 else "دفعة بيعية" if vote < -0.3 else "زخم هادي"


def bot_levels(c):
    cs = c.cs[60][-80:]
    if len(cs) < 15:
        cs = c.cs[15][-80:]
    a = atr_of(cs)
    hs, ls = swings(cs[:-1], 2)
    p = c.p
    sup = max([v for _, v in ls if v <= p], default=None)
    res = min([v for _, v in hs if v >= p], default=None)
    ds = (p - sup) / a if sup is not None else 9.0
    dr = (res - p) / a if res is not None else 9.0
    lv = math.exp(-ds) - math.exp(-dr)
    brk = 0.0
    if hs and cs[-1][4] > hs[-1][1] and cs[-2][4] <= hs[-1][1]:
        brk = 1.0
    if ls and cs[-1][4] < ls[-1][1] and cs[-2][4] >= ls[-1][1]:
        brk = -1.0
    f = {"lv": lv, "brk": brk}
    vote = clamp(lv * 0.9 + brk * 0.6)
    note = "قريب من دعم" if lv > 0.3 else "قريب من مقاومة" if lv < -0.3 else "بين المستويات"
    if brk:
        note = "كسر مقاومة" if brk > 0 else "كسر دعم"
    return f, vote, note


def bot_structure(c):
    hs, ls = swings(c.cs[30][-60:], 2)
    st = 0.0
    if len(hs) >= 2 and len(ls) >= 2:
        hh, hl = hs[-1][1] > hs[-2][1], ls[-1][1] > ls[-2][1]
        st = 1.0 if hh and hl else -1.0 if not hh and not hl else 0.0
    return {"st": st}, st * 0.8, "قمم وقيعان صاعدة" if st > 0 else "قمم وقيعان نازلة" if st < 0 else "هيكل متذبذب"


def bot_squeeze(c):
    x = [k[4] for k in c.cs[15][-120:]]
    if len(x) < 45:
        return {"sq": 0.0, "sqd": 0.0}, 0.0, "بيانات قليلة"
    widths = [std(x[i - 20:i]) for i in range(20, len(x) + 1, 2)]
    w = widths[-1]
    pct = sum(1 for v in widths if v <= w) / len(widths)
    sq = 1.0 - pct
    d = tanh(c.ret(15) / 2.0)
    f = {"sq": sq * 2 - 1, "sqd": sq * d}
    return f, clamp(sq * d * 1.5), "السوق مضغوط (انفجار قريب)" if sq > 0.7 else "تذبذب طبيعي"


def bot_ticks(c):
    with c.ser.lk:
        pp = list(c.ser.pp)[-121:]
    f = {}
    for n in (30, 120):
        seg = pp[-n - 1:]
        ups = sum(1 for a, b in zip(seg, seg[1:]) if b > a)
        dns = sum(1 for a, b in zip(seg, seg[1:]) if b < a)
        f["tk%d" % n] = (ups - dns) / max(ups + dns, 1)
    vote = clamp(f["tk30"] * 1.2 + f["tk120"] * 0.6)
    return f, vote, "التيكات تميل للشراء" if vote > 0.25 else "التيكات تميل للبيع" if vote < -0.25 else "التيكات متوازنة"


def bot_streak(c):
    s15, s60 = color_streak(c.cs[15][-12:]), color_streak(c.cs[60][-12:])
    f = {"sk15": clamp(s15 / 5.0), "sk60": clamp(s60 / 5.0)}
    vote = clamp((-s15 if abs(s15) >= 4 else s15 * 0.3) / 4.0)   # سلسلة طويلة = تعب، قصيرة = استمرار (والتعلّم يحدد)
    return f, vote, "%d شموع %s ورا بعض (15ث)" % (abs(s15), "خضراء" if s15 > 0 else "حمراء") if s15 else "ما فيه سلسلة"


def bot_heikin(c):
    h30, h60 = heikin_streak(c.cs[30][-40:]), heikin_streak(c.cs[60][-40:])
    f = {"ha30": clamp(h30 / 4.0), "ha60": clamp(h60 / 4.0)}
    vote = clamp(f["ha30"] * 0.6 + f["ha60"] * 0.6)
    return f, vote, "هيكن آشي أخضر" if vote > 0.2 else "هيكن آشي أحمر" if vote < -0.2 else "هيكن آشي متردد"


def bot_osc(c):
    cs = c.cs[15][-20:]
    if len(cs) >= 14:
        hi, lo = max(k[2] for k in cs[-14:]), min(k[3] for k in cs[-14:])
        k_ = (cs[-1][4] - lo) / (hi - lo) * 100 if hi > lo else 50
    else:
        k_ = 50
    cs6 = c.cs[60][-20:]
    if len(cs6) >= 20:
        tp = [(k[2] + k[3] + k[4]) / 3 for k in cs6]
        md = mean([abs(v - mean(tp)) for v in tp]) or 1e-9
        cci = (tp[-1] - mean(tp)) / (0.015 * md)
    else:
        cci = 0.0
    f = {"sto15": (k_ - 50) / 50.0, "cci60": clamp(cci / 200.0)}
    vote = clamp(-(f["sto15"] * 0.7 + f["cci60"] * 0.7)) if abs(k_ - 50) > 30 or abs(cci) > 100 else 0.0
    return f, vote, "تشبع شراء" if vote < -0.3 else "تشبع بيع" if vote > 0.3 else "مذبذبات بالوسط"


def rsi_series(x, n=14):
    """RSI (طريقة وايلدر) لكل نقطة."""
    out = [50.0] * len(x)
    if len(x) < n + 1:
        return out
    g = l = 0.0
    for i in range(1, n + 1):
        d = x[i] - x[i - 1]
        g += max(d, 0.0)
        l += max(-d, 0.0)
    g, l = g / n, l / n
    out[n] = 100.0 - 100.0 / (1 + g / l) if l else 100.0
    for i in range(n + 1, len(x)):
        d = x[i] - x[i - 1]
        g = (g * (n - 1) + max(d, 0.0)) / n
        l = (l * (n - 1) + max(-d, 0.0)) / n
        out[i] = 100.0 - 100.0 / (1 + g / l) if l else 100.0
    return out


def adx_of(cs, n=14):
    """ADX مع +DI و −DI: قوة الترند واتجاهه."""
    if len(cs) < 2 * n + 2:
        return 0.0, 0.0, 0.0
    tr, pdm, mdm = [], [], []
    for a, b in zip(cs, cs[1:]):
        up, dn = b[2] - a[2], a[3] - b[3]
        pdm.append(up if up > dn and up > 0 else 0.0)
        mdm.append(dn if dn > up and dn > 0 else 0.0)
        tr.append(max(b[2] - b[3], abs(b[2] - a[4]), abs(b[3] - a[4])))

    def wild(x):
        sm = sum(x[:n])
        out = [sm]
        for v in x[n:]:
            sm = sm - sm / n + v
            out.append(sm)
        return out
    dx, pdi, mdi = [], 0.0, 0.0
    for a_, p_, m_ in zip(wild(tr), wild(pdm), wild(mdm)):
        pdi = 100.0 * p_ / a_ if a_ else 0.0
        mdi = 100.0 * m_ / a_ if a_ else 0.0
        dx.append(100.0 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0.0)
    return mean(dx[-n:]), pdi, mdi


def bot_diverge(c):
    """الدايفرجنس: السعر يسوي قاع أدنى والـRSI قاع أعلى = البيع ضعف (والعكس بالقمم). من أقوى إشارات الانعكاس."""
    f, vote, notes = {}, 0.0, []
    for tf, w in ((15, 0.6), (60, 1.0)):
        cs = c.cs[tf][-50:]
        f["dv%d" % tf] = 0.0
        if len(cs) < 30:
            continue
        r = rsi_series([k[4] for k in cs])
        hs, ls = swings(cs, 2)
        v = 0.0
        if len(ls) >= 2:
            (i1, l1), (i2, l2) = ls[-2], ls[-1]
            if len(cs) - 1 - i2 <= 6 and l2 < l1 and r[i2] > r[i1] + 3:
                v = 1.0
                notes.append("إيجابي %s" % dur_short(tf))
        if len(hs) >= 2:
            (i1, h1), (i2, h2) = hs[-2], hs[-1]
            if len(cs) - 1 - i2 <= 6 and h2 > h1 and r[i2] < r[i1] - 3:
                v = 0.0 if v else -1.0
                if v:
                    notes.append("سلبي %s" % dur_short(tf))
        f["dv%d" % tf] = v
        vote += v * w
    vote = clamp(vote / 1.2)
    return f, vote, ("دايفرجنس " + "، ".join(notes)) if notes else "ما فيه دايفرجنس"


def bot_macd(c):
    """الماكد: الهستوجرام (زخم الترند) والتقاطع."""
    f, vote = {}, 0.0
    for tf, w in ((15, 0.7), (60, 1.0)):
        x = [k[4] for k in c.cs[tf][-80:]]
        if len(x) < 35:
            f["mh%d" % tf] = f["mx%d" % tf] = 0.0
            continue
        m = [a - b for a, b in zip(ema_series(x, 12), ema_series(x, 26))]
        h = [a - b for a, b in zip(m, ema_series(m, 9))]
        a = atr_of(c.cs[tf])
        hv = tanh(h[-1] / a * 4)
        cross = 1.0 if h[-2] <= 0 < h[-1] else -1.0 if h[-2] >= 0 > h[-1] else 0.0
        f["mh%d" % tf], f["mx%d" % tf] = hv, cross
        vote += (hv * 0.6 + cross * 0.5) * w
    vote = clamp(vote / 1.5)
    cr = f.get("mx60") or f.get("mx15")
    note = ("تقاطع %s" % ("شرائي" if cr > 0 else "بيعي")) if cr else ("زخم صاعد" if vote > 0.25 else "زخم نازل" if vote < -0.25 else "الماكد محايد")
    return f, vote, note


def bot_boll(c):
    """بولينجر: رجوع من برا الباند = انعكاس، والمشي على الباند = ترند قوي."""
    cs = c.cs[15][-60:]
    if len(cs) < 26:
        return {"bb15": 0.0, "bbw": 0.0, "bbr": 0.0}, 0.0, "بيانات قليلة"
    x = [k[4] for k in cs]

    def band(i):
        seg = x[i - 19:i + 1]
        return mean(seg), std(seg)
    m, sd = band(len(x) - 1)
    mp, sdp = band(len(x) - 2)
    if sd <= 0:
        return {"bb15": 0.0, "bbw": 0.0, "bbr": 0.0}, 0.0, "السوق واقف"
    pb = clamp((x[-1] - m) / (2 * sd), -1.5, 1.5)
    rev = -1.0 if x[-2] > mp + 2 * sdp and x[-1] < m + 2 * sd else 1.0 if x[-2] < mp - 2 * sdp and x[-1] > m - 2 * sd else 0.0
    up3 = all(x[-k] > band(len(x) - k)[0] + 1.6 * band(len(x) - k)[1] for k in (1, 2, 3))
    dn3 = all(x[-k] < band(len(x) - k)[0] - 1.6 * band(len(x) - k)[1] for k in (1, 2, 3))
    walk = 1.0 if up3 else -1.0 if dn3 else 0.0
    widths = [band(i)[1] for i in range(19, len(x))]
    bbw = sum(1 for v in widths if v <= sd) / float(len(widths)) * 2 - 1
    f = {"bb15": pb, "bbw": bbw, "bbr": rev}
    vote = clamp(rev * 0.8 + walk * 0.5 - (0.3 * pb if not walk else 0.0))
    note = "رجع من برا الباند %s" % ("العلوي (بيع)" if rev < 0 else "السفلي (شراء)") if rev else \
        "يمشي على الباند %s (ترند قوي)" % ("العلوي" if walk > 0 else "السفلي") if walk else \
        "قريب من الباند العلوي" if pb > 0.8 else "قريب من الباند السفلي" if pb < -0.8 else "داخل الباندات"
    return f, vote, note


def bot_adx(c):
    """قوة الترند (ADX): يقول هل فيه ترند يستاهل نمشي معه، ومين مسيطر (+DI أو −DI)."""
    cs = c.cs[60][-60:] if len(c.cs[60]) >= 32 else c.cs[15][-80:]
    adx, pdi, mdi = adx_of(cs)
    d = (pdi - mdi) / (pdi + mdi) if pdi + mdi else 0.0
    st = min(adx / 40.0, 1.0)
    f = {"adx": st * 2 - 1, "dip": d * st}
    vote = clamp(d * st * 1.3) if adx > 20 else 0.0
    note = ("ترند قوي (ADX %d) لصالح %s" % (adx, "المشترين" if d > 0 else "البايعين")) if adx > 25 else \
        "ترند ضعيف (ADX %d) — السوق متذبذب" % adx
    return f, vote, note


def bot_fib(c):
    """فيبوناتشي: لو فيه موجة واضحة والسعر صحّح لمنطقة 38-65% ورجع يتحرك مع الموجة = فرصة استكمال."""
    cs = c.cs[60][-60:] if len(c.cs[60]) >= 20 else c.cs[15][-80:]
    hs, ls = swings(cs, 2)
    if not hs or not ls:
        return {"fib": 0.0}, 0.0, "ما فيه موجة واضحة"
    (ih, h), (il, l) = hs[-1], ls[-1]
    rng, a, p = h - l, atr_of(cs), c.p
    v, note = 0.0, "ما فيه موجة واضحة"
    if rng >= 2.5 * a:
        last_up = cs[-1][4] > cs[-1][1]
        if il < ih:                    # موجة صاعدة ← تصحيح نازل
            r = (h - p) / rng
            note = "تصحيح %d%% من موجة صاعدة" % round(100 * r)
            if 0.382 <= r <= 0.65 and last_up:
                v, note = 1.0, "ارتداد من منطقة فيبوناتشي (%d%%) بموجة صاعدة" % round(100 * r)
            elif r > 0.786:
                v = -0.4
        else:                          # موجة نازلة ← تصحيح صاعد
            r = (p - l) / rng
            note = "تصحيح %d%% من موجة نازلة" % round(100 * r)
            if 0.382 <= r <= 0.65 and not last_up:
                v, note = -1.0, "ارتداد من منطقة فيبوناتشي (%d%%) بموجة نازلة" % round(100 * r)
            elif r > 0.786:
                v = 0.4
    return {"fib": v}, v * 0.8, note


def shape_vec(c):
    x = [k[4] for k in c.cs[5][-13:]]
    if len(x) < 13:
        return None
    return tuple(round(clamp((b - a) / c.vol5, -4, 4), 3) for a, b in zip(x, x[1:]))


BOT_FN = {"candles": bot_candles, "trend": bot_trend, "revert": bot_revert, "momentum": bot_momentum,
          "levels": bot_levels, "structure": bot_structure, "squeeze": bot_squeeze, "ticks": bot_ticks,
          "streak": bot_streak, "heikin": bot_heikin, "osc": bot_osc, "pressure": bot_pressure, "mtf": bot_mtf,
          "diverge": bot_diverge, "macd": bot_macd, "boll": bot_boll, "adx": bot_adx, "fib": bot_fib}


def efficiency(x):
    if len(x) < 3:
        return 0.0
    path = sum(abs(b - a) for a, b in zip(x, x[1:]))
    return abs(x[-1] - x[0]) / path if path else 0.0


def analyze(ser, now):
    """يشغّل كل البوتات على سوق واحد ← ميزات + آراء + شرح. None لو البيانات ما تكفي."""
    c = Ctx(ser, now)
    if not c.ok:
        return None
    feats, votes, notes = {}, {}, {}
    for b, fn in BOT_FN.items():
        f, v, n = fn(c)
        feats.update(f)
        votes[b], notes[b] = v, n
    er = efficiency([k[4] for k in c.cs[15][-20:]])
    feats["er"] = er * 2 - 1
    feats["rev_chop"] = -feats["z15"] * (1 - er)        # الارتداد يشتغل بالسوق المتذبذب
    feats["mom_trend"] = feats["m30"] * er              # والزخم بالسوق الماشي
    ph = (now % 60) / 60.0 * 2 * math.pi
    feats["ph_s"], feats["ph_c"] = math.sin(ph), math.cos(ph)
    r = cread(c)
    return {"feats": feats, "votes": votes, "notes": notes, "patterns": c.patterns, "shape": shape_vec(c),
            "price": c.p, "t": now, "er": er, "vol5": c.vol5, "story": r["story"], "cverdict": r["verdict"], "cscore": r["score"]}


# ============ نظام الاستنتاج والتعليم ============
def sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-min(z, 40)))
    e = math.exp(max(z, -40))
    return e / (1.0 + e)


class FTRL:
    """انحدار لوجستي يتعلم أونلاين (FTRL-Proximal): كل عينة تعدّل الأوزان شوي، ويتأقلم لو السوق تغيّر."""

    def __init__(s, alpha=0.05, beta=1.0, l1=0.05, l2=1.0):
        s.a, s.b, s.l1, s.l2 = alpha, beta, l1, l2
        s.z, s.n, s.seen = {}, {}, 0

    def w(s, k):
        z = s.z.get(k, 0.0)
        if abs(z) <= s.l1:
            return 0.0
        return -(z - math.copysign(s.l1, z)) / ((s.b + math.sqrt(s.n.get(k, 0.0))) / s.a + s.l2)

    def predict(s, x):
        return sigmoid(s.w("_b") + sum(s.w(k) * v for k, v in x.items() if v))

    def update(s, x, y, weight=1.0):
        p = s.predict(x)
        g0 = (p - y) * weight
        for k, v in list(x.items()) + [("_b", 1.0)]:
            if not v:
                continue
            g = g0 * v
            n = s.n.get(k, 0.0)
            sg = (math.sqrt(n + g * g) - math.sqrt(n)) / s.a
            s.z[k] = s.z.get(k, 0.0) + g - sg * s.w(k)
            s.n[k] = n + g * g
        s.seen += 1
        return p

    def weights(s):
        return {k: s.w(k) for k in s.z}

    def dump(s):
        return {"z": s.z, "n": s.n, "seen": s.seen}

    def load(s, d):
        s.z, s.n, s.seen = dict(d.get("z", {})), dict(d.get("n", {})), int(d.get("seen", 0))


CONF_BINS = (0.0, 0.01, 0.02, 0.03, 0.045, 0.06, 0.08, 0.10, 0.13, 0.17, 0.22)   # بُعد التوقع عن 50%


def conf_bin(p):
    d = abs(p - 0.5)
    i = 0
    for k, lim in enumerate(CONF_BINS):
        if d >= lim:
            i = k
    return i


def regime_of(an):
    """نوع السوق: T = ترند ماشي، R = متذبذب. كل محلل له دقة مختلفة بكل نوع."""
    return "T" if an.get("er", 0.0) > 0.35 else "R"


EXP_KEYS = [b for b, _ in BOTS if b != "memory"]


def exp_vec(an, d):
    """الموقف كأرقام من زاوية القرار: كل محلل قد إيش مع اتجاه القرار (+) أو ضده (−)."""
    sg = 1.0 if d == "BUY" else -1.0
    v = an["votes"]
    return tuple([round(v.get(b, 0.0) * sg, 3) for b in EXP_KEYS] +
                 [round(an.get("cscore", 0.0) * sg, 3), round(an.get("er", 0.5) * 2 - 1, 3)])


class Brain:
    """العقل: نموذج لكل مدة صفقة + معايرة + نسبة نجاح كل بوت وكل نمط شموع + ذاكرة الأنماط."""
    DECAY = 0.9995

    def __init__(s):
        s.lk = threading.RLock()
        s.models = {h: FTRL() for h in HORIZONS}
        s.cal = {h: [[0.0, 0.0] for _ in CONF_BINS] for h in HORIZONS}        # [صح، عدد] لكل درجة ثقة
        s.ev = {h: {"n": 0, "w": 0, "pre_n": 0, "pre_w": 0} for h in HORIZONS}
        s.recent = {h: deque(maxlen=400) for h in HORIZONS}
        s.bot = {b: {h: [0.0, 0.0] for h in HORIZONS} for b in BOT_IDS}
        s.bot_reg = {b: {h: {"T": [0.0, 0.0], "R": [0.0, 0.0]} for h in HORIZONS} for b in BOT_IDS}   # حسب نوع السوق
        s.exp = {h: deque(maxlen=800) for h in HORIZONS}   # دفتر الخبرة: [موقف، صح/غلط] لكل قرار
        s.exp_last = {}
        s.pat = {}                       # "نمط|إطار|مدة" -> [صح، عدد]
        s.mem = deque(maxlen=5000)       # [شكل الحركة، {مدة: ±1}]
        s.trades = {h: [0, 0] for h in HORIZONS}   # صفقات حقيقية [ربح، عدد]
        s.samples = 0
        s.pre_samples = 0

    # ----- ميزات خاصة بكل مدة (تعتمد على اللي تعلّمه) -----
    def bot_stats(s, b, h, reg=None):
        """[صح، عدد] للمحلل بهالمدة — وبنوع السوق الحالي (ترند/تذبذب) لو عنده خبرة كافية فيه."""
        if reg:
            st = s.bot_reg.get(b, {}).get(h, {}).get(reg)
            if st and st[1] >= 80:
                return st
        return s.bot.get(b, {}).get(h, [0.0, 0.0])

    def bot_edge(s, b, h, reg=None):
        w, n = s.bot_stats(b, h, reg)
        return (w - n / 2.0) / (n + 60.0) * 2.0   # ميزة البوت (−1..1) مع تحفّظ لو العينة صغيرة

    # ----- دفتر الخبرة: يحفظ كل قرار صح ولا غلط، ويرجع له بالمواقف المشابهة -----
    def exp_add(s, an, d, h, win):
        with s.lk:
            s.exp[h].append((exp_vec(an, d), 1 if win else 0))

    def exp_check(s, an, d, h, k=20):
        """بالمواقف اللي تشبه هذا الموقف (نفس آراء المحللين تقريبًا) — كم مرة كان القرار صح؟ يرجّع (نسبة، عدد)."""
        with s.lk:
            bank = list(s.exp.get(h, ()))
        if len(bank) < 40:
            return None, 0
        v = exp_vec(an, d)
        ds = sorted((sum((a - b) * (a - b) for a, b in zip(v, vec)), w) for vec, w in bank)[:k]
        return sum(w for _, w in ds) / float(len(ds)), len(ds)

    def pat_edge(s, k, tf, h):
        w, n = s.pat.get("%s|%d|%d" % (k, tf, h), (0.0, 0.0))
        return (w - n / 2.0) / (n + 30.0) * 2.0

    def mem_votes(s, an, k=25):
        """ذاكرة الأنماط: يدوّر أقرب 25 حركة شبه الحركة الحين بالماضي، ووش صار بعدها لكل مدة."""
        if "_mem" in an:
            return an["_mem"]
        shape, res = an.get("shape"), {}
        if shape:
            with s.lk:
                bank = list(s.mem)[-2000:]
            ds = []
            for vec, out in bank:
                if out:
                    d = 0.0
                    for a, b in zip(vec, shape):
                        d += (a - b) * (a - b)
                    ds.append((d, out))
            ds.sort(key=lambda z: z[0])
            for h in HORIZONS:
                top = [o[h] for _, o in ds if h in o][:k] if len(ds) >= 60 else []
                res[h] = mean(top) if len(top) >= 10 else 0.0
        an["_mem"] = res
        return res

    def enrich(s, an):
        """يضيف رأي بوت الذاكرة (يحتاج اللي تعلّمه العقل)."""
        if "memory" not in an["votes"]:
            mv = s.mem_votes(an)
            v = clamp(mean([mv.get(h, 0.0) for h in (30, 60, 120)]) * 1.5) if mv else 0.0
            an["votes"]["memory"] = v
            an["notes"]["memory"] = ("حركات شبهها بالماضي غالبًا %s" % ("طلعت" if v > 0 else "نزلت")) if abs(v) > 0.2 else "الماضي ما يرجّح اتجاه"
        return an

    def x_for(s, an, h):
        s.enrich(an)
        x = dict(an["feats"])
        reg = regime_of(an)
        x["council"] = clamp(sum(an["votes"][b] * s.bot_edge(b, h, reg) for b in an["votes"]) * 3.0)
        x["cl"] = clamp(sum(d * s.pat_edge(k, tf, h) for k, tf, d in an["patterns"]) * 2.0)
        x["mem"] = s.mem_votes(an).get(h, 0.0)
        return x

    def calibrated(s, h, p):
        """الثقة الحقيقية = نسبة صدقه الفعلية لما كان واثق بنفس الدرجة (مو رقم النموذج الخام)."""
        w, n = s.cal[h][conf_bin(p)]
        raw = max(p, 1 - p)
        k = 40.0
        return (w + min(raw, 0.5 + (raw - 0.5) * 0.5) * k) / (n + k), n

    def qualified(s, h):
        return s.ev[h]["n"] >= MIN_EVAL and not s.blocked(h)

    def blocked(s, h):
        w, n = s.trades[h]
        if n < 30:
            return False
        lo_loss = wilson_lo(n - w, n)            # أقل نسبة خسارة محتملة
        return 1 - lo_loss < 1.0 / (1.0 + (PAYOUT_REF[0] or 0.85))   # حتى أفضل تقدير للفوز تحت نقطة التعادل

    def predict(s, an, payout):
        """لكل مدة: احتمال الصعود، الاتجاه، الثقة المعايرة، القيمة المتوقعة. ويرجّع أفضل مدة."""
        out = {}
        with s.lk:
            for h in HORIZONS:
                x = s.x_for(an, h)
                p = s.models[h].predict(x)
                conf, nb = s.calibrated(h, p)
                d = "BUY" if p >= 0.5 else "SELL"
                ev = conf * payout - (1 - conf) if payout else -1
                out[h] = {"p": p, "dir": d, "conf": conf, "bin_n": nb, "ev": ev, "ok": s.qualified(h), "x": x}
        cands = [(v["ev"], h) for h, v in out.items() if v["ok"] and v["conf"] >= MIN_CONF and v["ev"] > 0 and v["bin_n"] >= 25]
        best = max(cands)[1] if cands else None
        return out, best

    # ----- التعلّم -----
    def learn(s, an, xs, preds, h, up, evaluate=True, source="live"):
        """up = هل طلع السعر بعد h ثانية. source: live (بوكت لحظي) / po (تاريخ بوكت) / pre (تاريخ أسواق عالمية)."""
        y = 1.0 if up else 0.0
        sgn = 1 if up else -1
        dec = s.DECAY
        with s.lk:
            p = preds.get(h)
            if p is None:
                p = s.models[h].predict(xs[h])
            if evaluate:
                right = (p >= 0.5) == up
                if source == "pre":
                    s.ev[h]["pre_n"] += 1
                    s.ev[h]["pre_w"] += right
                else:
                    s.ev[h]["n"] += 1
                    s.ev[h]["w"] += right
                    s.recent[h].append(1 if right else 0)
                    cb = s.cal[h][conf_bin(p)]
                    cb[0], cb[1] = cb[0] * dec + right, cb[1] * dec + 1
            s.models[h].update(xs[h], y, 0.5 if source == "pre" else 1.0)
            reg = regime_of(an)
            for b, v in an["votes"].items():
                if abs(v) >= 0.2 and b in s.bot:
                    st = s.bot[b][h]
                    st[0], st[1] = st[0] * dec + ((v > 0) == up), st[1] * dec + 1
                    sr = s.bot_reg[b][h][reg]
                    sr[0], sr[1] = sr[0] * dec + ((v > 0) == up), sr[1] * dec + 1
            for k, tf, d in an["patterns"]:
                key = "%s|%d|%d" % (k, tf, h)
                st = s.pat.setdefault(key, [0.0, 0.0])
                st[0], st[1] = st[0] * dec + ((d > 0) == up), st[1] * dec + 1
            if an.get("mem_ref") is not None:
                an["mem_ref"][1][h] = sgn

    def remember(s, an):
        if an.get("shape"):
            ref = [an["shape"], {}]
            with s.lk:
                s.mem.append(ref)
            an["mem_ref"] = ref

    def trade_result(s, h, win):
        with s.lk:
            t = s.trades.setdefault(h, [0, 0])
            t[0] += 1 if win else 0
            t[1] += 1

    # ----- عرض -----
    def summary(s):
        with s.lk:
            hz = []
            for h in HORIZONS:
                e = s.ev[h]
                rec = list(s.recent[h])
                hz.append({"h": h, "n": e["n"], "acc": round(100.0 * e["w"] / e["n"], 1) if e["n"] else None,
                           "recent": round(100.0 * sum(rec) / len(rec), 1) if len(rec) >= 30 else None,
                           "pre_n": e["pre_n"], "pre_acc": round(100.0 * e["pre_w"] / e["pre_n"], 1) if e["pre_n"] else None,
                           "ready": s.qualified(h), "blocked": s.blocked(h), "need": max(0, MIN_EVAL - e["n"]),
                           "trades": s.trades.get(h, [0, 0])})
            bots = []
            for b in BOT_IDS:
                best = max(HORIZONS, key=lambda h: abs(s.bot[b][h][0] / s.bot[b][h][1] - 0.5) if s.bot[b][h][1] >= 30 else -1)
                w, n = s.bot[b][best]
                tot = sum(s.bot[b][h][1] for h in HORIZONS)
                wts = [abs(s.bot_edge(b, h)) for h in HORIZONS]
                bots.append({"id": b, "name": BOT_AR[b], "n": int(tot), "best_h": best,
                             "acc": round(100.0 * w / n, 1) if n >= 30 else None, "weight": round(100 * max(wts), 1)})
            pats = []
            for key, (w, n) in s.pat.items():
                if n >= 40:
                    k, tf, h = key.split("|")
                    pats.append({"k": pat_name(k), "tf": int(tf), "h": int(h), "acc": round(100.0 * w / n, 1), "n": int(n)})
            pats.sort(key=lambda z: -z["acc"])
            return {"horizons": hz, "bots": bots, "patterns": pats[:12], "mem": len(s.mem), "samples": s.samples,
                    "pre_samples": s.pre_samples}

    def dump(s):
        with s.lk:
            return {"v": 2, "models": {str(h): m.dump() for h, m in s.models.items()},
                    "cal": {str(h): v for h, v in s.cal.items()}, "ev": {str(h): v for h, v in s.ev.items()},
                    "bot": {b: {str(h): v for h, v in d.items()} for b, d in s.bot.items()}, "pat": s.pat,
                    "mem": [[list(v), {str(h): o for h, o in out.items()}] for v, out in list(s.mem) if out],
                    "trades": {str(h): v for h, v in s.trades.items()}, "samples": s.samples, "pre_samples": s.pre_samples,
                    "bot_reg": {b: {str(h): v for h, v in d.items()} for b, d in s.bot_reg.items()},
                    "exp": {str(h): [[list(v), w] for v, w in q] for h, q in s.exp.items()}}

    def load(s, d):
        if not d or d.get("v") != 2:
            return
        with s.lk:
            for h in HORIZONS:
                k = str(h)
                if k in d.get("models", {}):
                    s.models[h].load(d["models"][k])
                if k in d.get("cal", {}) and len(d["cal"][k]) == len(CONF_BINS):   # تغيّر عدد الدرجات = تبدأ من جديد
                    s.cal[h] = [list(map(float, v)) for v in d["cal"][k]]
                if k in d.get("ev", {}):
                    s.ev[h].update(d["ev"][k])
                if k in d.get("trades", {}):
                    s.trades[h] = list(d["trades"][k])
            for b, dd in d.get("bot", {}).items():
                if b in s.bot:
                    for k, v in dd.items():
                        if int(k) in s.bot[b]:
                            s.bot[b][int(k)] = list(map(float, v))
            s.pat = {k: list(map(float, v)) for k, v in d.get("pat", {}).items()}
            for b, dd in (d.get("bot_reg") or {}).items():
                if b in s.bot_reg:
                    for k, v in dd.items():
                        if int(k) in s.bot_reg[b] and isinstance(v, dict):
                            for rg in ("T", "R"):
                                if rg in v:
                                    s.bot_reg[b][int(k)][rg] = list(map(float, v[rg]))
            for k, q in (d.get("exp") or {}).items():
                if int(k) in s.exp:
                    for v, w in q[-800:]:
                        if len(v) == len(EXP_KEYS) + 2:
                            s.exp[int(k)].append((tuple(v), int(w)))
            for vec, out in d.get("mem", [])[-5000:]:
                s.mem.append([tuple(vec), {int(h): o for h, o in out.items()}])
            s.samples, s.pre_samples = int(d.get("samples", 0)), int(d.get("pre_samples", 0))


def deliberate(brain, an, d, h):
    """الحكم (المحلل الأخير) — يفكّر بأربع خطوات قبل ما يقرر:
    1) الاتفاق: يوزن كل محلل بصدقه بهالمدة وبنوع السوق الحالي (ترند/تذبذب)، واللي طلع عكسي يقلب رأيه.
    2) احتمال الأدلة: يجمع الأدلة بطريقة بايز (لوغاريتم نسبة الصح للغلط لكل محلل) ← احتمال إن الاتجاه صح.
    3) الشموع: لو تعاكس بقوة، ما يدخل.
    4) دفتر الخبرة: بالمواقف اللي تشبه هذا بالضبط، كم مرة كان القرار صح؟ لو غلط أكثر، ما يدخل."""
    sgn = 1 if d == "BUY" else -1
    reg = regime_of(an)
    sup = opp = logit = 0.0
    pro, con = [], []
    with brain.lk:
        for b, v in an["votes"].items():
            if abs(v) < 0.2:
                continue
            w_, n_ = brain.bot_stats(b, h, reg)
            if n_ >= 40:
                acc = (w_ + 30.0) / (n_ + 60.0)
                logit += (1 if v * sgn > 0 else -1) * min(1.0, abs(v)) * math.log(acc / (1 - acc))
            e = brain.bot_edge(b, h, reg)
            if abs(e) < 0.01:
                continue
            eff = v if e >= 0 else -v
            w = abs(e) * abs(v)
            if eff * sgn > 0:
                sup += w
                pro.append((w, b))
            else:
                opp += w
                con.append((w, b))
    tot = sup + opp
    agree = sup / tot if tot > 1e-9 else None
    p_ev = sigmoid(logit) if logit else None
    xr, xn = brain.exp_check(an, d, h)
    cs = an.get("cscore", 0.0) * sgn
    regime = "ترند ماشي" if reg == "T" else "سوق متذبذب"
    ok, why = True, ""
    if agree is not None and agree < MIN_AGREE:
        ok, why = False, "المحللين الموثوقين مختلفين (اتفاق %d%%)" % round(100 * agree)
    elif p_ev is not None and p_ev < 0.47:
        ok, why = False, "الأدلة مجتمعة ما ترجّح الاتجاه (%d%%)" % round(100 * p_ev)
    elif cs < -0.6:
        ok, why = False, "الشموع تعاكس الاتجاه بقوة"
    elif xr is not None and xn >= 15 and xr < MIN_EXP:
        ok, why = False, "بمواقف تشبه هذا بالضبط، القرار كان غلط %d%% من المرات" % round(100 * (1 - xr))
    pro.sort(reverse=True)
    con.sort(reverse=True)
    txt = ["نوع السوق: %s — أوزان المحللين محسوبة على هالنوع." % regime]
    if agree is not None:
        txt.append("اتفاق المحللين الموثوقين: %d%%." % round(100 * agree))
    if p_ev is not None:
        txt.append("احتمال الأدلة مجتمعة إن %s صح: %d%%." % ("الشراء" if sgn > 0 else "البيع", round(100 * p_ev)))
    if pro:
        txt.append("مع %s: %s." % ("الشراء" if sgn > 0 else "البيع", "، ".join(BOT_AR[b].split(" ", 1)[1] for _, b in pro[:3])))
    if con:
        txt.append("ضد: %s." % "، ".join(BOT_AR[b].split(" ", 1)[1] for _, b in con[:2]))
    if xr is not None:
        txt.append("📓 دفتر الخبرة: بأقرب %d موقف مشابه، القرار كان صح %d%%." % (xn, round(100 * xr)))
    txt.append(("✅ القرار: ندخل." if ok else "⏸ القرار: ننتظر — " + why))
    return {"ok": ok, "agree": agree, "p_ev": p_ev, "exp": xr, "why": why, "regime": regime, "text": txt,
            "pro": [b for _, b in pro[:4]], "con": [b for _, b in con[:4]]}


class EntryTimer:
    """توقيت الدخول: لكل إشارة مؤكدة يجرّب «على الورق» 3 طرق دخول ويشوف أيها يربح أكثر لكل مدة:
    • فوري: يدخل الحين.
    • ارتداد: ينتظر لين 12 ثانية إن السعر يرجع شوي عكس الإشارة (سعر دخول أحسن)، وإلا يدخل.
    • شمعة: يدخل مع بداية شمعة 15ث الجاية.
    وبعد 40 تجربة لكل طريقة، التداول التلقائي يستخدم الأفضل (لو فرقها واضح) — يعني هو يحدد الوقت المناسب بنفسه."""
    MODES = ("now", "pullback", "candle")
    MODE_AR = {"now": "فوري", "pullback": "انتظار ارتداد", "candle": "بداية شمعة جديدة"}
    WAIT = 12.0

    def __init__(s):
        s.stats = {m: {h: [0, 0] for h in HORIZONS} for m in s.MODES}
        s.shadow = {}
        s.lk = threading.RLock()

    @staticmethod
    def trigger(mode, d, p0, vol, t0, now, p):
        """هل جات لحظة الدخول لهذي الطريقة؟"""
        if mode == "now":
            return True
        if mode == "pullback":
            back = (p <= p0 - 0.35 * vol) if d == "BUY" else (p >= p0 + 0.35 * vol)
            return back or now - t0 >= s_wait()
        if mode == "candle":
            return int(now) // 15 > int(t0) // 15 or now - t0 >= 15
        return True

    def observe(s, sym, d, h, p0, vol, now):
        with s.lk:
            if sym in s.shadow:
                return
            s.shadow[sym] = {"d": d, "h": h, "p0": p0, "vol": vol or 1e-9, "t0": now, "ent": {}}

    def update(s, ser_of, now):
        with s.lk:
            for sym, sh in list(s.shadow.items()):
                ser = ser_of(sym)
                t, p = ser.last()
                if p is None:
                    continue
                for m in s.MODES:
                    if m not in sh["ent"] and s.trigger(m, sh["d"], sh["p0"], sh["vol"], sh["t0"], now, p):
                        sh["ent"][m] = (now, p)
                if len(sh["ent"]) < len(s.MODES) or t < max(e[0] for e in sh["ent"].values()) + sh["h"]:
                    if now - sh["t0"] > sh["h"] + 120:
                        s.shadow.pop(sym, None)
                    continue
                for m, (te, pe) in sh["ent"].items():
                    p1 = ser.price_at(te + sh["h"])
                    if p1 is None or p1 == pe:
                        continue
                    st = s.stats[m].setdefault(sh["h"], [0, 0])
                    st[0] += (p1 > pe) == (sh["d"] == "BUY")
                    st[1] += 1
                s.shadow.pop(sym, None)

    def best_mode(s, h):
        with s.lk:
            base = s.stats["now"].get(h, [0, 0])
            if base[1] < 40:
                return "now"
            r0 = base[0] / float(base[1])
            best, br = "now", r0
            for m in ("pullback", "candle"):
                w, n = s.stats[m].get(h, [0, 0])
                if n >= 40 and w / float(n) > br + 0.02:
                    best, br = m, w / float(n)
            return best

    def summary(s):
        with s.lk:
            out = []
            for h in HORIZONS:
                row = {"h": h, "best": s.MODE_AR[s.best_mode(h)]}
                for m in s.MODES:
                    w, n = s.stats[m].get(h, [0, 0])
                    row[m] = {"n": n, "rate": round(100.0 * w / n, 1) if n else None}
                out.append(row)
            return out

    def dump(s):
        with s.lk:
            return {m: {str(h): v for h, v in d.items()} for m, d in s.stats.items()}

    def load(s, d):
        with s.lk:
            for m, dd in (d or {}).items():
                if m in s.stats:
                    for h, v in dd.items():
                        if int(h) in s.stats[m]:
                            s.stats[m][int(h)] = [int(v[0]), int(v[1])]


def s_wait():
    return EntryTimer.WAIT


TIMER = EntryTimer()
PAYOUT_REF = [0.85]
BRAIN = Brain()


class Learner:
    """يأخذ عينة من كل سوق كل 5 ثواني، ويحفظ توقّعه، وبعد ما تنتهي كل مدة يشوف وش صار ويتعلّم.
    كذا البوت يتعلم من آلاف المواقف بالساعة بدون ما يخاطر بأي صفقة."""
    STEP = 5

    def __init__(s, brain, source="live"):
        s.brain, s.source = brain, source
        s.pending = deque()
        s.last_s, s.last_eval = {}, {}

    def sample(s, sym, ser, t, payout=None):
        an = analyze(ser, t)
        if an is None:
            return None
        xs, preds = {}, {}
        with s.brain.lk:
            for h in HORIZONS:
                xs[h] = s.brain.x_for(an, h)
                preds[h] = s.brain.models[h].predict(xs[h])
        s.brain.remember(an)
        dec = None
        if s.source != "pre":            # قرار «لو كنت بتدخل الحين» ← ينحفظ بدفتر الخبرة بعد ما تبان النتيجة
            pr, best = s.brain.predict(an, payout or PAYOUT_REF[0])
            if best is not None and t - s.brain.exp_last.get((sym, best), -1e18) >= best:
                s.brain.exp_last[(sym, best)] = t
                dec = (pr[best]["dir"], best)
        s.pending.append({"sym": sym, "t": t, "p0": an["price"], "an": an, "xs": xs, "preds": preds, "done": set(), "dec": dec})
        return an

    def resolve(s, ser_of, now):
        keep = deque()
        while s.pending:
            smp = s.pending.popleft()
            ser = ser_of(smp["sym"])
            t_last = ser.last()[0] if ser else None
            for h in HORIZONS:
                if h in smp["done"] or t_last is None or t_last < smp["t"] + h:
                    continue
                smp["done"].add(h)
                p1 = ser.price_at(smp["t"] + h)
                if p1 is None or p1 == smp["p0"]:
                    continue   # تعادل = ما يتعلم منه (بوكت ترجع المبلغ)
                key = (smp["sym"], h)
                ev = smp["t"] - s.last_eval.get(key, -1e18) >= max(self_stride(h), s.STEP)
                if ev:
                    s.last_eval[key] = smp["t"]
                s.brain.learn(smp["an"], smp["xs"], smp["preds"], h, p1 > smp["p0"], evaluate=ev, source=s.source)
                dec = smp.get("dec")
                if dec and dec[1] == h:
                    s.brain.exp_add(smp["an"], dec[0], h, (p1 > smp["p0"]) == (dec[0] == "BUY"))
            if len(smp["done"]) < len(HORIZONS) and now - smp["t"] < max(HORIZONS) + 120:
                keep.append(smp)
            elif s.source == "pre":
                s.brain.pre_samples += 1
            else:
                s.brain.samples += 1
        s.pending = keep


def self_stride(h):
    """التقييم كل ثلث مدة (العينات المتداخلة ما تنحسب أكثر من مرة) — عشان النسبة اللي تشوفها صادقة."""
    return h / 3.0


def replay_series(ticks, sym, brain, source="po", stride=10, log=None, stop=None):
    """يتعلم من تاريخ (تيكات مرتبة) كأنه يعيشه لحظة بلحظة: يتوقع، وبعدين يشوف النتيجة."""
    if len(ticks) < 200:
        return 0
    ser = Series()
    lr = Learner(brain, source)
    nxt = ticks[0][0] + 900
    n = 0
    t_log = time.time()
    for t, p in ticks:
        ser.add(t, p)
        if t >= nxt:
            nxt = t + stride
            if lr.sample(sym, ser, t):
                n += 1
            lr.resolve(lambda _s: ser, t)
            if log and time.time() - t_log > 5:
                t_log = time.time()
                log(n)
            if stop is not None and stop():
                break
    lr.resolve(lambda _s: ser, ticks[-1][0] + 10 ** 6)
    return n


# ============ قاعدة البيانات ============
_DB = [None]
_DBLK = threading.RLock()


def db():
    if _DB[0] is None:
        c = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
        c.execute("""CREATE TABLE IF NOT EXISTS trades (id TEXT PRIMARY KEY, t REAL, sym TEXT, asset TEXT, sig TEXT, amount REAL,
                     dur INTEGER, conf REAL, kind TEXT, status TEXT, result TEXT, profit REAL, open REAL, close REAL, msg TEXT, why TEXT)""")
        c.commit()
        _DB[0] = c
    return _DB[0]


def db_exec(sql, args=()):
    with _DBLK:
        cur = db().execute(sql, args)
        db().commit()
        return cur


def db_rows(sql, args=()):
    with _DBLK:
        return db().execute(sql, args).fetchall()


def kv_get(k):
    r = db_rows("SELECT v FROM kv WHERE k=?", (k,))
    return json.loads(r[0][0]) if r else None


def kv_set(k, v):
    db_exec("INSERT OR REPLACE INTO kv (k, v) VALUES (?,?)", (k, json.dumps(v)))


def brain_save():
    try:
        kv_set("brain", BRAIN.dump())
        kv_set("timer", TIMER.dump())
    except Exception as e:
        print("تعذّر حفظ التعلّم:", e)


def brain_load():
    try:
        BRAIN.load(kv_get("brain"))
        TIMER.load(kv_get("timer"))
    except Exception as e:
        print("تعذّر تحميل التعلّم:", e)


# ============ أرشيف شموع بوكت (يتعلم من شارتات بوكت القديمة والجديدة) ============
# كل سعر يشوفه البوت من بوكت (لحظي + تاريخ + تاريخ عميق) ينحفظ هنا كشموع 5 ثواني.
# مع الأيام يصير عندك أرشيف شارتات OTC من بوكت نفسها، والبوت يتعلم منه ويختبر نفسه عليه.
ARCHIVE_SAVED = {}   # سوق -> آخر شمعة انحفظت


def _bars_table():
    db_exec("""CREATE TABLE IF NOT EXISTS bars (sym TEXT, per INTEGER, t INTEGER, o REAL, h REAL, l REAL, c REAL, src TEXT,
               PRIMARY KEY (sym, per, t))""")


def archive_bars(sym, rows, src="po", per=5):
    """rows = [[وقت، فتح، أعلى، أدنى، إغلاق]]."""
    if not rows:
        return 0
    _bars_table()
    with _DBLK:
        db().executemany("INSERT OR IGNORE INTO bars (sym, per, t, o, h, l, c, src) VALUES (?,?,?,?,?,?,?,?)",
                         [(sym, per, int(r[0]), r[1], r[2], r[3], r[4], src) for r in rows])
        db().commit()
    return len(rows)


def archive_ticks(sym, ticks, src="po"):
    bars = _bars5(ticks)
    return archive_bars(sym, [[k] + b for k, b in sorted(bars.items())], src)


def archive_flush(feed):
    """يحفظ الشموع المقفلة الجديدة من كل سوق مراقب (يتنادى كل دقيقة)."""
    if feed is None:
        return 0
    n = 0
    for sym in list(feed.watch):
        ser = feed.ser(sym)
        cs = ser.candles(5, 400, closed=True)
        last = ARCHIVE_SAVED.get(sym, 0)
        new = [c for c in cs if c[0] > last]
        if new:
            n += archive_bars(sym, [[c[0], c[1], c[2], c[3], c[4]] for c in new], "live" if feed.name == "pocket" else feed.name)
            ARCHIVE_SAVED[sym] = new[-1][0]
            cover(sym, new[0][0], new[-1][0])   # اللحظي تعلّمه أونلاين — ما نعيد التعلّم منه
    if n and ARCHIVE_DAYS:
        with _DBLK:
            db().execute("DELETE FROM bars WHERE src!='csv' AND t < ?", (int(time.time()) - ARCHIVE_DAYS * 86400,))
            db().commit()
    return n


def cover(sym, lo, hi):
    """المدى الزمني اللي البوت تعلّم منه لكل سوق — عشان ما يتعلّم من نفس الشارت مرتين (يخلي الدقة المعروضة كذابة)."""
    cv = kv_get("arch_cov") or {}
    a, b = cv.get(sym, [lo, hi])
    cv[sym] = [min(a, lo), max(b, hi)]
    kv_set("arch_cov", cv)


def archive_stats():
    try:
        _bars_table()
        rows = db_rows("SELECT sym, per, COUNT(*), MIN(t), MAX(t) FROM bars GROUP BY sym, per ORDER BY COUNT(*) DESC")
    except sqlite3.Error:
        return []
    return [{"sym": r[0], "per": r[1], "n": r[2], "from": time.strftime("%Y-%m-%d %H:%M", time.localtime(r[3])),
             "to": time.strftime("%Y-%m-%d %H:%M", time.localtime(r[4])), "hours": round(r[2] * r[1] / 3600.0, 1)} for r in rows]


def archive_segments(sym, per=None, since=None):
    """شموع سوق من الأرشيف مقسّمة لمقاطع متصلة (فجوة أكثر من دقيقتين = مقطع جديد)."""
    q, args = "SELECT t, o, h, l, c, per FROM bars WHERE sym=?", [sym]
    if per:
        q += " AND per=?"
        args.append(per)
    if since:
        q += " AND t>=?"
        args.append(int(since))
    rows = db_rows(q + " ORDER BY t", args)
    segs, cur, last, cper = [], [], None, None
    for t, o, h, l, c, pr in rows:
        if last is not None and (t - last > max(120, 3 * pr) or pr != cper):
            segs.append((cper, cur))
            cur = []
        cur.append([t, o, h, l, c])
        last, cper = t, pr
    if cur:
        segs.append((cper, cur))
    return segs


def bars_to_ticks_p(rows, per):
    out = []
    for t, o, h, l, c in rows:
        a, b = (l, h) if c >= o else (h, l)
        out += [(t + per * 0.1, o), (t + per * 0.3, a), (t + per * 0.6, b), (t + per * 0.98, c)]
    return out


def learn_from_archive(syms=None, log=print, stop=None, brain=None):
    """يعيش أرشيف بوكت لحظة بلحظة ويتعلم منه (نفس الأسواق اللي يتداول فيها)."""
    brain = brain or BRAIN
    _bars_table()
    syms = syms or [r[0] for r in db_rows("SELECT DISTINCT sym FROM bars")]
    PRE.update(running=True, msg="يتعلّم من أرشيف بوكت…", pct=0)
    total = 0
    try:
        cv = (kv_get("arch_cov") or {}) if brain is BRAIN else {}
        for i, sym in enumerate(syms):
            lo, hi = cv.get(sym, [None, None])
            for per, rows in archive_segments(sym):
                parts_ = [rows] if lo is None else [[r for r in rows if r[0] < lo], [r for r in rows if r[0] > hi]]
                for part in parts_:
                    if len(part) * per < 1800:
                        continue
                    n = replay_series(bars_to_ticks_p(part, per), sym, brain, "po", 10 if per <= 5 else max(10, per), stop=stop)
                    total += n
                    if brain is BRAIN:
                        cover(sym, part[0][0], part[-1][0])
                    log("  تعلّم من أرشيف %s: %d شمعة ← %d موقف" % (sym, len(part), n))
            PRE.update(pct=int(100 * (i + 1) / max(len(syms), 1)), msg="أرشيف بوكت: %s" % sym)
            brain_save()
        msg = "خلص التعلّم من أرشيف بوكت: %d موقف ✓" % total
        PRE.update(msg=msg, pct=100)
        log(msg)
        return total
    finally:
        PRE["running"] = False


def import_csv(path, sym, log=print):
    """يستورد شارت قديم (CSV من أي مصدر): time,open,high,low,close — الوقت ثواني يونكس أو تاريخ ISO."""
    import csv
    from datetime import datetime
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.reader(f)
        for r in rd:
            if len(r) < 5:
                continue
            t = _num(r[0])
            if t is None:
                try:
                    t = datetime.fromisoformat(r[0].strip().replace("Z", "+00:00")).timestamp()
                except ValueError:
                    continue
            t = t / 1000.0 if t > 1e11 else t
            v = [_num(x) for x in r[1:5]]
            if None in v:
                continue
            rows.append([int(t)] + v)
    rows.sort()
    if len(rows) < 3:
        raise ValueError("الملف ما فيه شموع (لازم أعمدة: time,open,high,low,close)")
    steps = sorted(b[0] - a[0] for a, b in zip(rows, rows[1:]) if b[0] > a[0])
    per = steps[len(steps) // 2] if steps else 60
    archive_bars(sym, rows, "csv", per)
    log("استوردت %d شمعة (%dث) لـ %s" % (len(rows), per, sym))
    return len(rows), per


def backtest(syms=None, train_frac=0.6, log=print, payout=None):
    """اختبار أمين: عقل جديد يتعلم من أول 60%% من الأرشيف، وبعدين «يتداول» على الباقي (اللي ما شافه)
    بنفس شروط التداول التلقائي (الثقة، الجاهزية، القيمة المتوقعة، تأكيد الحكم) ويستمر يتعلّم مثل الواقع.
    النتيجة = نسبة الفوز والربح على بيانات ما شافها قبل — هذا أصدق رقم تقدر تعتمد عليه."""
    _bars_table()
    syms = syms or [r[0] for r in db_rows("SELECT DISTINCT sym FROM bars")]
    br = Brain()
    pay = payout or PAYOUT_REF[0] or 0.85
    res = {"trades": 0, "wins": 0, "pnl": 0.0, "by_h": {}, "samples": 0, "syms": 0}
    for sym in syms:
        segs = [sg for sg in archive_segments(sym) if len(sg[1]) * sg[0] >= 1800]
        if not segs:
            continue
        res["syms"] += 1
        ticks = []
        for per, rows in segs:
            ticks += bars_to_ticks_p(rows, per)
        ticks.sort()
        cut = ticks[int(len(ticks) * train_frac)][0]
        replay_series([tp for tp in ticks if tp[0] < cut], sym, br, "po", 10)
        test = [tp for tp in ticks if tp[0] >= cut]
        if len(test) < 400:
            continue
        ser, lr = Series(), Learner(br, "po")
        nxt, busy_until = test[0][0] + 900, 0.0
        for t, p in test:
            ser.add(t, p, live=False)
            if t < nxt:
                continue
            nxt = t + 10
            an = lr.sample(sym, ser, t)
            lr.resolve(lambda _s: ser, t)
            if an is None or t < busy_until:
                continue
            pred, best = br.predict(an, pay)
            if best is None:
                continue
            j = deliberate(br, an, pred[best]["dir"], best)
            if not j["ok"]:
                continue
            res["pending"] = res.get("pending", []) + [(t, best, pred[best]["dir"], p)]
            busy_until = t + best
        lr.resolve(lambda _s: ser, test[-1][0] + 10 ** 6)
        for t0, h, d, p0 in res.pop("pending", []):
            p1 = ser.price_at(t0 + h)
            if p1 is None or p1 == p0:
                continue
            win = (p1 > p0) == (d == "BUY")
            res["trades"] += 1
            res["wins"] += win
            res["pnl"] += pay if win else -1.0
            bh = res["by_h"].setdefault(h, [0, 0])
            bh[0] += win
            bh[1] += 1
        res["samples"] = br.samples
        log("  %s: %d صفقة افتراضية حتى الآن" % (sym, res["trades"]))
    n = res["trades"]
    res["rate"] = round(100.0 * res["wins"] / n, 1) if n else None
    res["breakeven"] = round(100.0 / (1 + pay), 1)
    res["pnl"] = round(res["pnl"], 2)
    res["lo95"] = round(100 * wilson_lo(res["wins"], n, 1.96), 1) if n else None
    if not n:
        res["verdict"] = "ما فيه صفقات كافية — يحتاج أرشيف أكبر (شغّل البوت ساعات أكثر أو حمّل تاريخ عميق)"
    elif res["lo95"] > res["breakeven"]:
        res["verdict"] = "✅ فيه أفضلية حقيقية على بيانات ما شافها (حتى أسوأ تقدير فوق نقطة التعادل)"
    elif res["rate"] > res["breakeven"]:
        res["verdict"] = "⚠️ النتيجة فوق التعادل لكن العينة ما تكفي للجزم — كمّل جمع بيانات"
    else:
        res["verdict"] = "❌ ما فيه أفضلية على هذي البيانات — لا تعتمد عليه بفلوس"
    res["by_h"] = {str(h): {"w": v[0], "n": v[1], "rate": round(100.0 * v[0] / v[1], 1)} for h, v in sorted(res["by_h"].items())}
    BT.update(res)
    BT["at"] = time.strftime("%Y-%m-%d %H:%M")
    return res


BT = {}


# ============ الإعدادات ============
def apply_setting(k, v):
    if k not in SETTINGS:
        return False, "إعداد غير معروف: %s" % k
    typ, lo, hi, ar = SETTINGS[k]
    try:
        if typ is bool:
            v = v if isinstance(v, bool) else str(v).lower() in ("1", "true", "on", "yes", "نعم")
        else:
            v = typ(v)
            if (lo is not None and v < lo) or (hi is not None and v > hi):
                return False, "%s لازم بين %s و %s" % (ar, lo, hi)
    except (TypeError, ValueError):
        return False, "قيمة غلط لـ %s" % ar
    globals()[k] = v
    return True, "%s = %s" % (ar, v)


def save_settings():
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"ver": 20, "settings": {k: globals()[k] for k in SETTINGS},
                       "telegram": {"token": TG_TOKEN, "chat": TG_CHAT}, "pocket": {"ssid": PO_SSID, "pref": PO_PREF}},
                      f, ensure_ascii=False, indent=1)
    except OSError as e:
        print("تعذّر حفظ الإعدادات:", e)


def load_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return
    if (d.get("ver") or 0) >= 20:   # إعدادات النسخة القديمة ما تنقل — بس التوكنات
        for k, v in (d.get("settings") or {}).items():
            if k in SETTINGS:
                apply_setting(k, v)
    poc = d.get("pocket") or {}
    if not os.environ.get("PO_SSID") and poc.get("ssid"):
        globals()["PO_SSID"] = str(poc["ssid"]).strip()
    if isinstance(poc.get("pref"), dict):
        PO_PREF.update({k: int(v) for k, v in poc["pref"].items() if k in ("v", "u") and str(v).isdigit()})
    tg = d.get("telegram") or {}
    if not os.environ.get("TG_TOKEN") and tg.get("token"):
        globals()["TG_TOKEN"] = str(tg["token"]).strip()
    if not os.environ.get("TG_CHAT") and tg.get("chat"):
        globals()["TG_CHAT"] = str(tg["chat"]).strip()


# ============ تيليجرام ============
class Telegram:
    def __init__(s):
        s.q, s.ok, s.err, s.off = deque(maxlen=200), False, "", 0
        s.ev = threading.Event()
        threading.Thread(target=s._sender, daemon=True).start()
        threading.Thread(target=s._poller, daemon=True).start()

    def api(s, method, params, timeout=35):
        url = "https://api.telegram.org/bot%s/%s" % (TG_TOKEN, method)
        data = urllib.parse.urlencode(params).encode()
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=timeout) as r:
            return json.loads(r.read().decode())

    def send(s, html):
        if TG_TOKEN and TG_CHAT:
            s.q.append(html)
            s.ev.set()

    def _sender(s):
        while True:
            s.ev.wait(5)
            s.ev.clear()
            while s.q and TG_TOKEN and TG_CHAT:
                m = s.q.popleft()
                try:
                    s.api("sendMessage", {"chat_id": TG_CHAT, "text": m, "parse_mode": "HTML", "disable_web_page_preview": 1}, 20)
                    s.ok, s.err = True, ""
                except Exception as e:
                    s.ok, s.err = False, redact(str(e))[:120]
                    time.sleep(3)
                time.sleep(0.05)

    def _poller(s):
        while True:
            if not TG_TOKEN:
                time.sleep(5)
                continue
            try:
                r = s.api("getUpdates", {"offset": s.off, "timeout": 25}, 35)
                for u in r.get("result", []):
                    s.off = u["update_id"] + 1
                    m = u.get("message") or {}
                    chat = str((m.get("chat") or {}).get("id", ""))
                    txt = (m.get("text") or "").strip()
                    if not txt.startswith("/"):
                        continue
                    if not TG_CHAT:
                        if txt.startswith("/start") and chat:   # نعرضها بالصفحة وأنت تختار (ما نربط تلقائيًا)
                            fr = m.get("from") or {}
                            TG_SEEN[chat] = (fr.get("first_name") or "") + (" @" + fr["username"] if fr.get("username") else "")
                        continue   # حماية: ما نربط أي محادثة تلقائيًا (أي شخص يكتب للبوت كان ياخذ التحكم) — الربط من tg_setup.py
                    if chat == str(TG_CHAT):
                        s.send(tg_command(txt.split()[0].split("@")[0].lower()))
            except Exception as e:
                s.err = redact(str(e))[:120]
                time.sleep(10)


def tg_command(cmd):
    if cmd in ("/auto_on", "/on"):
        apply_setting("AUTO", True)
        save_settings()
        return "🤖 <b>التداول التلقائي شغّال</b> — البوت يدخل الصفقات ويختار المدة بنفسه (ديمو)."
    if cmd in ("/auto_off", "/off"):
        apply_setting("AUTO", False)
        save_settings()
        return "⏸ <b>وقّفت التداول التلقائي.</b>"
    if cmd in ("/report", "/today"):
        return day_report_html()
    if cmd in ("/status", "/start"):
        f = FEED_REF[0]
        st = today_stats()
        return ("<b>Zintchi Pocket</b> %s\n%s\nالتلقائي: %s\nاليوم: %d صفقة · %d ربح · %d خسارة · صافي %+.2f$\n\n"
                "الأوامر: /auto_on /auto_off /report /status") % (
            VERSION, "🟢 متصل بالديمو" if f is not None and f.authed else "🔴 مو متصل", "شغّال 🤖" if AUTO else "واقف ⏸",
            st["n"], st["w"], st["l"], st["pnl"])
    return "الأوامر: /status /auto_on /auto_off /report"


NOTIFY = None
TG_SEEN = {}   # محادثات كتبت /start للبوت (قبل الربط) — تختار منها بالصفحة


def notify(html):
    if NOTIFY is not None and TG_SIGNALS:
        NOTIFY.send(html)


def html_esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def sig_ar(sig):
    return "🟢 شراء ▲" if sig == "BUY" else "🔴 بيع ▼"


# ============ الصفقات والمخاطر ============
LAST = {}          # سوق -> آخر تحليل وتوقع
OPEN = {}          # رقم الصفقة -> الطلب
RISK = {"paused_until": 0.0, "streak": 0, "why": ""}
PENDING = {}       # سوق -> دخول ينتظر لحظته (توقيت ذكي)
TRADE_LK = threading.RLock()   # الصفقات تتعدّل من الحلقة ومن الصفحة بنفس الوقت
HOUR = deque(maxlen=200)


def day_key(ts=None):
    return time.strftime("%Y-%m-%d", time.localtime(ts or time.time()))


def today_rows():
    d0 = time.mktime(time.strptime(day_key(), "%Y-%m-%d"))
    return db_rows("SELECT id,t,sym,asset,sig,amount,dur,conf,kind,status,result,profit,open,close,msg,why FROM trades WHERE t>=? ORDER BY t DESC", (d0,))


def today_stats():
    w = l = tie = 0
    pnl = 0.0
    for r in today_rows():
        if r[10] == "win":
            w += 1
        elif r[10] == "loss":
            l += 1
        elif r[10] == "tie":
            tie += 1
        pnl += r[11] or 0.0
    n = w + l
    return {"n": n + tie, "w": w, "l": l, "tie": tie, "pnl": round(pnl, 2), "rate": round(100.0 * w / n, 1) if n else None}


def risk_block(now):
    """سبب يمنع الدخول التلقائي الحين (أو None)."""
    st = today_stats()
    if st["pnl"] <= -DAILY_STOP_LOSS:
        return "وصل حد الخسارة اليومي (%.0f$) — يرجع بكرة" % DAILY_STOP_LOSS
    if st["pnl"] >= DAILY_TAKE_PROFIT:
        return "وصل هدف الربح اليومي (%.0f$) 🎯" % DAILY_TAKE_PROFIT
    if time.time() < RISK["paused_until"]:
        return "يرتاح بعد %d خسائر ورا بعض — يرجع %s" % (LOSS_STREAK_PAUSE, hms(RISK["paused_until"]))
    if len([t for t in HOUR if time.time() - t < 3600]) >= MAX_PER_HOUR:
        return "وصل حد الصفقات بالساعة (%d)" % MAX_PER_HOUR
    if len(OPEN) + len(PENDING) >= MAX_OPEN:
        return "فيه صفقة مفتوحة — ينتظرها تخلص" if OPEN else "ينتظر لحظة الدخول المناسبة ⏱"
    return None


def place(feed, sym, sig, dur, conf=None, kind="auto", why=""):
    with TRADE_LK:
        return _place(feed, sym, sig, dur, conf, kind, why)


def _place(feed, sym, sig, dur, conf=None, kind="auto", why=""):
    if feed is None:
        return {"status": "rejected", "msg": "مو متصل"}
    o = feed.buy(sym, sig, AMOUNT, dur, why)
    o["kind"], o["conf"] = kind, conf
    db_exec("INSERT OR REPLACE INTO trades (id,t,sym,asset,sig,amount,dur,conf,kind,status,result,profit,open,close,msg,why) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (o["id"], time.time(), sym, o["asset"], sig, o["amount"], int(dur), conf, kind, o["status"], None, None,
             o.get("open_price"), None, o.get("msg", ""), why))
    if o["status"] != "rejected":
        OPEN[o["id"]] = o
        try:
            journal_add("trade", sym, o["asset"], LAST.get(sym), dur, sig, conf, o["id"])
        except sqlite3.Error:
            pass
        if kind == "auto":
            HOUR.append(time.time())
    else:
        notify("⚠️ المنصة ما قبلت الصفقة (%s %s): %s" % (o["asset"], sig_ar(sig), o["msg"]))
    return o


def opened_msg(o):
    return ("%s <b>%s</b>\n⏱ المدة: <b>%s</b>\n💵 المبلغ: %.2f$ (ديمو)%s%s\n%s") % (
        sig_ar(o["sig"]), o["asset"], dur_ar(o["dur"]), o["amount"],
        "\n🎯 الثقة: %.0f%%" % (100 * o["conf"]) if o.get("conf") else "",
        "\n💡 " + o["why"] if o.get("why") else "", "🤖 دخلها البوت بنفسه" if o.get("kind") == "auto" else "👆 صفقة يدوية")


def settle(now, feed):
    """يتابع كل صفقة: قبول المنصة ← النتيجة الحقيقية من المنصة بعد ما تنتهي."""
    with TRADE_LK:
        _settle(now, feed)


def _settle(now, feed):
    while ORDER_EVENTS:
        o = ORDER_EVENTS.popleft()
        if o["status"] == "accepted" and not o.get("told"):
            o["told"] = True
            db_exec("UPDATE trades SET status='accepted', open=? WHERE id=?", (o.get("open_price"), o["id"]))
            notify("✅ <b>تم %s</b>\n%s" % ("الشراء" if o["sig"] == "BUY" else "البيع", opened_msg(o)))
        elif o["status"] == "rejected":
            OPEN.pop(o["id"], None)
            db_exec("UPDATE trades SET status='rejected', msg=? WHERE id=?", (o.get("msg", ""), o["id"]))
            notify("⚠️ المنصة رفضت الصفقة (%s): %s" % (o["asset"], o.get("msg", "")))
    for oid, o in list(OPEN.items()):
        if o["status"] == "rejected":
            OPEN.pop(oid, None)
            continue
        if o["status"] == "sent" and time.time() - o.get("sent_at", time.time()) > 20:
            o["status"] = "rejected"
            o["msg"] = "المنصة ما ردّت على الطلب"
            OPEN.pop(oid, None)
            db_exec("UPDATE trades SET status='noreply', msg=? WHERE id=?", (o["msg"], oid))
            continue
        if not o.get("closed") and srv() < o["exp"] + 8:
            continue
        res, cp = None, o.get("close_price")
        op_ = o.get("open_price")
        if op_ and cp:
            d = cp - op_
            res = "tie" if d == 0 else "win" if (d > 0) == (o["sig"] == "BUY") else "loss"
        elif o.get("profit") is not None:
            res = "win" if o["profit"] > 0 else "loss" if o["profit"] < 0 else "tie"
        if res is None:   # المنصة ما أرسلت النتيجة: نحسبها من أسعارنا
            ser = feed.ser(o["sym"]) if feed else None
            p0 = op_ or (ser.price_at(o["t"]) if ser else None)
            p1 = ser.price_at(o["exp"]) if ser else None
            if p0 is None or p1 is None:
                if srv() < o["exp"] + 60:
                    continue
                res = "unknown"
            else:
                cp = p1
                res = "tie" if p1 == p0 else "win" if (p1 > p0) == (o["sig"] == "BUY") else "loss"
        pay = (feed.payout(o["sym"]) if feed else None) or PAYOUT_REF[0]
        profit = o.get("profit")
        if profit is None or (res == "win" and profit <= 0):
            profit = round(o["amount"] * pay, 2) if res == "win" else (-o["amount"] if res == "loss" else 0.0)
        if res == "loss" and profit > 0:
            profit = -o["amount"]
        if res == "loss" and profit == 0:
            profit = -o["amount"]
        OPEN.pop(oid, None)
        db_exec("UPDATE trades SET status='closed', result=?, profit=?, open=?, close=? WHERE id=?", (res, profit, op_, cp, oid))
        try:
            les = journal_close(oid, res, op_, cp) if res in ("win", "loss", "tie") else ""
        except sqlite3.Error:
            les = ""
        if res in ("win", "loss"):
            BRAIN.trade_result(o["dur"] if o["dur"] in HORIZONS else min(HORIZONS, key=lambda h: abs(h - o["dur"])), res == "win")
            if o.get("kind") == "auto":
                RISK["streak"] = 0 if res == "win" else RISK["streak"] + 1
                if RISK["streak"] >= LOSS_STREAK_PAUSE:
                    RISK["paused_until"] = time.time() + PAUSE_MIN * 60
                    RISK["streak"] = 0
                    notify("😮‍💨 %d خسائر ورا بعض — البوت يرتاح %d دقايق ويرجع." % (LOSS_STREAK_PAUSE, PAUSE_MIN))
        st = today_stats()
        icon = {"win": "🏆 <b>ربح</b>", "loss": "❌ <b>خسارة</b>", "tie": "🤝 <b>تعادل</b> (رجع المبلغ)"}.get(res, "❔ النتيجة غير معروفة")
        notify("%s %+.2f$\n%s %s · %s\nالدخول %s ← الخروج %s\n📓 %s\n\n📊 اليوم: %d ربح · %d خسارة · صافي %+.2f$" % (
            icon, profit, sig_ar(o["sig"]), o["asset"], dur_ar(o["dur"]), op_ if op_ else "—", cp if cp else "—",
            html_esc(les or "—"), st["w"], st["l"], st["pnl"]))


def auto_step(now, feed):
    """التداول التلقائي: يلقى أفضل فرصة (سوق + اتجاه + مدة)، ياخذ رأي الحكم، ويختار لحظة الدخول، ويدخل بنفسه."""
    if not AUTO or feed is None or not feed.authed or feed.real_seen:
        PENDING.clear()
        return None
    o = pending_step(now, feed)
    if o is not None:
        return o
    why = risk_block(now)
    if why:
        RISK["why"] = why
        return None
    RISK["why"] = ""
    cands = []
    for sym, L in list(LAST.items()):
        if sym not in feed.watch or now - L["t"] > 7 or L.get("best") is None:
            continue
        if any(o["sym"] == sym for o in OPEN.values()):
            continue
        if L.get("traded_t") == L["t"]:
            continue
        pay = feed.payout(sym) or 0
        if pay < MIN_PAYOUT:
            continue
        b = L["pred"][L["best"]]
        prev = L.get("prev_dir")
        if prev != b["dir"]:
            continue   # تأكيد: نفس الاتجاه بقراءتين ورا بعض (5 ثواني) — يدخل بأفضل لحظة مو أول إشارة
        if not (L.get("judge") or {}).get("ok", True):
            continue   # الحكم قال ننتظر
        if not feed.fresh(sym, 4):
            continue
        cands.append((b["ev"], sym, L))
    if not cands:
        return None
    cands.sort(key=lambda z: -z[0])
    _, sym, L = cands[0]
    h = L["best"]
    b = L["pred"][h]
    L["traded_t"] = L["t"]
    mode = TIMER.best_mode(h) if ENTRY_SMART else "now"
    if mode == "now":
        return place(feed, sym, b["dir"], h, b["conf"], "auto", reason_text(L, b["dir"]))
    PENDING[sym] = {"dir": b["dir"], "h": h, "conf": b["conf"], "t0": now, "p0": L["an"]["price"],
                    "vol": L["an"].get("vol5") or 1e-9, "mode": mode, "why": reason_text(L, b["dir"])}
    return None


def pending_step(now, feed):
    """الدخول المنتظر: لما تجي لحظته (ارتداد السعر أو بداية شمعة) يتأكد إن الإشارة لسا قائمة ويدخل."""
    for sym, pd in list(PENDING.items()):
        t, p = feed.ser(sym).last()
        if p is None:
            continue
        if not EntryTimer.trigger(pd["mode"], pd["dir"], pd["p0"], pd["vol"], pd["t0"], now, p):
            continue
        PENDING.pop(sym, None)
        L = LAST.get(sym) or {}
        cur = (L.get("pred") or {}).get(pd["h"])
        if cur is None or cur["dir"] != pd["dir"] or now - L.get("t", 0) > 8:
            continue   # الإشارة تغيّرت وهو ينتظر = ما يدخل
        why = pd["why"] + " · ⏱ دخول: " + EntryTimer.MODE_AR[pd["mode"]]
        return place(feed, sym, pd["dir"], pd["h"], pd["conf"], "auto", why)
    return None


def reason_text(L, d):
    """ليش دخل: أقوى 3 بوتات موافقة على الاتجاه (والشموع: بس الأنماط اللي بنفس الاتجاه)."""
    an = L["an"]
    sgn = 1 if d == "BUY" else -1
    agree = sorted(((v * sgn, b) for b, v in an["votes"].items() if v * sgn > 0.3), reverse=True)[:3]
    out = []
    for _, b in agree:
        note = an["notes"][b]
        if b == "candles":
            pats = ["%s %s" % (pat_name(k), dur_short(tf)) for k, tf, dd in an["patterns"] if dd == sgn]
            if not pats:
                continue
            note = "، ".join(pats[:2])
        out.append("%s: %s" % (BOT_AR[b].split(" ", 1)[1], note))
    return " · ".join(out)


SIG_T = [0.0]
SIGNALS = {}   # إشارات أرسلناها لتيليجرام (لما التلقائي واقف) ← نرسل نتيجتها بعد المدة


def signal_step(now, feed):
    """لما التلقائي واقف: يرسل لتيليجرام أفضل فرصة (السوق، شراء/بيع، المدة)، وبعد ما تخلص المدة يرسل هل صدقت."""
    for key, sg in list(SIGNALS.items()):
        if now < sg["t"] + sg["h"] + 2:
            continue
        SIGNALS.pop(key, None)
        p1 = feed.ser(sg["sym"]).price_at(sg["t"] + sg["h"])
        if p1 is None:
            continue
        res = "tie" if p1 == sg["p0"] else "win" if (p1 > sg["p0"]) == (sg["dir"] == "BUY") else "loss"
        notify("%s نتيجة الإشارة: %s %s · %s\nالدخول %s ← النهاية %s" % (
            {"win": "✅ <b>صدقت</b>", "loss": "❌ <b>ما صدقت</b>", "tie": "🤝 تعادل"}[res], sig_ar(sg["dir"]), sg["name"],
            dur_ar(sg["h"]), sg["p0"], p1))
    if AUTO or now - SIG_T[0] < 60:
        return
    cands = []
    for sym, L in list(LAST.items()):
        if L.get("best") is None or now - L["t"] > 6 or sym in SIGNALS:
            continue
        b = L["pred"][L["best"]]
        if L.get("prev_dir") == b["dir"] and now - L.get("alert_t", 0) >= 180 and (L.get("judge") or {}).get("ok", True):
            cands.append((b["ev"], sym, L, b))
    if not cands:
        return
    _, sym, L, b = max(cands, key=lambda z: z[0])   # أقوى فرصة بس (رسالة وحدة بالدقيقة كحد أقصى)
    SIG_T[0] = L["alert_t"] = now
    SIGNALS[sym] = {"sym": sym, "name": feed.name_of(sym), "dir": b["dir"], "h": L["best"], "t": now, "p0": L["an"]["price"]}
    notify("🔔 <b>فرصة</b>: %s <b>%s</b>\n⏱ المدة: <b>%s</b>\n🎯 الثقة: %.0f%%\n💡 %s\n\n🕯 %s" % (
        sig_ar(b["dir"]), feed.name_of(sym), dur_ar(L["best"]), 100 * b["conf"], reason_text(L, b["dir"]),
        html_esc(L["an"].get("cverdict", ""))))


def day_report_html():
    st = today_stats()
    s_ = BRAIN.summary()
    best = [h for h in s_["horizons"] if h["acc"] is not None]
    lines = ["📊 <b>تقرير اليوم</b> %s" % day_key(), "الصفقات: %d · ربح %d · خسارة %d · تعادل %d" % (st["n"], st["w"], st["l"], st["tie"]),
             "نسبة الفوز: %s · الصافي: %+.2f$" % ("%.1f%%" % st["rate"] if st["rate"] is not None else "—", st["pnl"]), "",
             "🧠 التعلّم: %d موقف" % s_["samples"]]
    for h in best:
        lines.append("  %s: دقة %.1f%% من %d %s" % (dur_short(h["h"]), h["acc"], h["n"], "✅" if h["ready"] else "⏳"))
    return "\n".join(lines)


# ============ التعلّم من التاريخ (آخر 60 / 100 يوم) ============
HIST_SOURCES = {
    "EUR/USD": ("duka", "EURUSD", 1e5), "GBP/USD": ("duka", "GBPUSD", 1e5), "USD/JPY": ("duka", "USDJPY", 1e3),
    "AUD/USD": ("duka", "AUDUSD", 1e5), "USD/CAD": ("duka", "USDCAD", 1e5), "EUR/JPY": ("duka", "EURJPY", 1e3),
    "AUD/CAD": ("duka", "AUDCAD", 1e5), "GBP/JPY": ("duka", "GBPJPY", 1e3),
    "BTC/USD": ("binance", "BTCUSDT", None), "ETH/USD": ("binance", "ETHUSDT", None),
}
HIST_DEFAULT = ["EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD"]
HIST_DIR = "history"
PRE = {"running": False, "msg": "", "pct": 0}


def http_get(url, tries=3, timeout=40):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": PO_UA}), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return b""
            time.sleep(1 + 2 * k)
        except Exception:
            time.sleep(1 + 2 * k)
    return None


def _bars5(ticks):
    bars = {}
    for t, p in ticks:
        k = int(t) // 5 * 5
        b = bars.get(k)
        if b is None:
            bars[k] = [p, p, p, p]
        else:
            b[1], b[2], b[3] = max(b[1], p), min(b[2], p), p
    return bars


def duka_day(sym, point, day_ts):
    import lzma
    g = time.gmtime(day_ts)
    ticks, failed = [], 0
    for h in range(24):
        url = "https://datafeed.dukascopy.com/datafeed/%s/%04d/%02d/%02d/%02dh_ticks.bi5" % (sym, g.tm_year, g.tm_mon - 1, g.tm_mday, h)
        raw = http_get(url)
        if raw is None:
            failed += 1
            continue
        if not raw:
            continue
        try:
            data = lzma.decompress(raw)
        except lzma.LZMAError:
            continue
        hour = day_ts + 3600 * h
        for off in range(0, len(data) - 19, 20):
            ms, ask, bid, _, _ = struct.unpack_from(">3I2f", data, off)
            ticks.append((hour + ms / 1000.0, (ask + bid) / 2.0 / point))
    return _bars5(ticks), failed


def binance_day(sym, day_ts):
    import io
    import zipfile
    d = time.strftime("%Y-%m-%d", time.gmtime(day_ts))
    raw = http_get("https://data.binance.vision/data/spot/daily/klines/%s/1s/%s-1s-%s.zip" % (sym, sym, d), timeout=90)
    if raw is None:
        return {}, 1
    if not raw:
        return {}, 0
    bars = {}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            with z.open(z.namelist()[0]) as f:
                for line in io.TextIOWrapper(f, encoding="utf-8"):
                    c = line.split(",")
                    if len(c) < 5 or not c[0][:1].isdigit():
                        continue
                    t = float(c[0])
                    t = t / 1e6 if t > 1e14 else t / 1e3 if t > 1e11 else t
                    k = int(t) // 5 * 5
                    o, h, l, cl = float(c[1]), float(c[2]), float(c[3]), float(c[4])
                    b = bars.get(k)
                    if b is None:
                        bars[k] = [o, h, l, cl]
                    else:
                        b[1], b[2], b[3] = max(b[1], h), min(b[2], l), cl
    except (zipfile.BadZipFile, OSError, ValueError):
        return {}, 1
    return bars, 0


def hist_path(name, day_ts):
    return os.path.join(HIST_DIR, name.replace("/", ""), time.strftime("%Y-%m-%d", time.gmtime(day_ts)) + ".z")


def download_history(names=None, days=60, log=print):
    from concurrent.futures import ThreadPoolExecutor
    names = names or HIST_DEFAULT
    end = int(time.time()) // 86400 * 86400 - 86400
    jobs = [(nm, end - 86400 * k) for nm in names if nm in HIST_SOURCES for k in range(days)]
    jobs = [j for j in jobs if not os.path.exists(hist_path(*j))]
    log("التحميل: %d يوم-سوق (اللي تحمّل قبل تخطّيته)" % len(jobs))

    def work(job):
        nm, day = job
        src, sym, pt = HIST_SOURCES[nm]
        return job, (duka_day(sym, pt, day) if src == "duka" else binance_day(sym, day))
    done = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        for (nm, day), (bars, failed) in ex.map(work, jobs):
            done += 1
            PRE["pct"] = int(50 * done / max(len(jobs), 1))
            if failed and not bars:
                log("  [%d/%d] %s %s: فشل التحميل (يعيده المرة الجاية)" % (done, len(jobs), nm, time.strftime("%Y-%m-%d", time.gmtime(day))))
                continue
            p = hist_path(nm, day)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            rows = [[k] + [round(v, 6) for v in b] for k, b in sorted(bars.items())]
            with open(p, "wb") as f:
                f.write(zlib.compress(json.dumps(rows).encode(), 6))
            log("  [%d/%d] %s %s: %s" % (done, len(jobs), nm, time.strftime("%Y-%m-%d", time.gmtime(day)),
                                        "%d شمعة" % len(rows) if rows else "سوق مغلق"))


def bars_to_ticks(rows):
    out = []
    for t, o, h, l, c in rows:
        if c >= o:
            out += [(t + 0.5, o), (t + 1.5, l), (t + 3.0, h), (t + 4.9, c)]
        else:
            out += [(t + 0.5, o), (t + 1.5, h), (t + 3.0, l), (t + 4.9, c)]
    return out


def pretrain(days=60, names=None, log=print):
    """يحمّل آخر N يوم ويعيشها لحظة بلحظة: البوتات تتعلم نسب نجاحها، والنموذج يتعلم لكل مدة."""
    PRE.update(running=True, msg="يحمّل التاريخ…", pct=0)
    try:
        names = names or HIST_DEFAULT
        download_history(names, days, log)
        stride = 60 if days <= 60 else 90
        end = int(time.time()) // 86400 * 86400 - 86400
        files = [(nm, hist_path(nm, end - 86400 * k)) for k in reversed(range(days)) for nm in names]
        files = [f for f in files if os.path.exists(f[1])]
        total = 0
        for i, (nm, p) in enumerate(files):
            with open(p, "rb") as f:
                rows = json.loads(zlib.decompress(f.read()).decode())
            if len(rows) < 500:
                continue
            n = replay_series(bars_to_ticks(rows), nm, BRAIN, "pre", stride)
            total += n
            PRE.update(pct=50 + int(50 * (i + 1) / len(files)), msg="يتعلّم: %s %s" % (nm, os.path.basename(p)[:-2]))
            log("  تعلّم %s %s: %d موقف" % (nm, os.path.basename(p)[:-2], n))
            if i % 10 == 9:
                brain_save()
        brain_save()
        msg = "خلص التعلّم من آخر %d يوم: %d موقف ✓" % (days, total)
        PRE.update(msg=msg, pct=100)
        log(msg)
        return total
    finally:
        PRE["running"] = False


def warm_from_po(sym, ser):
    """لما يوصل تاريخ سوق من بوكت نفسها، يتعلم منه فورًا (هذا نفس السوق اللي بيتداول فيه)."""
    with ser.lk:
        ticks = list(zip(ser.tt, ser.pp))
    if len(ticks) < 600 or ticks[-1][0] - ticks[0][0] < 1200:
        return 0
    return replay_series(ticks, sym, BRAIN, "po", 10)


# ============ 📓 دفتر الصح والغلط ============
# كل إشارة وكل صفقة تنحفظ بأسبابها (المحللين، الأنماط، الحكم، قراءة الشموع)، وبعد ما تخلص المدة
# ينحفظ: صح ولا غلط، والدرس (مين خذله ومين كان صح). وتقدر تحمّله كملف CSV.
JOPEN = {}   # إشارات تنتظر نتيجتها


def _journal_table():
    db_exec("""CREATE TABLE IF NOT EXISTS journal (id TEXT PRIMARY KEY, t REAL, sym TEXT, asset TEXT, h INTEGER, dir TEXT,
               conf REAL, kind TEXT, p0 REAL, p1 REAL, result TEXT, agree REAL, pev REAL, story TEXT, judge TEXT,
               pro TEXT, con TEXT, pats TEXT, lesson TEXT)""")


def journal_add(kind, sym, asset, L, h, d, conf, jid=None):
    _journal_table()
    jid = jid or secrets.token_hex(5)
    an = (L or {}).get("an") or {}
    jd = (L or {}).get("judge") or {}
    sg = 1 if d == "BUY" else -1
    votes = an.get("votes") or {}
    pro = [b for b, v in sorted(votes.items(), key=lambda z: -z[1] * sg) if v * sg > 0.2]
    con = [b for b, v in sorted(votes.items(), key=lambda z: z[1] * sg) if v * sg < -0.2]
    pats = ["%s %s" % (pat_name(k), dur_short(tf)) for k, tf, dd in an.get("patterns") or [] if dd == sg][:4]
    db_exec("INSERT OR REPLACE INTO journal (id,t,sym,asset,h,dir,conf,kind,p0,agree,pev,story,judge,pro,con,pats) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (jid, time.time(), sym, asset, int(h), d, conf, kind, an.get("price"), jd.get("agree"), jd.get("p_ev"),
             json.dumps(an.get("story") or [], ensure_ascii=False), json.dumps(jd.get("text") or [], ensure_ascii=False),
             json.dumps(pro), json.dumps(con), json.dumps(pats, ensure_ascii=False)))
    if kind == "signal":
        JOPEN[jid] = {"sym": sym, "t": srv(), "h": int(h), "dir": d, "p0": an.get("price")}
    return jid


def lesson_text(res, pro, con, pats):
    nm = lambda bs: "، ".join(BOT_AR.get(b, b).split(" ", 1)[-1] for b in bs[:3])
    if res == "win":
        return "✅ صح — نجح بفضل: %s%s" % (nm(pro) or "النموذج", (" · النمط: " + "، ".join(pats[:2])) if pats else "")
    if res == "loss":
        t = "❌ غلط — اعتمد على: %s" % (nm(pro) or "النموذج")
        if con:
            t += " · واللي كانوا صح: %s" % nm(con)
        if pats:
            t += " · النمط اللي خذل: %s" % "، ".join(pats[:2])
        return t
    return "🤝 تعادل — رجع المبلغ"


def journal_close(jid, res, p0, p1):
    _journal_table()
    r = db_rows("SELECT pro, con, pats FROM journal WHERE id=?", (jid,))
    if not r:
        return ""
    les = lesson_text(res, json.loads(r[0][0] or "[]"), json.loads(r[0][1] or "[]"), json.loads(r[0][2] or "[]"))
    db_exec("UPDATE journal SET result=?, p0=COALESCE(?, p0), p1=?, lesson=? WHERE id=?", (res, p0, p1, les, jid))
    return les


def journal_step(feed, now):
    """يحسب نتيجة كل إشارة بعد ما تخلص مدتها."""
    for jid, j in list(JOPEN.items()):
        if now < j["t"] + j["h"] + 2:
            continue
        JOPEN.pop(jid, None)
        p1 = feed.ser(j["sym"]).price_at(j["t"] + j["h"])
        if p1 is None or j["p0"] is None:
            continue
        res = "tie" if p1 == j["p0"] else "win" if (p1 > j["p0"]) == (j["dir"] == "BUY") else "loss"
        journal_close(jid, res, j["p0"], p1)


def journal_summary(limit=40):
    _journal_table()
    out = {}
    for kind, ar in (("signal", "الإشارات"), ("trade", "الصفقات")):
        w = db_rows("SELECT COUNT(*) FROM journal WHERE kind=? AND result='win'", (kind,))[0][0]
        l_ = db_rows("SELECT COUNT(*) FROM journal WHERE kind=? AND result='loss'", (kind,))[0][0]
        out[kind] = {"name": ar, "w": w, "l": l_, "rate": round(100.0 * w / (w + l_), 1) if w + l_ else None}
    blame, credit, badpat = {}, {}, {}
    for res, pro, con, pats in db_rows("SELECT result, pro, con, pats FROM journal WHERE result IN ('win','loss') ORDER BY t DESC LIMIT 400"):
        for b in json.loads(pro or "[]")[:3]:
            (blame if res == "loss" else credit)[b] = (blame if res == "loss" else credit).get(b, 0) + 1
        if res == "loss":
            for k in json.loads(pats or "[]")[:2]:
                badpat[k] = badpat.get(k, 0) + 1
    top = lambda d: [{"name": BOT_AR.get(k, k), "n": v} for k, v in sorted(d.items(), key=lambda z: -z[1])[:5]]
    out["blame"], out["credit"] = top(blame), top(credit)
    out["badpat"] = [{"name": k, "n": v} for k, v in sorted(badpat.items(), key=lambda z: -z[1])[:5]]
    rows = db_rows("SELECT id,t,asset,h,dir,conf,kind,result,lesson,story,judge FROM journal ORDER BY t DESC LIMIT ?", (limit,))
    out["rows"] = [{"t": time.strftime("%m-%d %H:%M:%S", time.localtime(r[1])), "asset": r[2], "h": r[3], "dir": r[4],
                    "conf": round(100 * r[5], 1) if r[5] else None, "kind": r[6], "result": r[7], "lesson": r[8] or "",
                    "story": json.loads(r[9] or "[]"), "judge": json.loads(r[10] or "[]")} for r in rows]
    return out


def journal_csv():
    import csv
    import io
    _journal_table()
    buf = io.StringIO()
    wr = csv.writer(buf)
    wr.writerow(["time", "asset", "minutes", "direction", "confidence", "kind", "entry", "exit", "result", "agree", "evidence", "lesson", "reasoning"])
    for r in db_rows("SELECT t,asset,h,dir,conf,kind,p0,p1,result,agree,pev,lesson,story,judge FROM journal ORDER BY t"):
        wr.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r[0])), r[1], round(r[2] / 60.0, 2), r[3], r[4], r[5], r[6], r[7],
                     r[8], r[9], r[10], r[11], " | ".join(json.loads(r[12] or "[]") + json.loads(r[13] or "[]"))])
    return "\ufeff" + buf.getvalue()


# ============ التاريخ العميق من بوكت ============
DEEP = {"running": False, "t": 0.0, "msg": ""}


def deep_history(feed, hours=None):
    """يجيب آخر DEEP_HOURS ساعة من شارت كل سوق مراقب (أقدم من اللي يجي مع الدخول) ويحفظها بالأرشيف،
    وبعدين يتعلم منها. يشتغل بالخلفية كل 3 ساعات."""
    if DEEP["running"]:
        return 0
    DEEP.update(running=True, t=time.time(), msg="يجيب شارتات بوكت القديمة…")
    total = 0
    try:
        hours = hours or DEEP_HOURS
        for sym in list(feed.watch):
            if not feed.alive() or FEED_REF[0] is not feed:
                break
            n = feed.fetch_deep(sym, hours, stop=lambda: FEED_REF[0] is not feed)
            total += n
            DEEP["msg"] = "%s: %d سعر" % (feed.name_of(sym), n)
        if total and not PRE["running"]:
            learn_from_archive(list(feed.watch), log=lambda *a: None,
                               stop=lambda: FEED_REF[0] is not feed)
        DEEP["msg"] = "آخر جلب: %s — %d سعر قديم" % (time.strftime("%H:%M"), total)
        return total
    except Exception as e:
        DEEP["msg"] = "تعذّر جلب التاريخ: %s" % redact(str(e))[:120]
        return total
    finally:
        DEEP["running"] = False


# ============ الحلقة الرئيسية ============
STATE = {"conn": "يبدأ…", "error": "", "need_ssid": False, "started": time.time()}
LEARNER = Learner(BRAIN, "live")
WARMED = set()


def make_feed():
    return SimFeed() if SIM else POFeed()


def loop():
    feed, delay, t_save, t_probe = None, 5, time.time(), 0.0
    while True:
        try:
            if not SIM and not PO_SSID:
                STATE.update(conn="ينتظر الربط", need_ssid=True, error="")
                time.sleep(1)
                continue
            STATE["need_ssid"] = False
            if PO_RECONNECT[0] and feed is not None:
                feed.close()
                feed = None
            if feed is None:
                PO_RECONNECT[0] = False
                STATE["conn"] = "يتصل بالديمو…"
                try:
                    feed = make_feed()
                except ValueError as e:
                    STATE.update(conn="التوكن غلط", error=str(e), need_ssid=True)
                    time.sleep(3)
                    continue
                FEED_REF[0] = feed
                if not feed.authed:
                    STATE.update(conn="ما دخل", error=feed.err)
                    wait = 300 if feed.unauth else delay
                    delay = min(delay * 2, 120)
                    for _ in range(int(wait)):
                        if PO_RECONNECT[0]:
                            break
                        time.sleep(1)
                    feed = None
                    continue
                delay = 5
            if not feed.alive():
                STATE.update(conn="انقطع — يعيد الاتصال", error=feed.err)
                feed.close()
                feed = None
                time.sleep(delay)
                delay = min(delay * 2, 120)
                continue
            now = srv()
            STATE.update(conn="متصل", error=feed.err if not feed.authed else "")
            pays = [feed.payout(a) for a in feed.watch if feed.payout(a)]
            if pays:
                PAYOUT_REF[0] = mean(pays)
            has = [a for a in feed.watch if feed.fresh(a, 30)]
            if isinstance(feed, POFeed) and not has and time.time() - feed.t_auth > 25:
                feed.write_probe("دخل الحساب لكن ما وصلت أسعار خلال 25 ثانية")
                if time.time() - t_probe > 30:
                    t_probe = time.time()
                    feed.resubscribe()   # بدون إعادة دخول (إعادة الدخول المتكرر تقفل الجلسة)
            for sym in feed.watch:   # عينة تعلّم + توقع كل 5 ثواني لكل سوق
                if not feed.fresh(sym, 20):
                    continue
                if now - LEARNER.last_s.get(sym, 0) < Learner.STEP:
                    continue
                LEARNER.last_s[sym] = now
                an = LEARNER.sample(sym, feed.ser(sym), now)
                if an is None:
                    continue
                pred, best = BRAIN.predict(an, feed.payout(sym) or PAYOUT_REF[0])
                prev = LAST.get(sym)
                prev_dir = prev["pred"][prev["best"]]["dir"] if prev and prev.get("best") is not None else None
                judge = deliberate(BRAIN, an, pred[best]["dir"], best) if best is not None else None
                LAST[sym] = {"t": now, "an": an, "pred": pred, "best": best, "prev_dir": prev_dir, "judge": judge}
                if best is not None and prev_dir == pred[best]["dir"] and judge and judge["ok"]:
                    TIMER.observe(sym, pred[best]["dir"], best, an["price"], an.get("vol5"), now)   # يتعلم أفضل توقيت دخول
                    if not any(j["sym"] == sym for j in JOPEN.values()):
                        journal_add("signal", sym, feed.name_of(sym), LAST[sym], best, pred[best]["dir"], pred[best]["conf"])
            TIMER.update(feed.ser, now)
            LEARNER.resolve(feed.ser, now)
            while HIST_ARRIVED:
                sym = HIST_ARRIVED.popleft()
                if sym not in WARMED:
                    WARMED.add(sym)
                    threading.Thread(target=warm_from_po, args=(sym, feed.ser(sym)), daemon=True).start()
            settle(now, feed)
            journal_step(feed, now)
            auto_step(now, feed)
            if NOTIFY is not None and TG_SIGNALS:
                signal_step(now, feed)
            if time.time() - t_save > 60:
                t_save = time.time()
                brain_save()
                try:
                    archive_flush(feed)
                except sqlite3.Error as e:
                    STATE["error"] = "الأرشيف: %s" % e
            if isinstance(feed, POFeed) and DEEP_HOURS and not DEEP["running"] and feed.watch and time.time() - DEEP["t"] > 3 * 3600 \
                    and time.time() - feed.t_auth > 60:
                threading.Thread(target=deep_history, args=(feed,), daemon=True).start()
            WAKE.wait(0.5)
            WAKE.clear()
        except Exception as e:
            import traceback
            STATE["error"] = "خطأ داخلي: %s" % e
            traceback.print_exc()
            time.sleep(1)


# ============ الصفحة (صفحة وحدة بسيطة) ============
API_TOKEN = secrets.token_hex(8)


def market_view(feed):
    out = []
    for sym in (feed.watch if feed else []):
        L = LAST.get(sym)
        ser = feed.ser(sym)
        t, p = ser.last()
        m = {"sym": sym, "name": feed.name_of(sym), "pay": feed.payout(sym), "price": p,
             "age": round(srv() - t, 1) if t else None, "open": any(o["sym"] == sym for o in OPEN.values())}
        if L:
            an = L["an"]
            hz = []
            for h in HORIZONS:
                v = L["pred"][h]
                hz.append({"h": h, "dir": v["dir"], "conf": round(100 * v["conf"], 1), "ok": v["ok"], "ev": round(v["ev"], 3)})
            m["hz"] = hz
            if L["best"] is not None:
                b = L["pred"][L["best"]]
                m["best"] = {"h": L["best"], "dir": b["dir"], "conf": round(100 * b["conf"], 1), "why": reason_text(L, b["dir"])}
            m["bots"] = [{"id": k, "name": BOT_AR[k], "v": round(an["votes"][k], 2), "note": an["notes"][k]} for k in BOT_IDS if k in an["votes"]]
            m["patterns"] = ["%s (%s)" % (pat_name(k), dur_short(tf)) for k, tf, _ in an["patterns"]][:4]
            m["story"] = an.get("story", [])
            m["cverdict"] = an.get("cverdict", "")
            m["judge"] = (L.get("judge") or {}).get("text", [])
            pd = PENDING.get(sym)
            if pd:
                m["pending"] = "⏱ ينتظر لحظة الدخول (%s) — %s %s" % (EntryTimer.MODE_AR[pd["mode"]], "شراء" if pd["dir"] == "BUY" else "بيع", dur_ar(pd["h"]))
        cs = ser.candles(15, 40, closed=False)
        m["candles"] = [[round(c[1], 6), round(c[2], 6), round(c[3], 6), round(c[4], 6)] for c in cs]
        out.append(m)
    return out


def api_state():
    feed = FEED_REF[0]
    rows = today_rows()[:40]
    trades = [{"id": r[0], "t": hms(r[1]), "asset": r[3], "sig": r[4], "amount": r[5], "dur": r[6], "conf": r[7], "kind": r[8],
               "status": r[9], "result": r[10], "profit": r[11], "msg": r[14], "why": r[15]} for r in rows]
    return {"v": VERSION, "sim": SIM, "conn": STATE["conn"], "error": STATE["error"], "need_ssid": STATE["need_ssid"],
            "feed": feed.info() if feed else None, "auto": AUTO, "risk": RISK["why"], "today": today_stats(),
            "markets": market_view(feed) if feed else [], "brain": BRAIN.summary(), "trades": trades,
            "open": len(OPEN), "pre": PRE, "tg": {"on": bool(TG_TOKEN and TG_CHAT), "err": NOTIFY.err if NOTIFY else ""},
            "settings": {k: globals()[k] for k in SETTINGS}, "horizons": list(HORIZONS),
            "timer": TIMER.summary(), "archive": archive_stats(), "deep": DEEP, "bt": BT,
            "journal": journal_summary(), "tg_seen": TG_SEEN}


def handle_set(d):
    if "po" in d:
        ss = str((d["po"] or {}).get("ssid", "")).strip()
        try:
            po_auth(ss)
        except ValueError as e:
            return {"ok": False, "msg": str(e)}
        globals()["PO_SSID"] = ss
        PO_PREF.clear()
        save_settings()
        g0 = FEED_GEN
        PO_RECONNECT[0] = True
        t_end = time.time() + 45
        while time.time() < t_end:   # ننتظر النتيجة الحقيقية من المنصة
            f = FEED_REF[0]
            if isinstance(f, POFeed) and f.gen > g0 and (f.authed or f.unauth or (f.err and f.ws is None)):
                if f.authed:
                    return {"ok": True, "msg": "تم الدخول للديمو ✓" + (" — الرصيد $%s" % format(f.balance, ",.2f") if f.balance is not None else "")}
                return {"ok": False, "msg": f.err or "المنصة رفضت التوكن"}
            time.sleep(0.3)
        return {"ok": False, "msg": "حفظته — يحاول يدخل الحين (شوف الحالة فوق)"}
    if "set" in d:
        msgs = []
        for k, v in (d["set"] or {}).items():
            ok, m = apply_setting(k, v)
            if not ok:
                return {"ok": False, "msg": m}
            msgs.append(m)
        save_settings()
        if "WATCH_N" in d["set"] and FEED_REF[0] is not None and hasattr(FEED_REF[0], "refresh_watch"):
            FEED_REF[0].refresh_watch()
        elif "WATCH_N" in d["set"] and FEED_REF[0] is not None:
            FEED_REF[0].watch = FEED_REF[0].pick_watch()
        return {"ok": True, "msg": "تم ✓"}
    if "trade" in d:
        t = d["trade"] or {}
        sym, sig = t.get("sym"), t.get("sig")
        feed = FEED_REF[0]
        if sig not in ("BUY", "SELL") or feed is None or sym not in feed.watch:
            return {"ok": False, "msg": "طلب غلط"}
        L = LAST.get(sym)
        dur = int(t.get("dur") or 0)
        if dur not in HORIZONS:
            dur = L["best"] if L and L.get("best") else 60
        o = place(feed, sym, sig, dur, None, "manual", "")
        return {"ok": o["status"] != "rejected", "msg": o.get("msg") or "أُرسلت (%s)" % dur_ar(dur)}
    if "tg" in d:
        t = d["tg"] or {}
        tok, chat = str(t.get("token") or TG_TOKEN).strip(), str(t.get("chat") or "").strip()
        if not re.fullmatch(r"\d{5,}:[A-Za-z0-9_-]{20,}", tok):
            return {"ok": False, "msg": "توكن البوت غلط (من @BotFather، شكله 123456:ABC...)"}
        try:
            with urllib.request.urlopen("https://api.telegram.org/bot%s/getMe" % tok, timeout=12) as r:
                me = json.loads(r.read().decode()).get("result") or {}
        except urllib.error.HTTPError:
            return {"ok": False, "msg": "تيليجرام رفض التوكن"}
        except Exception:
            me = {}
        globals()["TG_TOKEN"] = tok
        if chat:
            if not chat.lstrip("-").isdigit():
                return {"ok": False, "msg": "Chat ID لازم أرقام"}
            globals()["TG_CHAT"] = chat
            TG_SEEN.clear()
        save_settings()
        if TG_CHAT:
            notify("✅ <b>تم ربط تيليجرام</b> — /status للحالة")
            return {"ok": True, "msg": "تم الربط ✓"}
        return {"ok": True, "msg": "حفظت التوكن%s — الحين افتح البوت بتيليجرام واكتب /start، وبيطلع لك هنا تختاره" %
                (" (@%s)" % me["username"] if me.get("username") else "")}
    if "learn_po" in d:
        if PRE["running"]:
            return {"ok": False, "msg": "التعلّم شغّال من قبل"}
        threading.Thread(target=learn_from_archive, kwargs={"log": lambda *a: None}, daemon=True).start()
        return {"ok": True, "msg": "بدأ التعلّم من أرشيف بوكت (بالخلفية)"}
    if "backtest" in d:
        if BT.get("running"):
            return {"ok": False, "msg": "الاختبار شغّال"}

        def run():
            BT.clear()
            BT["running"] = True
            try:
                backtest(log=lambda *a: None)
            finally:
                BT["running"] = False
        threading.Thread(target=run, daemon=True).start()
        return {"ok": True, "msg": "بدأ الاختبار الأمين (ياخذ دقايق)"}
    if "deep" in d:
        f = FEED_REF[0]
        if not isinstance(f, POFeed) or not f.authed:
            return {"ok": False, "msg": "لازم تكون متصل ببوكت"}
        if DEEP["running"]:
            return {"ok": False, "msg": "يجيب التاريخ من قبل"}
        threading.Thread(target=deep_history, args=(f, max(1, min(48, int(d["deep"] or DEEP_HOURS or 6)))), daemon=True).start()
        return {"ok": True, "msg": "يجيب شارتات بوكت القديمة بالخلفية"}
    if "learn" in d:
        days = int(d["learn"])
        if days not in (60, 100):
            return {"ok": False, "msg": "60 أو 100 يوم"}
        if PRE["running"]:
            return {"ok": False, "msg": "التعلّم شغّال من قبل"}
        threading.Thread(target=pretrain, args=(days, None, lambda *a: None), daemon=True).start()
        return {"ok": True, "msg": "بدأ التعلّم من آخر %d يوم (يكمل بالخلفية)" % days}
    return {"ok": False, "msg": "طلب غير معروف"}


class Handler(BaseHTTPRequestHandler):
    def log_message(s, *a):
        pass

    def _send(s, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        s.send_response(code)
        s.send_header("Content-Type", ctype)
        s.send_header("Content-Length", str(len(b)))
        s.send_header("Cache-Control", "no-store")
        s.end_headers()
        s.wfile.write(b)

    def _host_ok(s):
        """حماية: الصفحة تفتح بس من جهازك (يمنع موقع خبيث يوصل لها بحيلة DNS rebinding)."""
        h = (s.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        return h in ("localhost", "127.0.0.1", "::1")

    def do_GET(s):
        if not s._host_ok():
            return s._send(403, '{"err":"host"}')
        path = s.path.split("?")[0]
        if path == "/":
            return s._send(200, PAGE.replace("__TOKEN__", API_TOKEN), "text/html; charset=utf-8")
        if path == "/api":
            if s.headers.get("X-Token") != API_TOKEN:
                return s._send(403, '{"err":"token"}')
            return s._send(200, json.dumps(api_state(), ensure_ascii=False, default=str))
        if path == "/journal.csv":
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(s.path).query)
            if (q.get("k") or [""])[0] != API_TOKEN:
                return s._send(403, '{"err":"token"}')
            s.send_response(200)
            b = journal_csv().encode("utf-8")
            s.send_header("Content-Type", "text/csv; charset=utf-8")
            s.send_header("Content-Disposition", 'attachment; filename="zintchi_journal.csv"')
            s.send_header("Content-Length", str(len(b)))
            s.end_headers()
            s.wfile.write(b)
            return
        if path == "/logo.png" and os.path.exists("logo.png"):
            with open("logo.png", "rb") as f:
                return s._send(200, f.read(), "image/png")
        s._send(404, '{"err":"404"}')

    def do_POST(s):
        if not s._host_ok() or s.path != "/set" or s.headers.get("X-Token") != API_TOKEN:
            return s._send(403, '{"ok":false,"msg":"ممنوع"}')
        n = int(s.headers.get("Content-Length") or 0)
        if n > 16384:
            return s._send(413, '{"ok":false,"msg":"كبير"}')
        try:
            d = json.loads(s.rfile.read(n).decode("utf-8") or "{}")
            r = handle_set(d)
        except Exception as e:
            r = {"ok": False, "msg": "خطأ: %s" % e}
        s._send(200, json.dumps(r, ensure_ascii=False))


PAGE = r"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Zintchi Pocket</title>
<style>
:root{--bg:#0b0c10;--card:#14161c;--line:#252833;--tx:#e8e9ee;--mut:#8a8f9c;--up:#19c37d;--dn:#ef4444;--acc:#6d8cff;--warn:#f5a524}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.6 system-ui,"Segoe UI",Tahoma,sans-serif}
.w{max-width:1100px;margin:auto;padding:14px}
.top{display:flex;align-items:center;gap:12px;margin-bottom:12px}.top b{font-size:20px;letter-spacing:1px}.top small{color:var(--acc);margin-inline-start:6px}
.pill{margin-inline-start:auto;padding:5px 12px;border-radius:99px;background:#1b1e27;border:1px solid var(--line);font-size:13px}
.pill.ok{color:var(--up);border-color:#19c37d55}.pill.bad{color:var(--dn);border-color:#ef444455}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px;margin-bottom:12px}
h2{font-size:15px;margin:0 0 10px;display:flex;justify-content:space-between;align-items:center;gap:8px}
.mut{color:var(--mut);font-size:13px}.up{color:var(--up)}.dn{color:var(--dn)}.warn{color:var(--warn)}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;text-align:center}.stats div{background:#0f1117;border-radius:12px;padding:8px}
.stats b{display:block;font-size:20px}
.auto{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.sw{position:relative;width:64px;height:34px;flex:none}.sw input{display:none}.sw i{position:absolute;inset:0;background:#2a2e3a;border-radius:99px;cursor:pointer;transition:.2s}
.sw i:after{content:"";position:absolute;top:4px;right:4px;width:26px;height:26px;border-radius:50%;background:#fff;transition:.2s}
.sw input:checked+i{background:var(--up)}.sw input:checked+i:after{right:34px}
input,textarea,select{background:#0f1117;color:var(--tx);border:1px solid var(--line);border-radius:10px;padding:8px;font:inherit}
textarea{width:100%;min-height:70px;direction:ltr}
button{font:inherit;border:0;border-radius:10px;padding:9px 14px;cursor:pointer;background:#232736;color:var(--tx)}
button.main{background:var(--acc);color:#fff}button.b{background:var(--up);color:#062}button.s{background:var(--dn);color:#fff}
button:disabled{opacity:.5}
.mk{border:1px solid var(--line);border-radius:14px;padding:12px;background:#10121a}
.mk .hd{display:flex;justify-content:space-between;align-items:center}.mk .nm{font-weight:700}
.sig{margin:8px 0;padding:10px;border-radius:12px;text-align:center;font-size:18px;font-weight:700;background:#191c26}
.sig.BUY{background:#19c37d22;color:var(--up)}.sig.SELL{background:#ef444422;color:var(--dn)}
.hz{display:flex;gap:4px;margin:6px 0}.hz span{flex:1;text-align:center;font-size:11px;padding:3px 0;border-radius:6px;background:#191c26}
.hz span.ok.BUY{color:var(--up)}.hz span.ok.SELL{color:var(--dn)}.hz span.no{color:#555}
.btns{display:flex;gap:8px}.btns button{flex:1}
canvas{width:100%;height:90px;display:block}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:6px 4px;border-bottom:1px solid var(--line);text-align:start}
.bar{height:6px;background:#222632;border-radius:9px;overflow:hidden}.bar i{display:block;height:100%;background:var(--acc)}
.tabs{display:flex;gap:6px;margin-bottom:12px;flex-wrap:wrap}.tabs button.on{background:var(--acc);color:#fff}
.hide{display:none}.toast{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);background:#1d2130;border:1px solid var(--line);padding:10px 16px;border-radius:12px;display:none;z-index:9}
.steps{padding-inline-start:20px;margin:6px 0}.steps code,code{background:#0b0c10;padding:1px 6px;border-radius:6px;direction:ltr;display:inline-block}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:6px 0}
details{margin-top:6px;font-size:13px}summary{cursor:pointer;color:var(--acc)}details ul{margin:4px 0;padding-inline-start:18px}
.pend{color:var(--warn);font-size:13px;text-align:center}
</style></head><body><div class="w">
<div class="top"><svg width="36" height="24" viewBox="0 0 200 132"><path fill="#6d8cff" fill-rule="evenodd" d="M100 2 192 32 192 88 100 118 8 88 8 32Z M100 16 178 41 178 79 100 104 22 79 22 41Z"/><path fill="#e8e9ee" d="M46 27H156L160 23V41L88 80H150L156 76V95H44L40 99V80L112 41H52L46 45Z"/></svg>
<b>ZINTCHI<small>POCKET 3</small></b><span class="pill" id="st">…</span></div>

<div class="card hide" id="link"><h2>🔗 اربط حساب Pocket Option (ديمو)</h2>
<ol class="steps"><li>افتح pocketoption.com بالكمبيوتر وسجّل دخول، وخلّ الحساب على <b>Demo</b>.</li>
<li><code>F12</code> ← Network ← WS ← حدّث الصفحة <code>F5</code> ← اضغط <code>socket.io</code> ← Messages.</li>
<li>اكتب <code>auth</code> بخانة الفلتر ← كليك يمين على الرسالة ← Copy message ← الصقها تحت.</li></ol>
<div class="mut">يقبل الرسالة كاملة أو التوكن بس. بعد الربط لا تسوي تسجيل خروج من الموقع.</div>
<textarea id="ssid" placeholder="الصق رسالة auth أو التوكن"></textarea>
<div class="row"><button class="main" id="linkB">ربط الحساب</button><span id="linkM" class="mut"></span></div></div>

<div class="card"><div class="auto">
<label class="sw"><input type="checkbox" id="auto"><i></i></label>
<div style="flex:1;min-width:200px"><b style="font-size:17px">التداول التلقائي</b><div class="mut" id="autoTx">البوت يختار السوق والاتجاه ومدة الصفقة، ويضغط شراء/بيع بنفسه (ديمو فقط).</div></div>
<div class="row"><span class="mut">المبلغ $</span><input id="amt" type="number" min="1" step="1" style="width:90px"><button id="amtB">حفظ</button></div>
</div><div class="stats" style="margin-top:12px">
<div><span class="mut">الرصيد</span><b id="bal">—</b></div><div><span class="mut">صفقات اليوم</span><b id="tn">0</b></div>
<div><span class="mut">نسبة الفوز</span><b id="tr">—</b></div><div><span class="mut">صافي اليوم</span><b id="tp">0</b></div></div></div>

<div class="tabs"><button class="on" data-t="mk">📡 الأسواق</button><button data-t="tr">📒 صفقاتي</button><button data-t="bt">🤖 البوتات</button><button data-t="jr">📓 الدفتر</button><button data-t="ln">🧠 التعلّم</button><button data-t="se">⚙️ الإعدادات</button></div>

<div id="t_mk"><div class="grid" id="mks"></div></div>
<div id="t_tr" class="hide"><div class="card"><h2>صفقات اليوم</h2><table><thead><tr><th>الوقت</th><th>السوق</th><th>الاتجاه</th><th>المدة</th><th>النتيجة</th><th></th></tr></thead><tbody id="trs"></tbody></table></div></div>
<div id="t_bt" class="hide"><div class="card"><h2>البوتات — كل بوت يتعلّم نسبة نجاحه لكل مدة <span class="mut">الوزن = قد إيش النظام يسمع له</span></h2><table><thead><tr><th>البوت</th><th>دقته (أوضح مدة)</th><th>الوزن</th><th>قراءات</th></tr></thead><tbody id="bts"></tbody></table></div>
<div class="card"><h2>أقوى أنماط الشموع اللي تعلّمها</h2><table><thead><tr><th>النمط</th><th>الإطار</th><th>المدة</th><th>نجاحه</th><th>مرات</th></tr></thead><tbody id="pts"></tbody></table></div></div>
<div id="t_jr" class="hide"><div class="card"><h2>📓 دفتر الصح والغلط <a id="jcsv" class="mut" href="#">⬇️ تحميل CSV</a></h2>
<div class="mut">كل إشارة وكل صفقة تنحفظ بأسبابها، وبعد ما تخلص: صح ولا غلط، والدرس. والبوت يرجع لهالدفتر قبل كل قرار (المواقف المشابهة).</div>
<div class="stats" id="jst" style="margin:10px 0"></div><div class="grid" id="jls"></div></div>
<div class="card"><h2>آخر القرارات</h2><table><thead><tr><th>الوقت</th><th>السوق</th><th>القرار</th><th>النتيجة والدرس</th></tr></thead><tbody id="jrs"></tbody></table></div></div>
<div id="t_ln" class="hide"><div class="card"><h2>التعلّم لكل مدة صفقة <span class="mut" id="lnS"></span></h2>
<div class="mut">كل 5 ثواني يتوقع لكل سوق، وبعد ما تنتهي المدة يشوف هل صدق. المدة تصير «جاهزة» بعد ما يتأكد منها بعدد كافي من التقييمات. التلقائي يدخل بس بالمدد الجاهزة.</div>
<table><thead><tr><th>المدة</th><th>الدقة</th><th>آخر 400</th><th>تقييمات</th><th>صفقات حقيقية</th><th>الحالة</th></tr></thead><tbody id="hzs"></tbody></table></div>
<div class="card"><h2>🗄 أرشيف شارتات بوكت <span class="mut" id="dpM"></span></h2><div class="mut">كل سعر يشوفه البوت من بوكت ينحفظ هنا (شموع 5ث). مع الوقت يصير عندك أرشيف شارتات OTC حقيقي من بوكت نفسها يتعلم منه البوت.</div>
<table><thead><tr><th>السوق</th><th>شموع</th><th>ساعات</th><th>من</th><th>إلى</th></tr></thead><tbody id="ars"></tbody></table>
<div class="row"><button id="dp">جيب شارتات قديمة من بوكت</button><button id="lpo">تعلّم من الأرشيف</button><button class="main" id="btB">🧪 اختبار أمين</button></div><div id="btR" class="mut"></div></div>
<div class="card"><h2>⏱ توقيت الدخول (يتعلّمه بنفسه)</h2><div class="mut">لكل إشارة يجرب على الورق: دخول فوري، انتظار ارتداد، بداية شمعة جديدة — ويستخدم الأفضل بعد 40 تجربة.</div>
<table><thead><tr><th>المدة</th><th>فوري</th><th>ارتداد</th><th>شمعة</th><th>المستخدم</th></tr></thead><tbody id="tms"></tbody></table></div>
<div class="card"><h2>تعلّم من التاريخ</h2><div class="mut">يحمّل أسعار آخر 60 أو 100 يوم ويعيشها لحظة بلحظة عشان البوتات تتعلّم. ياخذ وقت (يكمل بالخلفية).</div>
<div class="row"><button id="l60">آخر 60 يوم</button><button id="l100">آخر 100 يوم</button><span id="preM" class="mut"></span></div></div></div>
<div id="t_se" class="hide"><div class="card"><h2>✈️ ربط تيليجرام <span class="mut" id="tgS"></span></h2>
<div class="row"><input id="tgT" placeholder="توكن البوت من @BotFather" style="flex:1;min-width:220px;direction:ltr"><input id="tgC" placeholder="Chat ID (اختياري)" style="width:150px;direction:ltr"><button class="main" id="tgB">ربط</button></div>
<div id="tgSeen" class="row"></div></div><div class="card"><h2>الإعدادات</h2><div id="ses"></div><div class="row"><button class="main" id="seB">حفظ</button><button id="relink">ربط توكن جديد</button></div></div></div>
<div class="mut" style="text-align:center;margin-top:10px">ديمو فقط · التداول فيه مخاطرة، والنتائج السابقة ما تضمن اللي جاي.</div>
</div><div class="toast" id="toast"></div>
<script>
const OPEN_D={};const TOKEN="__TOKEN__",$=i=>document.getElementById(i);let D=null,tab="mk",amtTouched=false,arm=null,armT=0;
const LBL={AUTO:"التداول التلقائي",AMOUNT:"مبلغ الصفقة $",WATCH_N:"عدد الأسواق",MIN_PAYOUT:"أقل عائد (0.80 = 80%)",MIN_CONF:"أقل ثقة للدخول (0.57 = 57%)",MIN_EVAL:"تقييمات قبل اعتماد المدة",MAX_OPEN:"أقصى صفقات مفتوحة",MAX_PER_HOUR:"أقصى صفقات بالساعة",DAILY_STOP_LOSS:"حد الخسارة اليومي $",DAILY_TAKE_PROFIT:"هدف الربح اليومي $",LOSS_STREAK_PAUSE:"خسائر ورا بعض قبل الراحة",PAUSE_MIN:"دقايق الراحة",TG_SIGNALS:"رسائل تيليجرام",MIN_EXP:"دفتر الخبرة: أقل نجاح بالمواقف المشابهة (0.45)",MIN_AGREE:"الحكم: أقل اتفاق بين المحللين (0.58 = 58%)",ENTRY_SMART:"توقيت الدخول الذكي",DEEP_HOURS:"ساعات شارت قديم يجيبها من بوكت",ARCHIVE_DAYS:"أيام حفظ الأرشيف"};
function toast(t){const e=$("toast");e.textContent=t;e.style.display="block";clearTimeout(e._t);e._t=setTimeout(()=>e.style.display="none",3000)}
async function post(b){const r=await fetch("/set",{method:"POST",headers:{"Content-Type":"application/json","X-Token":TOKEN},body:JSON.stringify(b)});return r.json()}
const dur=s=>s<60?s+"ث":(s/60)+"د",esc=t=>String(t??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
document.querySelectorAll(".tabs button").forEach(b=>b.onclick=()=>{tab=b.dataset.t;document.querySelectorAll(".tabs button").forEach(x=>x.classList.toggle("on",x==b));["mk","tr","bt","jr","ln","se"].forEach(k=>$("t_"+k).classList.toggle("hide",k!=tab));if(tab=="se")drawSet()});
function drawCandles(cv,cs){const r=devicePixelRatio||1,W=cv.clientWidth,H=cv.clientHeight;cv.width=W*r;cv.height=H*r;const g=cv.getContext("2d");g.scale(r,r);g.clearRect(0,0,W,H);if(!cs||cs.length<2)return;
 let hi=Math.max(...cs.map(c=>c[1])),lo=Math.min(...cs.map(c=>c[2]));if(hi==lo){hi+=1e-6;lo-=1e-6}const y=v=>4+(H-8)*(hi-v)/(hi-lo),w=W/cs.length;
 cs.forEach((c,i)=>{const up=c[3]>=c[0];g.strokeStyle=g.fillStyle=up?"#19c37d":"#ef4444";const x=i*w+w/2;g.beginPath();g.moveTo(x,y(c[1]));g.lineTo(x,y(c[2]));g.stroke();const t=y(Math.max(c[0],c[3])),b=y(Math.min(c[0],c[3]));g.fillRect(i*w+w*.18,t,w*.64,Math.max(1,b-t))})}
function trade(sym,sig,btn){const k=sym+sig;if(arm!==k||Date.now()-armT>3000){arm=k;armT=Date.now();toast("اضغط مرة ثانية للتأكيد");return}arm=null;
 post({trade:{sym,sig}}).then(r=>{toast(r.ok?"📤 "+r.msg:"❌ "+r.msg);tick()})}
function render(){const d=D,f=d.feed||{};const st=$("st");
 st.textContent=d.sim?"● محاكاة":(f.authed?"● متصل بالديمو":"● "+d.conn);st.className="pill "+(f.authed?"ok":"bad");
 $("link").classList.toggle("hide",!(d.need_ssid||(f&&f.unauth)));
 if(d.error&&!f.authed&&!$("linkM").textContent)$("linkM").textContent="⚠️ "+d.error;
 $("auto").checked=d.auto;$("autoTx").innerHTML=d.auto?(d.risk?'<span class="warn">⏸ '+esc(d.risk)+"</span>":'<span class="up">🤖 شغّال — يدور على أفضل فرصة ويدخلها بنفسه</span>'):"البوت يختار السوق والاتجاه ومدة الصفقة، ويضغط شراء/بيع بنفسه (ديمو فقط).";
 if(!amtTouched)$("amt").value=d.settings.AMOUNT;
 $("bal").textContent=f.balance!=null?"$"+Number(f.balance).toLocaleString("en",{maximumFractionDigits:2}):"—";
 const t=d.today;$("tn").textContent=t.n;$("tr").textContent=t.rate!=null?t.rate+"%":"—";$("tp").textContent=(t.pnl>=0?"+":"")+t.pnl+"$";$("tp").className=t.pnl>=0?"up":"dn";
 if(tab=="mk"){const box=$("mks");if(!d.markets.length)box.innerHTML='<div class="card mut">'+(f.authed?"ينتظر أسعار الأسواق…":"ينتظر الاتصال…")+"</div>";else{
  box.innerHTML=d.markets.map((m,i)=>{const b=m.best,ready=(m.hz||[]).filter(h=>h.ok).length;
   const sig=b?`<div class="sig ${b.dir}">${b.dir=="BUY"?"▲ شراء":"▼ بيع"} · ${dur(b.h)} · ${b.conf}%</div>`:`<div class="sig">${m.hz?(ready?"ما فيه فرصة قوية الحين":"يتعلّم… (المدد الجاهزة: "+ready+")"):"يجمع بيانات…"}</div>`;
   const hz=(m.hz||[]).map(h=>`<span class="${h.ok?"ok":"no"} ${h.dir}" title="${h.ok?"جاهزة":"لسا تتعلم"}">${dur(h.h)}<br>${h.ok?(h.dir=="BUY"?"▲":"▼")+Math.round(h.conf):"·"}</span>`).join("");
   return `<div class="mk"><div class="hd"><span class="nm">${esc(m.name)}</span><span class="mut">${m.pay?Math.round(m.pay*100)+"%":""} · ${m.price??"—"}</span></div>
   <canvas id="cv${i}"></canvas>${sig}<div class="hz">${hz}</div>
   <div class="mut" style="min-height:20px">${b?"💡 "+esc(b.why):esc((m.patterns||[]).join("، "))}</div>
   ${m.pending?`<div class="pend">${esc(m.pending)}</div>`:""}
   ${m.story&&m.story.length?`<details${OPEN_D[m.sym]?" open":""} data-s="${m.sym}"><summary>🧠 قراءة الشموع: ${esc(m.cverdict)}</summary><ul>${m.story.map(x=>"<li>"+esc(x)+"</li>").join("")}</ul>${m.judge&&m.judge.length?"<b>⚖️ الحكم</b><ul>"+m.judge.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>":""}</details>`:""}
   <div class="btns"><button class="b" onclick="trade('${m.sym}','BUY')">▲ شراء</button><button class="s" onclick="trade('${m.sym}','SELL')">▼ بيع</button></div></div>`}).join("");
  d.markets.forEach((m,i)=>drawCandles($("cv"+i),m.candles));
  box.querySelectorAll("details").forEach(e=>e.ontoggle=()=>{OPEN_D[e.dataset.s]=e.open})}}
 if(tab=="tr")$("trs").innerHTML=d.trades.map(r=>{const res=r.result=="win"?`<b class="up">ربح ${r.profit>0?"+":""}${r.profit}$</b>`:r.result=="loss"?`<b class="dn">خسارة ${r.profit}$</b>`:r.result=="tie"?"تعادل":r.status=="rejected"||r.status=="noreply"?`<span class="warn">رفض: ${esc(r.msg)}</span>`:'<span class="mut">مفتوحة…</span>';
  return `<tr><td>${r.t}</td><td>${esc(r.asset)}</td><td class="${r.sig=="BUY"?"up":"dn"}">${r.sig=="BUY"?"▲ شراء":"▼ بيع"}</td><td>${dur(r.dur)}</td><td>${res}</td><td class="mut">${r.kind=="auto"?"🤖":"👆"}</td></tr>`}).join("")||'<tr><td colspan="6" class="mut">ما فيه صفقات اليوم</td></tr>';
 if(tab=="bt"){$("bts").innerHTML=d.brain.bots.map(b=>`<tr><td>${esc(b.name)}</td><td>${b.acc!=null?(b.acc>=50?'<span class="up">يصدق '+b.acc+"%</span>":'<span class="warn">عكسي: يغلط '+(100-b.acc).toFixed(1)+"% (النظام يعكس رأيه)</span>")+' <span class="mut">('+dur(b.best_h)+")</span>":'<span class="mut">يتعلّم…</span>'}</td><td style="width:30%"><div class="bar"><i style="width:${Math.min(100,b.weight*3)}%"></i></div></td><td class="mut">${b.n}</td></tr>`).join("");
  $("pts").innerHTML=d.brain.patterns.map(p=>`<tr><td>${esc(p.k)}</td><td>${dur(p.tf)}</td><td>${dur(p.h)}</td><td class="${p.acc>=55?"up":p.acc<=45?"dn":""}">${p.acc}%</td><td class="mut">${p.n}</td></tr>`).join("")||'<tr><td colspan="5" class="mut">لسا يجمع (يحتاج 40 مرة لكل نمط)</td></tr>'}
 if(tab=="jr")drawJr();
 if(tab=="se"){$("tgS").textContent=d.tg.on?"✅ مربوط":"غير مربوط";$("tgSeen").innerHTML=Object.entries(d.tg_seen||{}).map(([c,n])=>`<button onclick="$('tgC').value='${esc(c)}';$('tgB').click()">اختر: ${esc(n||c)} (${esc(c)})</button>`).join("")}
 if(tab=="ln"){$("lnS").textContent="مواقف تعلّمها: "+d.brain.samples.toLocaleString()+(d.brain.pre_samples?" · من التاريخ: "+d.brain.pre_samples.toLocaleString():"")+" · ذاكرة: "+d.brain.mem;
  $("hzs").innerHTML=d.brain.horizons.map(h=>`<tr><td><b>${dur(h.h)}</b></td><td>${h.acc!=null?h.acc+"%":"—"}${h.pre_acc!=null?'<div class="mut">تاريخ: '+h.pre_acc+"%</div>":""}</td><td>${h.recent!=null?h.recent+"%":"—"}</td><td>${h.n}</td><td>${h.trades[1]?h.trades[0]+"/"+h.trades[1]:"—"}</td><td>${h.blocked?'<span class="dn">موقوفة (خسرانة)</span>':h.ready?'<span class="up">✅ جاهزة</span>':'<span class="mut">⏳ باقي '+h.need+"</span>"}</td></tr>`).join("");
  $("preM").textContent=d.pre.running?("⏳ "+d.pre.pct+"% — "+d.pre.msg):d.pre.msg;$("l60").disabled=$("l100").disabled=$("lpo").disabled=d.pre.running;
  $("ars").innerHTML=(d.archive||[]).map(a=>`<tr><td>${esc(a.sym)}</td><td>${a.n.toLocaleString()} (${dur(a.per)})</td><td>${a.hours}</td><td class="mut">${a.from}</td><td class="mut">${a.to}</td></tr>`).join("")||'<tr><td colspan="5" class="mut">الأرشيف فاضي — يمتلي لحاله وهو شغّال</td></tr>';
  $("dpM").textContent=d.deep.running?"⏳ "+d.deep.msg:d.deep.msg;$("dp").disabled=d.deep.running;
  const bt=d.bt||{};$("btB").disabled=!!bt.running;$("btR").innerHTML=bt.running?"⏳ يختبر…":bt.verdict?`<b>${esc(bt.verdict)}</b><br>صفقات افتراضية على بيانات ما شافها: ${bt.trades} · فوز ${bt.rate??"—"}% (أسوأ تقدير ${bt.lo95??"—"}%) · نقطة التعادل ${bt.breakeven}% · الربح لكل 1$: ${bt.pnl} <span class="mut">(${esc(bt.at||"")})</span>`:"";
  const pc=v=>v&&v.n?`${v.rate}% <span class="mut">(${v.n})</span>`:'<span class="mut">—</span>';
  $("tms").innerHTML=(d.timer||[]).map(r=>`<tr><td><b>${dur(r.h)}</b></td><td>${pc(r.now)}</td><td>${pc(r.pullback)}</td><td>${pc(r.candle)}</td><td>${esc(r.best)}</td></tr>`).join("")}}
function drawJr(){const j=D.journal;if(!j)return;const st=k=>{const x=j[k];return `<div><span class="mut">${x.name}</span><b>${x.rate!=null?x.rate+"%":"—"}</b><span class="mut">✅${x.w} · ❌${x.l}</span></div>`};
 $("jst").innerHTML=st("signal")+st("trade");$("jcsv").href="/journal.csv?k="+TOKEN;
 const lst=(t,a)=>`<div class="mk"><b>${t}</b><ul style="margin:6px 0;padding-inline-start:18px">${a.map(x=>"<li>"+esc(x.name)+` <span class="mut">(${x.n})</span></li>`).join("")||'<li class="mut">لسا</li>'}</ul></div>`;
 $("jls").innerHTML=lst("🏅 المحللين اللي نجحوا أكثر",j.credit)+lst("⚠️ المحللين اللي خذلوه أكثر",j.blame)+lst("🕯 الأنماط اللي خذلته أكثر",j.badpat);
 $("jrs").innerHTML=j.rows.map(r=>`<tr><td class="mut">${r.t}<br>${r.kind=="trade"?"🤖 صفقة":"🔔 إشارة"}</td><td>${esc(r.asset)}</td><td class="${r.dir=="BUY"?"up":"dn"}">${r.dir=="BUY"?"▲ شراء":"▼ بيع"} ${dur(r.h)}${r.conf?'<br><span class="mut">'+r.conf+"%</span>":""}</td><td>${r.result?esc(r.lesson):'<span class="mut">⏳ ينتظر النتيجة</span>'}${r.story.length||r.judge.length?`<details><summary>التفكير</summary><ul>${r.story.concat(r.judge).map(x=>"<li>"+esc(x)+"</li>").join("")}</ul></details>`:""}</td></tr>`).join("")||'<tr><td colspan="4" class="mut">الدفتر فاضي — يمتلي لحاله لما يطلع إشارات</td></tr>'}
function drawSet(){if(!D)return;$("ses").innerHTML=Object.entries(D.settings).map(([k,v])=>`<div class="row"><span style="flex:1">${LBL[k]||k}</span>`+(typeof v=="boolean"?`<input type="checkbox" data-k="${k}" ${v?"checked":""}>`:`<input data-k="${k}" value="${v}" style="width:110px">`)+"</div>").join("")}
$("seB").onclick=async()=>{const s={};document.querySelectorAll("#ses [data-k]").forEach(e=>s[e.dataset.k]=e.type=="checkbox"?e.checked:e.value);const r=await post({set:s});toast(r.ok?"تم الحفظ ✓":"❌ "+r.msg);tick()};
$("tgB").onclick=async()=>{const r=await post({tg:{token:$("tgT").value.trim(),chat:$("tgC").value.trim()}});toast((r.ok?"✅ ":"❌ ")+r.msg);if(r.ok)$("tgT").value="";tick()};
$("relink").onclick=()=>{$("link").classList.remove("hide");$("ssid").focus()};
$("auto").onchange=async e=>{const r=await post({set:{AUTO:e.target.checked}});toast(r.ok?(e.target.checked?"🤖 التلقائي شغّال":"⏸ التلقائي واقف"):"❌ "+r.msg);tick()};
$("amt").oninput=()=>amtTouched=true;$("amtB").onclick=async()=>{const r=await post({set:{AMOUNT:$("amt").value}});amtTouched=false;toast(r.ok?"تم ✓":"❌ "+r.msg);tick()};
$("dp").onclick=async()=>{const r=await post({deep:0});toast(r.msg);tick()};$("lpo").onclick=async()=>{const r=await post({learn_po:1});toast(r.msg);tick()};$("btB").onclick=async()=>{const r=await post({backtest:1});toast(r.msg);tick()};
$("l60").onclick=async()=>{const r=await post({learn:60});toast(r.msg);tick()};$("l100").onclick=async()=>{const r=await post({learn:100});toast(r.msg);tick()};
$("linkB").onclick=async()=>{const v=$("ssid").value.trim();if(!v){$("linkM").textContent="الصق رسالة auth أو التوكن";return}
 $("linkM").textContent="⏳ يدخل المنصة ويتأكد… (لين 30 ثانية)";$("linkB").disabled=true;let r;try{r=await post({po:{ssid:v}})}catch(_){r={ok:false,msg:"تعذّر الاتصال بالبوت"}}
 $("linkB").disabled=false;$("linkM").textContent=(r.ok?"✅ ":"❌ ")+r.msg;if(r.ok){$("ssid").value="";setTimeout(tick,1000)}};
async function tick(){try{const r=await fetch("/api",{headers:{"X-Token":TOKEN}});D=await r.json();render()}catch(e){$("st").textContent="● البوت مو شغّال";$("st").className="pill bad"}}
tick();setInterval(tick,2000);
</script></body></html>"""


# ============ التشغيل ============
def serve():
    for port in (PORT, PORT + 1, PORT + 2, PORT + 3):
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            httpd.daemon_threads = True
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            return port
        except OSError:
            continue
    raise SystemExit("كل المنافذ 8000-8003 مشغولة — سكّر النسخة القديمة من البوت")


def main():
    global NOTIFY
    if "--test" in sys.argv:
        run_tests()
        return
    load_settings()
    brain_load()
    if "--import" in sys.argv:          # python pocket_bot.py --import chart.csv EURUSD_otc
        i = sys.argv.index("--import")
        path = sys.argv[i + 1]
        sym = sys.argv[i + 2] if len(sys.argv) > i + 2 else os.path.splitext(os.path.basename(path))[0]
        import_csv(path, sym)
        learn_from_archive([sym])
        return
    if "--learn-po" in sys.argv:
        learn_from_archive()
        return
    if "--backtest" in sys.argv:
        print("اختبار أمين على أرشيف بوكت (يتعلم من أول 60% ويتداول افتراضيًا على الباقي)…")
        r = backtest()
        print(json.dumps({k: v for k, v in r.items() if k != "running"}, ensure_ascii=False, indent=1))
        return
    if "--learn" in sys.argv:
        i = sys.argv.index("--learn")
        days = int(sys.argv[i + 1]) if len(sys.argv) > i + 1 and sys.argv[i + 1].isdigit() else 60
        print("يتعلّم من آخر %d يوم (أول مرة ياخذ وقت للتحميل)…" % days)
        pretrain(days)
        return
    NOTIFY = Telegram()
    port = serve()
    url = "http://localhost:%d" % port
    print("Zintchi Pocket %s — الصفحة: %s %s" % (VERSION, url, "(محاكاة)" if SIM else ""))
    if not SIM and not PO_SSID:
        print("افتح الصفحة واربط حساب الديمو.")
    threading.Thread(target=loop, daemon=True).start()
    if "--no-browser" not in sys.argv:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    notify("🚀 <b>Zintchi Pocket %s اشتغل</b>\nالتلقائي: %s · /status للحالة" % (VERSION, "شغّال 🤖" if AUTO else "واقف ⏸"))
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("يحفظ التعلّم…")
        brain_save()


# ============ الاختبارات ============
def _fake_po_server(got, ev):
    """سيرفر وهمي بنفس بروتوكول Pocket Option (Socket.IO على WebSocket)."""
    import socketserver

    def ws_send(sock, data, op):
        b = data.encode() if isinstance(data, str) else data
        hdr = bytes([0x80 | op]) + (bytes([len(b)]) if len(b) < 126 else bytes([126]) + struct.pack(">H", len(b)) if len(b) < 65536 else bytes([127]) + struct.pack(">Q", len(b)))
        sock.sendall(hdr + b)

    def ev_bin(sock, name, obj):
        ws_send(sock, '451-["%s",{"_placeholder":true,"num":0}]' % name, 1)
        ws_send(sock, b"\x04" + json.dumps(obj).encode(), 2)

    class H(socketserver.BaseRequestHandler):
        def handle(self):
            sk = self.request
            buf = b""
            while b"\r\n\r\n" not in buf:
                buf += sk.recv(4096)
            hdrs = dict(l.split(": ", 1) for l in buf.decode().split("\r\n")[1:] if ": " in l)
            got.append(("origin", hdrs.get("Origin")))
            acc = base64.b64encode(hashlib.sha1((hdrs["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
            sk.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n" % acc).encode())
            ws_send(sk, '0{"sid":"a","pingInterval":25000}', 1)
            rest = b""

            def rd(n):
                nonlocal rest
                while len(rest) < n:
                    c = sk.recv(65536)
                    if not c:
                        raise ConnectionError()
                    rest += c
                o, rest = rest[:n], rest[n:]
                return o
            try:
                while True:
                    h = rd(2)
                    op, ln = h[0] & 0x0F, h[1] & 0x7F
                    if ln == 126:
                        ln = struct.unpack(">H", rd(2))[0]
                    mk = rd(4)
                    d = bytes(b ^ mk[i % 4] for i, b in enumerate(rd(ln)))
                    if op == 8:
                        return
                    t = d.decode()
                    got.append(("in", t))
                    if t == "40":
                        ws_send(sk, '40{"sid":"b"}', 1)
                    elif t.startswith('42["auth"'):
                        a = json.loads(t[2:])[1]
                        got.append(("auth", a))
                        if "rejall" in a["session"] or ("plat1only" in a["session"] and a.get("platform") != 1):
                            ws_send(sk, '42["NotAuthorized",{}]', 1)
                            continue
                        ev_bin(sk, "successauth", {"id": "u1"})
                        ev_bin(sk, "updateAssets", [[1, "EURUSD_otc", "EUR/USD (OTC)", "currency", 2, 92, 60, 30, 3, 0, 170, 0, [], 1, True],
                                                    [2, "GBPUSD_otc", "GBP/USD (OTC)", "currency", 2, 90, 60, 30, 3, 0, 170, 0, [], 1, True],
                                                    [3, "BTCUSD", "Bitcoin", "cryptocurrency", 2, 70, 60, 30, 3, 0, 170, 0, [], 1, True],
                                                    [4, "AUDCAD_otc", "AUD/CAD (OTC)", "currency", 2, 91, 60, 30, 3, 0, 170, 0, [], 1, False]])
                        ev_bin(sk, "successupdateBalance", {"isDemo": 0 if ev.get("real") else 1, "balance": 50000})
                        ws_send(sk, "2", 1)
                    elif t.startswith('42["changeSymbol"') and ev.get("silent"):
                        continue
                    elif t.startswith('42["loadHistoryPeriod"'):
                        q = json.loads(t[2:])[1]
                        ev_bin(sk, "loadHistoryPeriod", {"asset": q["asset"], "period": 5,
                                                         "data": [{"time": q["time"] - 1000 + i * 5, "open": 1.08, "close": 1.0801, "high": 1.0802, "low": 1.0799}
                                                                  for i in range(200)]})
                    elif t.startswith('42["changeSymbol"'):
                        a = json.loads(t[2:])[1]["asset"]
                        now = time.time()
                        ev_bin(sk, "updateHistoryNewFast", {"asset": a, "period": 5,
                                                            "history": [[now - 3000 + i, 1.08 + 0.0002 * math.sin(i / 40.0)] for i in range(0, 3000, 1)]})
                        for k in range(3):
                            ev_bin(sk, "updateStream", [[a, time.time(), 1.0805 + 0.0001 * k]])
                    elif t.startswith('42["openOrder"'):
                        o = json.loads(t[2:])[1]
                        got.append(("order", o))
                        if o["amount"] == 13:
                            ev_bin(sk, "failopenOrder", {"requestId": o["requestId"], "error": "amount_too_low"})
                        elif o["amount"] == 11:   # مثل بوكت أحيانًا: النتيجة تجي بقائمة الصفقات المقفلة بس
                            ev_bin(sk, "successopenOrder", {"requestId": o["requestId"], "id": "deal-%s" % o["requestId"], "openPrice": 1.08,
                                                            "closeTimestamp": int(time.time()) + o["time"], "isDemo": 1})
                            ev_bin(sk, "updateClosedDeals", [{"id": "deal-other", "profit": 50, "openPrice": 1, "closePrice": 2},
                                                             {"id": "deal-%s" % o["requestId"], "openPrice": 1.08, "closePrice": 1.079, "profit": 0}])
                        else:
                            ev_bin(sk, "successopenOrder", {"requestId": o["requestId"], "id": "deal-%s" % o["requestId"], "openPrice": 1.08,
                                                            "closeTimestamp": int(time.time()) + o["time"], "isDemo": 1})
                            ev_bin(sk, "successcloseOrder", {"profit": 9.2, "deals": [{"id": "deal-%s" % o["requestId"], "requestId": o["requestId"],
                                                                                         "closePrice": 1.081, "profit": 9.2}]})
            except Exception:
                return

    srv_ = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
    srv_.daemon_threads = True
    threading.Thread(target=srv_.serve_forever, daemon=True).start()
    return srv_, "ws://127.0.0.1:%d/socket.io/?EIO=4&transport=websocket" % srv_.server_address[1]


def _mk(cs):
    return [[i * 15] + list(c) for i, c in enumerate(cs)]


def run_tests():
    global DB_PATH, SETTINGS_FILE, AUTO, MIN_EVAL
    import tempfile
    tmp = tempfile.mkdtemp()
    DB_PATH, SETTINGS_FILE = os.path.join(tmp, "t.db"), os.path.join(tmp, "s.json")
    _DB[0] = None
    PO_LOGIN_GAP[0] = 0.0
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل: " + what)
        ok[0] += 1

    # 1) الدخول: أي شكل + الديمو إجباري
    SSID = '42["auth",{"session":"abc123sessionXYZ","isDemo":0,"uid":777,"platform":1}]'
    a = po_auth(SSID)
    check(a["isDemo"] == 1 and a["uid"] == 777 and a["session"] == "abc123sessionXYZ", "قراءة رسالة auth")
    check(po_auth("  abc123sessionXYZ  ")["uid"] == 0, "التوكن بس")
    check(po_auth('session: "zz99tokenAAAA", uid: 55')["uid"] == 55, "نص فيه session")
    for bad in ("", "hello", '42["auth",{"isDemo":1}]'):
        try:
            po_auth(bad)
            check(False, "قبل توكن غلط %r" % bad)
        except ValueError:
            ok[0] += 1
    check(po_real_fmt(po_auth('a:4:{s:10:"session_id";s:32:"x"}')), "كشف جلسة الحقيقي")
    check(all(v["isDemo"] == 1 for v in po_variants(a)), "كل صيغ الدخول ديمو")
    check(po_url_ok(PO_URLS[0]) and po_url_ok(PO_URLS[1]) and not po_url_ok("wss://api-eu.po.market/socket.io/"), "سيرفر الديمو فقط")
    check("abc123sessionXYZ" not in redact('{"session":"abc123sessionXYZ"}'), "إخفاء الجلسة")

    # 2) الشموع اليابانية
    base = [(1.0, 1.001, 0.999, 1.0)] * 6
    down = [(1.0 - 0.001 * i, 1.0 - 0.001 * i + 0.0002, 1.0 - 0.001 * (i + 1) - 0.0002, 1.0 - 0.001 * (i + 1)) for i in range(6)]
    eng = _mk(base + down + [(0.9945, 0.9952, 0.9935, 0.994), (0.9938, 0.9962, 0.9936, 0.996)])
    check(any(k == "bull_engulf" and d == 1 for k, d, _ in candle_patterns(eng)), "ابتلاع شرائي")
    ham = _mk(base + down + [(0.9940, 0.99405, 0.9915, 0.99395)])
    check(any(k == "hammer" and d == 1 for k, d, _ in candle_patterns(ham)), "مطرقة بعد نزول")
    up = [(1.0 + 0.001 * i, 1.0 + 0.001 * (i + 1) + 0.0002, 1.0 + 0.001 * i - 0.0002, 1.0 + 0.001 * (i + 1)) for i in range(6)]
    star = _mk(base + up + [(1.0062, 1.0088, 1.00615, 1.00625)])
    check(any(k == "shooting" and d == -1 for k, d, _ in candle_patterns(star)), "نجمة ساقطة بعد صعود")
    check(color_streak(_mk([(1, 1.1, .9, 1.05)] * 4)) == 4, "سلسلة شموع")

    # 3) السلاسل والشموع بكل الأطر
    ser = Series()
    for i in range(400):
        ser.add(1000.0 + i, 1.0 + i * 1e-5)
    check(len(ser.candles(60, 100, closed=False)) == 8 and abs(ser.price_at(1100.5) - (1.0 + 100e-5)) < 1e-12, "بناء الشموع وسعر لحظة")
    check(not ser.add(500.0, 9.9), "تيك قديم يتجاهله")

    # 4) التعلّم: نموذج يتعلم نمط، والعقل يتعلم من سوق فيه أنماط
    m = FTRL()
    rnd = random.Random(1)
    for _ in range(3000):
        x = {"a": rnd.uniform(-1, 1), "b": rnd.uniform(-1, 1)}
        m.update(x, 1.0 if x["a"] > 0 else 0.0)
    check(m.predict({"a": 0.8, "b": 0}) > 0.7 and m.predict({"a": -0.8, "b": 0}) < 0.3, "FTRL يتعلم")
    br = Brain()
    sim = SimFeed.__new__(SimFeed)
    BaseFeed.__init__(sim)
    sim.rnd, sim.catalog = random.Random(5), {"S": {"id": "S", "name": "S", "pay": 0.9, "open": True}}
    sim.px, sim.mom = {"S": 1.085}, {"S": 0.0}
    t0 = 1.7e9
    ticks = [(t0 + i, sim._step("S")) for i in range(3600 * 4)]
    n = replay_series(ticks, "S", br, "po", 5)
    sm = br.summary()
    best = max(h["acc"] or 0 for h in sm["horizons"])
    check(n > 2000 and best > 56, "العقل يتعلم من سوق فيه أنماط (أفضل دقة %.1f%%)" % best)
    check(sm["bots"][0]["n"] > 0 and br.mem, "البوتات والذاكرة تتعلم")
    d = br.dump()
    br2 = Brain()
    br2.load(json.loads(json.dumps(d)))
    check(br2.ev[60]["n"] == br.ev[60]["n"] and len(br2.mem) > 0 and br2.models[60].seen == br.models[60].seen, "حفظ واسترجاع التعلّم")
    # الاستنتاج يختار مدة لما تكون جاهزة
    MIN_EVAL = 100
    ser2 = Series()
    for t, p in ticks[-4000:]:
        ser2.add(t, p)
    picks = 0
    for k in range(60):
        an = analyze(ser2, ticks[-1][0] - 2000 + k * 30)
        if an:
            pr, b = br.predict(an, 0.9)
            picks += b is not None
            if b is not None:
                check(pr[b]["conf"] >= MIN_CONF and pr[b]["ok"], "يختار مدة جاهزة وثقتها كافية")
    check(picks > 0, "الاستنتاج يلقى فرص")
    MIN_EVAL = 250

    # 5) المنصة (سيرفر وهمي): دخول، أسعار، تاريخ، شراء/بيع بمدد مختلفة، رفض، حماية الحقيقي
    got, ev = [], {}
    srv_, url = _fake_po_server(got, ev)
    old_ref = FEED_REF[0]
    try:
        f = POFeed(SSID, urls=[url], wait=5)
        FEED_REF[0] = f
        check(f.authed and f.balance == 50000, "الدخول والرصيد")
        check(("origin", PO_ORIGIN) in got and any(k == "auth" and v["isDemo"] == 1 for k, v in got), "الدخول بالديمو")
        for _ in range(50):
            if f.watch and all(f.ser(a).span() > 2000 for a in f.watch):
                break
            time.sleep(0.1)
        check(f.watch[:2] == ["EURUSD_otc", "GBPUSD_otc"], "يختار الأسواق المفتوحة بعائد عالي")
        check("AUDCAD_otc" not in f.watch and "BTCUSD" not in f.watch, "يتجاهل المقفل والعائد الضعيف")
        check(f.ser("EURUSD_otc").span() > 2000, "التاريخ وصل وانبنت منه الشموع")
        o = place(f, "EURUSD_otc", "BUY", 120, 0.6, "auto", "اختبار")
        time.sleep(0.4)
        orders = [v for k, v in got if k == "order"]
        check(orders and orders[-1]["time"] == 120 and orders[-1]["isDemo"] == 1 and orders[-1]["action"] == "call", "الشراء بالمدة اللي اختارها")
        o2 = place(f, "EURUSD_otc", "SELL", 30)
        time.sleep(0.4)
        check([v for k, v in got if k == "order"][-1]["action"] == "put", "البيع")
        settle(srv(), f)
        settle(srv(), f)
        r = db_rows("SELECT result, profit, status FROM trades WHERE id=?", (o["id"],))
        check(r and r[0][0] == "win" and abs(r[0][1] - 9.2) < 1e-9, "النتيجة من المنصة نفسها")
        r2 = db_rows("SELECT result FROM trades WHERE id=?", (o2["id"],))
        check(r2 and r2[0][0] == "loss", "خسارة البيع لما السعر طلع")
        globals()["AMOUNT"] = 13
        o3 = place(f, "EURUSD_otc", "BUY", 60)
        time.sleep(0.4)
        settle(srv(), f)
        globals()["AMOUNT"] = 10
        check(db_rows("SELECT status FROM trades WHERE id=?", (o3["id"],))[0][0] == "rejected", "رفض المنصة ينسجل")
        globals()["AMOUNT"] = 11
        o4 = place(f, "EURUSD_otc", "BUY", 60)
        time.sleep(0.4)
        settle(srv(), f)
        globals()["AMOUNT"] = 10
        r4 = db_rows("SELECT result, close FROM trades WHERE id=?", (o4["id"],))
        check(r4 and r4[0][0] == "loss" and abs(r4[0][1] - 1.079) < 1e-9, "النتيجة من updateClosedDeals (وما يخلطها بصفقة ثانية)")
        f.deep = {}
        nd = f.fetch_deep("EURUSD_otc", hours=0.5)
        check(nd > 0 and any(a["sym"] == "EURUSD_otc" for a in archive_stats()), "جلب التاريخ العميق للأرشيف")
        f.close()
        ev["silent"] = True
        PO_LOGINS.clear()
        KEEPALIVE[0], KEEPALIVE[1] = 0.2, 0.6
        fs = POFeed(SSID, urls=[url], wait=5)
        for _ in range(40):
            if not fs.alive():
                break
            time.sleep(0.1)
        check(fs.authed is False or not fs.alive(), "يكشف الاتصال الميت (سيرفر ساكت)")
        check(not fs.alive(), "يقفل الاتصال الساكت عشان يعيد الاتصال")
        fs.close()
        KEEPALIVE[0], KEEPALIVE[1] = 20.0, 90.0
        ev["silent"] = False
        ev["real"] = True
        PO_LOGINS.clear()
        fr = POFeed(SSID, urls=[url], wait=5)
        time.sleep(0.3)
        n0 = len([1 for k, _ in got if k == "order"])
        orr = fr.buy("EURUSD_otc", "BUY", 10, 60)
        time.sleep(0.3)
        check(fr.real_seen and orr["status"] == "rejected" and len([1 for k, _ in got if k == "order"]) == n0, "حماية: الحساب الحقيقي ما يشتري")
        fr.close()
        ev["real"] = False
        PO_LOGINS.clear()
        f3 = POFeed('{"session":"plat1only_tok","uid":5,"platform":2}', urls=[url], wait=3)
        check(f3.authed and f3.auth["platform"] == 1, "يجرب طرق دخول ثانية لو رفضت")
        f3.close()
        PO_LOGINS.clear()
        f4 = POFeed("rejall_token_123", urls=[url], wait=3)
        check(not f4.authed and f4.unauth and "رفضت" in f4.err, "توكن مرفوض: رسالة واضحة")
        f4.close()
    finally:
        FEED_REF[0] = old_ref
        PO_PREF.clear()
        PO_LOGINS.clear()
        srv_.shutdown()

    # 6) التداول التلقائي: يدخل بنفسه بأفضل مدة، ويحترم حدود المخاطرة
    class Stub(BaseFeed):
        def __init__(s):
            BaseFeed.__init__(s)
            s.authed, s.watch = True, ["EURUSD_otc"]
            s.catalog = {"EURUSD_otc": {"id": "EURUSD_otc", "name": "EUR/USD OTC", "pay": 0.92, "open": True}}
            s.tick("EURUSD_otc", srv(), 1.08)
            s.sent = []

        def buy(s, sym, sig, amount, dur, why=""):
            s.sent.append((sym, sig, dur))
            return {"id": secrets.token_hex(4), "sym": sym, "asset": "EUR/USD OTC", "sig": sig, "amount": amount, "dur": dur,
                    "t": srv(), "exp": srv() + dur, "status": "accepted", "open_price": 1.08, "why": why}
    st = Stub()
    an = {"votes": {b: 0.5 for b in BOT_IDS}, "notes": {b: "x" for b in BOT_IDS}, "patterns": [], "feats": {}}
    pred = {h: {"dir": "BUY", "conf": 0.6, "ev": 0.15, "ok": True} for h in HORIZONS}
    OPEN.clear()
    LAST.clear()
    LAST["EURUSD_otc"] = {"t": srv(), "an": an, "pred": pred, "best": 180, "prev_dir": "BUY"}
    AUTO = False
    check(auto_step(srv(), st) is None and not st.sent, "التلقائي واقف = ما يدخل")
    AUTO = True
    o = auto_step(srv(), st)
    check(st.sent == [("EURUSD_otc", "BUY", 180)] and o["kind"] == "auto", "التلقائي يدخل بنفسه بالمدة اللي اختارها")
    LAST["EURUSD_otc"]["t"] = srv()
    check(auto_step(srv(), st) is None and len(st.sent) == 1, "ما يفتح صفقتين بنفس الوقت")
    OPEN.clear()
    LAST["EURUSD_otc"].update(t=srv(), prev_dir="SELL")
    check(auto_step(srv(), st) is None, "ينتظر تأكيد الاتجاه")
    db_exec("INSERT INTO trades (id,t,sym,asset,sig,amount,dur,kind,status,result,profit) VALUES ('x',?,?,?,?,?,?,?,?,?,?)",
            (time.time(), "EURUSD_otc", "E", "BUY", 100, 60, "auto", "closed", "loss", -DAILY_STOP_LOSS - 1))
    LAST["EURUSD_otc"].update(t=srv(), prev_dir="BUY")
    check(auto_step(srv(), st) is None and "الخسارة" in RISK["why"], "يوقف عند حد الخسارة اليومي")
    AUTO = False
    OPEN.clear()
    LAST.clear()

    # 8) محرك الشموع الجديد (candle_ai)
    def C(o, h, l, c):
        return (o, h, l, c)
    flat = [C(1.0, 1.0006, 0.9994, 1.0)] * 8
    t_in = _mk(flat + [C(1.0, 1.0002, 0.9978, 0.998), C(0.9985, 0.9992, 0.9983, 0.999), C(0.999, 1.0012, 0.9989, 1.001)])
    check(any(k == "three_in_up" for k, d, _ in candle_patterns(t_in)), "الثلاثة الداخلية الصاعدة")
    lows = _mk(flat + [C(1.0, 1.0004, 0.9990, 0.9995), C(0.9995, 0.9999, 0.9993, 0.9996)] * 3 + [C(0.9996, 0.9998, 0.9980, 0.9997)])
    rd = candle_ai.read_tf(lows, 15)
    check(any(k in ("fake_dn", "hammer", "rej_low", "double_rej_low") and d == 1 for k, d, _w, _q in rd["patterns"]), "كسر كاذب/رفض قاع")
    check(-1 <= rd["pressure"] <= 1 and rd["shape"], "ضغط الشموع ووصف الشمعة")
    star3 = _mk(flat + [C(1.0, 1.0001, 0.9975, 0.9978), C(0.9977, 0.9979, 0.9974, 0.9976), C(0.9977, 0.9995, 0.9976, 0.9993),
                        C(0.9993, 1.0004, 0.9992, 1.0003)])
    check(any(k == "morning_star_ok" for k, d, _w, _q in candle_ai.read_tf(star3, 15)["patterns"]), "تأكيد النمط بالشمعة اللي بعده")
    ra = candle_ai.read_all({15: star3, 30: star3, 60: star3, 300: []})
    check(ra["score"] > 0 and ra["story"] and "الخلاصة" in ra["story"][-1] and ra["confluence"] > 0, "الاستنتاج الكامل وتوافق الأطر")
    check(all(k in candle_ai.PATTERN_AR for k in candle_ai.KIND) and len(candle_ai.PATTERN_AR) >= 44, "أسماء كل الأنماط")

    # 9) بروتوكول بوكت: صيغ التاريخ ومحاذاة الساعة
    th = parse_history({"asset": "X", "period": 5, "data": [{"time": 1000, "open": 1, "close": 2, "high": 2.5, "low": 0.5}]})
    check(len(th) == 4 and th[0] == (1000, 1) and th[-1][1] == 2 and min(p for _, p in th) == 0.5, "تاريخ بصيغة القواميس")
    check(len(parse_history({"history": [[1700000000000, 1.1], [1700000001, 1.2, None]]})) == 2, "تاريخ تيكات + ملّي ثانية")
    sr = Series()
    now_ = 1.7e9
    sr.merge([(now_ - 7200 - 600 + i, 1.0 + i * 1e-6) for i in range(600)])   # تاريخ بتوقيت UTC
    sr.add(now_, 1.0006)                                                       # لحظي بتوقيت السيرفر (+2 ساعة)
    check(sr.shift == 7200 and sr.span() < 700 and len(sr.candles(15, 100)) >= 35, "محاذاة التاريخ مع اللحظي (فرق ساعتين)")
    sr2 = Series()
    sr2.add(now_, 1.0)
    sr2.merge([(now_ - 300 + i, 1.0) for i in range(299)])
    check(sr2.shift == 0 and sr2.span() >= 299, "بدون فرق توقيت = ما يحرك شي")

    # 10) الحكم + توقيت الدخول
    brj = Brain()
    for b in BOT_IDS:
        brj.bot[b][60] = [80.0, 100.0]          # كل المحللين صادقين 80%
    anj = {"votes": {b: (0.6 if i % 2 else -0.6) for i, b in enumerate(BOT_IDS)}, "cscore": 0.0, "er": 0.3}
    check(not deliberate(brj, anj, "BUY", 60)["ok"], "الحكم: المحللين مختلفين = ينتظر")
    anj["votes"] = {b: 0.6 for b in BOT_IDS}
    jd = deliberate(brj, anj, "BUY", 60)
    check(jd["ok"] and jd["agree"] > 0.99 and not deliberate(brj, dict(anj, cscore=-0.9), "BUY", 60)["ok"], "الحكم: اتفاق = يدخل، والشموع تعاكس بقوة = لا")
    brj.bot["trend"][60] = [10.0, 100.0]        # محلل عكسي: النظام يقلب رأيه
    check(deliberate(brj, dict(anj, votes={"trend": -0.8}), "BUY", 60)["ok"], "الحكم يقلب رأي المحلل العكسي")
    check(EntryTimer.trigger("pullback", "BUY", 1.0, 0.01, 0, 1, 0.996) and not EntryTimer.trigger("pullback", "BUY", 1.0, 0.01, 0, 1, 1.0)
          and EntryTimer.trigger("pullback", "BUY", 1.0, 0.01, 0, 13, 1.0) and EntryTimer.trigger("candle", "SELL", 1, 1, 14.0, 15.2, 1)
          and not EntryTimer.trigger("candle", "SELL", 1, 1, 15.5, 20.0, 1), "شروط لحظة الدخول")
    tm = EntryTimer()
    tm.stats["now"][60], tm.stats["pullback"][60], tm.stats["candle"][60] = [22, 50], [32, 50], [23, 50]
    tm.stats["now"][30], tm.stats["pullback"][30] = [25, 50], [26, 50]
    check(tm.best_mode(60) == "pullback" and tm.best_mode(30) == "now" and tm.best_mode(15) == "now", "يختار توقيت الدخول الأفضل بس لما الفرق واضح")
    tm2 = EntryTimer()
    tser = Series()
    tm2.observe("X", "BUY", 15, 1.0, 0.01, 5000.0)
    for i in range(100):                        # السعر ينزل شوي (ارتداد) وبعدين يطلع
        tser.add(5000.0 + i, 1.0 + (0.0 if i < 3 else -0.01 if i < 17 else 0.02))
        tm2.update(lambda _s: tser, 5000.0 + i)
    check(sum(tm2.stats[m][15][1] for m in tm2.MODES) == 3 and not tm2.shadow, "يقيّم طرق الدخول الثلاث على الورق")
    check(tm2.stats["now"][15][0] == 0 and tm2.stats["pullback"][15][0] == 1, "الدخول بعد الارتداد كسب والفوري خسر بهالمثال")

    # 12) المحللين الجدد + موثوقية حسب نوع السوق + دفتر الخبرة + دفتر الصح والغلط
    an12 = analyze(ser2, ticks[-1][0] - 10)
    check(an12 and all(b in an12["votes"] for b in ("diverge", "macd", "boll", "adx", "fib")) and
          all(-1 <= an12["votes"][b] <= 1 and an12["notes"][b] for b in an12["votes"]), "المحللين الجدد (%d محلل)" % len(an12["votes"]))
    up_ = [1.0 + 0.0001 * i for i in range(60)]
    check(rsi_series(up_)[-1] > 90 and rsi_series(list(reversed(up_)))[-1] < 10, "RSI")
    trend_cs = [[i * 60, 1 + i * 1e-4, 1 + i * 1e-4 + 6e-5, 1 + i * 1e-4 - 2e-5, 1 + i * 1e-4 + 5e-5] for i in range(60)]
    ax, pdi_, mdi_ = adx_of(trend_cs)
    check(ax > 25 and pdi_ > mdi_, "ADX يكشف الترند الصاعد")
    check(br.bot_reg["trend"][60]["T"][1] + br.bot_reg["trend"][60]["R"][1] > 0, "دقة كل محلل حسب نوع السوق")
    check(sum(len(q) for q in br.exp.values()) > 0, "دفتر الخبرة يحفظ القرارات ونتيجتها (%d)" % sum(len(q) for q in br.exp.values()))
    bx = Brain()
    fake = {"votes": {b: 0.5 for b in BOT_IDS}, "cscore": 0.3, "er": 0.5}
    for i in range(60):
        bx.exp_add(fake, "BUY", 60, False)          # نفس الموقف غلط دايمًا
    xr_, xn_ = bx.exp_check(fake, "BUY", 60)
    check(xr_ == 0.0 and xn_ == 20, "يلقى المواقف المشابهة")
    check(not deliberate(bx, fake, "BUY", 60)["ok"] and "غلط" in deliberate(bx, fake, "BUY", 60)["why"], "الحكم يتجنب موقف غلط فيه قبل")
    for b in BOT_IDS:
        bx.bot[b][60] = [30.0, 100.0]                 # كل المحللين يغلطون 70%
    bx.exp = {h: deque(maxlen=800) for h in HORIZONS}
    jx = deliberate(bx, fake, "BUY", 60)
    check(jx["p_ev"] is not None and jx["p_ev"] < 0.1, "احتمال الأدلة (بايز) يقلب المحللين الغلطانين")
    bx2 = Brain()
    bx2.load(json.loads(json.dumps(br.dump())))
    check(sum(len(q) for q in bx2.exp.values()) == sum(len(q) for q in br.exp.values()) and
          bx2.bot_reg["trend"][60] == br.bot_reg["trend"][60], "حفظ واسترجاع دفتر الخبرة ودقة الأنواع")
    LJ = {"an": dict(an12, price=1.0), "judge": deliberate(br, an12, "BUY", 60)}
    j1 = journal_add("signal", "EURUSD_otc", "EUR/USD", LJ, 60, "BUY", 0.6)
    journal_add("trade", "EURUSD_otc", "EUR/USD", LJ, 60, "SELL", 0.6, "tradeX")
    l1, l2 = journal_close(j1, "win", 1.0, 1.1), journal_close("tradeX", "loss", 1.0, 1.1)
    js = journal_summary()
    check(l1.startswith("✅") and l2.startswith("❌") and js["signal"]["w"] >= 1 and js["trade"]["l"] >= 1 and js["rows"], "دفتر الصح والغلط والدروس")
    check("zintchi" not in journal_csv()[:5] and journal_csv().count("\n") >= 3, "تحميل الدفتر CSV")
    JOPEN.clear()

    # 11) الأرشيف: حفظ ← تعلّم ← اختبار أمين ← استيراد CSV
    a_ticks = [(t0 + i, p) for i, (_t, p) in enumerate(ticks)]
    check(archive_ticks("SIM_otc", a_ticks, "po") > 2000 and archive_stats()[0]["sym"] == "SIM_otc", "حفظ الشارت بالأرشيف")
    check(len(archive_segments("SIM_otc")) == 1, "مقاطع الأرشيف")
    old_eval = MIN_EVAL
    MIN_EVAL = 100
    bt = backtest(["SIM_otc"], log=lambda *a: None, payout=0.9)
    MIN_EVAL = old_eval
    check(bt["trades"] > 20 and bt["rate"] is not None and bt["verdict"], "الاختبار الأمين على بيانات ما شافها (%s صفقة، فوز %s%%)" % (bt["trades"], bt["rate"]))
    brx = Brain()
    check(learn_from_archive(["SIM_otc"], log=lambda *a: None, brain=brx) > 1000 and brx.ev[60]["n"] > 0, "التعلّم من أرشيف بوكت")
    n_before = BRAIN.samples
    cover("SIM_otc", 0, 4e9)
    learn_from_archive(["SIM_otc"], log=lambda *a: None)
    check(BRAIN.samples == n_before, "ما يتعلّم من نفس الشارت مرتين")
    PRE["running"] = False
    csvp = os.path.join(tmp, "old_chart.csv")
    with open(csvp, "w", encoding="utf-8") as f_:
        f_.write("time,open,high,low,close\n")
        for i in range(300):
            f_.write("2025-01-01T00:%02d:%02dZ,1.1,1.2,1.0,1.15\n" % (i // 60, i % 60) if i < 3600 else "")
    nrow, per = import_csv(csvp, "OLD_otc", log=lambda *a: None)
    check(nrow == 300 and per == 1, "استيراد شارت قديم CSV")

    # 7) الصفحة والإعدادات
    check(apply_setting("AMOUNT", "25")[0] and AMOUNT == 25 and not apply_setting("MIN_CONF", "0.99")[0], "الإعدادات وحدودها")
    apply_setting("AMOUNT", 10)
    save_settings()
    check(json.load(open(SETTINGS_FILE, encoding="utf-8"))["settings"]["AMOUNT"] == 10, "حفظ الإعدادات")
    simf = SimFeed()
    FEED_REF[0] = simf
    s_ = api_state()
    check(s_["markets"] and s_["brain"]["horizons"] and json.dumps(s_, default=str), "بيانات الصفحة")
    check("__TOKEN__" in PAGE and "التداول التلقائي" in PAGE, "الصفحة")
    simf.close()
    FEED_REF[0] = None
    _DB[0] = None
    print("كل الاختبارات نجحت ✔ (%d فحص)" % ok[0])


if __name__ == "__main__":
    main()
