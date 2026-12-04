#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zintchi Pocket 5 — بوت تداول لحساب Pocket Option (ديمو أو حقيقي)، لأكثر من شخص (كل واحد حسابه) + بوت تيليجرام وتطبيق داخله.

• يتداول على الحساب اللي تربطه: ديمو أو حقيقي (حسب التوكن اللي تلصقه). الحقيقي يحتاج تأكيد مرة وحدة من صاحب الحساب.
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
import hmac
import json
import math
import os
import platform
import random
import re
import secrets
import shutil
import socket
import sqlite3
import ssl
import struct
import subprocess
import sys
import tarfile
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

VERSION = "5.5"

# ============ الإعدادات (تتغير من الصفحة، وتنحفظ في settings.json) ============
PORT = 8000
SETTINGS_FILE = "settings.json"
DB_PATH = "zintchi_pocket.db"
AUTO = False             # التداول التلقائي (هو يضغط شراء/بيع ويختار المدة)
AMOUNT = 10              # مبلغ الصفقة بالدولار (لكل حساب — أنت تحدده)
HORIZONS = (15, 30, 60, 120, 180, 300)   # مدد الصفقة اللي يختار منها (ثواني)
WATCH_N = 6              # كم سوق يراقب ويتعلم منه بنفس الوقت
MIN_PAYOUT = 0.80        # ما يدخل سوق عائده أقل من هذا
MIN_CONF = 0.57          # أقل نسبة نجاح متوقعة (بعد المعايرة) عشان يدخل
MIN_EVAL = 250           # أقل عدد تقييمات حقيقية للمدة قبل ما يعتمد عليها
MAX_OPEN = 0             # أقصى صفقات مفتوحة بنفس الوقت (0 = بدون حد)
MAX_PER_HOUR = 0         # أقصى صفقات تلقائية بالساعة (0 = بدون حد)
DAILY_STOP_LOSS = 0.0    # يوقف التلقائي لو خسارة اليوم وصلت هذا المبلغ ($) — 0 = بدون حد
DAILY_TAKE_PROFIT = 0.0  # ويوقف لو ربح اليوم وصل هذا — 0 = بدون حد
LOSS_STREAK_PAUSE = 0    # بعد هالعدد من الخسائر ورا بعض يرتاح — 0 = ما يرتاح
PAUSE_MIN = 10           # دقايق الراحة
TG_TOKEN = os.environ.get("TG_TOKEN", "")
TG_CHAT = os.environ.get("TG_CHAT", "")
TG_SIGNALS = True        # يرسل لتيليجرام كل صفقة ونتيجتها
MIN_AGREE = 0.58         # الحكم: أقل نسبة اتفاق (بين المحللين الموثوقين) عشان يدخل
ENTRY_SMART = True       # توقيت الدخول الذكي: البوت يتعلم بنفسه أفضل لحظة دخول (فوري / ارتداد / بداية شمعة)
DEEP_HOURS = 6           # كم ساعة تاريخ قديم يجيب من بوكت لكل سوق ويحفظه بالأرشيف (0 = لا)
ARCHIVE_DAYS = 120       # كم يوم يحتفظ بأرشيف شموع بوكت
MIN_EXP = 0.45           # دفتر الخبرة: لو المواقف المشابهة كان القرار فيها صح أقل من هذا ← ما يدخل
AI_ENABLED = True        # 🧠 نظام الذكاء الذاتي (وكلاء يبحثون ويبتكرون ويختبرون)
AI_ONLINE = True         # يسمح للباحث يقرأ arXiv/Wikipedia (مجاني)
AI_LLM = True            # يستخدم نموذج لغوي محلي (Ollama) لو موجود
AI_EVOLVE = True         # التطور الذاتي: إعدادات البحث وحدود الذكاء (بقواعد) وتعديل الكود
AI_CODE_EVOLVE = True    # تعديل الكود الذاتي (يحتاج نموذج لغوي محلي أو تعديلات بـ inbox/patches) — كل تعديل يمر بالاختبارات ونسخة احتياطية
AI_TRADE = False         # (لكل حساب) تنفيذ صفقات الاستراتيجيات المثبتة على الحساب المربوط (ديمو أو حقيقي)
REAL_OK = False          # (لكل حساب) صاحب الحساب وافق على التداول بفلوس حقيقية — مطفي لين يوافق بنفسه

SETTINGS = {   # الاسم: (النوع، أقل، أعلى، الوصف)
    "AUTO": (bool, None, None, "التداول التلقائي"),
    "AMOUNT": (float, 1, 1000000, "مبلغ الصفقة"),
    "WATCH_N": (int, 1, 12, "عدد الأسواق المراقبة"),
    "MIN_PAYOUT": (float, 0.5, 0.99, "أقل عائد"),
    "MIN_CONF": (float, 0.52, 0.80, "أقل ثقة للدخول"),
    "MIN_EVAL": (int, 50, 5000, "أقل تقييمات قبل الاعتماد"),
    "MAX_OPEN": (int, 0, 100000, "أقصى صفقات مفتوحة (0 = بدون حد)"),
    "MAX_PER_HOUR": (int, 0, 100000, "أقصى صفقات بالساعة (0 = بدون حد)"),
    "DAILY_STOP_LOSS": (float, 0, 100000000, "حد الخسارة اليومي (0 = بدون حد)"),
    "DAILY_TAKE_PROFIT": (float, 0, 100000000, "هدف الربح اليومي (0 = بدون حد)"),
    "LOSS_STREAK_PAUSE": (int, 0, 1000, "خسائر متتالية قبل الراحة (0 = بدون)"),
    "PAUSE_MIN": (int, 1, 240, "دقايق الراحة"),
    "TG_SIGNALS": (bool, None, None, "رسائل تيليجرام"),
    "MIN_AGREE": (float, 0.5, 0.9, "أقل اتفاق بين المحللين"),
    "ENTRY_SMART": (bool, None, None, "توقيت الدخول الذكي"),
    "DEEP_HOURS": (int, 0, 48, "ساعات التاريخ العميق"),
    "ARCHIVE_DAYS": (int, 0, 3650, "أيام الأرشيف"),
    "MIN_EXP": (float, 0.0, 0.6, "أقل نجاح بالمواقف المشابهة"),
    "AI_ENABLED": (bool, None, None, "نظام الذكاء الذاتي"),
    "AI_ONLINE": (bool, None, None, "بحث الإنترنت للذكاء"),
    "AI_LLM": (bool, None, None, "النموذج اللغوي المحلي"),
    "AI_EVOLVE": (bool, None, None, "التطور الذاتي"),
    "AI_CODE_EVOLVE": (bool, None, None, "تطوير الكود الذاتي"),
    "AI_TRADE": (bool, None, None, "تنفيذ صفقات الذكاء"),
    "REAL_OK": (bool, None, None, "موافقة التداول بالحساب الحقيقي"),
}

SIM = "--sim" in sys.argv
if SIM:
    DB_PATH = "zintchi_sim.db"
SMOKE = "--smoke" in sys.argv      # تشغيل تجريبي لنسخة معزولة (تطوير الكود): بدون إنترنت للذكاء ولا نموذج لغوي ولا تطوير كود
if "--port" in sys.argv:
    PORT = int(sys.argv[sys.argv.index("--port") + 1])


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


# ============ الاتصال بـ Pocket Option (ديمو أو حقيقي حسب الحساب المربوط) ============
PO_SSID = os.environ.get("PO_SSID", "")
# المنصة: pocket = Pocket Option · expert = Expert Option (نفس البوت بالضبط، بس طبقة الاتصال تتغيّر)
PLATFORM = ["expert" if "--expert" in sys.argv else "pocket" if "--pocket" in sys.argv else (os.environ.get("ZP_PLATFORM") or "pocket")]
PO_URLS = ["wss://demo-api-eu.po.market/socket.io/?EIO=4&transport=websocket",
           "wss://try-demo-eu.po.market/socket.io/?EIO=4&transport=websocket"]   # سيرفرات الديمو
# سيرفرات الحساب الحقيقي (من مكتبات مفتوحة المصدر محدّثة — المتصفح يختار واحد منها حسب المنطقة، فنجربها كلها)
PO_URLS_REAL = ["wss://api-%s.po.market/socket.io/?EIO=4&transport=websocket" % r for r in (
    "eu", "sc", "asia", "l", "fr", "fr2", "hk", "in", "fin", "msk", "spb", "c", "us-north", "us-south", "us2", "us3", "us4")]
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
    """حماية: البوت يتصل بسيرفرات Pocket Option الرسمية بس (أو سيرفر محلي للاختبار) — ما يرسل التوكن لأي مكان ثاني."""
    u = urllib.parse.urlsplit(url)
    h = (u.hostname or "").lower()
    if h in ("127.0.0.1", "localhost"):
        return True
    return u.scheme == "wss" and (h == "po.market" or h.endswith(".po.market"))


def redact(t):
    t = re.sub(r'("(?:session|token)"\s*:\s*")[^"]+(")', r"\1***\2", str(t))
    secs = [PO_SSID] + [a.ssid for a in list(globals().get("ACCOUNTS", {}).values())]
    for sec in secs + [TG_TOKEN]:
        if sec and len(sec) > 8:
            t = t.replace(sec, "***")
    for sec in secs:
        try:
            ss = (eo_auth(sec)["token"] if PLATFORM[0] == "expert" else po_auth(sec)["session"]) if sec else ""
            if len(ss) > 8:
                t = t.replace(ss, "***")
        except ValueError:
            pass
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "***@***", t)
    return re.sub(r"\b[0-9a-fA-F]{24,}\b", "***", t)


def po_auth(ssid):
    """يقرأ أي شي تلصقه: رسالة auth كاملة، أو التوكن (session) بس.
    نوع الحساب: من isDemo اللي بالرسالة لو موجود، وإلا جلسة «a:...» = حقيقي، وإلا ديمو."""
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
    dm = d.get("isDemo", d.get("is_demo"))
    if dm in (0, False, "0", "false"):
        d["isDemo"] = 0
    elif dm in (1, True, "1", "true"):
        d["isDemo"] = 1
    else:
        d["isDemo"] = 0 if str(d["session"]).startswith("a:") else 1
    d.pop("is_demo", None)
    d.setdefault("platform", 2)
    return d


def po_is_real(d):
    return (d or {}).get("isDemo") == 0


def po_real_fmt(d):
    return str((d or {}).get("session", "")).startswith("a:")


def po_variants(d):
    mode = 0 if po_is_real(d) else 1
    base = {"session": d["session"], "isDemo": mode, "uid": d.get("uid", 0)}
    out = [dict(d)]
    for pf in (d.get("platform", 2), 2, 1, 3):
        out.append(dict(base, platform=pf))
    out.append(dict(base, platform=2, isFastHistory=True, isOptimized=True))
    seen, res = set(), []
    for v in out:
        v["isDemo"] = mode
        k = json.dumps(v, sort_keys=True)
        if k not in seen:
            seen.add(k)
            res.append(v)
    return res


PO_LOGINS_BY = {}


def po_login_gate(key=""):
    """حماية من الدخول المتكرر (يخلي المنصة تقفل الجلسة) — لكل حساب لحاله."""
    q = PO_LOGINS if not key else PO_LOGINS_BY.setdefault(key, deque(maxlen=20))
    now = time.time()
    if len([t for t in q if now - t < 600]) >= 10:
        return False
    if q and now - q[-1] < PO_LOGIN_GAP[0]:
        time.sleep(PO_LOGIN_GAP[0] - (now - q[-1]))
    q.append(time.time())
    return True


def po_login_undo(key=""):
    """محاولة ما وصلت للسيرفر أصلاً (ما انرسل توكن) — ما تنحسب من حد الدخول."""
    q = PO_LOGINS if not key else PO_LOGINS_BY.get(key)
    if q:
        q.pop()


PO_NET = {"how": ""}      # آخر طريقة اتصال نجحت (مباشر / بروكسي / DNS بديل) — للتشخيص


def _sys_proxy(host):
    """بروكسي النظام (ويندوز: من الريجستري، أو متغيرات HTTPS_PROXY) — بعض برامج VPN تشتغل كبروكسي."""
    try:
        if urllib.request.proxy_bypass(host):
            return None
        pr = urllib.request.getproxies().get("https") or urllib.request.getproxies().get("http")
    except Exception:
        return None
    if not pr:
        return None
    u = urllib.parse.urlsplit(pr if "://" in pr else "http://" + pr)
    return (u.hostname, u.port or 8080) if u.hostname and u.scheme in ("http", "https") else None


def doh_resolve(host, timeout=8):
    """DNS بديل عبر HTTPS (Cloudflare ثم Google) — لو مزوّد الإنترنت حاجب اسم السيرفر بالـDNS."""
    ips = []
    for url in ("https://1.1.1.1/dns-query?name=%s&type=A", "https://dns.google/resolve?name=%s&type=A",
                "https://1.0.0.1/dns-query?name=%s&type=A"):
        try:
            rq = urllib.request.Request(url % urllib.parse.quote(host), headers={"accept": "application/dns-json", "User-Agent": "Mozilla/5.0"})
            d = json.loads(urllib.request.urlopen(rq, timeout=timeout).read().decode())
            ips = [a["data"] for a in d.get("Answer", []) if a.get("type") == 1]
        except Exception:
            ips = []
        if ips:
            break
    return ips


def net_connect(host, port, timeout=15):
    """اتصال TCP: مباشر ← لو فشل: عبر بروكسي النظام ← لو اسم السيرفر محجوب: DNS بديل. يرجع (socket, الطريقة)."""
    errs = []
    px = _sys_proxy(host)
    order = (["proxy", "direct"] if px else ["direct"]) + ["doh"]
    if PO_NET.get("pref") in order:                    # الطريقة اللي نجحت آخر مرة أول
        order.remove(PO_NET["pref"])
        order.insert(0, PO_NET["pref"])
    for how in order:
        try:
            if how == "direct":
                sk = socket.create_connection((host, port), timeout=timeout)
                PO_NET["pref"] = "direct"
                return sk, "مباشر"
            if how == "proxy":
                raw = socket.create_connection(px, timeout=timeout)
                raw.sendall(("CONNECT %s:%d HTTP/1.1\r\nHost: %s:%d\r\n\r\n" % (host, port, host, port)).encode())
                buf = b""
                while b"\r\n\r\n" not in buf and len(buf) < 8192:
                    c = raw.recv(1024)
                    if not c:
                        break
                    buf += c
                if b" 200" not in buf.split(b"\r\n", 1)[0]:
                    raw.close()
                    raise ConnectionError("البروكسي رفض: %s" % buf.split(b"\r\n", 1)[0].decode("latin1", "replace")[:60])
                PO_NET["pref"] = "proxy"
                return raw, "بروكسي النظام %s:%d" % px
            if time.time() - PO_NET.get("doh_fail", 0) < 120:
                raise ConnectionError("DNS البديل فشل قبل شوي")
            ips = doh_resolve(host)
            if not ips:
                PO_NET["doh_fail"] = time.time()
                raise ConnectionError("DNS البديل ما لقى عنوان")
            for ip in ips[:3]:
                try:
                    sk = socket.create_connection((ip, port), timeout=timeout)
                    PO_NET["pref"] = "doh"
                    return sk, "DNS بديل (%s)" % ip
                except OSError as e:
                    errs.append("%s: %s" % (ip, e))
            raise ConnectionError("كل عناوين DNS البديل فشلت")
        except Exception as e:
            errs.append("%s: %s" % ({"direct": "مباشر", "proxy": "بروكسي", "doh": "DNS بديل"}[how], e))
    raise ConnectionError(" | ".join(errs)[:300])


def po_check(ssid=None, wait=12):
    """🔎 فحص الاتصال بالمنصة خطوة بخطوة — يقول وين المشكلة بالضبط (الإنترنت / الحجب / السيرفر / التوكن)."""
    if PLATFORM[0] == "expert":
        return eo_check(ssid, wait)
    out = []
    add = out.append
    try:
        urllib.request.urlopen(urllib.request.Request("https://www.google.com/generate_204", headers={"User-Agent": "Mozilla/5.0"}), timeout=8)
        add("✅ الإنترنت شغّال")
    except Exception as e:
        add("❌ الإنترنت: %s" % str(e)[:80])
    px = _sys_proxy("api-eu.po.market")
    add("ℹ️ بروكسي النظام: %s" % ("%s:%d" % px if px else "ما فيه"))
    auth = None
    if ssid:
        try:
            auth = po_auth(ssid)
            add("✅ التوكن مقروء — نوع الحساب: %s · طوله %d · uid=%s" % ("حقيقي 💵" if po_is_real(auth) else "تجريبي 🧪", len(str(auth["session"])), auth.get("uid") or "؟"))
        except ValueError as e:
            add("❌ التوكن: %s" % e)
    urls = (PO_URLS_REAL if auth and po_is_real(auth) else PO_URLS + PO_URLS_REAL)[:7]
    reach = []
    for url in urls:
        h = urllib.parse.urlsplit(url).hostname
        try:
            socket.getaddrinfo(h, 443)
            dns = "DNS ✓"
        except OSError:
            dns = "DNS ✗ (محجوب؟ يجرب البديل)"
        got = []
        try:
            ws = WSClient(url, {"Origin": PO_ORIGIN, "User-Agent": PO_UA}, on_text=lambda t, g=got: g.append(t), timeout=10)
            ws.connect()
            for _ in range(50):
                if got:
                    break
                time.sleep(0.1)
            ws.close()
            ok = bool(got) and got[0].startswith("0")
            add("%s %s — %s · اتصال %s · %s" % ("✅" if ok else "🟡", h, dns, ws.how, "السيرفر رد (socket.io)" if ok else "اتصل بس ما رد"))
            if ok:
                reach.append(url)
        except Exception as e:
            add("❌ %s — %s · %s" % (h, dns, redact(str(e))[:140]))
    if not reach:
        add("\n⛔ ولا سيرفر وصلناه. الأسباب المحتملة: مزوّد الإنترنت حاجب المنصة، أو جدار حماية/مضاد فيروسات يمنع بايثون. "
            "الحل: شغّل VPN (أي دولة مسموحة) ثم أعد المحاولة، أو اسمح لـ Python بجدار الحماية.")
    elif auth:
        f = POFeed(ssid, urls=reach, connect=False, pref={}, on_pref=lambda: None)
        f.connect(wait)
        if f.authed:
            add("✅ الدخول نجح على %s — الرصيد: %s" % (urllib.parse.urlsplit(f.url).hostname, f.balance if f.balance is not None else "ينتظر"))
        else:
            add("❌ الدخول: %s" % redact(f.err)[:300])
            if f.unauth:
                add("💡 السيرفر يوصل بس رفض التوكن: افتح pocketoption.com، سجّل دخول، اختر الحساب (ديمو/حقيقي)، وانسخ رسالة "
                    "42[\"auth\",{...}] كاملة من جديد (F12 ← Network ← WS ← socket.io ← Messages). ولا تسوي تسجيل خروج بعدها.")
        f.close()
    else:
        add("ℹ️ السيرفرات توصل — الحين اربط التوكن (/link) وأعد الفحص.")
    return "\n".join(out)


class WSClient:
    """عميل WebSocket بمكتبات بايثون الأساسية."""

    def __init__(s, url, headers=None, on_text=None, on_binary=None, on_close=None, timeout=15):
        s.url, s.headers, s.on_text, s.on_binary, s.on_close, s.timeout = url, headers or {}, on_text, on_binary, on_close, timeout
        s.sock, s.buf, s.alive, s.err, s.how = None, b"", False, "", ""
        s.lk = threading.Lock()
        s.last_rx = time.time()

    def connect(s):
        u = urllib.parse.urlsplit(s.url)
        sec = u.scheme == "wss"
        host, port = u.hostname, u.port or (443 if sec else 80)
        raw, s.how = net_connect(host, port, s.timeout)
        PO_NET["how"] = s.how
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
                "unauth": s.unauth, "real_seen": s.real_seen, "real": s.real_seen, "kind": s.name}


class POFeed(BaseFeed):
    """Pocket Option عبر Socket.IO — يدخل على سيرفر الديمو أو الحقيقي حسب التوكن، وكل صفقة تنرسل بنفس نوع الحساب.
    real_seen = الحساب حقيقي (من التوكن، وبعدها من رد المنصة نفسها — المنصة هي المرجع)."""
    name = "pocket"

    def __init__(s, ssid=None, urls=None, connect=True, wait=15, pref=None, on_pref=None):
        BaseFeed.__init__(s)
        s.auth = po_auth(ssid if ssid is not None else PO_SSID)
        s.pref = pref if pref is not None else PO_PREF       # أنجح طريقة دخول (لكل حساب)
        s.on_pref = on_pref or save_settings
        s.closed = False
        s.real_seen = po_is_real(s.auth)
        s.mismatch = ""
        # الديمو: سيرفرات الديمو أول، وبعدها العامة احتياط (لو سيرفر الديمو محجوب/طايح)
        s.urls = [u for u in (urls or (PO_URLS_REAL if s.real_seen else PO_URLS + PO_URLS_REAL)) if po_url_ok(u)]
        s.n_primary = len(PO_URLS) if not urls and not s.real_seen else len(s.urls)   # الاحتياط بس لو الأساسية ما توصل
        s.ws, s.url, s.pending_bin, s.rej_txt, s.t_auth = None, None, None, "", time.time()
        s.by_action, s.samples, s.probe_done, s.subs, s.hist_req = {}, {}, False, [], {}
        s.deep = {}
        if connect:
            s.connect(wait)

    def connect(s, wait=15):
        errs, rej = [], []
        variants = po_variants(s.auth)
        plan = [(vi, ui) for vi in range(len(variants)) for ui in range(len(s.urls))]
        pv, pu = s.pref.get("v"), s.pref.get("u")
        if pv is not None and pu is not None and (pv, pu) in plan:
            plan.remove((pv, pu))
            plan.insert(0, (pv, pu))
        dead_u, tries = set(), 0
        for vi, ui in plan:
            if tries >= 6 or (len(dead_u) >= 5 and tries == 0):   # 5 سيرفرات ما توصل = مشكلة شبكة عندك، مو بالسيرفر
                break
            if ui in dead_u or (ui >= s.n_primary and tries):   # سيرفر ما يوصل — أو احتياط والأساسي يوصل
                continue
            url = s.urls[ui]
            if s.ws is not None:
                s.ws.close()
            s.auth, s.unauth, s.err, s.authed, s.rej_txt = variants[vi], False, "", False, ""
            ref = [None]

            def g(f, ref=ref):
                return lambda *a: f(*a) if (ref[0] is not None and s.ws is ref[0]) else None
            gk = s.auth["session"][:24] if s.pref is not PO_PREF else ""
            if not po_login_gate(gk):
                s.err = "دخلت مرات كثيرة بوقت قصير — أنتظر دقايق عشان المنصة ما تقفل الجلسة"
                return False
            try:
                ws = WSClient(url, {"Origin": PO_ORIGIN, "User-Agent": PO_UA}, g(s._on_text), g(s._on_bin), g(s._on_close))
                ref[0] = ws
                s.ws, s.url = ws, url
                ws.connect()
            except Exception as e:
                s.ws = None
                po_login_undo(gk)
                dead_u.add(ui)
                errs.append("%s: %s" % (urllib.parse.urlsplit(url).hostname, e))
                continue
            tries += 1
            for _ in range(int(wait * 10)):
                if s.authed or s.unauth or not ws.alive:
                    break
                time.sleep(0.1)
            if s.authed:
                s.t_auth = time.time()
                if s.pref.get("v") != vi or s.pref.get("u") != ui:
                    s.pref.update(v=vi, u=ui)
                    s.on_pref()
                threading.Thread(target=s._keepalive, args=(s.gen,), daemon=True).start()
                return True
            rej.append(s.rej_txt or ("رفض" if s.unauth else "ما رد"))
            ws.close()
            s.ws = None
        s.authed = False
        if rej and any(r != "ما رد" for r in rej):
            s.unauth = True
            hint = (" — التوكن انتهى أو سيرفر الحقيقي تغيّر: سجّل دخول بالموقع وانسخ رسالة auth كاملة من جديد" if s.real_seen else
                    " — التوكن انتهى: سجّل دخول بالموقع وانسخ واحد جديد (لو هو من الحساب الحقيقي الصق رسالة auth كاملة فيها isDemo:0)")
            s.err = "المنصة رفضت التوكن (جربت %d طرق دخول)%s" % (len(rej), hint)
        else:
            s.err = "تعذّر الاتصال بسيرفر %s — " % ("الحقيقي" if s.real_seen else "الديمو") + (" | ".join(errs) or "ما رد")
        return False

    def alive(s):
        return s.ws is not None and s.ws.alive

    def _keepalive(s, gen):
        """ping كل 20 ثانية. ولو السيرفر سكت 90 ثانية (اتصال ميت بدون ما ينقفل) نقفله عشان يعيد الاتصال."""
        while s.gen == gen and not s.closed and s.alive():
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
        s.closed = True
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
        dm = d.get("isDemo", d.get("is_demo"))
        if dm in (0, False, "0", "false", 1, True, "1", "true"):
            real = dm in (0, False, "0", "false")
            if real != s.real_seen:
                s.mismatch = "المنصة تقول الحساب %s (التوكن كان يوحي بـ%s) — مشيت على كلام المنصة" % (
                    "حقيقي" if real else "تجريبي", "الحقيقي" if s.real_seen else "التجريبي")
                s.real_seen = real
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

    # ---------- الصفقات (بنوع الحساب المربوط) ----------
    def buy(s, sym, sig, amount, dur, why=""):
        rid = secrets.randbelow(10 ** 9)
        o = {"id": secrets.token_hex(4), "sym": sym, "asset": s.name_of(sym), "sig": sig, "amount": float(amount), "dur": int(dur),
             "t": srv(), "exp": srv() + dur, "status": "sent", "msg": "", "pid": None, "rid": rid, "why": why}
        msg = {"asset": sym, "amount": amount, "action": "call" if sig == "BUY" else "put", "isDemo": 0 if s.real_seen else 1,
               "requestId": rid, "optionType": 100, "time": int(dur)}
        with s.lk:
            s.orders.appendleft(o)
        o["real"] = bool(s.real_seen)
        if not s.authed or not s.alive():
            o.update(status="rejected", msg="مو متصل بالمنصة الحين")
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
        if d.get("isDemo") in (0, False, "0") and not s.real_seen:
            s.real_seen = True
            s.mismatch = "المنصة فتحت الصفقة على الحساب الحقيقي — صار الحساب يُعامل كحقيقي"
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


# ============ 🟦 Expert Option (نفس البوت — منصة ثانية) ============
# البروتوكول من مكتبات مفتوحة المصدر (A11ksa/API-Expert-Option و ChipaDevTeam/ExpertOptionApi):
# WebSocket JSON: {"action", "message", "token", "ns"} · الدخول بتوكن 32 حرف · setContext يحدد ديمو/حقيقي.
EO_URLS = ["wss://fr24g1%s.expertoption.com/" % r for r in ("eu", "us", "in", "hk", "sg")]
EO_ORIGIN = "https://app.expertoption.com"
EO_SITE = "https://expertoption.com"
EO_APP = "https://app.expertoption.com/"
EO_LOGIN_URL = EO_SITE + "/login"


def eo_url_ok(url):
    u = urllib.parse.urlsplit(url)
    h = (u.hostname or "").lower()
    if h in ("127.0.0.1", "localhost"):
        return True
    return u.scheme == "wss" and (h == "expertoption.com" or h.endswith(".expertoption.com"))


def eo_auth(raw):
    """يقرأ أي شي تلصقه من Expert Option: التوكن بس، أو رسالة فيها "token":"...". نوع الحساب: is_demo لو موجود، أو كلمة real/حقيقي، وإلا تجريبي."""
    t = (raw or "").strip()
    if not t:
        raise ValueError("ما فيه رمز دخول — الصق التوكن حق Expert Option")
    if t.startswith("%7B") or t.startswith("%7b"):
        t = urllib.parse.unquote(t)
    tok, dm = None, None
    m_ = re.search(r"\{.*\}", t, re.S)
    if m_:
        try:
            d = json.loads(m_.group(0))
            if isinstance(d, dict):
                tok = d.get("token")
                dm = d.get("is_demo", d.get("isDemo", (d.get("message") or {}).get("is_demo") if isinstance(d.get("message"), dict) else None))
        except ValueError:
            pass
    if not tok:
        mt = re.search(r'"?token"?\s*[:=]\s*"?([A-Za-z0-9]{16,128})', t)
        if mt:
            tok = mt.group(1)
        else:
            w = re.sub(r"(?i)\b(real|demo)\b|حقيقي|تجريبي|ديمو", " ", t).strip().strip("'\"` ")
            if re.fullmatch(r"[A-Za-z0-9]{16,128}", w):
                tok = w
    if not tok or not re.fullmatch(r"[A-Za-z0-9]{16,128}", str(tok)):
        raise ValueError("ما لقيت التوكن بالنص اللي لصقته — الصق التوكن (32 حرف) أو استخدم «📧 دخول بالإيميل»")
    if dm is None:
        md = re.search(r'"?is_?[dD]emo"?\s*[:=]\s*"?(0|1|true|false)', t)
        if md:
            dm = md.group(1)
    if dm in (0, False, "0", "false"):
        dm = 0
    elif dm in (1, True, "1", "true"):
        dm = 1
    else:
        dm = 0 if re.search(r"(?i)\breal\b|حقيقي", t) else 1
    return {"token": str(tok), "is_demo": dm}


def eo_ssid(token, is_demo):
    return json.dumps({"token": token, "is_demo": 1 if is_demo else 0}, separators=(",", ":"))


def plat_auth(raw):
    """قراءة رمز الدخول حسب المنصة المختارة."""
    return eo_auth(raw) if PLATFORM[0] == "expert" else po_auth(raw)


def plat_is_real(a):
    return a.get("is_demo") == 0 if PLATFORM[0] == "expert" else po_is_real(a)


def plat_name():
    return "Expert Option" if PLATFORM[0] == "expert" else "Pocket Option"


def make_feed(ssid, **kw):
    return (EOFeed if PLATFORM[0] == "expert" else POFeed)(ssid, **kw)


BRAND_EO = [("Pocket Option", "Expert Option"), ("PocketOption", "ExpertOption"), ("pocketoption.com", "expertoption.com"),
            ("بوكت أوبشن", "إكسبرت أوبشن"), ("بوكيت", "إكسبرت"), ("بوكت", "إكسبرت"), ("Zintchi Pocket", "Zintchi Expert"),
            ("اكتب <code>auth</code> بالفلتر", "اكتب <code>token</code> بالفلتر"),
            ("الصق رسالة auth أو التوكن", "الصق التوكن (أو رسالة فيها token)"),
            ("اضغط socket.io ← Messages", "اضغط على اتصال expertoption ← Messages"),
            ("اضغط <code>socket.io</code> ← Messages", "اضغط على اتصال <code>expertoption</code> ← Messages"),
            ("(الرسالة فيها isDemo: 1 = تجريبي، 0 = حقيقي)", "(نفس التوكن للتجريبي والحقيقي — اكتب معه كلمة real لو تبي الحقيقي)"),
            ("رسالة 42[\"auth\",{...}] كاملة", "التوكن"), ("رسالة auth كاملة", "التوكن"), ("رسالة auth", "التوكن")]


def brand(t):
    """النصوص اللي تطلع لك (تيليجرام والصفحة) باسم المنصة المختارة."""
    if PLATFORM[0] != "expert" or not t:
        return t
    for a, b in BRAND_EO:
        if a in t:
            t = t.replace(a, b)
    return t


class EOFeed(POFeed):
    """Expert Option عبر WebSocket (JSON). نفس واجهة POFeed بالضبط — باقي البوت (التحليل والذكاء والصفقات وتيليجرام) ما يتغير."""
    name = "expert"

    def __init__(s, ssid=None, urls=None, connect=True, wait=15, pref=None, on_pref=None):
        BaseFeed.__init__(s)
        s.auth = eo_auth(ssid if ssid is not None else PO_SSID)
        s.pref = pref if pref is not None else PO_PREF
        s.on_pref = on_pref or save_settings
        s.closed = False
        s.real_seen = s.auth["is_demo"] == 0
        s.mismatch = ""
        s.urls = [u for u in (urls or EO_URLS) if eo_url_ok(u)]
        s.n_primary = len(s.urls)
        s.ws, s.url, s.pending_bin, s.rej_txt, s.t_auth = None, None, None, "", time.time()
        s.by_action, s.samples, s.probe_done, s.subs, s.hist_req = {}, {}, False, [], {}
        s.deep, s.ids, s.syms, s.binmode, s.nsn, s.ns_auth = {}, {}, {}, False, 0, set()
        if connect:
            s.connect(wait)

    def _ns(s):
        s.nsn += 1
        return "z%d_%s" % (s.nsn, secrets.token_hex(3))

    def connect(s, wait=15):
        errs, rej = [], []
        plan = [(vi, ui) for vi in (0, 1) for ui in range(len(s.urls))]   # 0 = نص JSON، 1 = ثنائي مُرمّز (نسخ قديمة)
        pv, pu = s.pref.get("v"), s.pref.get("u")
        if pv is not None and pu is not None and (pv, pu) in plan:
            plan.remove((pv, pu))
            plan.insert(0, (pv, pu))
        dead_u, tries = set(), 0
        for vi, ui in plan:
            if tries >= 6 or (len(dead_u) >= 4 and tries == 0):
                break
            if ui in dead_u:
                continue
            url = s.urls[ui]
            if s.ws is not None:
                s.ws.close()
            s.binmode, s.unauth, s.err, s.authed, s.rej_txt = vi == 1, False, "", False, ""
            ref = [None]

            def g(f, ref=ref):
                return lambda *a: f(*a) if (ref[0] is not None and s.ws is ref[0]) else None
            gk = s.auth["token"][:24] if s.pref is not PO_PREF else ""
            if not po_login_gate(gk):
                s.err = "دخلت مرات كثيرة بوقت قصير — أنتظر دقايق"
                return False
            try:
                ws = WSClient(url, {"Origin": EO_ORIGIN, "User-Agent": PO_UA}, g(s._on_text), g(s._on_bin), g(s._on_close))
                ref[0] = ws
                s.ws, s.url = ws, url
                ws.connect()
            except Exception as e:
                s.ws = None
                po_login_undo(gk)
                dead_u.add(ui)
                errs.append("%s: %s" % (urllib.parse.urlsplit(url).hostname, e))
                continue
            tries += 1
            try:
                s._hello()
            except Exception as e:
                errs.append(str(e))
            for _ in range(int(wait * 10)):
                if s.authed or s.unauth or not ws.alive:
                    break
                time.sleep(0.1)
            if s.authed:
                s.t_auth = time.time()
                if s.pref.get("v") != vi or s.pref.get("u") != ui:
                    s.pref.update(v=vi, u=ui)
                    s.on_pref()
                threading.Thread(target=s._keepalive, args=(s.gen,), daemon=True).start()
                return True
            rej.append(s.rej_txt or ("رفض" if s.unauth else "ما رد"))
            ws.close()
            s.ws = None
            if s.unauth:            # التوكن نفسه مرفوض ← ما فيه فايدة نجرب سيرفرات ثانية
                break
        s.authed = False
        if rej and any(r != "ما رد" for r in rej):
            s.unauth = True
            s.err = "المنصة رفضت التوكن — انتهى أو غلط: ادخل بالإيميل («📧 دخول بالإيميل» أو «🔑 دخول تلقائي») أو انسخ توكن جديد"
        else:
            s.err = "تعذّر الاتصال بسيرفر Expert Option — " + (" | ".join(errs) or "ما رد")
        return False

    def _hello(s):
        dm = 0 if s.real_seen else 1
        n1, n2 = s._ns(), s._ns()
        s.ns_auth.update((n1, n2))
        s.send("setContext", {"is_demo": dm}, ns=n1)
        s.send("multipleAction", {"actions": [
            {"action": "userGroup", "ns": s._ns(), "token": s.auth["token"]},
            {"action": "profile", "ns": s._ns(), "token": s.auth["token"]},
            {"action": "assets", "message": {"mode": ["vanilla"], "subscribeMode": ["vanilla"]}, "ns": s._ns(), "token": s.auth["token"]},
            {"action": "getCurrency", "ns": s._ns(), "token": s.auth["token"]},
            {"action": "environment", "ns": s._ns(), "token": s.auth["token"]},
            {"action": "setTimeZone", "message": {"timeZone": 180}, "ns": s._ns(), "token": s.auth["token"]}]})
        s.send("profile", None, ns=n2)

    def _keepalive(s, gen):
        n = 0
        while s.gen == gen and not s.closed and s.alive():
            time.sleep(KEEPALIVE[0])
            ws = s.ws
            if ws is not None and time.time() - ws.last_rx > KEEPALIVE[1]:
                s.err = "السيرفر سكت أكثر من 90 ثانية — يعيد الاتصال"
                ws.close()
                break
            n += 1
            try:
                s._raw(json.dumps({"action": "ping", "v": 23, "message": {"data": str(int(time.time() * 1000))}}, separators=(",", ":")))
                if n % 3 == 0:
                    s.send("profile")           # الرصيد
            except Exception:
                pass

    def _raw(s, t):
        if s.ws is None:
            raise ConnectionError("مو متصل")
        if s.binmode:
            if not s.ws.alive:
                raise ConnectionError("الاتصال مقطوع")
            s.ws._send(2, urllib.parse.quote(t).encode())
        else:
            s.ws.send_text(t)

    def send(s, action, message=None, ns=None):
        d = {"action": action, "token": s.auth["token"], "ns": ns or s._ns()}
        if message is not None:
            d["message"] = message
        s._raw(json.dumps(d, separators=(",", ":")))
        return d["ns"]

    # ---------- الاستقبال ----------
    def _on_text(s, t):
        s._msg(t)

    def _on_bin(s, b):
        try:
            s._msg(b.decode("utf-8"))
        except UnicodeDecodeError:
            pass

    def _msg(s, t):
        t_rx = time.time()
        t = t.strip()
        if t[:1] == "%":
            t = urllib.parse.unquote(t)
        try:
            d = json.loads(t)
        except ValueError:
            return
        s.n_msgs += 1
        for it in d if isinstance(d, list) else [d]:
            if isinstance(it, dict) and it.get("action"):
                s._event(it["action"], it.get("message"), t_rx, it.get("ns"))

    def _event(s, name, data, t_rx, ns=None):
        name = str(name)
        s.by_action[name] = s.by_action.get(name, 0) + 1
        smp = s.samples.setdefault(name, [])
        if len(smp) < 2:
            smp.append(redact(json.dumps(data, default=str))[:1200])
        try:
            if name == "multipleAction":
                for it in (data or {}).get("actions") or [] if isinstance(data, dict) else []:
                    if isinstance(it, dict) and it.get("action"):
                        s._event(it["action"], it.get("message"), t_rx, it.get("ns"))
            elif name == "ping":
                s._raw(json.dumps({"action": "pong", "message": data if isinstance(data, dict) else {}, "token": s.auth["token"], "ns": ns or s._ns()}))
            elif name == "profile":
                s._profile(data)
            elif name in ("balance", "balance_updated", "changeBalance", "updateBalance"):
                s._balance_eo(data)
            elif name == "assets":
                s._assets(data)
            elif name == "candles":
                s._stream(data)
            elif name == "assetHistoryCandles":
                s._history(data)
            elif name in ("buySuccessful", "openTradeSuccessful", "buyOption", "openOption"):
                s._order_ok(data, ns)
            elif name in ("optionFinished", "closeTradeSuccessful", "closeOption", "optionClosed"):
                s._order_close(data)
            elif name == "error":
                s._error(data, ns)
        except Exception as e:
            s.err = "%s: %s" % (name, e)

    def _error(s, d, ns):
        txt = (d.get("reason") or d.get("message") or d.get("error") or json.dumps(d, default=str)) if isinstance(d, dict) else str(d)
        with s.lk:
            o = next((x for x in s.orders if ns is not None and str(x.get("rid")) == str(ns)), None)
        if o is not None:
            if o["status"] == "sent" and o.get("alt") and not o.get("retried"):   # صيغة الصفقة الثانية (المكتبات تختلف بحقل الانتهاء)
                o["retried"] = True
                try:
                    s.send("buyOption", o.pop("alt"), ns=o["rid"])
                    return
                except Exception:
                    pass
            if o["status"] == "sent":
                o.update(status="rejected", msg=redact(str(txt))[:200])
                ORDER_EVENTS.append(o)
            return
        if not s.authed and (ns in s.ns_auth or re.search(r"(?i)token|auth|login|session|unauthori", str(txt))):
            s.unauth = True
            s.rej_txt = redact(str(txt))[:120]
            s.err = "المنصة رفضت التوكن"
        elif s.authed and re.search(r"(?i)token|unauthori|not.?auth", str(txt)):
            s.authed = False
            s.err = "المنصة قطعت الجلسة — يعيد الاتصال"
            if s.ws is not None:
                s.ws.close()

    def _profile(s, d):
        if not isinstance(d, dict):
            return
        p = d.get("profile") if isinstance(d.get("profile"), dict) else d
        if not any(k in p for k in ("demo_balance", "real_balance", "id", "uid", "balance", "is_demo")) and not isinstance(d.get("balances"), list):
            return
        first = not s.authed
        s.authed, s.err = True, ""
        if first:
            s.t_auth = time.time()
        key = "real_balance" if s.real_seen else "demo_balance"
        b = _num(p.get(key))
        if b is None and isinstance(d.get("balances"), list):
            b = next((_num(x.get("amount")) for x in d["balances"] if isinstance(x, dict) and x.get("type") == ("real" if s.real_seen else "demo")), None)
        if b is None and p.get("is_demo") in (0, 1) and (p["is_demo"] == 0) == s.real_seen:
            b = _num(p.get("balance"))
        if b is not None:
            s.balance = b
        if first:
            if not s.catalog:
                try:
                    s.send("assets", {"mode": ["vanilla"], "subscribeMode": ["vanilla"]})
                except Exception:
                    pass
            s.refresh_watch(force=True)

    def _balance_eo(s, d):
        if isinstance(d, dict):
            dm = d.get("is_demo")
            if dm is None or (dm in (0, "0", False)) == s.real_seen:
                b = _num(d.get("balance", d.get("amount")))
                if b is not None:
                    s.balance = b

    def _assets(s, data):
        items = data.get("assets") if isinstance(data, dict) else data
        changed = False
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict) or it.get("id") is None:
                continue
            raw = str(it.get("symbol") or it.get("name") or it["id"])
            nm = str(it.get("name") or raw)
            otc = bool(it.get("is_otc")) or "otc" in (raw + " " + nm).lower()
            base = re.sub(r"(?i)[^A-Za-z0-9]|otc", "", raw).upper() or str(it["id"])
            sym = base + ("_otc" if otc else "")
            pay = None
            for k in ("profit", "profit_percent", "payout", "profitRate"):
                v = _num(it.get(k))
                if v:
                    pay = v
                    break
            if pay is None and isinstance(it.get("rates"), list):
                ps = [_num(r.get("profit")) for r in it["rates"] if isinstance(r, dict) and _num(r.get("profit"))]
                pay = max(ps) if ps else None
            if pay is not None:
                pay = pay / 100.0 if pay > 1 else pay
                pay = pay if 0 < pay <= 1 else None
            act = it.get("is_active", it.get("is_open", it.get("active", True)))
            if it.get("is_closed") or it.get("closed"):
                act = False
            s.catalog[sym] = {"id": sym, "name": nm.replace("(OTC)", "OTC").strip() + (" OTC" if otc and "otc" not in nm.lower() else ""),
                              "pay": pay, "open": bool(act) and act not in (0, "0"), "eo_id": int(it["id"]) if str(it["id"]).isdigit() else it["id"],
                              "step": int(_num(it.get("expiration_step"), 0) or 0), "max_exp": int(_num(it.get("expiration_max_seconds"), 0) or 0)}
            s.ids[sym] = s.catalog[sym]["eo_id"]
            s.syms[str(s.catalog[sym]["eo_id"])] = sym
            changed = True
        if changed and s.authed:
            s.refresh_watch()

    def _sym_of(s, d):
        aid = d.get("assetId", d.get("assetid", d.get("asset_id", d.get("asset"))))
        return s.syms.get(str(aid)) if aid is not None else None

    def _stream(s, data):
        for blk in data if isinstance(data, list) else [data]:
            if not isinstance(blk, dict):
                continue
            sym = s._sym_of(blk)
            cs = blk.get("candles") if isinstance(blk.get("candles"), list) else [blk] if "v" in blk else []
            if not sym:
                continue
            best = None
            for c in cs:
                if not isinstance(c, dict) or _num(c.get("t")) is None:
                    continue
                tf = _num(c.get("tf"), 0) or 0
                if best is None or tf < best[0] or (tf == best[0] and _num(c["t"]) >= best[1]):
                    best = (tf, _num(c["t"]), c.get("v"))
            if best is None:
                continue
            tf, t0, v = best
            px = _num(v[3] if isinstance(v, list) and len(v) >= 4 else v[-1] if isinstance(v, list) and v else v)
            if px is None:
                continue
            t0 = t0 / 1000.0 if t0 > 1e11 else t0
            tt = max(t0, min(CLOCK.now(), t0 + tf - 0.01)) if tf else t0
            last, _ = s.ser(sym).last()
            if last is not None and tt <= last:
                tt = last + 0.001
            s.tick(sym, tt, px)

    def _hist_ticks(s, d):
        out = []
        for blk in d.get("candles") or [] if isinstance(d, dict) else []:
            if not isinstance(blk, dict):
                continue
            tf = int(_num(blk.get("tf"), 5) or 5)
            for per in blk.get("periods") or []:
                if not isinstance(per, list) or len(per) < 2 or not isinstance(per[1], list):
                    continue
                t = _num(per[0])
                if t is None:
                    continue
                for i, row in enumerate(per[1]):
                    if not isinstance(row, list) or len(row) < 4 or any(_num(x) is None for x in row[:4]):
                        continue
                    o, h, l, c = (_num(x) for x in row[:4])
                    t0 = t + i * tf
                    m1, m2 = (h, l) if c < o else (l, h)
                    out += [(t0, o), (t0 + tf * 0.33, m1), (t0 + tf * 0.66, m2), (t0 + tf * 0.99, c)]
        return sorted(out)

    def _history(s, d):
        if not isinstance(d, dict):
            return
        sym = s._sym_of(d)
        if not sym:
            return
        ticks = s._hist_ticks(d)
        deep = s.deep.get(sym)
        if deep is not None and not deep["ev"].is_set():
            deep["ticks"] = ticks
            deep["ev"].set()
            return
        if ticks:
            s.ser(sym).merge(ticks)
            HIST_ARRIVED.append(sym)

    def _hist_req(s, sym, t_end, n=1000, tf=5):
        aid = s.ids.get(sym)
        if aid is None:
            return False
        t_end = int(t_end) - int(t_end) % tf
        s.send("assetHistoryCandles", {"assetid": aid, "periods": [[t_end - n * tf, t_end]], "timeframes": [tf]})
        return True

    def fetch_deep(s, sym, hours=6.0, stop=None):
        t_end = int(srv())
        target = t_end - int(hours * 3600)
        got, pages = 0, 0
        while t_end > target and pages < 400 and s.alive() and not (stop and stop()):
            pages += 1
            ev = threading.Event()
            s.deep[sym] = {"ev": ev, "ticks": []}
            try:
                if not s._hist_req(sym, t_end):
                    break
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

    def refresh_watch(s, force=False):
        w = s.pick_watch() or PO_DEFAULT_ASSETS[:WATCH_N]
        new = [a for a in w if a in s.ids and (force or a not in s.subs)]
        if w == s.watch and not new:
            return
        s.watch = w
        s.subs = list(set(s.subs) | set(new))
        if new:
            threading.Thread(target=s._subscribe, args=(new,), daemon=True).start()

    def _subscribe(s, assets):
        try:
            ids = [s.ids[a] for a in assets if a in s.ids]
            if ids:
                s.send("subscribeCandles", {"assets": [{"id": i, "timeframes": [0, 5]} for i in ids], "modes": ["vanilla"]})
            for a in assets:
                if a in s.ids and time.time() - s.hist_req.get(a, 0) > 600:
                    s.hist_req[a] = time.time()
                    s._hist_req(a, srv(), 1000)
                    time.sleep(0.3)
        except Exception as e:
            s.err = "اشتراك: %s" % e

    # ---------- الصفقات ----------
    def buy(s, sym, sig, amount, dur, why=""):
        ns = s._ns()
        now = int(srv())
        c = s.catalog.get(sym) or {}
        step = c.get("step") or 0
        exp = now + int(dur)
        if step > 1:
            exp = -(-exp // step) * step
        if c.get("max_exp") and exp - now > c["max_exp"]:
            exp = now + c["max_exp"]
        o = {"id": secrets.token_hex(4), "sym": sym, "asset": s.name_of(sym), "sig": sig, "amount": float(amount), "dur": int(dur),
             "t": srv(), "exp": float(exp), "status": "sent", "msg": "", "pid": None, "rid": ns, "why": why}
        typ, dm = ("call" if sig == "BUY" else "put"), (0 if s.real_seen else 1)
        aid = s.ids.get(sym)
        msg = {"type": typ, "amount": float(amount), "assetid": aid, "strike_time": now, "expiration_time": int(exp), "is_demo": dm, "rateIndex": 1}
        o["alt"] = {"type": typ, "amount": float(amount), "assetid": aid, "strike_time": now, "is_demo": dm,
                    "expiration_shift": max(1, int(exp - now)), "ratePosition": 0}
        with s.lk:
            s.orders.appendleft(o)
        o["real"] = bool(s.real_seen)
        if aid is None:
            o.update(status="rejected", msg="السوق مو موجود بقائمة المنصة")
        elif not s.authed or not s.alive():
            o.update(status="rejected", msg="مو متصل بالمنصة الحين")
        else:
            o["sent_at"] = time.time()
            try:
                s.send("buyOption", msg, ns=ns)
            except Exception as e:
                o.update(status="rejected", msg="تعذّر الإرسال: %s" % e)
        return o

    def _trades(s, d):
        if not isinstance(d, dict):
            return []
        for k in ("trades", "options"):
            if isinstance(d.get(k), list):
                return [x for x in d[k] if isinstance(x, dict)]
        for k in ("trade", "option"):
            if isinstance(d.get(k), dict):
                return [d[k]]
        return [d]

    def _match(s, tr, ns=None, strict=False):
        with s.lk:
            if ns is not None:
                o = next((x for x in s.orders if str(x.get("rid")) == str(ns)), None)
                if o is not None:
                    return o
            pid = tr.get("id")
            if pid is not None:
                o = next((x for x in s.orders if x.get("pid") is not None and str(x["pid"]) == str(pid)), None)
                if o is not None:
                    return o
            if strict:
                return None
            a_ = s.syms.get(str(tr.get("asset_id", tr.get("assetid", tr.get("assetId")))))
            am = _num(tr.get("amount"))
            for x in s.orders:
                if x["status"] == "sent" and time.time() - x.get("sent_at", 0) < 15 and (a_ is None or a_ == x["sym"]) and (am is None or abs(am - x["amount"]) < 1e-6):
                    return x
            return None

    def _order_ok(s, d, ns=None):
        for tr in s._trades(d):
            o = s._match(tr, ns)
            if o is None or o["status"] != "sent":
                continue
            o.update(status="accepted", pid=tr.get("id"), open_price=_num(tr.get("strike_rate", tr.get("open_rate", tr.get("rate")))))
            et = _num(tr.get("exp_time", tr.get("expiration_time")))
            if et:
                o["exp"] = et / 1000.0 if et > 1e11 else et
            o["rtt"] = round(1000 * (time.time() - o.get("sent_at", time.time())))
            ORDER_EVENTS.append(o)

    def _order_close(s, d):
        for tr in s._trades(d):
            if tr.get("id") is None:
                continue
            o = s._match(tr, strict=True)
            if o is None:
                continue
            st = str(tr.get("status", tr.get("result", ""))).lower()
            cp = next((_num(tr.get(k)) for k in ("close_rate", "closePrice", "price", "p") if _num(tr.get(k)) is not None), None)
            wa = next((_num(tr.get(k)) for k in ("win_amount", "result_amount", "resultAmount", "profit") if _num(tr.get(k)) is not None), None)
            profit = None
            if st in ("win", "won", "profit"):
                profit = (wa - o["amount"]) if wa and wa > o["amount"] else wa
            elif st in ("loss", "lose", "lost"):
                profit = -o["amount"]
            elif st in ("draw", "equal", "tie", "return"):
                profit = 0.0
            o.update(closed=True)
            if cp is not None:
                o["close_price"] = cp
            if profit is not None:
                o["profit"] = profit


def eo_check(ssid=None, wait=12):
    """🔎 فحص الاتصال بـ Expert Option خطوة بخطوة."""
    out = []
    add = out.append
    try:
        urllib.request.urlopen(urllib.request.Request("https://www.google.com/generate_204", headers={"User-Agent": "Mozilla/5.0"}), timeout=8)
        add("✅ الإنترنت شغّال")
    except Exception as e:
        add("❌ الإنترنت: %s" % str(e)[:80])
    auth = None
    if ssid:
        try:
            auth = eo_auth(ssid)
            add("✅ التوكن مقروء — نوع الحساب: %s · طوله %d" % ("حقيقي 💵" if auth["is_demo"] == 0 else "تجريبي 🧪", len(auth["token"])))
        except ValueError as e:
            add("❌ التوكن: %s" % e)
    reach = []
    for url in EO_URLS:
        h = urllib.parse.urlsplit(url).hostname
        try:
            ws = WSClient(url, {"Origin": EO_ORIGIN, "User-Agent": PO_UA}, timeout=10)
            ws.connect()
            ws.close()
            add("✅ %s — اتصال %s" % (h, ws.how))
            reach.append(url)
        except Exception as e:
            add("❌ %s — %s" % (h, redact(str(e))[:140]))
    if not reach:
        add("\n⛔ ولا سيرفر وصلناه: مزوّد الإنترنت حاجب المنصة، أو جدار حماية يمنع بايثون. شغّل VPN أو اسمح لـ Python بجدار الحماية.")
    elif auth:
        f = EOFeed(ssid, urls=reach, connect=False, pref={}, on_pref=lambda: None)
        f.connect(wait)
        add(("✅ الدخول نجح على %s — الرصيد: %s" % (urllib.parse.urlsplit(f.url).hostname, f.balance if f.balance is not None else "ينتظر"))
            if f.authed else "❌ الدخول: %s" % redact(f.err)[:300])
        f.close()
    else:
        add("ℹ️ السيرفرات توصل — الحين اربط حسابك (/link ← 📧 دخول بالإيميل) وأعد الفحص.")
    return "\n".join(out)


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
        while s.run:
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
    rd = r["reads"].get(60) or r["reads"].get(15)
    lv = {"sup": rd["ctx"]["sup"], "res": rd["ctx"]["res"], "atr": rd["ctx"]["atr"]} if rd else {}
    return {"levels": lv, "feats": feats, "votes": votes, "notes": notes, "patterns": c.patterns, "shape": shape_vec(c),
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


CROSS_SIG = ("council", "cl", "mem", "tr60", "tr15", "z15", "lv", "cs60", "cs15", "m30", "dip", "bb15", "mh60", "dv60", "fib")
CROSS_CTX = ("er", "adx", "sq", "loc60", "bbw")


def cross_feats(x):
    """ميزات النموذج الثاني: كل إشارة لحالها + «إشارة × سياق» (مثلًا: نمط شموع × مكانه، زخم × قوة الترند).
    كذا يتعلّم إن نفس الإشارة تنفع بسوق وتخرب بسوق ثاني."""
    out = {k: x[k] for k in CROSS_SIG if x.get(k)}
    for a in CROSS_SIG:
        va = x.get(a)
        if not va:
            continue
        for b in CROSS_CTX:
            vb = x.get(b)
            if vb:
                out[a + "*" + b] = va * vb
    return out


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
        s.models2 = {h: FTRL(alpha=0.04) for h in HORIZONS}   # النموذج الثاني: يتعلّم «تركيبات» الإشارات مع نوع السوق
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

    def p_pair(s, h, x):
        """احتمال الصعود من النموذجين (الأساسي + نموذج التركيبات)."""
        p1 = s.models[h].predict(x)
        if s.models2[h].seen < 200:
            return p1, p1
        return p1, s.models2[h].predict(cross_feats(x))

    def p_of(s, h, x):
        p1, p2 = s.p_pair(h, x)
        return (p1 + p2) / 2.0

    def predict(s, an, payout):
        """لكل مدة: احتمال الصعود، الاتجاه، الثقة المعايرة، القيمة المتوقعة. ويرجّع أفضل مدة.
        المدة ما تنفع إلا لو النموذجين متفقين على الاتجاه (استنتاج من زاويتين)."""
        out = {}
        with s.lk:
            for h in HORIZONS:
                x = s.x_for(an, h)
                p1, p2 = s.p_pair(h, x)
                p = (p1 + p2) / 2.0
                conf, nb = s.calibrated(h, p)
                d = "BUY" if p >= 0.5 else "SELL"
                ev = conf * payout - (1 - conf) if payout else -1
                split = (p1 - 0.5) * (p2 - 0.5) < 0
                out[h] = {"p": p, "p1": p1, "p2": p2, "split": split, "dir": d, "conf": conf, "bin_n": nb, "ev": ev,
                          "ok": s.qualified(h), "x": x}
        cands = [(v["ev"], h) for h, v in out.items() if v["ok"] and not v["split"] and v["conf"] >= MIN_CONF and v["ev"] > 0 and v["bin_n"] >= 25]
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
                p = s.p_of(h, xs[h])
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
            s.models2[h].update(cross_feats(xs[h]), y, 0.5 if source == "pre" else 1.0)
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
                    "models2": {str(h): m.dump() for h, m in s.models2.items()},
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
                if k in (d.get("models2") or {}):
                    s.models2[h].load(d["models2"][k])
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


def fmt_px(v):
    return ("%.5f" % v).rstrip("0").rstrip(".") if v is not None else "—"


def conclude(L, h=None):
    """الاستنتاج: يبني «قضية الشراء» و«قضية البيع» من المحللين (موزونة بصدقهم)، ويحدد المستوى اللي يلغي الفكرة،
    ويطلع خلاصة واضحة بجملة وحدة — مثل محلل يكتب تقرير قبل الصفقة."""
    an, pred, best = L["an"], L["pred"], L.get("best")
    h = h or best or 60
    reg = regime_of(an)
    bull, bear = [], []
    for b, v in an["votes"].items():
        if abs(v) < 0.25:
            continue
        w = abs(BRAIN.bot_edge(b, h, reg)) + 0.02
        item = (w * abs(v), "%s: %s" % (BOT_AR[b].split(" ", 1)[1], an["notes"].get(b, "")))
        (bull if v > 0 else bear).append(item)
    bull.sort(reverse=True)
    bear.sort(reverse=True)
    sb, ss = sum(w for w, _ in bull), sum(w for w, _ in bear)
    pv = pred[h]
    d = pv["dir"]
    lv = an.get("levels") or {}
    p0 = an.get("price")
    a = lv.get("atr") or 0
    if d == "BUY":
        lvl = lv.get("sup") if lv.get("sup") is not None else (p0 - 2 * a if p0 and a else None)
        inval = "لو السعر نزل تحت %s (الدعم) الفكرة تنلغي" % fmt_px(lvl) if lvl else ""
        target = lv.get("res")
    else:
        lvl = lv.get("res") if lv.get("res") is not None else (p0 + 2 * a if p0 and a else None)
        inval = "لو السعر طلع فوق %s (المقاومة) الفكرة تنلغي" % fmt_px(lvl) if lvl else ""
        target = lv.get("sup")
    tot = sb + ss
    tilt = (sb - ss) / tot if tot else 0.0
    side = "الشراء" if d == "BUY" else "البيع"
    agree_models = not pv.get("split")
    if best is None:
        head = "⏸ ما فيه فرصة تستاهل الحين"
        why = "الثقة أو الجاهزية ما تكفي، أو النموذجين مختلفين" if pv.get("split") else "الثقة أو الجاهزية ما تكفي"
    else:
        jd = L.get("judge") or {}
        head = ("✅ %s %s" % (side, dur_ar(h))) if jd.get("ok", True) else "⏸ %s مرشّح لكن الحكم قال ننتظر" % side
        why = "قضية %s أقوى (%d%% من وزن الأدلة)%s" % (side, round(100 * max(sb, ss) / tot) if tot else 50,
                                                     "، والنموذجين متفقين" if agree_models else "")
    summ = "%s — %s. السوق %s." % (head, why, "ماشي بترند" if reg == "T" else "متذبذب")
    if target is not None and best is not None:
        summ += " الهدف القريب %s." % fmt_px(target)
    return {"head": head, "summary": summ, "bull": [t for _, t in bull[:4]], "bear": [t for _, t in bear[:4]],
            "invalid": inval, "tilt": round(tilt, 2), "models": [round(100 * pv.get("p1", pv["p"])), round(100 * pv.get("p2", pv["p"]))],
            "conf": round(100 * pv["conf"], 1), "h": h, "dir": d}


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
                preds[h] = s.brain.p_of(h, xs[h])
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
        c.execute("CREATE TABLE IF NOT EXISTS users (uid TEXT PRIMARY KEY, name TEXT, role TEXT, ssid TEXT, pref TEXT, cfg TEXT, created REAL)")
        try:   # النسخ القديمة: عمود صاحب الصفقة
            c.execute("ALTER TABLE trades ADD COLUMN uid TEXT")
        except sqlite3.OperationalError:
            pass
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
USER_KEYS = ("AUTO", "AMOUNT", "MAX_OPEN", "MAX_PER_HOUR", "DAILY_STOP_LOSS", "DAILY_TAKE_PROFIT",
             "LOSS_STREAK_PAUSE", "PAUSE_MIN", "MIN_PAYOUT", "MIN_CONF", "ENTRY_SMART", "TG_SIGNALS", "AI_TRADE", "REAL_OK")   # كل حساب له قيمه
TG_ADMINS = []      # Chat ID المسؤولين (يوافقون على المستخدمين الجدد)
TUNNEL = True       # رابط عام للتطبيق داخل تيليجرام (عن طريق cloudflared — مجاني وبدون حساب)
PUBLIC_URL = ""     # لو عندك رابط https خاص فيك (اختياري)
APP_URL = [""]      # رابط التطبيق داخل تيليجرام (يتحدّث لحاله)


def check_setting(k, v):
    """يتأكد من القيمة وحدودها ← (True، القيمة) أو (False، السبب)."""
    if k not in SETTINGS:
        return False, "إعداد غير معروف: %s" % k
    typ, lo, hi, ar = SETTINGS[k]
    try:
        if typ is bool:
            v = v if isinstance(v, bool) else str(v).lower() in ("1", "true", "on", "yes", "نعم")
        else:
            v = typ(v)
            if typ is float and not math.isfinite(v):
                raise ValueError
            if (lo is not None and v < lo) or (hi is not None and v > hi):
                return False, "%s لازم بين %s و %s" % (ar, lo, hi)
    except (TypeError, ValueError, OverflowError):
        return False, "قيمة غلط لـ %s" % ar
    return True, v


def apply_setting(k, v):
    ok, r = check_setting(k, v)
    if not ok:
        return False, r
    globals()[k] = r
    return True, "%s = %s" % (SETTINGS[k][3], r)


UNLIMITED_KEYS = ("MAX_OPEN", "MAX_PER_HOUR", "DAILY_STOP_LOSS", "DAILY_TAKE_PROFIT", "LOSS_STREAK_PAUSE")
LIMITS_MIGRATE = [False]


def save_settings():
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"ver": 40, "limits_v54": True, "settings": {k: globals()[k] for k in SETTINGS},
                       "telegram": {"token": TG_TOKEN, "chat": TG_CHAT, "admins": TG_ADMINS},
                       "app": {"tunnel": TUNNEL, "public_url": PUBLIC_URL},
                       "pocket": {"ssid": PO_SSID, "pref": PO_PREF}, "platform": PLATFORM[0]},
                      f, ensure_ascii=False, indent=1)
    except OSError as e:
        print("تعذّر حفظ الإعدادات:", e)


def load_settings():
    global TUNNEL, PUBLIC_URL
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return
    if (d.get("ver") or 0) >= 20:   # إعدادات النسخة القديمة ما تنقل — بس التوكنات
        for k, v in (d.get("settings") or {}).items():
            if k in SETTINGS and not (k in UNLIMITED_KEYS and not d.get("limits_v54")):
                apply_setting(k, v)
    if not d.get("limits_v54"):          # 5.4: «بدون حد» صار الأساس (طلبك) — مرة وحدة، وبعدها اللي تختاره ينحفظ
        LIMITS_MIGRATE[0] = True
    if d.get("platform") in ("pocket", "expert") and not os.environ.get("ZP_PLATFORM") and "--expert" not in sys.argv and "--pocket" not in sys.argv:
        PLATFORM[0] = d["platform"]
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
    adm = tg.get("admins") or []
    if isinstance(adm, (str, int)):
        adm = [adm]
    TG_ADMINS[:] = [str(a).strip() for a in adm if str(a).strip().lstrip("-").isdigit()]
    if TG_CHAT and TG_CHAT not in TG_ADMINS:     # الربط القديم (محادثة وحدة) ← صاحبها مسؤول
        TG_ADMINS.append(TG_CHAT)
    app = d.get("app") or {}
    if "tunnel" in app:
        TUNNEL = bool(app["tunnel"])
    PUBLIC_URL = str(app.get("public_url") or "").strip()


def html_esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def sig_ar(sig):
    return "🟢 شراء ▲" if sig == "BUY" else "🔴 بيع ▼"


def money(v):
    return ("%+.2f$" % v) if v else "0$"


# ============ الحسابات: أكثر من شخص، وكل واحد له حسابه ============
# كل حساب: توكن بوكت حقه، اتصال حقه، صفقاته وإعداداته ومخاطره. التحليل والتعلّم مشتركين (عقل واحد يتعلم من الكل).
# التداول التلقائي يشتغل على هذا الجهاز — يعني لو طلعت من تيليجرام أو سكّرت الجوال، البوت يكمل لحاله.
ROLES_AR = {"admin": "👑 مسؤول", "user": "👤 مستخدم", "pending": "⏳ ينتظر الموافقة", "blocked": "⛔ موقوف"}
ACCOUNTS = {}
ACC_LK = threading.RLock()
SIM_FEED = [None]


class Account:
    def __init__(s, uid, name="", role="user", ssid="", pref=None, cfg=None, created=None):
        s.uid, s.name, s.role, s.ssid = str(uid), (name or str(uid)).strip()[:60], role, (ssid or "").strip()
        s.pref, s.cfg = dict(pref or {}), dict(cfg or {})
        s.created = created or time.time()
        s.feed = None
        s.open, s.pending, s.signals = {}, {}, {}
        s.risk = {"paused_until": 0.0, "streak": 0, "why": ""}
        s.hour = deque(maxlen=200)
        s.ai_hour = deque(maxlen=60)
        s.conn, s.err, s.need_ssid = "يبدأ…", "", not s.ssid
        s.reconnect, s.dead, s.tries, s.sig_t = False, False, 0, 0.0
        s.ui, s.thread = {}, None

    def get(s, k):
        v = s.cfg.get(k)
        if v is None:
            return globals()[k]
        if k == "MIN_CONF":
            return max(v, MIN_CONF)      # الحساب يقدر يشدّد الثقة بس، ما ينزلها عن حد المسؤول
        return v

    def set(s, k, v, save=True):
        if k not in USER_KEYS:
            return False, "هذا الإعداد للمسؤول بس"
        ok, r = check_setting(k, v)
        if not ok:
            return False, r
        if k == "MIN_CONF" and r < MIN_CONF:
            return False, "أقل ثقة ما تنزل عن %.2f (حد المسؤول)" % MIN_CONF
        s.cfg[k] = r
        if k == "AUTO" and not r:
            s.pending.clear()
        if save:
            user_save(s)
        return True, "%s = %s" % (SETTINGS[k][3], r)

    @property
    def is_tg(s):
        return s.uid.lstrip("-").isdigit()

    def can_trade(s):
        return s.role in ("admin", "user")

    def authed(s):
        f = s.feed
        return f is not None and f.authed and f.alive()

    def is_real(s):
        f = s.feed
        return bool(f is not None and f.real_seen and not SIM)

    def real_block(s):
        """الحساب الحقيقي يحتاج موافقة صاحبه مرة وحدة (REAL_OK) قبل أي صفقة. بعدها حدوده هو (المبلغ وحد الخسارة...)."""
        if s.is_real() and not s.get("REAL_OK"):
            return "الحساب المربوط حقيقي 💵 — لازم توافق على التداول بفلوس حقيقية أول (زر «أوافق» بالرئيسية أو /real)"
        return None

    def view(s):
        f = s.feed
        return {"uid": s.uid, "name": s.name, "role": s.role, "role_ar": ROLES_AR.get(s.role, s.role), "conn": s.conn,
                "err": s.err, "need_ssid": s.need_ssid and s.can_trade(), "linked": bool(s.ssid) or SIM, "authed": s.authed(),
                "balance": f.balance if f is not None else None, "real_seen": bool(f is not None and f.real_seen), "real": s.is_real(), "real_ok": bool(s.get("REAL_OK")),
                "auto": bool(s.get("AUTO")), "risk": s.risk["why"], "open": len(s.open), "tg": s.is_tg,
                "blogin": (BLOGIN.get(s.uid) or {}).get("msg", ""),
                "settings": {k: s.get(k) for k in USER_KEYS}}


def accounts():
    with ACC_LK:
        return list(ACCOUNTS.values())


def get_acc(uid):
    return ACCOUNTS.get(str(uid)) if uid is not None else None


def user_save(acc):
    db_exec("INSERT OR REPLACE INTO users (uid,name,role,ssid,pref,cfg,created) VALUES (?,?,?,?,?,?,?)",
            (acc.uid, acc.name, acc.role, acc.ssid, json.dumps(acc.pref), json.dumps(acc.cfg), acc.created))


def user_add(uid, name="", role="user", start=True):
    with ACC_LK:
        acc = ACCOUNTS.get(str(uid))
        if acc is None:
            acc = ACCOUNTS[str(uid)] = Account(uid, name, role)
            user_save(acc)
    if start:
        acc_start(acc)
    return acc


def user_set_role(acc, role):
    acc.role = role
    if role in ("blocked", "pending"):
        acc.cfg["AUTO"] = False
        acc.pending.clear()
        acc.reconnect = True
    user_save(acc)
    if role in ("admin", "user"):
        acc_start(acc)


def user_delete(acc):
    with ACC_LK:
        ACCOUNTS.pop(acc.uid, None)
    acc.dead = True
    acc.cfg["AUTO"] = False
    db_exec("DELETE FROM users WHERE uid=?", (acc.uid,))


def users_load(start=True):
    """يحمّل الحسابات من قاعدة البيانات. أول مرة: ينقل ربط النسخة القديمة لحساب «هذا الجهاز»."""
    for uid, name, role, ssid, pref, cfg, created in db_rows("SELECT uid,name,role,ssid,pref,cfg,created FROM users"):
        try:
            pr, cf = json.loads(pref or "{}"), json.loads(cfg or "{}")
        except ValueError:
            pr, cf = {}, {}
        ACCOUNTS[uid] = Account(uid, name, role or "user", ssid or "", pr, {k: v for k, v in cf.items() if k in USER_KEYS
                                                                            and not (LIMITS_MIGRATE[0] and k in UNLIMITED_KEYS)}, created)
        if LIMITS_MIGRATE[0]:
            user_save(ACCOUNTS[uid])
    if LIMITS_MIGRATE[0]:
        LIMITS_MIGRATE[0] = False
        save_settings()
    for a in TG_ADMINS:
        acc = ACCOUNTS.get(a) or user_add(a, "المسؤول", "admin", start=False)
        if acc.role != "admin":
            acc.role = "admin"
            user_save(acc)
    if not any(a.uid == "local" or (a.is_tg and a.uid in TG_ADMINS) for a in accounts()):
        user_add("local", "هذا الجهاز", "admin", start=False)
    if PO_SSID:   # ربط قديم (من النسخة 3 أو po_setup.py) ← لحساب المسؤول
        tgt = ACCOUNTS.get(TG_CHAT) or ACCOUNTS.get("local") or next((a for a in accounts() if a.role == "admin"), None)
        if tgt is not None and tgt.ssid != PO_SSID:
            tgt.ssid, tgt.pref, tgt.need_ssid = PO_SSID, dict(PO_PREF), False
            if AUTO and "AUTO" not in tgt.cfg:
                tgt.cfg["AUTO"] = True
            user_save(tgt)
        globals()["PO_SSID"] = ""
        PO_PREF.clear()
        save_settings()
    if start:
        for acc in accounts():
            acc_start(acc)


def sim_feed():
    with ACC_LK:
        if SIM_FEED[0] is None:
            SIM_FEED[0] = SimFeed()
        return SIM_FEED[0]


def acc_start(acc):
    if acc.thread is not None and acc.thread.is_alive():
        return
    acc.dead = False
    acc.thread = threading.Thread(target=acc_conn_loop, args=(acc,), daemon=True)
    acc.thread.start()


def acc_conn_loop(acc):
    """يحافظ على اتصال الحساب بالمنصة: يدخل، ويعيد لو انقطع، ويوقف لو الحساب انوقف."""
    delay = 5
    while not acc.dead:
        try:
            if not acc.can_trade():
                if acc.feed is not None and not SIM:
                    acc.feed.close()
                acc.feed, acc.conn = None, ROLES_AR.get(acc.role, acc.role)
                time.sleep(1)
                continue
            if SIM:
                acc.feed, acc.conn, acc.need_ssid = sim_feed(), "محاكاة", False
                if acc.reconnect:
                    acc.reconnect = False
                    acc.tries += 1
                time.sleep(0.5)
                continue
            if not acc.ssid:
                if _bg_relogin(acc):
                    continue
                acc.conn, acc.need_ssid = "ينتظر ربط الحساب", True
                time.sleep(1)
                continue
            if acc.reconnect and acc.feed is not None:
                acc.feed.close()
                acc.feed = None
            if acc.feed is None:
                acc.reconnect, acc.conn = False, "يتصل بالمنصة…"
                try:
                    f = make_feed(acc.ssid, pref=acc.pref, on_pref=lambda a=acc: user_save(a))
                except ValueError as e:
                    acc.conn, acc.err, acc.need_ssid = "التوكن غلط", str(e), True
                    acc.tries += 1
                    time.sleep(3)
                    continue
                acc.err = f.err
                if not f.authed and f.unauth and _bg_relogin(acc):
                    f.close()
                    continue
                if not f.authed:
                    f.close()
                    acc.conn, acc.need_ssid = "ما دخل", f.unauth
                    acc.tries += 1
                    wait = 300 if f.unauth else delay
                    delay = min(delay * 2, 120)
                    for _ in range(int(wait * 2)):
                        if acc.reconnect or acc.dead:
                            break
                        time.sleep(0.5)
                    continue
                acc.feed, acc.need_ssid = f, False
                acc.tries += 1
                delay = 5
            f = acc.feed
            if not f.alive():
                acc.conn, acc.err = "انقطع — يعيد الاتصال", f.err
                f.close()
                acc.feed = None
                for _ in range(int(delay * 2)):
                    if acc.reconnect or acc.dead:
                        break
                    time.sleep(0.5)
                delay = min(delay * 2, 120)
                continue
            acc.conn, acc.err = "متصل", getattr(f, "mismatch", "")
            time.sleep(0.5)
        except Exception as e:
            acc.err = "خطأ: %s" % redact(str(e))[:120]
            time.sleep(2)
    if acc.feed is not None and not SIM:
        acc.feed.close()
    acc.feed = None


# ============ 🔑 دخول تلقائي بالحساب (بدون نسخ توكن) ============
# البوت يفتح صفحة دخول Pocket Option بمتصفح Edge/Chrome اللي بجهازك (نافذة حقيقية للموقع الرسمي)،
# تسجّل دخول ببريدك وكلمة السر (أو البوت يعبيها لك)، والبوت يلتقط رسالة الدخول الكاملة (التوكن + رقم الحساب) بنفسه
# عن طريق أداة المطوّر المدمجة بالمتصفح (DevTools Protocol) — على جهازك بس (127.0.0.1)، وما يرسل شي لأي مكان ثاني.
# بعدها المتصفح يبقى مسجّل دخول بملف خاص بالبوت (po_browser)، فلما التوكن ينتهي البوت يجدّده بنفسه بالخلفية.
PO_SITE = "https://pocketoption.com"
PO_LOGIN_URL = PO_SITE + "/en/login/"
PO_CABINET = {"demo": PO_SITE + "/en/cabinet/demo-quick-high-low/", "real": PO_SITE + "/en/cabinet/quick-high-low/"}
BLOGIN = {}          # حالة الدخول التلقائي لكل حساب: uid ← {"busy", "msg", "ok", "t"}
BLOGIN_LK = threading.Lock()


def po_profile_dir(key=""):
    """ملف متصفح منفصل لكل حساب صديق (جلسته وكوكيزه ما تختلط بحسابك)."""
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "po_browser")
    return os.path.join(base, "u_" + re.sub(r"[^0-9A-Za-z_-]", "", key)) if key else base


def acc_profile_key(acc):
    return "" if acc.role == "admin" else acc.uid


def find_browser():
    """Edge (موجود بكل ويندوز 10/11) أو Chrome — أو المسار بمتغير ZP_BROWSER."""
    c = [os.environ.get("ZP_BROWSER", "")]
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("LOCALAPPDATA", "")):
            c += [os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                  os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    elif sys.platform == "darwin":
        c += ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    c += [shutil.which(n) or "" for n in ("msedge", "microsoft-edge", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")]
    c += ["/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"]
    return next((x for x in c if x and os.path.isfile(x)), None)


def _free_port():
    sk = socket.socket()
    sk.bind(("127.0.0.1", 0))
    pt = sk.getsockname()[1]
    sk.close()
    return pt


class CDP:
    """عميل صغير لأداة مطوّر المتصفح (Chrome DevTools Protocol) — محلي بس."""

    def __init__(s, ws_url, on_event=None):
        u = urllib.parse.urlsplit(ws_url)
        if u.hostname not in ("127.0.0.1", "localhost"):
            raise ValueError("CDP محلي بس")
        s.n, s.res, s.cv, s.on_event = 0, {}, threading.Condition(), on_event
        s.ws = WSClient(ws_url, {}, on_text=s._on, timeout=10)
        s.ws.connect()

    def _on(s, t):
        try:
            m = json.loads(t)
        except ValueError:
            return
        if "id" in m:
            with s.cv:
                s.res[m["id"]] = m
                s.cv.notify_all()
        elif s.on_event:
            s.on_event(m.get("method", ""), m.get("params") or {})

    def call(s, method, params=None, timeout=10):
        with s.cv:
            s.n += 1
            i = s.n
        s.ws.send_text(json.dumps({"id": i, "method": method, "params": params or {}}))
        t_end = time.time() + timeout
        with s.cv:
            while i not in s.res and time.time() < t_end and s.ws.alive:
                s.cv.wait(0.2)
            return s.res.pop(i, {}).get("result")

    def close(s):
        s.ws.close()


def _json_get(url, timeout=3):
    return json.loads(urllib.request.urlopen(url, timeout=timeout).read().decode("utf-8"))


FILL_JS = r"""(function(e,p){function put(el,v){var d=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value');d.set.call(el,v);
el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));}
var em=document.querySelector('input[name=email],input[type=email],input[name=login],input[name=username]'),pw=document.querySelector('input[name=password],input[type=password]');
if(!em||!pw)return 'noform';put(em,e);put(pw,p);
var b=(pw.form&&pw.form.querySelector('button[type=submit],input[type=submit]'))||document.querySelector('form button[type=submit]');
if(b){b.click();return 'sent'}if(pw.form){pw.form.submit();return 'sent'}return 'filled';})(%s,%s)"""


CODE_JS = r"""(function(v){var el=document.querySelector('input[autocomplete="one-time-code"],input[name*="code" i],input[name*="otp" i],input[name*="2fa" i],input[name*="token" i]');
if(!el||el.offsetParent===null)return 'none';if(v===null)return 'has';var d=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value');d.set.call(el,v);
el.dispatchEvent(new Event('input',{bubbles:true}));var b=(el.form&&el.form.querySelector('button[type=submit],input[type=submit]'));if(b)b.click();else if(el.form)el.form.submit();return 'sent';})(%s)"""


def po_browser_login(mode="demo", email="", password="", headless=False, timeout=600, status=None, start_url=None, site=None, exe=None,
                     hidden=False, profile="", ask_code=None):
    """يفتح المتصفح على موقع المنصة ويلتقط رسالة auth الكاملة لما تسجّل دخول. يرجع {"ok", "ssid", "msg"}.
    mode: demo / real — لو الموقع فتح الحساب الثاني ينقله للمطلوب. site/start_url للاختبار بس."""
    say = status or (lambda m: None)
    exe = exe or find_browser()
    if not exe:
        return {"ok": False, "msg": "ما لقيت متصفح Edge أو Chrome بالجهاز — ثبّت واحد منهم، أو الصق رسالة auth يدوي"}
    eo = PLATFORM[0] == "expert"
    site = site or ("expertoption.com" if eo else "pocketoption.com")
    want = 0 if mode == "real" else 1
    port, prof = _free_port(), po_profile_dir(profile)
    os.makedirs(prof, exist_ok=True)
    url0 = start_url or (EO_APP if eo else PO_CABINET["real" if want == 0 else "demo"])
    args = [exe, "--remote-debugging-port=%d" % port, "--remote-allow-origins=*", "--user-data-dir=" + prof, "--no-first-run",
            "--no-default-browser-check", "--disable-features=Translate", "--window-size=1150,860", "--new-window"]
    if headless or hidden:                       # hidden = نافذة عادية بس مخفية (للاختبار)
        args += ["--headless=new", "--disable-gpu"]
    if not hasattr(os, "geteuid") or os.geteuid() == 0:
        args += ["--no-sandbox"] if os.name != "nt" else []
    try:
        proc = subprocess.Popen(args + [url0], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        return {"ok": False, "msg": "ما قدرت أفتح المتصفح: %s" % e}
    got = {"auth": None, "ok": False, "bad": False, "t": 0.0}
    cdp = None
    try:
        tgt = None
        for _ in range(100):
            try:
                pages = [t for t in _json_get("http://127.0.0.1:%d/json" % port) if t.get("type") == "page"]
                tgt = next((t for t in pages if site in (t.get("url") or "")), None) or (pages[0] if pages else None)
                if tgt and tgt.get("webSocketDebuggerUrl"):
                    break
            except Exception:
                pass
            if proc.poll() is not None:
                return {"ok": False, "msg": "المتصفح انقفل قبل ما يفتح (لو Edge مفتوح بنفس الملف قفله وجرب)"}
            time.sleep(0.15)
        if not tgt:
            return {"ok": False, "msg": "ما قدرت أتصل بالمتصفح"}

        def on_ev(m, p):
            if eo:                                 # Expert Option: التوكن داخل أي رسالة يرسلها الموقع لسيرفره
                d = (p.get("response") or {}).get("payloadData") or ""
                if d[:1] == "%":
                    d = urllib.parse.unquote(d)
                if m == "Network.webSocketFrameSent" and not got["auth"]:
                    mt = re.search(r'"token"\s*:\s*"([A-Za-z0-9]{16,128})"', d)
                    if mt:
                        got["auth"], got["t"], got["ok"], got["bad"] = eo_ssid(mt.group(1), want == 1), time.time(), False, False
                elif m == "Network.webSocketFrameReceived" and got["auth"]:
                    if re.search(r'"action"\s*:\s*"profile"', d[:200]):
                        got["ok"] = True
                return
            if m == "Network.webSocketFrameSent":
                d = (p.get("response") or {}).get("payloadData") or ""
                if d.startswith('42["auth"'):
                    got["auth"], got["t"], got["ok"], got["bad"] = d, time.time(), False, False
            elif m == "Network.webSocketFrameReceived" and got["auth"]:
                d = (p.get("response") or {}).get("payloadData") or ""
                if "successauth" in d[:80]:
                    got["ok"] = True
                elif "NotAuthorized" in d[:80]:
                    got["bad"] = True
        cdp = CDP(tgt["webSocketDebuggerUrl"], on_ev)
        cdp.call("Network.enable")
        cdp.call("Page.enable")
        if not headless:
            cdp.call("Page.bringToFront")
            say("🔑 فتحت نافذة Pocket Option — سجّل دخول بحسابك (البريد وكلمة السر)، وأنا ألتقط الدخول بنفسي.")
        else:
            cdp.call("Page.reload")             # عشان نلتقط رسالة الدخول من أولها
        filled, moved, t_end = False, 0, time.time() + timeout
        while time.time() < t_end:
            if proc.poll() is not None or not cdp.ws.alive:
                return {"ok": False, "msg": "انقفلت نافذة الدخول قبل ما يكتمل"}
            if got["auth"] and (got["ok"] or time.time() - got["t"] > 6) and not got["bad"]:
                try:
                    a = plat_auth(got["auth"])
                except ValueError:
                    a = None
                if a and eo:
                    return {"ok": True, "ssid": got["auth"], "msg": "التقطت الدخول ✓ (%s)" % ("حقيقي" if want == 0 else "تجريبي")}
                if a and a.get("isDemo") == want:
                    return {"ok": True, "ssid": got["auth"], "msg": "التقطت الدخول ✓ (%s)" % ("حقيقي" if want == 0 else "تجريبي")}
                if a and moved < 2:                # الموقع فتح الحساب الثاني ← ننقله للمطلوب
                    moved += 1
                    got["auth"] = None
                    say("↪️ أنقل للحساب %s…" % ("الحقيقي" if want == 0 else "التجريبي"))
                    cdp.call("Page.navigate", {"url": start_url or PO_CABINET["real" if want == 0 else "demo"]})
            href = ((cdp.call("Runtime.evaluate", {"expression": "location.href", "returnByValue": True}, 5) or {}).get("result") or {}).get("value") or ""
            if "/login" in href and email and password and not filled:
                time.sleep(1.5)
                r = ((cdp.call("Runtime.evaluate", {"expression": FILL_JS % (json.dumps(email), json.dumps(password)), "returnByValue": True}) or {})
                     .get("result") or {}).get("value")
                filled = r in ("sent", "filled")
                got["tf"] = time.time()
                say("✍️ عبّيت البريد وكلمة السر — لو طلع لك تحقق (كابتشا) كمّله بالنافذة." if filled and not hidden else
                    "✍️ عبّيت البريد وكلمة السر — أنتظر الموقع…" if filled else "✍️ سجّل دخول بالنافذة.")
            if filled and ask_code and not got.get("code_done") and time.time() - got.get("tf", time.time()) > 4:
                has = ((cdp.call("Runtime.evaluate", {"expression": CODE_JS % "null", "returnByValue": True}, 5) or {}).get("result") or {}).get("value")
                if has == "has":
                    got["code_done"] = True
                    code = ask_code()
                    if code:
                        cdp.call("Runtime.evaluate", {"expression": CODE_JS % json.dumps(str(code).strip()[:12]), "returnByValue": True})
                        got["tf"] = time.time()
                        say("🔢 كتبت الرمز — أنتظر الموقع…")
            if hidden and filled and "/login" in href and time.time() - got.get("tf", time.time()) > 30:
                return {"ok": False, "msg": "الموقع ما قبل الدخول: البريد/كلمة السر غلط، أو طلب تحقق (كابتشا/رمز) — "
                                            "سجّل دخول مرة من متصفح الكمبيوتر اللي عليه البوت، أو الصق رسالة auth يدوي"}
            if headless and "/login" in href:
                return {"ok": False, "msg": "انتهى تسجيل الدخول بالمتصفح — لازم تدخل مرة ثانية", "need_login": True}
            if (("app." in href or "/app" in href) if eo else "/cabinet" in href) and not got["auth"] and moved == 0 and time.time() - got.get("tc", time.time()) > 12:
                got["tc"] = time.time()
                cdp.call("Page.reload")
            got.setdefault("tc", time.time())
            time.sleep(1)
        return {"ok": False, "msg": "انتهى الوقت وما سجّلت دخول"}
    except Exception as e:
        return {"ok": False, "msg": "خطأ بالدخول التلقائي: %s" % redact(str(e))[:150]}
    finally:
        if cdp is not None:
            try:
                cdp.call("Browser.close", timeout=3)
            except Exception:
                pass
            cdp.close()
        try:
            proc.wait(5)
        except Exception:
            proc.kill()


def acc_auto_login(acc, mode=None, email="", password="", headless=False, notify=None, hidden=False, ask_code=None):
    """دخول تلقائي لحساب: يلتقط التوكن ويربطه. يشتغل بخيط لحاله، والحالة تظهر بالصفحة وتيليجرام."""
    mode = mode or kv_get("po_auto:" + acc.uid) or "demo"
    st = BLOGIN.setdefault(acc.uid, {})
    with BLOGIN_LK:
        if st.get("busy"):
            return {"ok": False, "msg": "فيه دخول تلقائي شغّال الحين"}
        st.update(busy=True, ok=False, msg="⏳ يفتح المتصفح…", t=time.time())

    def say(m):
        st["msg"] = m
        if notify:
            notify(m)
    try:
        r = po_browser_login(mode, email, password, headless=headless, timeout=120 if headless or hidden else 600, status=say,
                             hidden=hidden, profile=acc_profile_key(acc), ask_code=ask_code)
        if r["ok"]:
            kv_set("po_auto:" + acc.uid, mode)
            say("🔗 يربط الحساب…")
            lr = link_account(acc, r["ssid"])
            r = {"ok": lr["ok"], "msg": ("✅ " if lr["ok"] else "❌ ") + lr["msg"]}
        else:
            r["msg"] = "❌ " + r["msg"]
        say(r["msg"])
        st["ok"] = r["ok"]
        return r
    finally:
        st["busy"] = False


def auto_refresh_ok(acc):
    """التجديد التلقائي بالخلفية: لو دخل تلقائي قبل (ملف المتصفح موجود) وما جربنا آخر 10 دقايق."""
    if SIM or not kv_get("po_auto:" + acc.uid) or not os.path.isdir(po_profile_dir(acc_profile_key(acc))) or not find_browser():
        return False
    st = BLOGIN.setdefault(acc.uid, {})
    if st.get("busy") or time.time() - st.get("bg", 0) < 600:
        return False
    st["bg"] = time.time()
    return True


def _bg_relogin(acc):
    """التوكن انتهى/انرفض ← لو سبق ودخل تلقائي: يجدده بالخلفية من المتصفح (مسجّل دخول) بدون ما يسألك."""
    if not auto_refresh_ok(acc):
        return False
    acc.conn = "🔑 يجدد الدخول تلقائي…"
    r = po_browser_login(kv_get("po_auto:" + acc.uid) or "demo", headless=True, timeout=90, profile=acc_profile_key(acc))
    if r.get("ok"):
        acc.ssid, acc.pref, acc.err, acc.need_ssid = r["ssid"], {}, "", False
        user_save(acc)
        print("[po] %s: تجدد الدخول تلقائي" % acc.uid)
        return True
    acc.err = (acc.err + " · " if acc.err else "") + "التجديد التلقائي: " + r.get("msg", "")
    if r.get("need_login"):
        acc.err += " — اضغط «🔑 دخول تلقائي» وسجّل دخول مرة"
    return False


def link_account(acc, raw, wait=45):
    """يربط توكن بوكت بالحساب وينتظر الرد الحقيقي من المنصة."""
    ss = str(raw or "").strip()
    try:
        plat_auth(ss)
    except ValueError as e:
        return {"ok": False, "msg": str(e)}
    if not acc.can_trade():
        return {"ok": False, "msg": "حسابك لسا ما انقبل"}
    nouid = "" if PLATFORM[0] == "expert" or po_auth(ss).get("uid") else ("\n⚠️ اللي لصقته فيه التوكن بس بدون رقم حسابك (uid) — المنصة غالبًا ترفضه. "
                                                "الأسهل: زر «🔑 دخول تلقائي» (تسجّل دخول بإيميلك والبوت يجيب كل شي)، أو الصق رسالة 42[\"auth\",{...}] كاملة.")
    t0 = acc.tries
    acc.ssid, acc.pref, acc.need_ssid, acc.err = ss, {}, False, ""
    user_save(acc)
    acc.reconnect = True
    acc_start(acc)
    t_end = time.time() + wait
    while time.time() < t_end:
        if acc.tries > t0:
            f = acc.feed
            if f is not None and f.authed:
                real = f.real_seen and not SIM
                msg = ("تم الدخول للحساب %s ✓" % ("الحقيقي 💵" if real else "التجريبي 🧪")) + (" — الرصيد $%s" % format(f.balance, ",.2f") if f.balance is not None else "")
                if real and not acc.get("REAL_OK"):
                    msg += "\n⚠️ هذا حساب حقيقي: البوت ما بيتداول فيه لين توافق بنفسك (زر «أوافق» بالرئيسية أو /real)."
                return {"ok": True, "real": real, "msg": msg}
            return {"ok": False, "msg": (acc.err or "المنصة رفضت التوكن") + nouid}
        time.sleep(0.2)
    return {"ok": False, "msg": "حفظته — يحاول يدخل الحين (شوف الحالة)" + nouid}


def data_feed():
    """مصدر الأسعار للتحليل: أول حساب متصل (المسؤول أول). التحليل واحد للكل، والصفقات كل واحد من حسابه."""
    if SIM:
        return sim_feed()
    cur = FEED_REF[0]
    accs = sorted(accounts(), key=lambda a: (a.role != "admin", a.created))
    if cur is not None and cur.authed and cur.alive() and any(a.feed is cur for a in accs):
        return cur
    for a in accs:
        f = a.feed
        if f is not None and f.authed and f.alive():
            return f
    return None


# ============ تيليجرام: بوت لأكثر من شخص + تطبيق بواجهة كاملة ============
TGBOT = None


def B(t, d):
    return {"text": t, "callback_data": d[:64]}


def BW(t, url):
    return {"text": t, "web_app": {"url": url}}


def notify_user(acc, html, kb=None, force=False):
    """رسالة لصاحب الحساب بتيليجرام (لو حسابه من تيليجرام ورسائله شغّالة)."""
    if TGBOT is None or acc is None or not acc.is_tg or acc.role == "blocked":
        return
    if force or acc.get("TG_SIGNALS"):
        TGBOT.send(acc.uid, html, kb)


def notify_admins(html, kb=None):
    if TGBOT is None:
        return
    for a in TG_ADMINS:
        TGBOT.send(a, html, kb)


def init_data_user(init, token=None, max_age=86400):
    """يتحقق من توقيع تيليجرام لبيانات التطبيق (initData) ← رقم المستخدم، أو None لو مزوّر/قديم.
    المفتاح = HMAC_SHA256("WebAppData", توكن البوت) · التوقيع = HMAC_SHA256(المفتاح، الحقول مرتبة)."""
    token = token if token is not None else TG_TOKEN
    if not init or not token or len(init) > 8192:
        return None
    try:
        pairs = urllib.parse.parse_qsl(init, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    d = dict(pairs)
    h = d.pop("hash", "")
    if not h or len(d) != len(pairs) - 1:
        return None
    dcs = "\n".join("%s=%s" % (k, d[k]) for k in sorted(d))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest(), h):
        return None
    try:
        age = time.time() - int(d.get("auth_date", "0"))
        uid = json.loads(d.get("user") or "{}").get("id")
    except (ValueError, AttributeError):
        return None
    if uid is None or age > max_age or age < -300:
        return None
    return str(uid)


def opp_pick(now, need_ok=True):
    """أقوى فرصة الحين بين كل الأسواق ← (سوق، تحليله، المدة) أو None."""
    best = None
    for sym, L in list(LAST.items()):
        if now - L.get("t", 0) > 8 or L.get("best") is None:
            continue
        if need_ok and not (L.get("judge") or {}).get("ok", True):
            continue
        b = L["pred"][L["best"]]
        if best is None or b["ev"] > best[0]:
            best = (b["ev"], sym, L)
    return (best[1], best[2], best[2]["best"]) if best else None


def hero_view(now=None):
    """بطاقة «أقوى فرصة» مع الاستنتاج كامل (لو ما فيه فرصة: أقرب سوق لها وليش لا)."""
    now = now or srv()
    f = FEED_REF[0]
    pk = opp_pick(now, need_ok=False)
    if pk is None:
        cands = [(max(v["conf"] for v in L["pred"].values()), s_, L) for s_, L in list(LAST.items()) if now - L.get("t", 0) < 10]
        if not cands:
            return None
        _, sym, L = max(cands, key=lambda z: z[0])
        h = max(L["pred"], key=lambda k: L["pred"][k]["conf"])
    else:
        sym, L, h = pk
    c = conclude(L, h)
    c.update(sym=sym, name=f.name_of(sym) if f else sym, ok=pk is not None and (L.get("judge") or {}).get("ok", True),
             judge=(L.get("judge") or {}).get("text", [])[:4], cverdict=L["an"].get("cverdict", ""), price=L["an"].get("price"),
             pay=f.payout(sym) if f else None)
    return c


class TGBot:
    """بوت تيليجرام: قائمة أزرار كاملة (كل شي من داخل المحادثة) + زر يفتح التطبيق بالواجهة الكاملة.
    كل شخص يكتب /start يصير له حساب خاص (بعد موافقة المسؤول)."""

    def __init__(s, token, start=True):
        s.token, s.q, s.ev = token, deque(maxlen=800), threading.Event()
        s.ok, s.err, s.off, s.me, s.menu_url, s.sync = False, "", 0, {}, None, not start
        s.lk = threading.Lock()
        if start:
            threading.Thread(target=s._sender, daemon=True).start()
            threading.Thread(target=s._poller, daemon=True).start()

    # ---------- الإرسال ----------
    def api(s, method, params=None, timeout=35):
        url = "https://api.telegram.org/bot%s/%s" % (s.token, method)
        p = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v) for k, v in (params or {}).items() if v is not None}
        data = urllib.parse.urlencode(p).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            try:
                return json.loads(e.read().decode())
            except Exception:
                raise e

    def call(s, method, params):
        if PLATFORM[0] == "expert" and isinstance(params, dict):
            params = {k: (brand(v) if k in ("text", "caption") and isinstance(v, str) else v) for k, v in params.items()}
        s.q.append((method, params))
        s.ev.set()
        if s.sync:
            s.flush()

    def send(s, chat, html, kb=None):
        s.call("sendMessage", {"chat_id": chat, "text": html[:4000], "parse_mode": "HTML", "disable_web_page_preview": True,
                               "reply_markup": {"inline_keyboard": kb} if kb else None})

    def show(s, acc, html, kb, mid=None):
        """يعرض شاشة: يعدّل نفس الرسالة (تنقّل سلس بين الشاشات) أو يرسل جديدة."""
        if mid:
            s.call("editMessageText", {"chat_id": acc.uid, "message_id": mid, "text": html[:4000], "parse_mode": "HTML",
                                       "disable_web_page_preview": True, "reply_markup": {"inline_keyboard": kb}})
        else:
            s.send(acc.uid, html, kb)

    def flush(s):
        with s.lk:
            while s.q:
                method, params = s.q.popleft()
                try:
                    r = s.api(method, params, 20)
                    if r.get("ok"):
                        s.ok, s.err = True, ""
                    else:
                        desc = str(r.get("description", ""))
                        if "not modified" in desc:
                            continue
                        ra = ((r.get("parameters") or {}).get("retry_after"))
                        if ra and not s.sync:
                            time.sleep(min(30, int(ra)))
                            s.q.appendleft((method, params))
                            continue
                        if method == "editMessageText":     # الرسالة قديمة/انحذفت ← نرسل جديدة
                            s.q.appendleft(("sendMessage", {k: v for k, v in params.items() if k != "message_id"}))
                            continue
                        s.err = redact(desc)[:120]
                except Exception as e:
                    s.ok, s.err = False, redact(str(e))[:120]
                    if not s.sync:
                        s.q.appendleft((method, params))
                        time.sleep(3)
                        return
                if not s.sync:
                    time.sleep(0.04)

    def _sender(s):
        while True:
            s.ev.wait(5)
            s.ev.clear()
            s.flush()

    def _poller(s):
        t_setup = 0.0
        while True:
            try:
                if time.time() - t_setup > 3600:
                    t_setup = time.time()
                    s.setup()
                r = s.api("getUpdates", {"offset": s.off, "timeout": 25, "allowed_updates": ["message", "callback_query"]}, 35)
                if not r.get("ok"):
                    s.err = redact(str(r.get("description", "")))[:120]
                    time.sleep(10)
                    continue
                s.ok = True
                for u in r.get("result", []):
                    s.off = u["update_id"] + 1
                    try:
                        s.handle(u)
                    except Exception as e:
                        s.err = "رسالة: %s" % redact(str(e))[:100]
            except Exception as e:
                s.err = redact(str(e))[:120]
                time.sleep(10)

    def setup(s):
        try:
            me = s.api("getMe", {}, 15)
            s.me = me.get("result") or {}
            s.api("setMyCommands", {"commands": [{"command": "start", "description": "القائمة الرئيسية"},
                                                  {"command": "app", "description": "فتح التطبيق"},
                                                  {"command": "auto_on", "description": "تشغيل التداول التلقائي"},
                                                  {"command": "auto_off", "description": "إيقاف التداول التلقائي"},
                                                  {"command": "report", "description": "تقرير اليوم"},
                                                  {"command": "link", "description": "ربط حساب بوكت"},
                                                  {"command": "check", "description": "فحص الاتصال بالمنصة"},
                                                  {"command": "real", "description": "التداول بالحساب الحقيقي (موافقة/إيقاف)"},
                                                  {"command": "ai", "description": "مركز الذكاء الذاتي"}]}, 15)
        except Exception as e:
            s.err = redact(str(e))[:120]
        s.menu_url = None
        s.set_menu(APP_URL[0])

    def set_menu(s, url):
        """زر «📱 التطبيق» جنب مربع الكتابة — يفتح الواجهة الكاملة داخل تيليجرام."""
        if url == s.menu_url:
            return
        s.menu_url = url
        mb = {"type": "web_app", "text": "📱 التطبيق", "web_app": {"url": url}} if url else {"type": "commands"}
        s.call("setChatMenuButton", {"menu_button": mb})

    # ---------- الاستقبال ----------
    def handle(s, u):
        if u.get("callback_query"):
            return s._cb(u["callback_query"])
        m = u.get("message") or {}
        chat = m.get("chat") or {}
        if chat.get("type") != "private" or chat.get("id") is None:
            return
        uid, fr = str(chat["id"]), m.get("from") or {}
        txt = (m.get("text") or "").strip()
        acc = get_acc(uid)
        if acc is None or (acc.role == "pending" and txt.startswith("/start")):
            acc = s.register(uid, fr)
        if acc.role == "blocked":
            return
        if acc.role == "pending":
            return s.send(uid, "⏳ <b>طلبك وصل للمسؤول</b>\nأول ما يوافق يوصلك إشعار، وتقدر تستخدم البوت بحساب خاص فيك.")
        if txt and not txt.startswith("/") and acc.ui.get("await") in ("po_email", "po_pass"):
            s.call("deleteMessage", {"chat_id": uid, "message_id": m.get("message_id")})     # خصوصية: نحذف البريد/كلمة السر من المحادثة
            if acc.ui["await"] == "po_email":
                if "@" not in txt or len(txt) > 200:
                    return s.send(uid, "❌ هذا مو بريد. اكتب بريدك مرة ثانية:", [[B("❌ إلغاء", "link")]])
                acc.ui["pe_email"], acc.ui["await"] = txt.strip(), "po_pass"
                return s.send(uid, "🔑 الحين اكتب <b>كلمة السر</b> (أحذفها فورًا وما أحفظها):", [[B("❌ إلغاء", "link")]])
            em, mode = acc.ui.pop("pe_email", ""), acc.ui.pop("pe_mode", "demo")
            acc.ui.pop("await", None)
            s.send(uid, "🔐 حذفت رسائلك.\n⏳ أدخل حسابك %s… (لين دقيقة)" % ("💵 الحقيقي" if mode == "real" else "🧪 التجريبي"))
            job = (acc, mode, em, txt[:200])
            kw = {"hidden": True, "notify": lambda x, a=acc: s.send(a.uid, x), "ask_code": lambda a=acc: s._ask_code(a)}
            if s.sync:
                acc_auto_login(*job, **kw)
            else:
                threading.Thread(target=acc_auto_login, args=job, kwargs=kw, daemon=True).start()
            return
        if txt and not txt.startswith("/") and acc.ui.get("await") == "po_code":
            s.call("deleteMessage", {"chat_id": uid, "message_id": m.get("message_id")})
            acc.ui.pop("await", None)
            acc.ui["po_code_val"] = txt.strip()[:12]
            ev_ = acc.ui.get("po_code_ev")
            if ev_:
                ev_.set()
            return s.send(uid, "🔢 وصلني الرمز — أكمل الدخول…")
        looks_auth = '"session"' in txt or txt.startswith('42["auth"')
        if txt and not txt.startswith("/") and (acc.ui.get("await") == "ssid" or looks_auth):
            acc.ui.pop("await", None)
            s.call("deleteMessage", {"chat_id": uid, "message_id": m.get("message_id")})   # خصوصية: نحذف التوكن من المحادثة
            s.send(uid, "🔐 حذفت رسالتك عشان التوكن ما يبقى بالمحادثة.\n⏳ أدخل المنصة وأتأكد… (لين 45 ثانية)")
            if s.sync:
                s._link(acc, txt)
            else:
                threading.Thread(target=s._link, args=(acc, txt), daemon=True).start()
            return
        if txt and not txt.startswith("/") and acc.ui.get("await") == "ai_search" and AI[0] is not None:
            acc.ui.pop("await", None)
            from zintchi_ai import tg as ai_tg
            return s.send(uid, ai_tg.search_reply(AI[0], txt), [[B("🔎 بحث ثاني", "ai:ks"), B("🧠 المركز", "ai")]])
        cmd = txt.split()[0].split("@")[0].lower() if txt.startswith("/") else ""
        if cmd == "/ai":
            sc, _ = s.scr_ai(acc, "ai")
            return s.show(acc, *sc)
        if cmd in ("/auto_on", "/on"):
            s._auto(acc, True)
        elif cmd in ("/auto_off", "/off"):
            s._auto(acc, False)
        elif cmd in ("/report", "/today"):
            return s.send(uid, day_report_html(acc), [[B("🏠 القائمة", "home")]])
        elif cmd == "/real":
            return s.show(acc, *s.scr_real(acc))
        elif cmd == "/link":
            return s.show(acc, *s.scr_link(acc))
        elif cmd in ("/check", "/pocheck"):
            s.send(uid, "🔎 أفحص الاتصال بالمنصة… (لين دقيقة)")
            return threading.Thread(target=s._pocheck, args=(acc,), daemon=True).start()
        elif cmd == "/app":
            if APP_URL[0]:
                return s.send(uid, "📱 <b>التطبيق</b> — الواجهة الكاملة داخل تيليجرام:", [[BW("✨ افتح التطبيق", APP_URL[0])]])
            return s.send(uid, "التطبيق يجهز… (يحتاج إنترنت على الجهاز اللي شغّال عليه البوت). استخدم القائمة هنا بالأثناء.", [[B("🏠 القائمة", "home")]])
        s.show(acc, *s.scr_home(acc))

    def register(s, uid, fr):
        name = ((fr.get("first_name") or "") + " " + (fr.get("last_name") or "")).strip()
        if fr.get("username"):
            name = (name + " @" + fr["username"]).strip()
        acc = get_acc(uid)
        if acc is None:
            role = "admin" if uid in TG_ADMINS else "pending"
            acc = user_add(uid, name or uid, role)
            if role == "pending":
                notify_admins("🆕 <b>طلب دخول جديد</b>\n👤 %s\n🆔 <code>%s</code>\n\nتوافق يصير له حساب خاص فيه؟" % (html_esc(acc.name), uid),
                              [[B("✅ موافقة", "ap:" + uid), B("❌ رفض", "rj:" + uid)]])
        elif uid in TG_ADMINS and acc.role != "admin":
            user_set_role(acc, "admin")
        if name and acc.name in (uid, "المسؤول"):
            acc.name = name[:60]
            user_save(acc)
        return acc

    def _link(s, acc, txt):
        r = link_account(acc, txt)
        s.send(acc.uid, ("✅ " if r["ok"] else "❌ ") + html_esc(r["msg"]), [[B("🏠 القائمة", "home")]] if r["ok"] else
               [[B("🔗 أحاول مرة ثانية", "link"), B("🏠 القائمة", "home")]])

    def _auto(s, acc, on):
        if on and not acc.authed() and not SIM:
            return s.send(acc.uid, "🔗 اربط حساب بوكت أول، وبعدين شغّل التلقائي.", [[B("🔗 ربط الحساب", "link")]])
        acc.set("AUTO", on)
        s.send(acc.uid, "🤖 <b>التداول التلقائي شغّال</b>\nالبوت يختار السوق والاتجاه والمدة ولحظة الدخول بنفسه، ويكمل حتى لو طلعت من تيليجرام."
               if on else "⏸ <b>وقّفت التداول التلقائي.</b>", [[B("🏠 القائمة", "home")]])

    def _cb(s, q):
        uid = str((q.get("from") or {}).get("id", ""))
        data = str(q.get("data") or "")
        mid = (q.get("message") or {}).get("message_id")
        acc = get_acc(uid)
        toast = ""
        if acc is None or not acc.can_trade():
            s.call("answerCallbackQuery", {"callback_query_id": q.get("id"), "text": "حسابك لسا ما انقبل ⏳", "show_alert": True})
            return
        p = data.split(":")
        k = p[0]
        scr = None
        if k == "home":
            scr = s.scr_home(acc)
        elif k == "pe" and len(p) > 1:
            acc.ui["await"], acc.ui["pe_mode"] = "po_email", ("real" if p[1] == "real" else "demo")
            acc.ui.pop("pe_email", None)
            return s.send(acc.uid, "📧 اكتب <b>بريدك</b> حق Pocket Option (%s):" % ("💵 حقيقي" if p[1] == "real" else "🧪 تجريبي"),
                          [[B("❌ إلغاء", "link")]])
        elif k == "pl" and len(p) > 1 and acc.role == "admin":
            if not find_browser():
                toast = "ما لقيت Edge أو Chrome بجهاز البوت"
            else:
                toast = "🔑 يفتح نافذة الدخول على جهاز البوت…"
                threading.Thread(target=acc_auto_login, args=(acc, "real" if p[1] == "real" else "demo"),
                                 kwargs={"notify": lambda m, a=acc: s.send(a.uid, m)}, daemon=True).start()
        elif k == "pochk":
            toast = "🔎 أفحص… (لين دقيقة)"
            threading.Thread(target=s._pocheck, args=(acc,), daemon=True).start()
        elif k == "porc":
            acc.reconnect = True
            PO_LOGINS_BY.clear()
            toast = "🔄 يعيد الاتصال…"
            scr = s.scr_link(acc)
        elif k == "auto":
            on = not acc.get("AUTO")
            if on and not acc.authed() and not SIM:
                toast = "اربط حساب بوكت أول 🔗"
                scr = s.scr_link(acc)
            else:
                acc.set("AUTO", on)
                toast = "🤖 التلقائي شغّال" if on else "⏸ التلقائي واقف"
                scr = s.scr_home(acc)
        elif k == "real":
            if len(p) > 1 and p[1] == "yes" and acc.is_real():
                acc.set("REAL_OK", True)
                toast = "✅ وافقت — يتداول بالحقيقي بحدودك"
                print("[real] %s وافق على التداول بالحساب الحقيقي" % acc.uid)
            elif len(p) > 1 and p[1] == "off":
                acc.set("REAL_OK", False)
                acc.pending.clear()
                toast = "⛔ وقّف التداول بالحقيقي"
                print("[real] %s أوقف التداول بالحساب الحقيقي" % acc.uid)
            scr = s.scr_real(acc)
        elif k == "mk":
            scr = s.scr_markets(acc)
        elif k == "an" and len(p) > 1:
            scr = s.scr_analysis(acc, p[1])
        elif k == "bt" and len(p) > 3:
            scr = s.scr_confirm(acc, p[1], p[2], p[3])
        elif k == "go" and len(p) > 3:
            sym, sig, h = p[1], "BUY" if p[2] == "B" else "SELL", int(p[3]) if p[3].isdigit() else 60
            if not acc.authed():
                toast = "حسابك مو متصل بالمنصة"
            elif h not in HORIZONS or sym not in LAST:
                toast = "طلب غلط"
            else:
                o = place(acc, sym, sig, h, None, "manual", "")
                toast = "📤 أُرسلت" if o["status"] != "rejected" else "❌ " + o.get("msg", "")
            scr = s.scr_trades(acc)
        elif k == "tr":
            scr = s.scr_trades(acc)
        elif k == "jr":
            scr = s.scr_journal(acc)
        elif k == "ln":
            scr = s.scr_learn(acc)
        elif k == "set":
            scr = s.scr_settings(acc)
        elif k == "cfg" and len(p) > 2:
            ok, msg = cfg_step(acc, p[1], p[2])
            toast = msg if not ok else "✓"
            scr = s.scr_settings(acc)
        elif k == "link":
            acc.ui["await"] = "ssid"
            scr = s.scr_link(acc)
        elif k == "rep":
            scr = (day_report_html(acc), [[B("⬅️ رجوع", "home")]])
        elif k == "ai":
            scr, toast = s.scr_ai(acc, data)
        elif k == "users" and acc.role == "admin":
            scr = s.scr_users(acc)
        elif k in ("ap", "rj", "bl", "ub") and acc.role == "admin" and len(p) > 1:
            t = get_acc(p[1])
            if t is None:
                toast = "ما لقيته"
            elif t.uid == acc.uid:
                toast = "ما تقدر تغيّر نفسك"
            elif k == "ap":
                user_set_role(t, "user")
                toast = "✅ تمت الموافقة"
                s.send(t.uid, "🎉 <b>تمت الموافقة على حسابك!</b>\nالحين اربط حساب بوكت حقك (ديمو أو حقيقي) وابدأ.", [[B("🔗 ربط الحساب", "link")], [B("🏠 القائمة", "home")]])
            elif k == "rj":
                user_delete(t)
                toast = "❌ رفضته"
            elif k == "bl":
                user_set_role(t, "blocked")
                toast = "⛔ أوقفته"
            elif k == "ub":
                user_set_role(t, "user")
                toast = "♻️ رجّعته"
            scr = s.scr_users(acc)
        else:
            scr = s.scr_home(acc)
        s.call("answerCallbackQuery", {"callback_query_id": q.get("id"), "text": toast[:190]})
        if scr:
            s.show(acc, scr[0], scr[1], mid)

    # ---------- الشاشات ----------
    def scr_ai(s, acc, data="ai"):
        if AI[0] is None:
            return ("🧠 نظام الذكاء مو شغّال%s" % ((" — " + html_esc(STATE["error"])) if "الذكاء" in STATE["error"] else ""), [[B("⬅️ رجوع", "home")]]), ""
        from zintchi_ai import tg as ai_tg
        try:
            text, kb, toast = ai_tg.screen(AI[0], AIHost(), data, {"uid": acc.uid, "admin": acc.role == "admin", "ai_trade": bool(acc.get("AI_TRADE"))})
        except Exception as e:
            import traceback
            traceback.print_exc()
            return ("❗ خطأ بلوحة الذكاء: %s" % html_esc(str(e)), [[B("⬅️ رجوع", "ai"), B("🏠 الرئيسية", "home")]]), ""
        if text is None:
            return None, toast
        return (text, kb), toast

    def _app_row(s):
        return [[BW("📱 افتح التطبيق (الواجهة الكاملة)", APP_URL[0])]] if APP_URL[0] else []

    def scr_home(s, acc):
        st = today_stats(acc.uid)
        f = acc.feed
        conn = ("🧪 محاكاة" if SIM else ("🟢 متصل · " + acc_mode_ar(acc)) if acc.authed() else "🔴 " + acc.conn)
        bal = (" · 💰 <b>$%s</b>" % format(f.balance, ",.2f")) if f is not None and f.balance is not None else ""
        auto = acc.get("AUTO")
        L = ["✨ <b>ZINTCHI POCKET %s</b>" % VERSION, "أهلًا <b>%s</b> %s" % (html_esc(acc.name), "👑" if acc.role == "admin" else ""),
             "━━━━━━━━━━━━━━", "🔌 %s%s" % (conn, bal),
             "🤖 التلقائي: %s" % ("<b>شغّال</b> — يكمل لحاله حتى لو طلعت" if auto else "واقف ⏸"),
             "📊 اليوم: %d صفقة · ✅%d ❌%d · <b>%s</b>%s" % (st["n"], st["w"], st["l"], money(st["pnl"]),
                                                          (" · فوز %s%%" % st["rate"]) if st["rate"] is not None else "")]
        if auto and acc.risk["why"]:
            L.append("⏸ %s" % html_esc(acc.risk["why"]))
        for pd in list(acc.pending.values())[:1]:
            L.append("⏱ ينتظر لحظة الدخول: %s %s" % (sig_ar(pd["dir"]), dur_ar(pd["h"])))
        hv = hero_view()
        if hv:
            L += ["", "🎯 <b>%s</b> %s" % (html_esc(hv["name"]), "· " + sig_ar(hv["dir"]) + " · " + dur_ar(hv["h"]) + " · %.0f%%" % hv["conf"]),
                  "💬 %s" % html_esc(hv["summary"])]
        elif FEED_REF[0] is None:
            L += ["", "⏳ ينتظر أسعار من المنصة (أول ما يتصل أي حساب)."]
        if acc.need_ssid and not SIM:
            L += ["", "🔗 <b>حسابك مو مربوط</b> — اضغط «ربط الحساب»."]
        rb = acc.real_block()
        if rb:
            L += ["", "💵 <b>الحساب المربوط حقيقي</b> — البوت واقف عن التداول فيه لين توافق."]
        kb = [[B("⏸ إيقاف التلقائي" if auto else "🤖 تشغيل التداول التلقائي", "auto")],
              [B("📡 الأسواق والتحليل", "mk"), B("📒 صفقاتي", "tr")],
              [B("📓 دفتر الصح والغلط", "jr"), B("🧠 العقل", "ln")],
              [B("⚙️ الإعدادات", "set"), B("🔗 ربط الحساب", "link")]]
        if AI[0] is not None:
            kb.insert(3, [B("🧠 AUTONOMOUS AI CENTER", "ai")])
        if rb:
            kb.insert(0, [B("💵 مراجعة التداول بالحساب الحقيقي", "real")])
        elif acc.is_real():
            kb.append([B("⛔ إيقاف التداول بالحقيقي", "real:off")])
        if hv:
            kb.insert(1, [B("🎯 تحليل أقوى فرصة", "an:" + hv["sym"])])
        if acc.role == "admin":
            np_ = len([a for a in accounts() if a.role == "pending"])
            kb.append([B("👥 المستخدمين" + (" (%d جديد)" % np_ if np_ else ""), "users"), B("📊 التقرير", "rep")])
        else:
            kb.append([B("📊 تقرير اليوم", "rep")])
        kb += s._app_row()
        kb.append([B("🔄 تحديث", "home")])
        return "\n".join(L), kb

    def scr_markets(s, acc):
        f = FEED_REF[0]
        rows, L = [], ["📡 <b>الأسواق</b> — اضغط أي سوق تشوف التحليل والاستنتاج كامل", ""]
        for sym in (f.watch if f else []):
            Lx = LAST.get(sym)
            if not Lx:
                rows.append([B("⏳ %s — يجمع بيانات" % f.name_of(sym), "an:" + sym)])
                continue
            b = Lx["pred"][Lx["best"]] if Lx.get("best") is not None else None
            if b:
                t = "%s %s · %s · %.0f%%" % ("🟢▲" if b["dir"] == "BUY" else "🔴▼", f.name_of(sym), dur_short(Lx["best"]), 100 * b["conf"])
            else:
                t = "⚪ %s · ما فيه فرصة قوية" % f.name_of(sym)
            rows.append([B(t, "an:" + sym)])
        if not rows:
            L.append("⏳ ينتظر الاتصال بالمنصة…")
        rows.append([B("🔄 تحديث", "mk"), B("⬅️ رجوع", "home")])
        return "\n".join(L), rows

    def scr_analysis(s, acc, sym):
        f = FEED_REF[0]
        L = LAST.get(sym)
        if not L or f is None:
            return "⏳ لسا يجمع بيانات هالسوق…", [[B("🔄", "an:" + sym), B("⬅️ الأسواق", "mk")]]
        h = L.get("best") or max(L["pred"], key=lambda k: L["pred"][k]["conf"])
        c = conclude(L, h)
        an = L["an"]
        out = ["🧠 <b>%s</b> · %s · العائد %s" % (html_esc(f.name_of(sym)), fmt_px(an.get("price")),
                                                ("%d%%" % round(100 * f.payout(sym))) if f.payout(sym) else "—"),
               "━━━━━━━━━━━━━━", "<b>%s</b>" % html_esc(c["head"]), "💬 %s" % html_esc(c["summary"]), ""]
        if c["bull"]:
            out.append("🟢 <b>قضية الشراء</b>")
            out += ["  • " + html_esc(x) for x in c["bull"][:3]]
        if c["bear"]:
            out.append("🔴 <b>قضية البيع</b>")
            out += ["  • " + html_esc(x) for x in c["bear"][:3]]
        if c["invalid"]:
            out.append("⛔ " + html_esc(c["invalid"]))
        out.append("🤝 النموذجين: %d%% و %d%% · الثقة %.0f%%" % (c["models"][0], c["models"][1], c["conf"]))
        if an.get("cverdict"):
            out.append("🕯 " + html_esc(an["cverdict"]))
        jd = (L.get("judge") or {}).get("text") or []
        if jd:
            out.append("⚖️ " + html_esc(" · ".join(jd[:2])))
        d = c["dir"]
        kb = [[B("▲ شراء %s" % dur_short(h), "bt:%s:B:%d" % (sym, h)), B("▼ بيع %s" % dur_short(h), "bt:%s:S:%d" % (sym, h))],
              [B("🔄 تحديث", "an:" + sym), B("⬅️ الأسواق", "mk")]]
        if d not in ("BUY", "SELL"):
            kb = kb[1:]
        return "\n".join(out), kb

    def scr_confirm(s, acc, sym, sd, h):
        f = FEED_REF[0]
        nm = f.name_of(sym) if f else sym
        h = int(h) if str(h).isdigit() else 60
        return ("⚠️ <b>تأكيد صفقة يدوية</b>\n%s <b>%s</b>\n⏱ %s · 💵 %s$ (%s)" % (sig_ar("BUY" if sd == "B" else "SELL"), html_esc(nm), dur_ar(h),
                                                                              fmt_num(acc.get("AMOUNT")), acc_mode_ar(acc)),
                [[B("✅ أكّد", "go:%s:%s:%d" % (sym, sd, h)), B("✖️ إلغاء", "an:" + sym)]])

    def scr_trades(s, acc):
        rows = today_rows(acc.uid)[:10]
        st = today_stats(acc.uid)
        L = ["📒 <b>صفقاتي اليوم</b> — %d صفقة · صافي <b>%s</b>" % (st["n"], money(st["pnl"])), ""]
        for r in rows:
            res = {"win": "🏆 +%.2f$" % (r[11] or 0), "loss": "❌ %.2f$" % (r[11] or 0), "tie": "🤝 تعادل"}.get(r[10])
            if res is None:
                res = "⚠️ رفض" if r[9] in ("rejected", "noreply") else "⏳ مفتوحة"
            L.append("%s %s %s · %s · %s %s" % (hms(r[1])[:5], "▲" if r[4] == "BUY" else "▼", html_esc(r[3]), dur_short(r[6]), res,
                                               "🤖" if r[8] == "auto" else "👆"))
        if not rows:
            L.append("ما فيه صفقات اليوم.")
        return "\n".join(L), [[B("🔄 تحديث", "tr"), B("⬅️ رجوع", "home")]]

    def scr_journal(s, acc):
        j = journal_summary(8, acc.uid)
        L = ["📓 <b>دفتر الصح والغلط</b>"]
        for k in ("signal", "trade"):
            x = j[k]
            L.append("%s: %s · ✅%d ❌%d" % (x["name"], ("%s%%" % x["rate"]) if x["rate"] is not None else "—", x["w"], x["l"]))
        if j["credit"]:
            L.append("🏅 نجحوا أكثر: " + "، ".join(html_esc(x["name"].split(" ", 1)[-1]) for x in j["credit"][:3]))
        if j["blame"]:
            L.append("⚠️ خذلوه أكثر: " + "، ".join(html_esc(x["name"].split(" ", 1)[-1]) for x in j["blame"][:3]))
        L.append("")
        for r in j["rows"][:6]:
            L.append("%s %s %s %s — %s" % (r["t"][6:11], "▲" if r["dir"] == "BUY" else "▼", html_esc(r["asset"]), dur_short(r["h"]),
                                          html_esc(r["lesson"][:90]) if r["result"] else "⏳"))
        return "\n".join(L), [[B("🔄 تحديث", "jr"), B("⬅️ رجوع", "home")]]

    def scr_learn(s, acc):
        sm = BRAIN.summary()
        L = ["🧠 <b>العقل</b> — تعلّم من %s موقف" % format(sm["samples"], ","), ""]
        for h in sm["horizons"]:
            L.append("%s: %s · %s" % (dur_short(h["h"]), ("دقة %.1f%%" % h["acc"]) if h["acc"] is not None else "يتعلّم",
                                      "✅ جاهزة" if h["ready"] else "⛔ موقوفة" if h.get("blocked") else "⏳ باقي %s" % h.get("need", "")))
        top = [b for b in sm["bots"] if b["acc"] is not None][:5]
        if top:
            L += ["", "🏅 <b>أصدق المحللين</b>"] + ["  %s — %.1f%%" % (html_esc(b["name"]), b["acc"]) for b in top]
        return "\n".join(L), [[B("🔄 تحديث", "ln"), B("⬅️ رجوع", "home")]]

    def scr_real(s, acc):
        f = acc.feed
        bal = ("$%s" % format(f.balance, ",.2f")) if f is not None and f.balance is not None else "—"
        if not acc.is_real():
            return ("🧪 حسابك المربوط تجريبي — ما يحتاج موافقة.", [[B("⬅️ رجوع", "home")]])
        st = "✅ موافق — البوت يتداول فيه بحدودك" if acc.get("REAL_OK") else "⛔ واقف — ما وافقت للحين"
        L = ["💵 <b>التداول بالحساب الحقيقي</b>", "الحالة: " + st, "الرصيد: <b>%s</b>" % bal, "",
             "⚠️ <b>اقرأ قبل ما توافق:</b>",
             "• الخيارات الثنائية مخاطرتها عالية، وممكن تخسر المبلغ كامل. ما فيه نظام يضمن ربح.",
             "• البوت يتصل بطريقة غير رسمية (نفس اتصال المتصفح) — ممكن يخالف شروط المنصة وممكن يتعطل لو غيّروا شي.",
             "• نتائج الديمو والاختبار التاريخي ما تضمن نفس النتيجة بالحقيقي.",
             "", "📏 <b>حدودك الحالية</b> (تغيّرها من ⚙️ الإعدادات متى ما تبي):",
             "• مبلغ الصفقة: %s$ · أقصى بالساعة: %s · مفتوحة: %s" % (fmt_num(acc.get("AMOUNT")), lim_txt(acc.get("MAX_PER_HOUR")), lim_txt(acc.get("MAX_OPEN"))),
             "• حد الخسارة اليومي: %s · هدف الربح: %s" % (lim_txt(acc.get("DAILY_STOP_LOSS"), "$"), lim_txt(acc.get("DAILY_TAKE_PROFIT"), "$")),
             "• يرتاح بعد خسائر ورا بعض: %s" % lim_txt(acc.get("LOSS_STREAK_PAUSE"))]
        kb = ([[B("⛔ أوقف التداول بالحقيقي", "real:off")]] if acc.get("REAL_OK") else
              [[B("✅ أوافق — تداول بفلوسي الحقيقية بحدودي", "real:yes")]])
        kb.append([B("⚙️ الإعدادات (الحدود)", "set"), B("⬅️ رجوع", "home")])
        return "\n".join(L), kb

    def scr_settings(s, acc):
        L = ["⚙️ <b>إعداداتك</b> (خاصة بحسابك)", "اضغط ➖ أو ➕ للتغيير", ""]
        kb = []
        for k in ("AMOUNT", "MAX_PER_HOUR", "DAILY_STOP_LOSS", "DAILY_TAKE_PROFIT", "MIN_CONF", "LOSS_STREAK_PAUSE"):
            v = acc.get(k)
            val = ("%.0f%%" % (100 * v)) if k == "MIN_CONF" else fmt_num(v)
            kb.append([B("➖", "cfg:%s:-" % k), B("%s: %s" % (SETTINGS[k][3], val), "set"), B("➕", "cfg:%s:+" % k)])
        for k in ("ENTRY_SMART", "TG_SIGNALS"):
            kb.append([B(("✅ " if acc.get(k) else "⬜ ") + SETTINGS[k][3], "cfg:%s:t" % k)])
        kb.append([B("⬅️ رجوع", "home")])
        return "\n".join(L), kb

    def scr_link(s, acc):
        acc.ui["await"] = "ssid"
        st = "✅ مربوط ومتصل" if acc.authed() else ("🟡 " + acc.conn if acc.ssid else "⚪ مو مربوط")
        t = ("🔗 <b>ربط حساب Pocket Option (ديمو أو حقيقي)</b>\nالحالة: %s\n\n"
             "1️⃣ افتح pocketoption.com بالكمبيوتر وسجّل دخول، واختار الحساب اللي تبيه (<b>Demo</b> أو <b>Real</b>).\n"
             "2️⃣ اضغط <code>F12</code> ← Network ← WS ← حدّث الصفحة <code>F5</code> ← اضغط socket.io ← Messages.\n"
             "3️⃣ اكتب <code>auth</code> بالفلتر ← كليك يمين على الرسالة ← Copy message.\n"
             "4️⃣ <b>الصقها هنا كرسالة</b> وأنا أتأكد منها (الرسالة فيها isDemo: 1 = تجريبي، 0 = حقيقي).\n"
             "💵 لو حقيقي: البوت ما يتداول فيه لين توافق بنفسك، وبعدها يمشي على حدودك (المبلغ وحد الخسارة اليومي…).\n\n"
             "🔐 أحذف رسالتك فورًا بعد ما أقرأها. ولا تسوي تسجيل خروج من الموقع بعد الربط.") % st
        if acc.err and not acc.authed():
            t += "\n\n⚠️ آخر خطأ: <code>%s</code>" % html_esc(redact(acc.err)[:300])
        kb = [[B("🔎 فحص الاتصال", "pochk"), B("🔄 أعد المحاولة", "porc")], [B("⬅️ رجوع", "home")]]
        if not SIM:
            t = ("📧 <b>الأسهل من الجوال:</b> «دخول بالإيميل» ← اكتب بريدك ثم كلمة السر حق Pocket Option ← البوت يدخل حسابك بنفسه "
                 "(أحذف رسائلك فورًا، وما أحفظ كلمة السر).\n\n") + t
            kb.insert(0, [B("📧 دخول بالإيميل 🧪 تجريبي", "pe:demo"), B("📧 💵 حقيقي", "pe:real")])
        if acc.role == "admin" and not SIM:
            t = ("🔑 <b>الأسهل:</b> اضغط «دخول تلقائي» ← تنفتح نافذة Pocket Option على جهاز البوت ← سجّل دخول بإيميلك ← "
                 "البوت يجيب التوكن ورقم الحساب بنفسه ويتصل، ويجدّده لحاله بعدين.\n\n<b>أو يدوي:</b>\n") + t
            kb.insert(0, [B("🔑 دخول تلقائي 🧪 تجريبي", "pl:demo"), B("🔑 💵 حقيقي", "pl:real")])
        return t, kb

    def _ask_code(s, acc, wait=180):
        """الموقع طلب رمز تحقق (يوصلك على الإيميل) ← أسأل صاحب الحساب بتيليجرام وأنتظر رده."""
        ev_ = threading.Event()
        acc.ui.update({"await": "po_code", "po_code_ev": ev_})
        acc.ui.pop("po_code_val", None)
        s.send(acc.uid, "📨 الموقع أرسل <b>رمز تحقق</b> لإيميلك — اكتبه هنا (عندك 3 دقايق):")
        ev_.wait(wait)
        acc.ui.pop("po_code_ev", None)
        return acc.ui.pop("po_code_val", None)

    def _pocheck(s, acc):
        rep = po_check(acc.ssid or None)
        s.send(acc.uid, "🔎 <b>فحص الاتصال بالمنصة</b>\n" + html_esc(rep), [[B("🔄 أعد المحاولة", "porc"), B("🔗 الربط", "link")]])

    def scr_users(s, acc):
        L = ["👥 <b>المستخدمين</b>", ""]
        kb = []
        for a in sorted(accounts(), key=lambda a: ({"pending": 0, "admin": 1, "user": 2, "blocked": 3}.get(a.role, 4), a.created))[:20]:
            if a.role == "admin":
                st = today_stats(a.uid)
                L.append("%s <b>%s</b> · %s · %s · اليوم %s" % (ROLES_AR.get(a.role, a.role).split(" ")[0], html_esc(a.name),
                                                             "🟢" if a.authed() else "⚪", "🤖" if a.get("AUTO") else "⏸", money(st["pnl"])))
            else:     # 🔒 حساب صديق: الاسم والحالة بس
                L.append("%s <b>%s</b> · %s · 🔒 صفقاته خاصة فيه" % (ROLES_AR.get(a.role, a.role).split(" ")[0], html_esc(a.name),
                                                                    "🟢" if a.authed() else "⚪"))
            if a.uid == acc.uid or not a.is_tg:
                continue
            if a.role == "pending":
                kb.append([B("✅ " + a.name[:20], "ap:" + a.uid), B("❌ رفض", "rj:" + a.uid)])
            elif a.role == "user":
                kb.append([B("⛔ إيقاف " + a.name[:20], "bl:" + a.uid)])
            elif a.role == "blocked":
                kb.append([B("♻️ رجّع " + a.name[:20], "ub:" + a.uid), B("🗑 حذف", "rj:" + a.uid)])
        kb.append([B("🔄 تحديث", "users"), B("⬅️ رجوع", "home")])
        return "\n".join(L), kb


def lim_txt(v, unit=""):
    """0 = بدون حد."""
    return "∞ بدون حد" if not v else fmt_num(v) + unit


def fmt_num(v):
    try:
        return ("%d" % v) if float(v) == int(v) else ("%.2f" % v)
    except (TypeError, ValueError, OverflowError):
        return str(v)


AMOUNT_STEPS = (1, 2, 3, 5, 10, 15, 20, 25, 50, 75, 100, 150, 200, 300, 500, 1000, 2000, 5000)
CFG_STEP = {"MAX_PER_HOUR": 1, "DAILY_STOP_LOSS": 10, "DAILY_TAKE_PROFIT": 10, "MIN_CONF": 0.01, "LOSS_STREAK_PAUSE": 1,
            "MAX_OPEN": 1, "PAUSE_MIN": 5, "MIN_PAYOUT": 0.01}


def cfg_step(acc, k, op):
    """زر ➖/➕/تبديل من تيليجرام."""
    if k not in USER_KEYS:
        return False, "ممنوع"
    v = acc.get(k)
    if op == "t":
        return acc.set(k, not v)
    sg = 1 if op == "+" else -1
    if k == "AMOUNT":
        nxt = [x for x in AMOUNT_STEPS if (x > v if sg > 0 else x < v)]
        if not nxt:
            return False, "وصلت الحد"
        nv = nxt[0] if sg > 0 else nxt[-1]
    elif k in CFG_STEP:
        nv = round(v + sg * CFG_STEP[k], 2)
        if SETTINGS[k][0] is int:
            nv = int(nv)
    else:
        return False, "ممنوع"
    return acc.set(k, nv)


# ============ الصفقات والمخاطر (لكل حساب) ============
LAST = {}          # سوق -> آخر تحليل وتوقع (مشترك)
TRADE_LK = threading.RLock()   # الصفقات تتعدّل من الحلقة ومن الصفحة وتيليجرام بنفس الوقت


def day_key(ts=None):
    return time.strftime("%Y-%m-%d", time.localtime(ts or time.time()))


def today_rows(uid=None):
    d0 = time.mktime(time.strptime(day_key(), "%Y-%m-%d"))
    q = "SELECT id,t,sym,asset,sig,amount,dur,conf,kind,status,result,profit,open,close,msg,why,uid FROM trades WHERE t>=?"
    if uid is None:
        return db_rows(q + " ORDER BY t DESC", (d0,))
    return db_rows(q + " AND uid=? ORDER BY t DESC", (d0, str(uid)))


def today_stats(uid=None):
    w = l = tie = 0
    pnl = 0.0
    for r in today_rows(uid):
        if r[10] == "win":
            w += 1
        elif r[10] == "loss":
            l += 1
        elif r[10] == "tie":
            tie += 1
        pnl += r[11] or 0.0
    n = w + l
    return {"n": n + tie, "w": w, "l": l, "tie": tie, "pnl": round(pnl, 2), "rate": round(100.0 * w / n, 1) if n else None}


def risk_block(acc, now):
    """سبب يمنع الدخول التلقائي الحين لهالحساب (أو None)."""
    st = today_stats(acc.uid)
    if acc.get("DAILY_STOP_LOSS") > 0 and st["pnl"] <= -acc.get("DAILY_STOP_LOSS"):
        return "وصل حد الخسارة اليومي (%.0f$) — يرجع بكرة" % acc.get("DAILY_STOP_LOSS")
    if acc.get("DAILY_TAKE_PROFIT") > 0 and st["pnl"] >= acc.get("DAILY_TAKE_PROFIT"):
        return "وصل هدف الربح اليومي (%.0f$) 🎯" % acc.get("DAILY_TAKE_PROFIT")
    if time.time() < acc.risk["paused_until"]:
        return "يرتاح بعد %d خسائر ورا بعض — يرجع %s" % (acc.get("LOSS_STREAK_PAUSE"), hms(acc.risk["paused_until"]))
    if acc.get("MAX_PER_HOUR") > 0 and len([t for t in acc.hour if time.time() - t < 3600]) >= acc.get("MAX_PER_HOUR"):
        return "وصل حد الصفقات بالساعة (%d)" % acc.get("MAX_PER_HOUR")
    if acc.get("MAX_OPEN") > 0 and len(acc.open) + len(acc.pending) >= acc.get("MAX_OPEN"):
        return "فيه صفقة مفتوحة — ينتظرها تخلص" if acc.open else "ينتظر لحظة الدخول المناسبة ⏱"
    return None


def place(acc, sym, sig, dur, conf=None, kind="auto", why=""):
    with TRADE_LK:
        return _place(acc, sym, sig, dur, conf, kind, why)


def _place(acc, sym, sig, dur, conf=None, kind="auto", why=""):
    feed = acc.feed
    if feed is None:
        return {"status": "rejected", "msg": "حسابك مو متصل بالمنصة"}
    rb = acc.real_block()
    if rb:
        return {"status": "rejected", "msg": rb}
    o = feed.buy(sym, sig, acc.get("AMOUNT"), dur, why)
    o["kind"], o["conf"], o["uid"] = kind, conf, acc.uid
    db_exec("INSERT OR REPLACE INTO trades (id,t,sym,asset,sig,amount,dur,conf,kind,status,result,profit,open,close,msg,why,uid) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (o["id"], time.time(), sym, o["asset"], sig, o["amount"], int(dur), conf, kind, o["status"], None, None,
             o.get("open_price"), None, o.get("msg", ""), why, acc.uid))
    if o["status"] != "rejected":
        acc.open[o["id"]] = o
        try:
            journal_add("trade", sym, o["asset"], LAST.get(sym), dur, sig, conf, o["id"], acc.uid)
        except sqlite3.Error:
            pass
        if kind in ("auto", "ai"):
            acc.hour.append(time.time())
        if kind == "ai":
            acc.ai_hour.append(time.time())
    else:
        notify_user(acc, "⚠️ المنصة ما قبلت الصفقة (%s %s): %s" % (o["asset"], sig_ar(sig), html_esc(o["msg"])))
    return o


def acc_mode_ar(acc):
    return "🧪 محاكاة" if SIM else ("💵 حقيقي" if acc.is_real() else "🧪 ديمو")


def opened_msg(o):
    return ("%s <b>%s</b>\n⏱ المدة: <b>%s</b>\n💵 المبلغ: %.2f$ (%s)%s%s\n%s") % (
        sig_ar(o["sig"]), html_esc(o["asset"]), dur_ar(o["dur"]), o["amount"], "حقيقي 💵" if o.get("real") else "تجريبي",
        "\n🎯 الثقة: %.0f%%" % (100 * o["conf"]) if o.get("conf") else "",
        "\n💡 " + html_esc(o["why"]) if o.get("why") else "", "🤖 دخلها البوت بنفسه" if o.get("kind") == "auto" else "🧠 دخلها نظام الذكاء (استراتيجية مثبتة)" if o.get("kind") == "ai"
        else "👆 صفقة يدوية")


def settle_all(now):
    """يوزّع ردود المنصة على أصحابها، ويتابع صفقات كل حساب لين تطلع نتيجتها."""
    with TRADE_LK:
        evs = []
        while ORDER_EVENTS:
            evs.append(ORDER_EVENTS.popleft())
        for acc in accounts():
            _settle(acc, now, [o for o in evs if o.get("uid") == acc.uid or (o.get("uid") is None and o["id"] in acc.open)])


def _settle(acc, now, evs):
    for o in evs:
        if o["status"] == "accepted" and not o.get("told"):
            o["told"] = True
            db_exec("UPDATE trades SET status='accepted', open=? WHERE id=?", (o.get("open_price"), o["id"]))
            notify_user(acc, "✅ <b>تم %s</b>\n%s" % ("الشراء" if o["sig"] == "BUY" else "البيع", opened_msg(o)))
        elif o["status"] == "rejected":
            acc.open.pop(o["id"], None)
            db_exec("UPDATE trades SET status='rejected', msg=? WHERE id=?", (o.get("msg", ""), o["id"]))
            notify_user(acc, "⚠️ المنصة رفضت الصفقة (%s): %s" % (html_esc(o["asset"]), html_esc(o.get("msg", ""))))
    dfeed = FEED_REF[0] or acc.feed
    for oid, o in list(acc.open.items()):
        if o["status"] == "rejected":
            acc.open.pop(oid, None)
            continue
        if o["status"] == "sent" and time.time() - o.get("sent_at", time.time()) > 20:
            o["status"] = "rejected"
            o["msg"] = "المنصة ما ردّت على الطلب"
            acc.open.pop(oid, None)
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
            ser = dfeed.ser(o["sym"]) if dfeed else None
            p0 = op_ or (ser.price_at(o["t"]) if ser else None)
            p1 = ser.price_at(o["exp"]) if ser else None
            if p0 is None or p1 is None:
                if srv() < o["exp"] + 60:
                    continue
                res = "unknown"
            else:
                cp = p1
                res = "tie" if p1 == p0 else "win" if (p1 > p0) == (o["sig"] == "BUY") else "loss"
        pay = ((acc.feed or dfeed).payout(o["sym"]) if (acc.feed or dfeed) else None) or PAYOUT_REF[0]
        profit = o.get("profit")
        if profit is None or (res == "win" and profit <= 0):
            profit = round(o["amount"] * pay, 2) if res == "win" else (-o["amount"] if res == "loss" else 0.0)
        if res == "loss" and profit >= 0:
            profit = -o["amount"]
        acc.open.pop(oid, None)
        db_exec("UPDATE trades SET status='closed', result=?, profit=?, open=?, close=? WHERE id=?", (res, profit, op_, cp, oid))
        try:
            les = journal_close(oid, res, op_, cp) if res in ("win", "loss", "tie") else ""
        except sqlite3.Error:
            les = ""
        if res in ("win", "loss"):
            BRAIN.trade_result(o["dur"] if o["dur"] in HORIZONS else min(HORIZONS, key=lambda h: abs(h - o["dur"])), res == "win")
            if o.get("kind") in ("auto", "ai"):
                acc.risk["streak"] = 0 if res == "win" else acc.risk["streak"] + 1
                if acc.get("LOSS_STREAK_PAUSE") > 0 and acc.risk["streak"] >= acc.get("LOSS_STREAK_PAUSE"):
                    acc.risk["paused_until"] = time.time() + acc.get("PAUSE_MIN") * 60
                    acc.risk["streak"] = 0
                    notify_user(acc, "😮‍💨 %d خسائر ورا بعض — البوت يرتاح %d دقايق ويرجع." % (acc.get("LOSS_STREAK_PAUSE"), acc.get("PAUSE_MIN")))
        st = today_stats(acc.uid)
        icon = {"win": "🏆 <b>ربح</b>", "loss": "❌ <b>خسارة</b>", "tie": "🤝 <b>تعادل</b> (رجع المبلغ)"}.get(res, "❔ النتيجة غير معروفة")
        notify_user(acc, "%s %+.2f$\n%s %s · %s\nالدخول %s ← الخروج %s\n📓 %s\n\n📊 اليوم: %d ربح · %d خسارة · صافي %+.2f$" % (
            icon, profit, sig_ar(o["sig"]), html_esc(o["asset"]), dur_ar(o["dur"]), op_ if op_ else "—", cp if cp else "—",
            html_esc(les or "—"), st["w"], st["l"], st["pnl"]), [[B("📒 صفقاتي", "tr"), B("🏠 القائمة", "home")]])


def auto_step(acc, now):
    """التداول التلقائي لحساب: يلقى أفضل فرصة (سوق + اتجاه + مدة)، ياخذ رأي الحكم، ويختار لحظة الدخول، ويدخل بنفسه."""
    feed = acc.feed
    if not acc.get("AUTO") or not acc.can_trade() or feed is None or not feed.authed or acc.real_block():
        acc.pending.clear()
        return None
    o = pending_step(acc, now)
    if o is not None:
        return o
    why = risk_block(acc, now)
    if why:
        acc.risk["why"] = why
        return None
    acc.risk["why"] = ""
    dfeed = FEED_REF[0] or feed
    cands = []
    for sym, L in list(LAST.items()):
        if now - L["t"] > 7 or L.get("best") is None:
            continue
        if any(o["sym"] == sym for o in acc.open.values()):
            continue
        if acc.ui.get("traded_" + sym) == L["t"]:
            continue
        pay = feed.payout(sym) or dfeed.payout(sym) or 0
        if pay < acc.get("MIN_PAYOUT"):
            continue
        b = L["pred"][L["best"]]
        if b["conf"] < acc.get("MIN_CONF"):
            continue
        if L.get("prev_dir") != b["dir"]:
            continue   # تأكيد: نفس الاتجاه بقراءتين ورا بعض (5 ثواني) — يدخل بأفضل لحظة مو أول إشارة
        if not (L.get("judge") or {}).get("ok", True):
            continue   # الحكم قال ننتظر
        if not dfeed.fresh(sym, 4):
            continue
        cands.append((b["ev"], sym, L))
    if not cands:
        return None
    cands.sort(key=lambda z: -z[0])
    _, sym, L = cands[0]
    h = L["best"]
    b = L["pred"][h]
    acc.ui["traded_" + sym] = L["t"]
    mode = TIMER.best_mode(h) if acc.get("ENTRY_SMART") else "now"
    if mode == "now":
        return place(acc, sym, b["dir"], h, b["conf"], "auto", reason_text(L, b["dir"]))
    acc.pending[sym] = {"dir": b["dir"], "h": h, "conf": b["conf"], "t0": now, "p0": L["an"]["price"],
                        "vol": L["an"].get("vol5") or 1e-9, "mode": mode, "why": reason_text(L, b["dir"])}
    return None


def pending_step(acc, now):
    """الدخول المنتظر: لما تجي لحظته (ارتداد السعر أو بداية شمعة) يتأكد إن الإشارة لسا قائمة ويدخل."""
    dfeed = FEED_REF[0] or acc.feed
    for sym, pd in list(acc.pending.items()):
        t, p = dfeed.ser(sym).last()
        if p is None:
            continue
        if not EntryTimer.trigger(pd["mode"], pd["dir"], pd["p0"], pd["vol"], pd["t0"], now, p):
            continue
        acc.pending.pop(sym, None)
        L = LAST.get(sym) or {}
        cur = (L.get("pred") or {}).get(pd["h"])
        if cur is None or cur["dir"] != pd["dir"] or now - L.get("t", 0) > 8:
            continue   # الإشارة تغيّرت وهو ينتظر = ما يدخل
        why = pd["why"] + " · ⏱ دخول: " + EntryTimer.MODE_AR[pd["mode"]]
        return place(acc, sym, pd["dir"], pd["h"], pd["conf"], "auto", why)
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


SIG_PICK = {"t": 0.0, "pick": None}


def signal_pick(now):
    """أقوى فرصة (تتحسب مرة وحدة للكل) — للي التلقائي عندهم واقف، رسالة وحدة بالدقيقة كحد أقصى."""
    if now - SIG_PICK["t"] < 60:
        return SIG_PICK["pick"] if SIG_PICK["pick"] and SIG_PICK["pick"]["t"] == SIG_PICK["t"] else None
    pk = opp_pick(now)
    if pk is None:
        return None
    sym, L, h = pk
    if L.get("prev_dir") != L["pred"][h]["dir"] or now - L.get("alert_t", 0) < 180:
        return None
    f = FEED_REF[0]
    SIG_PICK["t"] = L["alert_t"] = now
    b = L["pred"][h]
    c = conclude(L, h)
    SIG_PICK["pick"] = {"t": now, "sym": sym, "name": f.name_of(sym) if f else sym, "dir": b["dir"], "h": h, "p0": L["an"]["price"],
                        "html": "🔔 <b>فرصة</b>: %s <b>%s</b>\n⏱ المدة: <b>%s</b> · 🎯 الثقة: %.0f%%\n💬 %s%s%s\n\n🕯 %s" % (
                            sig_ar(b["dir"]), html_esc(f.name_of(sym) if f else sym), dur_ar(h), 100 * b["conf"], html_esc(c["summary"]),
                            ("\n🟢 " + html_esc(c["bull"][0])) if c["bull"] else "", ("\n🔴 " + html_esc(c["bear"][0])) if c["bear"] else "",
                            html_esc(L["an"].get("cverdict", "")))}
    return SIG_PICK["pick"]


def signal_step(acc, now, pick):
    """لما التلقائي واقف: يرسل لصاحب الحساب أفضل فرصة، وبعد ما تخلص المدة يرسل هل صدقت."""
    f = FEED_REF[0]
    for key, sg in list(acc.signals.items()):
        if now < sg["t"] + sg["h"] + 2:
            continue
        acc.signals.pop(key, None)
        p1 = f.ser(sg["sym"]).price_at(sg["t"] + sg["h"]) if f else None
        if p1 is None:
            continue
        res = "tie" if p1 == sg["p0"] else "win" if (p1 > sg["p0"]) == (sg["dir"] == "BUY") else "loss"
        notify_user(acc, "%s نتيجة الإشارة: %s %s · %s\nالدخول %s ← النهاية %s" % (
            {"win": "✅ <b>صدقت</b>", "loss": "❌ <b>ما صدقت</b>", "tie": "🤝 تعادل"}[res], sig_ar(sg["dir"]), html_esc(sg["name"]),
            dur_ar(sg["h"]), sg["p0"], p1))
    if pick is None or acc.get("AUTO") or not acc.is_tg or not acc.get("TG_SIGNALS") or TGBOT is None:
        return
    if now - acc.sig_t < 60 or pick["sym"] in acc.signals:
        return
    acc.sig_t = now
    acc.signals[pick["sym"]] = dict(pick)
    sd = "B" if pick["dir"] == "BUY" else "S"
    notify_user(acc, pick["html"], [[B("%s ادخلها" % ("▲" if sd == "B" else "▼"), "bt:%s:%s:%d" % (pick["sym"], sd, pick["h"])),
                                     B("🧠 التحليل كامل", "an:" + pick["sym"])]])


def day_report_html(acc=None):
    st = today_stats(acc.uid if acc else None)
    s_ = BRAIN.summary()
    best = [h for h in s_["horizons"] if h["acc"] is not None]
    lines = ["📊 <b>تقرير اليوم</b> %s%s" % (day_key(), (" — " + html_esc(acc.name)) if acc else ""),
             "الصفقات: %d · ربح %d · خسارة %d · تعادل %d" % (st["n"], st["w"], st["l"], st["tie"]),
             "نسبة الفوز: %s · الصافي: %+.2f$" % ("%.1f%%" % st["rate"] if st["rate"] is not None else "—", st["pnl"]), "",
             "🧠 التعلّم: %s موقف" % format(s_["samples"], ",")]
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
_JMIG = [None]


def _journal_table():
    db_exec("""CREATE TABLE IF NOT EXISTS journal (id TEXT PRIMARY KEY, t REAL, sym TEXT, asset TEXT, h INTEGER, dir TEXT,
               conf REAL, kind TEXT, p0 REAL, p1 REAL, result TEXT, agree REAL, pev REAL, story TEXT, judge TEXT,
               pro TEXT, con TEXT, pats TEXT, lesson TEXT)""")
    if _JMIG[0] is not db():      # مرة وحدة لكل قاعدة بيانات: عمود صاحب الصفقة (للنسخ القديمة)
        _JMIG[0] = db()
        try:
            db_exec("ALTER TABLE journal ADD COLUMN uid TEXT")
        except sqlite3.OperationalError:
            pass


def journal_add(kind, sym, asset, L, h, d, conf, jid=None, uid=""):
    _journal_table()
    jid = jid or secrets.token_hex(5)
    an = (L or {}).get("an") or {}
    jd = (L or {}).get("judge") or {}
    sg = 1 if d == "BUY" else -1
    votes = an.get("votes") or {}
    pro = [b for b, v in sorted(votes.items(), key=lambda z: -z[1] * sg) if v * sg > 0.2]
    con = [b for b, v in sorted(votes.items(), key=lambda z: z[1] * sg) if v * sg < -0.2]
    pats = ["%s %s" % (pat_name(k), dur_short(tf)) for k, tf, dd in an.get("patterns") or [] if dd == sg][:4]
    db_exec("INSERT OR REPLACE INTO journal (id,t,sym,asset,h,dir,conf,kind,p0,agree,pev,story,judge,pro,con,pats,uid) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (jid, time.time(), sym, asset, int(h), d, conf, kind, an.get("price"), jd.get("agree"), jd.get("p_ev"),
             json.dumps(an.get("story") or [], ensure_ascii=False), json.dumps(jd.get("text") or [], ensure_ascii=False),
             json.dumps(pro), json.dumps(con), json.dumps(pats, ensure_ascii=False), str(uid or "")))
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


def journal_summary(limit=40, uid=None):
    """الإشارات مشتركة للكل، والصفقات: لو uid محدد ← صفقات هالحساب بس."""
    _journal_table()
    out = {}
    own, oa = ("", ()) if uid is None else (" AND (kind='signal' OR uid=?)", (str(uid),))
    for kind, ar in (("signal", "الإشارات"), ("trade", "صفقاتك" if uid is not None else "الصفقات")):
        w = db_rows("SELECT COUNT(*) FROM journal WHERE kind=? AND result='win'" + own, (kind,) + oa)[0][0]
        l_ = db_rows("SELECT COUNT(*) FROM journal WHERE kind=? AND result='loss'" + own, (kind,) + oa)[0][0]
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
    rows = db_rows("SELECT id,t,asset,h,dir,conf,kind,result,lesson,story,judge FROM journal WHERE 1=1" + own + " ORDER BY t DESC LIMIT ?",
                   oa + (limit,))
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


def analyze_step(feed, now):
    """كل 5 ثواني لكل سوق: تحليل ← توقع ← حكم (مشترك للكل)، ويتعلّم بنفس الوقت."""
    for sym in list(feed.watch):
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
        LAST[sym] = {"t": now, "an": an, "pred": pred, "best": best, "prev_dir": prev_dir, "judge": judge,
                     "alert_t": (prev or {}).get("alert_t", 0)}
        if best is not None and prev_dir == pred[best]["dir"] and judge and judge["ok"]:
            TIMER.observe(sym, pred[best]["dir"], best, an["price"], an.get("vol5"), now)   # يتعلم أفضل توقيت دخول
            if not any(j["sym"] == sym for j in JOPEN.values()):
                journal_add("signal", sym, feed.name_of(sym), LAST[sym], best, pred[best]["dir"], pred[best]["conf"])
    TIMER.update(feed.ser, now)
    LEARNER.resolve(feed.ser, now)
    while HIST_ARRIVED:
        sym = HIST_ARRIVED.popleft()
        if sym not in WARMED and feed.ser(sym).span() > 300:
            WARMED.add(sym)
            threading.Thread(target=warm_from_po, args=(sym, feed.ser(sym)), daemon=True).start()
    journal_step(feed, now)


def loop():
    t_save, t_probe = time.time(), 0.0
    while True:
        try:
            feed = data_feed()
            FEED_REF[0] = feed
            now = srv()
            if feed is None:
                linked = [a for a in accounts() if a.ssid and a.can_trade()]
                STATE.update(conn="يتصل بالمنصة…" if linked else "ينتظر ربط حساب", need_ssid=not linked)
                for k in list(LAST):
                    if now - LAST[k]["t"] > 60:
                        LAST.pop(k, None)
            else:
                STATE.update(conn="متصل", need_ssid=False, error="")
                pays = [feed.payout(a) for a in feed.watch if feed.payout(a)]
                if pays:
                    PAYOUT_REF[0] = mean(pays)
                has = [a for a in feed.watch if feed.fresh(a, 30)]
                if isinstance(feed, POFeed) and not has and time.time() - feed.t_auth > 25:
                    feed.write_probe("دخل الحساب لكن ما وصلت أسعار خلال 25 ثانية")
                    if time.time() - t_probe > 30:
                        t_probe = time.time()
                        feed.resubscribe()   # بدون إعادة دخول (إعادة الدخول المتكرر تقفل الجلسة)
                for k in list(LAST):
                    if k not in feed.watch:
                        LAST.pop(k, None)
                analyze_step(feed, now)
            settle_all(now)
            if AI[0] is not None and feed is not None:
                AI[0].live_step(now)
            pick = signal_pick(now) if feed is not None else None
            for acc in accounts():
                if acc.can_trade():
                    auto_step(acc, now)
                    signal_step(acc, now, pick)
            if time.time() - t_save > 60:
                t_save = time.time()
                brain_save()
                if feed is not None:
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


# ============ الرابط العام للتطبيق (cloudflared) ============
# تيليجرام يفتح التطبيق من رابط https عام. البوت شغّال على جهازك، فنستخدم cloudflared (من Cloudflare، مجاني وبدون حساب)
# يعطي رابط مؤقت يوصّل للبوت. الرابط يتغيّر لما يعيد التشغيل، والبوت يحدّث زر «📱 التطبيق» بتيليجرام لحاله.
TUN = {"state": "مطفي", "err": "", "proc": None}
CF_RE = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def set_app_url(u):
    if u != APP_URL[0]:
        APP_URL[0] = u
        if TGBOT is not None:
            TGBOT.set_menu(u)


def cf_asset():
    mach = platform.machine().lower()
    arm = mach in ("arm64", "aarch64")
    if os.name == "nt":
        return "cloudflared-windows-%s.exe" % ("amd64" if "64" in mach or not mach else "386")
    if sys.platform == "darwin":
        return "cloudflared-darwin-%s.tgz" % ("arm64" if arm else "amd64")
    return "cloudflared-linux-%s" % ("arm64" if arm else "arm" if mach.startswith("arm") else "amd64" if "64" in mach else "386")


def cf_path(download=True):
    name = "cloudflared.exe" if os.name == "nt" else "cloudflared"
    local = os.path.join(BASE_DIR, name)
    if os.path.exists(local):
        return local
    w = shutil.which("cloudflared")
    if w:
        return w
    if not download:
        return None
    asset = cf_asset()
    TUN["state"] = "يحمّل cloudflared (مرة وحدة)…"
    url = "https://github.com/cloudflare/cloudflared/releases/latest/download/" + asset
    tmp = local + ".part"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "zintchi"}), timeout=120) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    if asset.endswith(".tgz"):
        with tarfile.open(tmp) as t:
            m = next(m for m in t.getmembers() if os.path.basename(m.name) == "cloudflared" and m.isfile())
            with t.extractfile(m) as src, open(local, "wb") as dst:
                shutil.copyfileobj(src, dst)
        os.remove(tmp)
    else:
        os.replace(tmp, local)
    os.chmod(local, 0o755)
    return local


def tunnel_loop(port):
    delay = 5
    while True:
        try:
            if PUBLIC_URL:
                TUN["state"] = "رابط خاص"
                set_app_url(PUBLIC_URL.rstrip("/") + "/app")
                time.sleep(3)
                continue
            if not TUNNEL or not TG_TOKEN:
                TUN["state"] = "مطفي" if not TUNNEL else "يحتاج توكن تيليجرام"
                set_app_url("")
                time.sleep(3)
                continue
            exe = cf_path()
            TUN["state"] = "يفتح الرابط…"
            kw = {"creationflags": 0x08000000} if os.name == "nt" else {}   # بدون نافذة سوداء بويندوز
            p = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:%d" % port],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 text=True, encoding="utf-8", errors="replace", **kw)
            TUN["proc"] = p
            stop = threading.Event()

            def watch():
                while not stop.wait(2):
                    if not TUNNEL or PUBLIC_URL or not TG_TOKEN:
                        p.terminate()
                        return
            threading.Thread(target=watch, daemon=True).start()
            for line in p.stdout:
                m = CF_RE.search(line)
                if m:
                    TUN.update(state="شغّال ✓", err="")
                    set_app_url(m.group(0) + "/app")
                    delay = 5
            stop.set()
            p.wait()
            set_app_url("")
            TUN["state"] = "انقطع — يعيد"
        except Exception as e:
            TUN.update(state="تعذّر", err=redact(str(e))[:160])
            set_app_url("")
        time.sleep(delay)
        delay = min(delay * 2, 300)


# ============ الصفحة والتطبيق (نفس الواجهة: المتصفح + داخل تيليجرام) ============
API_TOKEN = secrets.token_hex(8)


def market_view(feed, acc=None):
    out = []
    for sym in (feed.watch if feed else []):
        L = LAST.get(sym)
        ser = feed.ser(sym)
        t, p = ser.last()
        m = {"sym": sym, "name": feed.name_of(sym), "pay": feed.payout(sym), "price": p,
             "age": round(srv() - t, 1) if t else None, "open": bool(acc and any(o["sym"] == sym for o in acc.open.values()))}
        if L:
            an = L["an"]
            m["hz"] = [{"h": h, "dir": L["pred"][h]["dir"], "conf": round(100 * L["pred"][h]["conf"], 1), "ok": L["pred"][h]["ok"],
                        "ev": round(L["pred"][h]["ev"], 3)} for h in HORIZONS]
            if L["best"] is not None:
                b = L["pred"][L["best"]]
                m["best"] = {"h": L["best"], "dir": b["dir"], "conf": round(100 * b["conf"], 1), "why": reason_text(L, b["dir"]),
                             "ok": (L.get("judge") or {}).get("ok", True)}
            m["bots"] = [{"id": k, "name": BOT_AR[k], "v": round(an["votes"][k], 2), "note": an["notes"][k]} for k in BOT_IDS if k in an["votes"]]
            m["patterns"] = ["%s (%s)" % (pat_name(k), dur_short(tf)) for k, tf, _ in an["patterns"]][:4]
            m["story"] = an.get("story", [])
            m["cverdict"] = an.get("cverdict", "")
            m["judge"] = (L.get("judge") or {}).get("text", [])
            try:
                m["c"] = conclude(L, L["best"] or max(L["pred"], key=lambda k: L["pred"][k]["conf"]))
            except Exception:
                m["c"] = None
            pd = acc.pending.get(sym) if acc else None
            if pd:
                m["pending"] = "⏱ ينتظر لحظة الدخول (%s) — %s %s" % (EntryTimer.MODE_AR[pd["mode"]], "شراء" if pd["dir"] == "BUY" else "بيع", dur_ar(pd["h"]))
        cs = ser.candles(15, 40, closed=False)
        m["candles"] = [[round(c[1], 6), round(c[2], 6), round(c[3], 6), round(c[4], 6)] for c in cs]
        out.append(m)
    return out


def own_acc(a):
    """🔒 الخصوصية: صفحة الجهاز المحلي (صاحب السيرفر) تتحكم بحسابات المسؤول بس — حسابات الأصدقاء ما تنفتح منها."""
    if a is not None and a.role == "admin":
        return a
    return next(iter(sorted([x for x in accounts() if x.role == "admin"], key=lambda x: x.created)), None)


def user_public(a):
    """اللي يشوفه المسؤول عن حساب غيره: الاسم والحالة بس — بدون صفقات ولا أرباح ولا رصيد."""
    return {"uid": a.uid, "name": a.name, "role": a.role, "role_ar": ROLES_AR.get(a.role, a.role), "tg": a.is_tg,
            "authed": a.authed(), "linked": bool(a.ssid) or SIM, "conn": a.conn, "private": True}


def api_state(acc=None, full=True, local=True):
    feed = FEED_REF[0]
    if acc is None:
        acc = own_acc(None)
    uid = acc.uid if acc else None
    rows = today_rows(uid)[:40]
    trades = [{"id": r[0], "t": hms(r[1]), "asset": r[3], "sig": r[4], "amount": r[5], "dur": r[6], "conf": r[7], "kind": r[8],
               "status": r[9], "result": r[10], "profit": r[11], "msg": r[14], "why": r[15]} for r in rows]
    out = {"v": VERSION, "sim": SIM, "conn": STATE["conn"], "error": STATE["error"], "local": local, "full": full,
           "me": acc.view() if acc else None, "today": today_stats(uid), "markets": market_view(feed, acc) if feed else [],
           "hero": hero_view(), "brain": BRAIN.summary(), "trades": trades, "horizons": list(HORIZONS), "timer": TIMER.summary(),
           "journal": journal_summary(40, uid), "app_url": APP_URL[0], "data": feed.info() if feed else None,
           "limits": {k: SETTINGS[k][1:3] for k in USER_KEYS}, "labels": {k: SETTINGS[k][3] for k in SETTINGS}, "ai": ai_view()}
    if full:
        out.update(users=[dict(a.view(), today=today_stats(a.uid), created=hms(a.created)) if a.role == "admin" or a is acc
                          else dict(user_public(a), created=hms(a.created)) for a in
                          sorted(accounts(), key=lambda a: ({"pending": 0, "admin": 1, "user": 2, "blocked": 3}.get(a.role, 4), a.created))],
                   gsettings={k: globals()[k] for k in SETTINGS if k not in USER_KEYS},
                   pre=PRE, archive=archive_stats(), deep=DEEP, bt=BT,
                   tg={"on": bool(TG_TOKEN), "ok": bool(TGBOT and TGBOT.ok), "err": TGBOT.err if TGBOT else "",
                       "bot": (TGBOT.me.get("username") if TGBOT else "") or "", "admins": TG_ADMINS},
                   tunnel={"on": TUNNEL, "state": TUN["state"], "err": TUN["err"], "public": PUBLIC_URL})
    return out


def handle_set(d, acc, full=True, local=True):
    """أوامر الصفحة/التطبيق. acc = الحساب اللي يتحكم فيه. full = صلاحيات المسؤول. local = من نفس الجهاز."""
    if acc is None:
        return {"ok": False, "msg": "ما فيه حساب"}
    if "po" in d:
        return link_account(acc, (d["po"] or {}).get("ssid", ""))
    if "pologin" in d:
        q = d["pologin"] or {}
        hide = not (local or acc.role == "admin")      # صديق من جواله: الدخول يصير بالخلفية (بدون نافذة على جهازك)
        if hide and not (q.get("email") and q.get("password")):
            return {"ok": False, "msg": "اكتب بريدك وكلمة السر حق Pocket Option، والبوت يدخل بنفسه"}
        if not find_browser():
            return {"ok": False, "msg": "ما لقيت متصفح Edge أو Chrome بالجهاز — ثبّت واحد، أو الصق رسالة auth يدوي"}
        if (BLOGIN.get(acc.uid) or {}).get("busy"):
            return {"ok": True, "msg": BLOGIN[acc.uid].get("msg", "شغّال…")}
        mode = "real" if q.get("mode") == "real" else "demo"
        threading.Thread(target=acc_auto_login, args=(acc, mode, str(q.get("email") or "")[:200], str(q.get("password") or "")[:200]),
                         kwargs={"hidden": hide}, daemon=True).start()
        return {"ok": True, "msg": "⏳ يدخل حسابك… (لين دقيقة)" if hide else "⏳ يفتح نافذة Pocket Option على هالجهاز… سجّل دخول فيها"}
    if "pocheck" in d:
        return {"ok": True, "msg": po_check(acc.ssid or None)}
    if "unlink" in d:
        acc.ssid, acc.need_ssid = "", True
        acc.cfg["AUTO"] = False
        acc.reconnect = True
        user_save(acc)
        return {"ok": True, "msg": "فصلت الحساب"}
    if "set" in d:
        changed_watch = False
        for k, v in (d["set"] or {}).items():
            if k in USER_KEYS:
                if k == "AUTO" and v and str(v).lower() not in ("0", "false") and not acc.authed() and not SIM:
                    return {"ok": False, "msg": "اربط حساب بوكت أول"}
                ok, m = acc.set(k, v)
            elif full and k in SETTINGS:
                ok, m = apply_setting(k, v)
                changed_watch |= k in ("WATCH_N", "MIN_PAYOUT")
            else:
                ok, m = False, "هذا الإعداد للمسؤول بس"
            if not ok:
                return {"ok": False, "msg": m}
        save_settings()
        if changed_watch:
            for f in set([a.feed for a in accounts() if a.feed is not None] + ([FEED_REF[0]] if FEED_REF[0] else [])):
                if hasattr(f, "refresh_watch"):
                    f.refresh_watch()
                else:
                    f.watch = f.pick_watch()
        return {"ok": True, "msg": "تم ✓"}
    if "trade" in d:
        t = d["trade"] or {}
        sym, sig = t.get("sym"), t.get("sig")
        feed = FEED_REF[0]
        if sig not in ("BUY", "SELL") or feed is None or sym not in feed.watch:
            return {"ok": False, "msg": "طلب غلط"}
        if not acc.authed():
            return {"ok": False, "msg": "حسابك مو متصل بالمنصة"}
        L = LAST.get(sym)
        try:
            dur = int(t.get("dur") or 0)
        except (TypeError, ValueError):
            dur = 0
        if dur not in HORIZONS:
            dur = L["best"] if L and L.get("best") else 60
        o = place(acc, sym, sig, dur, None, "manual", "")
        return {"ok": o["status"] != "rejected", "msg": o.get("msg") or "أُرسلت (%s)" % dur_ar(dur)}
    if "user" in d:
        if not full:
            return {"ok": False, "msg": "للمسؤول بس"}
        u = d["user"] or {}
        t = get_acc(u.get("uid"))
        act = u.get("act")
        if t is None:
            return {"ok": False, "msg": "ما لقيت الحساب"}
        if t.uid == acc.uid and act in ("block", "delete", "user"):
            return {"ok": False, "msg": "ما تقدر تسويها على حسابك"}
        if act == "approve":
            user_set_role(t, "user")
            notify_user(t, "🎉 <b>تمت الموافقة على حسابك!</b>\nاربط حساب بوكت حقك (ديمو أو حقيقي) وابدأ.", [[B("🔗 ربط الحساب", "link")]], force=True)
        elif act in ("block", "user", "admin"):
            user_set_role(t, {"block": "blocked"}.get(act, act))
        elif act == "delete":
            user_delete(t)
        elif act == "rename" and local:
            t.name = str(u.get("name") or t.name).strip()[:60] or t.name
            user_save(t)
        else:
            return {"ok": False, "msg": "أمر غير معروف"}
        return {"ok": True, "msg": "تم ✓"}
    if "add" in d:
        if not local:
            return {"ok": False, "msg": "من الجهاز بس"}
        nm = str((d["add"] or {}).get("name") or "").strip()[:60] or "حساب جديد"
        a = user_add("local-" + secrets.token_hex(3), nm, "user")
        return {"ok": True, "msg": "انضاف ✓", "uid": a.uid}
    if "tg" in d:
        if not local:
            return {"ok": False, "msg": "من الجهاز بس"}
        t = d["tg"] or {}
        tok = str(t.get("token") or TG_TOKEN).strip()
        if not re.fullmatch(r"\d{5,}:[A-Za-z0-9_-]{20,}", tok):
            return {"ok": False, "msg": "توكن البوت غلط (من @BotFather، شكله 123456:ABC...)"}
        adm = [x.strip() for x in re.split(r"[,\s]+", str(t.get("admins") if t.get("admins") is not None else ",".join(TG_ADMINS))) if x.strip()]
        if any(not x.lstrip("-").isdigit() for x in adm):
            return {"ok": False, "msg": "Chat ID لازم أرقام"}
        restart = tok != TG_TOKEN
        globals()["TG_TOKEN"] = tok
        TG_ADMINS[:] = adm
        for a in adm:
            ac = get_acc(a) or user_add(a, "المسؤول", "admin")
            if ac.role != "admin":
                user_set_role(ac, "admin")
        save_settings()
        if restart or TGBOT is None:
            start_tg()
        return {"ok": True, "msg": "تم ✓ — افتح البوت بتيليجرام واكتب /start"}
    if "app" in d:
        if not local:
            return {"ok": False, "msg": "من الجهاز بس"}
        a = d["app"] or {}
        global TUNNEL, PUBLIC_URL
        if "tunnel" in a:
            TUNNEL = bool(a["tunnel"])
        if "public_url" in a:
            pu = str(a["public_url"] or "").strip()
            if pu and not re.fullmatch(r"https://[\w.-]+(:\d+)?(/[\w./-]*)?", pu):
                return {"ok": False, "msg": "الرابط لازم يبدأ بـ https://"}
            PUBLIC_URL = pu
        save_settings()
        return {"ok": True, "msg": "تم ✓"}
    if not full:
        return {"ok": False, "msg": "للمسؤول بس"}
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
            return {"ok": False, "msg": "لازم يكون فيه حساب متصل ببوكت"}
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
    """الصفحة المحلية (كل شي — بس من نفس الجهاز) + التطبيق داخل تيليجرام (/app — كل واحد حسابه، بتوقيع تيليجرام)."""
    server_version = "Zintchi"

    def log_message(s, *a):
        pass

    def _send(s, code, body, ctype="application/json; charset=utf-8", extra=None):
        b = body if isinstance(body, bytes) else brand(body).encode("utf-8")
        s.send_response(code)
        s.send_header("Content-Type", ctype)
        s.send_header("Content-Length", str(len(b)))
        s.send_header("Cache-Control", "no-store")
        s.send_header("X-Content-Type-Options", "nosniff")
        s.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            s.send_header(k, v)
        s.end_headers()
        s.wfile.write(b)

    def _remote(s):
        """طلب جاي من برا (عن طريق الرابط العام) أو باسم موقع غريب (حماية DNS rebinding) ← يوصل للتطبيق بس."""
        h = s.headers
        if any(h.get(k) for k in ("Cf-Ray", "Cf-Connecting-Ip", "X-Forwarded-For", "X-Real-Ip", "Forwarded", "True-Client-Ip")):
            return True
        host = (h.get("Host") or "").strip().lower()
        host = host[1:host.index("]")] if host.startswith("[") and "]" in host else host.rsplit(":", 1)[0]
        return host not in ("localhost", "127.0.0.1", "::1")

    def _tg_acc(s):
        uid = init_data_user(s.headers.get("X-Init-Data") or "")
        acc = get_acc(uid) if uid else None
        return uid, acc

    def _page(s, app):
        tgjs = '<script src="https://telegram.org/js/telegram-web-app.js"></script>' if app else ""
        csp = ("default-src 'self'; script-src 'self' 'unsafe-inline' https://telegram.org; style-src 'self' 'unsafe-inline'; "
               "img-src 'self' data:; connect-src 'self'; frame-ancestors https://web.telegram.org https://*.telegram.org 'self'")
        return s._send(200, PAGE.replace("__TOKEN__", "" if app else API_TOKEN).replace("__TGJS__", tgjs),
                       "text/html; charset=utf-8", {"Content-Security-Policy": csp})

    def do_GET(s):
        path = s.path.split("?")[0]
        remote = s._remote()
        if path == "/app":
            return s._page(True)
        if path == "/tapi":
            uid, acc = s._tg_acc()
            if uid is None:
                return s._send(403, '{"err":"sig","msg":"افتح التطبيق من داخل بوت تيليجرام"}')
            if acc is None or not acc.can_trade():
                return s._send(403, json.dumps({"err": "pending", "msg": "حسابك ينتظر موافقة المسؤول ⏳" if acc is not None and acc.role == "pending"
                                                else "حسابك موقوف" if acc is not None else "اكتب /start للبوت أول"}, ensure_ascii=False))
            return s._send(200, json.dumps(api_state(acc, acc.role == "admin", False), ensure_ascii=False, default=str))
        if remote:
            return s._send(403, '{"err":"host"}')
        if path == "/":
            return s._page(False)
        if path == "/ping":
            return s._send(200, '{"app":"zintchi","v":"%s"}' % VERSION)
        if path == "/api":
            if not hmac.compare_digest(s.headers.get("X-Token") or "", API_TOKEN):
                return s._send(403, '{"err":"token"}')
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(s.path).query)
            return s._send(200, json.dumps(api_state(own_acc(get_acc((q.get("u") or [""])[0])), True, True), ensure_ascii=False, default=str))
        if path == "/journal.csv":
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(s.path).query)
            if not hmac.compare_digest((q.get("k") or [""])[0], API_TOKEN):
                return s._send(403, '{"err":"token"}')
            return s._send(200, journal_csv().encode("utf-8"), "text/csv; charset=utf-8",
                           {"Content-Disposition": 'attachment; filename="zintchi_journal.csv"'})
        if path == "/logo.png" and os.path.exists("logo.png"):
            with open("logo.png", "rb") as f:
                return s._send(200, f.read(), "image/png")
        s._send(404, '{"err":"404"}')

    def do_POST(s):
        path = s.path.split("?")[0]
        n = int(s.headers.get("Content-Length") or 0)
        if n > 16384:
            return s._send(413, '{"ok":false,"msg":"كبير"}')
        if path == "/tset":
            uid, acc = s._tg_acc()
            if acc is None or not acc.can_trade():
                return s._send(403, '{"ok":false,"msg":"ممنوع"}')
            full, local = acc.role == "admin", False
        elif path == "/set" and not s._remote() and hmac.compare_digest(s.headers.get("X-Token") or "", API_TOKEN):
            acc, full, local = None, True, True
        else:
            return s._send(403, '{"ok":false,"msg":"ممنوع"}')
        try:
            d = json.loads(s.rfile.read(n).decode("utf-8") or "{}")
            if not isinstance(d, dict):
                raise ValueError("صيغة")
            if local:
                acc = own_acc(get_acc(d.pop("u", None)))
            r = handle_set(d, acc, full, local)
        except Exception as e:
            r = {"ok": False, "msg": "خطأ: %s" % redact(str(e))[:120]}
        s._send(200, json.dumps(r, ensure_ascii=False))


PAGE = r"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#7c5cff">
<title>Zintchi Pocket</title>__TGJS__
<style>
:root{--bg:#f5f3ff;--card:#ffffff;--tx:#1d1b38;--mut:#7a7898;--line:#ece9fb;--vi:#7c5cff;--pk:#ff4fa3;--or:#ff9f43;--te:#12c2a5;--up:#10b981;--dn:#f43f5e;--sh:0 10px 30px -12px rgba(76,52,190,.28);--r:22px}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.6 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif}
body{min-height:100vh;padding-bottom:calc(86px + env(safe-area-inset-bottom))}
.blob{position:fixed;inset:-20vh -20vw auto auto;width:70vw;height:70vw;max-width:620px;max-height:620px;background:radial-gradient(circle,#c9b8ff 0,#ffd1ea 40%,transparent 70%);filter:blur(20px);opacity:.55;z-index:-1;pointer-events:none}
.blob.b2{inset:auto auto -25vh -25vw;background:radial-gradient(circle,#b9f3e6 0,#ffe3c4 45%,transparent 70%)}
.w{max-width:1080px;margin:auto;padding:14px 16px}
.top{display:flex;align-items:center;gap:10px;margin:4px 0 14px}
.logo{width:42px;height:42px;border-radius:14px;background:linear-gradient(135deg,var(--vi),var(--pk));display:grid;place-items:center;color:#fff;font-weight:900;font-size:20px;box-shadow:var(--sh)}
.brand b{display:block;font-size:17px;letter-spacing:.5px}.brand small{color:var(--mut);font-size:12px}
.pill{margin-inline-start:auto;padding:6px 12px;border-radius:99px;background:#fff;font-size:12.5px;font-weight:600;box-shadow:var(--sh);white-space:nowrap}
.pill.ok{color:var(--up)}.pill.bad{color:var(--dn)}
select,input,textarea{font:inherit;color:var(--tx);background:#fff;border:1.5px solid var(--line);border-radius:14px;padding:9px 12px;outline:none;max-width:100%}
select:focus,input:focus,textarea:focus{border-color:var(--vi)}
textarea{width:100%;min-height:74px;direction:ltr}
button{font:inherit;font-weight:700;border:0;border-radius:14px;padding:10px 16px;cursor:pointer;background:#efeafe;color:var(--vi);transition:transform .12s}
button:active{transform:scale(.96)}button:disabled{opacity:.45}
.btn-main{background:linear-gradient(135deg,var(--vi),var(--pk));color:#fff;box-shadow:0 8px 20px -8px #7c5cffaa}
.btn-buy{background:linear-gradient(135deg,#16d19b,#0ea371);color:#fff}.btn-sell{background:linear-gradient(135deg,#ff6b8b,#e11d48);color:#fff}
.card{background:var(--card);border-radius:var(--r);padding:16px;margin-bottom:14px;box-shadow:var(--sh)}
h2{font-size:16px;margin:0 0 10px;display:flex;align-items:center;gap:8px;justify-content:space-between;flex-wrap:wrap}
h3{font-size:14px;margin:12px 0 6px}
.mut{color:var(--mut);font-size:13px}.up{color:var(--up)}.dn{color:var(--dn)}.warn{color:var(--or)}
.hero{border-radius:28px;padding:20px;color:#fff;background:linear-gradient(135deg,#7c5cff 0%,#b44dff 45%,#ff4fa3 100%);box-shadow:0 18px 40px -16px #7c5cffcc;margin-bottom:14px;position:relative;overflow:hidden}
.hero:after{content:"";position:absolute;inset:auto -60px -80px auto;width:220px;height:220px;border-radius:50%;background:#ffffff22}
.hero .hi{opacity:.9;font-size:14px}.hero .bal{font-size:34px;font-weight:900;letter-spacing:.5px;margin:2px 0}
.hero .row2{display:flex;align-items:center;gap:12px;margin-top:12px;flex-wrap:wrap;position:relative;z-index:1}
.autobox{display:flex;align-items:center;gap:12px;background:#ffffff26;border-radius:18px;padding:10px 14px;flex:1;min-width:230px}
.sw{position:relative;width:62px;height:34px;flex:none}.sw input{display:none}.sw i{position:absolute;inset:0;background:#ffffff55;border-radius:99px;cursor:pointer;transition:.25s}
.sw i:after{content:"";position:absolute;top:4px;right:4px;width:26px;height:26px;border-radius:50%;background:#fff;transition:.25s;box-shadow:0 2px 6px #0003}
.sw input:checked+i{background:#16d19b}.sw input:checked+i:after{right:32px}
.card .sw i{background:#e3defa}
.chips{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:14px}
.chip{background:#fff;border-radius:18px;padding:10px 8px;text-align:center;box-shadow:var(--sh)}.chip b{display:block;font-size:19px}.chip span{font-size:12px;color:var(--mut)}
.chip:nth-child(1) b{color:var(--vi)}.chip:nth-child(2) b{color:var(--te)}.chip:nth-child(3) b{color:var(--or)}
.opp{position:relative}.badge{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:99px;font-weight:800;font-size:14px}
.badge.BUY{background:#dcfaf0;color:#059669}.badge.SELL{background:#ffe1e8;color:#e11d48}.badge.NONE{background:#efeafe;color:var(--vi)}
.ring{--p:50;width:74px;height:74px;border-radius:50%;background:conic-gradient(var(--vi) calc(var(--p)*1%),#efeafe 0);display:grid;place-items:center;flex:none}
.ring b{width:58px;height:58px;border-radius:50%;background:#fff;display:grid;place-items:center;font-size:16px}
.opph{display:flex;gap:14px;align-items:center}.opph .t{flex:1;min-width:0}.opph .t b{font-size:18px}
.sum{background:linear-gradient(135deg,#f4f0ff,#fff1f8);border-radius:16px;padding:10px 12px;margin:12px 0;font-weight:600}
.cases{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.case{border-radius:16px;padding:10px 12px;font-size:13.5px}.case ul{margin:4px 0 0;padding-inline-start:18px}
.case.bull{background:#e9fbf4}.case.bear{background:#fff0f3}.case b{font-size:13px}
.inv{margin-top:10px;font-size:13px;color:#b45309;background:#fff6e6;border-radius:12px;padding:8px 10px}
.meter{display:flex;height:10px;border-radius:99px;overflow:hidden;margin:10px 0 2px;background:#eee}.meter i{display:block}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:14px}
.mk .hd{display:flex;justify-content:space-between;align-items:center;gap:8px}.mk .nm{font-weight:800;font-size:15.5px}
canvas{width:100%;height:96px;display:block;margin:8px 0}
.sig{margin:6px 0;padding:10px;border-radius:16px;text-align:center;font-weight:800;background:#f4f2fd;color:var(--mut)}
.sig.BUY{background:#dcfaf0;color:#059669}.sig.SELL{background:#ffe1e8;color:#e11d48}
.hz{display:flex;gap:5px;margin:8px 0}.hz span{flex:1;text-align:center;font-size:11px;padding:4px 0;border-radius:10px;background:#f4f2fd;color:#b7b4cc;line-height:1.35}
.hz span.ok.BUY{background:#dcfaf0;color:#059669}.hz span.ok.SELL{background:#ffe1e8;color:#e11d48}
.btns{display:flex;gap:8px}.btns button{flex:1}
details{margin-top:8px;font-size:13.5px}summary{cursor:pointer;color:var(--vi);font-weight:700}details ul{margin:4px 0;padding-inline-start:18px}
.pend{color:var(--or);font-size:13px;text-align:center;font-weight:700}
.list .it{display:flex;align-items:center;gap:10px;padding:10px 0;border-bottom:1px solid var(--line)}.list .it:last-child{border:0}
.ic{width:38px;height:38px;border-radius:12px;display:grid;place-items:center;font-size:17px;flex:none}
.ic.BUY{background:#dcfaf0}.ic.SELL{background:#ffe1e8}
.list .m{flex:1;min-width:0}.list .m b{display:block;font-size:14px}.list .r{text-align:end;font-weight:800;font-size:14px}
table{width:100%;border-collapse:collapse;font-size:13.5px}td,th{padding:7px 4px;border-bottom:1px solid var(--line);text-align:start}th{color:var(--mut);font-weight:600;font-size:12px}
.tw{overflow-x:auto}
.bar{height:8px;background:#f0edfb;border-radius:9px;overflow:hidden}.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--vi),var(--pk))}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0}
.set{display:flex;align-items:center;gap:10px;padding:9px 0;border-bottom:1px solid var(--line)}.set:last-child{border:0}.set span{flex:1}
.step{display:flex;align-items:center;gap:6px}.step button{width:36px;height:36px;padding:0;border-radius:12px}.step input{width:86px;text-align:center}
.steps{padding-inline-start:20px;margin:6px 0}code{background:#f4f2fd;padding:1px 7px;border-radius:8px;direction:ltr;display:inline-block;color:var(--vi)}
.tabbar{position:fixed;inset:auto 0 0 0;background:#ffffffee;backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);display:flex;justify-content:space-around;padding:8px 6px calc(8px + env(safe-area-inset-bottom));box-shadow:0 -8px 30px -14px #7c5cff55;z-index:5}
.tabbar button{background:none;color:var(--mut);display:flex;flex-direction:column;align-items:center;gap:2px;padding:6px 8px;font-size:11.5px;font-weight:700;border-radius:14px;flex:1;max-width:120px}
.tabbar button i{font-style:normal;font-size:21px;line-height:1}
.tabbar button.on{color:var(--vi);background:#f1ecff}
.hide{display:none!important}
.toast{position:fixed;bottom:calc(96px + env(safe-area-inset-bottom));left:50%;transform:translateX(-50%);background:#1d1b38;color:#fff;padding:11px 18px;border-radius:16px;display:none;z-index:9;font-weight:600;max-width:90vw;text-align:center}
.gate{text-align:center;padding:40px 20px}.gate .e{font-size:54px}
.tag{display:inline-block;font-size:11.5px;padding:2px 9px;border-radius:99px;background:#f1ecff;color:var(--vi);font-weight:700}
.tag.g{background:#dcfaf0;color:#059669}.tag.r{background:#ffe1e8;color:#e11d48}.tag.o{background:#fff1e0;color:#c2410c}
.user{display:flex;align-items:center;gap:10px;padding:10px 0;border-bottom:1px solid var(--line);flex-wrap:wrap}.user:last-child{border:0}
.av{width:40px;height:40px;border-radius:14px;background:linear-gradient(135deg,var(--te),var(--vi));color:#fff;display:grid;place-items:center;font-weight:800}
.user .m{flex:1;min-width:140px}.user .acts{display:flex;gap:6px}.user .acts button{padding:7px 10px;font-size:12.5px}
@media(max-width:560px){.chips{grid-template-columns:repeat(2,1fr)}.cases{grid-template-columns:1fr}.hero .bal{font-size:28px}.brand small{display:none}}
</style></head><body><div class="blob"></div><div class="blob b2"></div><div class="w">
<div class="top"><div class="logo">Z</div><div class="brand"><b>ZINTCHI POCKET</b><small id="ver"></small></div>
<select id="usel" class="hide" title="الحساب"></select><span class="pill" id="st">…</span></div>

<div id="gate" class="card gate hide"><div class="e">⏳</div><h2 style="justify-content:center" id="gateT"></h2><div class="mut" id="gateM"></div></div>

<div id="app">
<!-- 🏠 الرئيسية -->
<section id="p_home">
 <div class="hero"><div class="hi" id="hHi">…</div><div class="bal" id="hBal">—</div><div class="hi" id="hConn"></div>
  <div class="row2"><div class="autobox"><label class="sw"><input type="checkbox" id="auto"><i></i></label>
   <div><b style="font-size:16px">التداول التلقائي</b><div style="font-size:12.5px;opacity:.92" id="autoTx">البوت يختار السوق والاتجاه والمدة ولحظة الدخول</div></div></div></div></div>
 <div class="chips"><div class="chip"><span>صفقات اليوم</span><b id="cN">0</b></div><div class="chip"><span>نسبة الفوز</span><b id="cR">—</b></div>
  <div class="chip"><span>مفتوحة</span><b id="cO">0</b></div><div class="chip"><span>صافي اليوم</span><b id="cP">0</b></div></div>
 <div class="card hide" id="realCard"><h2>💵 الحساب المربوط حقيقي</h2>
  <div class="mut">البوت <b>واقف</b> عن التداول فيه لين توافق. الخيارات الثنائية مخاطرتها عالية وممكن تخسر المبلغ كامل، والاتصال غير رسمي (ممكن يخالف شروط المنصة).
  نتائج الديمو والاختبار ما تضمن نفس النتيجة. بعد الموافقة يمشي على حدودك (المبلغ، حد الخسارة اليومي…) من الإعدادات.</div>
  <button class="btn-main" onclick="realOk(true)">✅ أوافق — تداول بفلوسي الحقيقية بحدودي</button></div>
 <div class="card hide" id="realOn"><div class="row"><span>💵 التداول بالحساب الحقيقي <b>مفعّل</b> بحدودك</span>
  <button class="btn-sell" onclick="realOk(false)">⛔ إيقاف</button></div></div>
 <div class="card hide" id="linkCard"><h2>🔗 اربط حساب Pocket Option (ديمو أو حقيقي)</h2>
  <div style="background:#f3efff;border-radius:16px;padding:12px;margin-bottom:12px">
   <b>🔑 الأسهل: دخول تلقائي بحسابك</b>
   <div class="mut">💻 من الكمبيوتر: تنفتح نافذة موقع Pocket Option الرسمي ← تسجّل دخول ← البوت يجيب التوكن ورقم الحساب بنفسه ويتصل.<br>📱 من الجوال (التطبيق): اكتب البريد وكلمة السر ← البوت يدخل بالخلفية. وبعدها يجدّد الدخول لحاله.</div>
   <div class="row" style="gap:8px;flex-wrap:wrap;margin-top:8px">
    <select id="blMode"><option value="demo">🧪 تجريبي (Demo)</option><option value="real">💵 حقيقي (Real)</option></select>
    <input id="blE" type="email" placeholder="البريد (اختياري)" autocomplete="username" style="direction:ltr;width:190px">
    <input id="blP" type="password" placeholder="كلمة السر (اختياري)" autocomplete="current-password" style="direction:ltr;width:160px">
    <button class="btn-main" id="blB">🔑 دخول تلقائي</button></div>
   <div class="mut" id="blS"></div>
   <div class="mut" style="font-size:12px">البريد وكلمة السر ينكتبون بصفحة الموقع الرسمي (بالمتصفح اللي على جهاز البوت) بس — ما ينحفظون ولا ينرسلون لأي مكان ثاني.</div>
  </div>
  <div class="mut" style="margin-bottom:6px"><b>أو يدوي:</b></div>
  <ol class="steps"><li>افتح pocketoption.com بالكمبيوتر وسجّل دخول، واختار الحساب (<b>Demo</b> أو <b>Real</b>).</li>
  <li><code>F12</code> ← Network ← WS ← حدّث <code>F5</code> ← اضغط <code>socket.io</code> ← Messages.</li>
  <li>اكتب <code>auth</code> بالفلتر ← كليك يمين على الرسالة ← Copy message ← الصقها تحت.</li></ol>
  <textarea id="ssid" placeholder="الصق رسالة auth أو التوكن"></textarea>
  <div class="row"><button class="btn-main" id="linkB">ربط الحساب</button><button id="chkB">🔎 فحص الاتصال</button><span id="linkM" class="mut"></span></div>
  <pre id="chkR" class="mut hide" style="white-space:pre-wrap;direction:rtl;font:12.5px/1.6 inherit"></pre>
  <div class="mut">التوكن ينحفظ على الجهاز اللي شغّال عليه البوت بس. لا تسوي تسجيل خروج من الموقع بعد الربط.</div></div>
 <div class="card opp" id="opp"></div>
 <div class="card"><h2>🧠 العقل بسرعة <span class="mut" id="brS"></span></h2><div id="brQ"></div></div>
 <div class="card hide" id="aiCard"><h2>🧠 AUTONOMOUS AI <span class="mut" id="aiS"></span></h2><div id="aiQ"></div></div>
</section>

<!-- 📡 الأسواق -->
<section id="p_mk" class="hide"><div class="grid" id="mks"></div></section>

<!-- 📒 صفقاتي -->
<section id="p_tr" class="hide"><div class="card"><h2>📒 صفقات اليوم <span class="mut" id="trS"></span></h2><div class="list" id="trs"></div></div></section>

<!-- 🧠 العقل -->
<section id="p_br" class="hide">
 <div class="card"><h2>🎯 الدقة لكل مدة <span class="mut" id="lnS"></span></h2>
  <div class="mut">كل 5 ثواني يتوقع لكل سوق، وبعد ما تنتهي المدة يشوف هل صدق. التلقائي يدخل بس بالمدد الجاهزة.</div>
  <div class="tw"><table><thead><tr><th>المدة</th><th>الدقة</th><th>آخر 400</th><th>تقييمات</th><th>صفقات</th><th>الحالة</th></tr></thead><tbody id="hzs"></tbody></table></div></div>
 <div class="card"><h2>📓 دفتر الصح والغلط <a id="jcsv" class="mut hide" href="#">⬇️ CSV</a></h2>
  <div class="chips" id="jst" style="grid-template-columns:1fr 1fr"></div><div class="grid" id="jls" style="grid-template-columns:repeat(auto-fill,minmax(220px,1fr))"></div>
  <h3>آخر القرارات</h3><div class="list" id="jrs"></div></div>
 <div class="card"><h2>🤖 المحللين — صدق كل واحد</h2><div class="tw"><table><thead><tr><th>المحلل</th><th>دقته</th><th style="width:28%">الوزن</th><th>قراءات</th></tr></thead><tbody id="bts"></tbody></table></div></div>
 <div class="card"><h2>🕯 أقوى الأنماط اللي تعلّمها</h2><div class="tw"><table><thead><tr><th>النمط</th><th>الإطار</th><th>المدة</th><th>نجاحه</th><th>مرات</th></tr></thead><tbody id="pts"></tbody></table></div></div>
 <div class="card"><h2>⏱ توقيت الدخول (يتعلّمه بنفسه)</h2><div class="tw"><table><thead><tr><th>المدة</th><th>فوري</th><th>ارتداد</th><th>شمعة</th><th>المستخدم</th></tr></thead><tbody id="tms"></tbody></table></div></div>
 <div class="card full"><h2>🗄 أرشيف شارتات بوكت <span class="mut" id="dpM"></span></h2>
  <div class="tw"><table><thead><tr><th>السوق</th><th>شموع</th><th>ساعات</th><th>من</th><th>إلى</th></tr></thead><tbody id="ars"></tbody></table></div>
  <div class="row"><button id="dp">جيب شارتات قديمة</button><button id="lpo">تعلّم من الأرشيف</button><button class="btn-main" id="btB">🧪 اختبار أمين</button></div><div id="btR" class="mut"></div>
  <div class="row"><button id="l60">تعلّم من آخر 60 يوم</button><button id="l100">آخر 100 يوم</button><span id="preM" class="mut"></span></div></div>
</section>

<!-- ⚙️ الإعدادات -->
<section id="p_se" class="hide">
 <div class="card"><h2>⚙️ إعداداتك <span class="mut">خاصة بحسابك</span></h2><div id="mys"></div><div class="row"><button class="btn-main" id="mysB">حفظ</button></div></div>
 <div class="card"><h2>🔗 حساب بوكت <span class="mut" id="acS"></span></h2><div class="row"><button id="relink">ربط توكن جديد</button><button id="unlink">فصل الحساب</button></div></div>
 <div class="card full"><h2>👥 المستخدمين <span class="mut">كل واحد له حسابه وصفقاته</span></h2><div id="users"></div>
  <div class="row local"><input id="newU" placeholder="اسم حساب جديد على هذا الجهاز"><button id="addU">➕ إضافة</button></div></div>
 <div class="card local"><h2>✈️ بوت تيليجرام <span class="mut" id="tgS"></span></h2>
  <div class="row"><input id="tgT" placeholder="توكن البوت من @BotFather (اتركه فاضي = نفس الحالي)" style="flex:1;min-width:220px;direction:ltr"></div>
  <div class="row"><input id="tgA" placeholder="Chat ID المسؤولين (مثال: 123456789)" style="flex:1;min-width:220px;direction:ltr"><button class="btn-main" id="tgB">حفظ</button></div>
  <div class="mut">أي شخص يكتب <code>/start</code> للبوت يوصلك طلبه، وتوافق عليه بزر. بعدها يصير له حساب خاص فيه: يربط بوكت حقه، ويشغّل التلقائي، ويشوف صفقاته بس.</div></div>
 <div class="card local"><h2>📱 التطبيق داخل تيليجرام <span class="mut" id="tuS"></span></h2>
  <div class="set"><span>رابط عام تلقائي (cloudflared — مجاني)</span><label class="sw"><input type="checkbox" id="tun"><i></i></label></div>
  <div class="row"><input id="pub" placeholder="أو رابط https خاص فيك (اختياري)" style="flex:1;min-width:220px;direction:ltr"><button id="pubB">حفظ</button></div>
  <div class="mut" id="appU"></div></div>
 <div class="card full"><h2>🛠 إعدادات عامة <span class="mut">للمسؤول — تنطبق على الكل</span></h2><div id="gs"></div><div class="row"><button class="btn-main" id="gsB">حفظ</button></div></div>
 <div class="mut" style="text-align:center;margin:10px 0">ديمو أو حقيقي حسب حسابك · التداول فيه مخاطرة عالية، والنتائج السابقة ما تضمن اللي جاي.</div>
</section>
</div></div>

<nav class="tabbar" id="tabs"><button class="on" data-t="home"><i>🏠</i>الرئيسية</button><button data-t="mk"><i>📡</i>الأسواق</button><button data-t="tr"><i>📒</i>صفقاتي</button><button data-t="br"><i>🧠</i>العقل</button><button data-t="se"><i>⚙️</i>الإعدادات</button></nav>
<div class="toast" id="toast"></div>
<script>
const TOKEN="__TOKEN__",$=i=>document.getElementById(i);
const W=(window.Telegram&&Telegram.WebApp&&Telegram.WebApp.initData)?Telegram.WebApp:null;
if(W){try{W.ready();W.expand();W.setHeaderColor&&W.setHeaderColor("#7c5cff");W.setBackgroundColor&&W.setBackgroundColor("#f5f3ff")}catch(_){}}
let D=null,tab="home",U="",arm=null,armT=0;const OPEN_D={};
try{U=localStorage.getItem("zp_u")||""}catch(_){}
const esc=t=>String(t??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const dur=s=>s<60?s+"ث":(s/60)+"د",durL=s=>s<60?s+" ثانية":s==60?"دقيقة":s==120?"دقيقتين":(s/60)+" دقايق";
const money=v=>(v>0?"+":"")+Number(v||0).toFixed(2)+"$";
function toast(t){const e=$("toast");e.textContent=t;e.style.display="block";clearTimeout(e._t);e._t=setTimeout(()=>e.style.display="none",3200);try{W&&W.HapticFeedback&&W.HapticFeedback.impactOccurred("light")}catch(_){}}
async function post(b){const h={"Content-Type":"application/json"};let url="/set";
 if(W){url="/tset";h["X-Init-Data"]=W.initData}else{h["X-Token"]=TOKEN;b=Object.assign({u:U},b)}
 try{const r=await fetch(url,{method:"POST",headers:h,body:JSON.stringify(b)});return await r.json()}catch(_){return{ok:false,msg:"تعذّر الاتصال بالبوت"}}}
document.querySelectorAll("#tabs button").forEach(b=>b.onclick=()=>go(b.dataset.t));
function go(t){tab=t;document.querySelectorAll("#tabs button").forEach(x=>x.classList.toggle("on",x.dataset.t==t));["home","mk","tr","br","se"].forEach(k=>$("p_"+k).classList.toggle("hide",k!=t));window.scrollTo(0,0);if(D){render();if(t=="se")drawSet()}}
function drawCandles(cv,cs){if(!cv)return;const r=devicePixelRatio||1,Wd=cv.clientWidth,H=cv.clientHeight;cv.width=Wd*r;cv.height=H*r;const g=cv.getContext("2d");g.scale(r,r);g.clearRect(0,0,Wd,H);if(!cs||cs.length<2)return;
 let hi=Math.max(...cs.map(c=>c[1])),lo=Math.min(...cs.map(c=>c[2]));if(hi==lo){hi+=1e-6;lo-=1e-6}const y=v=>5+(H-10)*(hi-v)/(hi-lo),w=Wd/cs.length;
 cs.forEach((c,i)=>{const up=c[3]>=c[0];g.strokeStyle=g.fillStyle=up?"#10b981":"#f43f5e";const x=i*w+w/2;g.lineWidth=1.2;g.beginPath();g.moveTo(x,y(c[1]));g.lineTo(x,y(c[2]));g.stroke();const t=y(Math.max(c[0],c[3])),b=y(Math.min(c[0],c[3]));
 const rw=w*.62,rx=i*w+w*.19;g.beginPath();if(g.roundRect)g.roundRect(rx,t,rw,Math.max(1.5,b-t),2);else g.rect(rx,t,rw,Math.max(1.5,b-t));g.fill()})}
function trade(sym,sig,h){const k=sym+sig;if(arm!==k||Date.now()-armT>3000){arm=k;armT=Date.now();toast("اضغط مرة ثانية للتأكيد ("+(sig=="BUY"?"شراء":"بيع")+")");return}arm=null;
 post({trade:{sym,sig,dur:h||0}}).then(r=>{toast(r.ok?"📤 "+r.msg:"❌ "+r.msg);tick()})}
function caseHTML(c){if(!c)return"";const tot=(c.bull.length+c.bear.length)||1,bp=Math.round(50+50*(c.tilt||0));
 return `<div class="sum">💬 ${esc(c.summary)}</div><div class="meter"><i style="width:${bp}%;background:linear-gradient(90deg,#16d19b,#10b981)"></i><i style="width:${100-bp}%;background:linear-gradient(90deg,#ff6b8b,#f43f5e)"></i></div>
 <div class="mut" style="display:flex;justify-content:space-between;margin-bottom:8px"><span>🟢 وزن أدلة الشراء ${bp}%</span><span>🔴 البيع ${100-bp}%</span></div>
 <div class="cases"><div class="case bull"><b>🟢 قضية الشراء</b><ul>${c.bull.map(x=>"<li>"+esc(x)+"</li>").join("")||'<li class="mut">ما فيه أدلة قوية</li>'}</ul></div>
 <div class="case bear"><b>🔴 قضية البيع</b><ul>${c.bear.map(x=>"<li>"+esc(x)+"</li>").join("")||'<li class="mut">ما فيه أدلة قوية</li>'}</ul></div></div>
 ${c.invalid?`<div class="inv">⛔ ${esc(c.invalid)}</div>`:""}
 <div class="row"><span class="tag">🤝 النموذج الأول ${c.models[0]}%</span><span class="tag">النموذج الثاني ${c.models[1]}%</span><span class="tag ${c.conf>=57?"g":"o"}">الثقة ${c.conf}%</span></div>`}
function render(){const d=D,me=d.me||{};
 $("ver").textContent="v"+d.v+(d.sim?" · محاكاة":"");
 const st=$("st");st.textContent=d.sim?"● محاكاة":me.authed?(me.real?"● 💵 متصل بالحقيقي":"● متصل بالديمو"):"● "+(me.conn||d.conn);st.className="pill "+(me.authed||d.sim?"ok":"bad");
 document.querySelectorAll(".full").forEach(e=>e.classList.toggle("hide",!d.full));document.querySelectorAll(".local").forEach(e=>e.classList.toggle("hide",!d.local));
 if(d.local&&d.users){const s=$("usel");s.classList.remove("hide");const opts=d.users.filter(u=>u.role=="admin").map(u=>`<option value="${esc(u.uid)}" ${u.uid==me.uid?"selected":""}>${esc(u.name)}${u.auto?" 🤖":""}</option>`).join("");if(s._o!==opts){s.innerHTML=opts;s._o=opts}}
 if(tab=="home"){
  $("hHi").textContent="أهلًا "+(me.name||"")+" "+(me.role=="admin"?"👑":"");
  $("hBal").textContent=me.balance!=null?"$"+Number(me.balance).toLocaleString("en",{maximumFractionDigits:2}):"—";
  $("hConn").textContent=d.sim?"🧪 وضع المحاكاة":me.authed?(me.real?"💵 متصل بالحساب الحقيقي":"🟢 متصل بالديمو"):me.need_ssid?"🔗 اربط حسابك عشان تبدأ":"🔴 "+(me.conn||"")+(me.err?" — "+me.err:"");
  $("auto").checked=!!me.auto;$("autoTx").innerHTML=me.auto?(me.risk?"⏸ "+esc(me.risk):"🤖 شغّال — يكمل لحاله حتى لو قفلت التطبيق"):"البوت يختار السوق والاتجاه والمدة ولحظة الدخول";
  const t=d.today;$("cN").textContent=t.n;$("cR").textContent=t.rate!=null?t.rate+"%":"—";$("cO").textContent=me.open||0;$("cP").textContent=money(t.pnl);$("cP").className=t.pnl>=0?"up":"dn";
  $("linkCard").classList.toggle("hide",!(me.need_ssid||(!d.sim&&!me.authed)));if(me.blogin)$("blS").textContent=me.blogin;
  $("realCard").classList.toggle("hide",!(me.real&&!me.real_ok));$("realOn").classList.toggle("hide",!(me.real&&me.real_ok));
  const h=d.hero;$("opp").innerHTML=h?`<h2>🎯 أقوى فرصة الحين <span class="mut">${esc(h.name)} · ${h.price??""}</span></h2>
   <div class="opph"><div class="ring" style="--p:${Math.round(h.conf)}"><b>${Math.round(h.conf)}%</b></div><div class="t"><span class="badge ${h.ok?h.dir:"NONE"}">${h.ok?(h.dir=="BUY"?"▲ شراء":"▼ بيع"):"⏸ انتظار"} · ${durL(h.h)}</span><div style="margin-top:6px"><b>${esc(h.head)}</b></div>${h.cverdict?`<div class="mut">🕯 ${esc(h.cverdict)}</div>`:""}</div></div>
   ${caseHTML(h)}${h.judge&&h.judge.length?`<details><summary>⚖️ تفكير الحكم</summary><ul>${h.judge.map(x=>"<li>"+esc(x)+"</li>").join("")}</ul></details>`:""}
   <div class="btns" style="margin-top:10px"><button class="btn-buy" onclick="trade('${esc(h.sym)}','BUY',${h.h})">▲ شراء ${dur(h.h)}</button><button class="btn-sell" onclick="trade('${esc(h.sym)}','SELL',${h.h})">▼ بيع ${dur(h.h)}</button></div>`
   :`<h2>🎯 أقوى فرصة</h2><div class="mut">${d.data?"يجمع بيانات ويحلّل… أول قراءة تطلع خلال ثواني.":"ينتظر أسعار المنصة (أول ما يتصل أي حساب)."}</div>`;
  const b=d.brain,rd=b.horizons.filter(x=>x.ready);$("brS").textContent=b.samples.toLocaleString()+" موقف";
  $("brQ").innerHTML=`<div class="row">${b.horizons.map(x=>`<span class="tag ${x.ready?"g":x.blocked?"r":""}">${dur(x.h)} ${x.acc!=null?x.acc+"%":"…"}</span>`).join("")}</div><div class="mut">${rd.length?"المدد الجاهزة للتداول: "+rd.map(x=>dur(x.h)).join("، "):"لسا يتعلّم — التلقائي ما يدخل لين تجهز مدة."}</div>`;
  const ai=d.ai;$("aiCard").classList.toggle("hide",!ai);if(ai&&!ai.err){$("aiS").textContent=ai.enabled?"شغّال":"متوقف";
   $("aiQ").innerHTML=`<div class="row"><span class="tag g">🤖 ${ai.agents} وكيل (${ai.active} نشط${ai.specialists?" · "+ai.specialists+" متخصص":""})</span><span class="tag">📋 ${ai.queued} بالطابور · ${ai.done_24h} خلصت اليوم</span><span class="tag">🧩 ${ai.skills} مهارة</span><span class="tag">📚 ${ai.knowledge} معرفة</span></div>
   <div class="row"><span class="tag">⚗️ ${ai.strategies} استراتيجية</span><span class="tag ${ai.promising?"g":""}">🟡 واعدة ${ai.promising}</span><span class="tag ${ai.validated?"g":""}">🟢 مثبتة ${ai.validated}</span><span class="tag">📡 مباشر ${ai.forward}</span><span class="tag ${ai.live?"g":""}">💹 تنفيذ ${ai.live}</span><span class="tag">🧪 ${ai.experiments} تجربة</span></div>
   <div class="mut">${ai.data.ok?(ai.data.real?"البيانات: "+ai.data.n+" مجموعة ("+ai.data.real+" حقيقية)":"⚠️ البيانات المتاحة محاكاة بس — ما تنحسب دليل"):"⚠️ "+esc(ai.data.why)} · النموذج: ${ai.model.length?esc(ai.model.join("، ")):"بدون (قواعد وإحصاء)"}</div>
   <details><summary>📜 آخر النشاط</summary><ul>${ai.log.map(x=>"<li>#"+x[0]+" "+x[1]+" — "+esc(x[4])+"</li>").join("")}</ul></details>
   <div class="mut">اللوحة الكاملة (17 صفحة) بتيليجرام: زر «🧠 AUTONOMOUS AI CENTER» أو /ai</div>`}}
 if(tab=="mk"){const box=$("mks");if(!d.markets.length)box.innerHTML='<div class="card mut">'+(d.data?"ينتظر أسعار الأسواق…":"ينتظر الاتصال…")+"</div>";else{
  box.innerHTML=d.markets.map((m,i)=>{const b=m.best,ready=(m.hz||[]).filter(h=>h.ok).length;
   const sig=b?`<div class="sig ${b.ok?b.dir:""}">${b.dir=="BUY"?"▲ شراء":"▼ بيع"} · ${durL(b.h)} · ${b.conf}%${b.ok?"":" · الحكم: ننتظر"}</div>`:`<div class="sig">${m.hz?(ready?"ما فيه فرصة قوية الحين":"يتعلّم… (جاهزة: "+ready+")"):"يجمع بيانات…"}</div>`;
   const hz=(m.hz||[]).map(h=>`<span class="${h.ok?"ok":""} ${h.dir}">${dur(h.h)}<br>${h.ok?(h.dir=="BUY"?"▲":"▼")+Math.round(h.conf):"·"}</span>`).join("");
   return `<div class="card mk"><div class="hd"><span class="nm">${esc(m.name)}</span><span class="tag">${m.pay?Math.round(m.pay*100)+"%":"—"}</span></div><div class="mut">${m.price??"—"}${m.open?' · <span class="warn">صفقة مفتوحة</span>':""}</div>
   <canvas id="cv${i}"></canvas>${sig}<div class="hz">${hz}</div>
   ${m.c?`<div class="mut">💬 ${esc(m.c.summary)}</div>`:""}${m.pending?`<div class="pend">${esc(m.pending)}</div>`:""}
   ${m.c?`<details${OPEN_D[m.sym]?" open":""} data-s="${esc(m.sym)}"><summary>🧠 الاستنتاج كامل وقراءة الشموع</summary>${caseHTML(m.c)}${m.story&&m.story.length?"<h3>🕯 قراءة الشموع</h3><ul>"+m.story.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>":""}${m.judge&&m.judge.length?"<h3>⚖️ الحكم</h3><ul>"+m.judge.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>":""}${m.bots?"<h3>🤖 المحللين</h3><ul>"+m.bots.filter(x=>Math.abs(x.v)>=.25).map(x=>`<li><span class="${x.v>0?"up":"dn"}">${x.v>0?"▲":"▼"}</span> ${esc(x.name)}: ${esc(x.note)}</li>`).join("")+"</ul>":""}</details>`:""}
   <div class="btns" style="margin-top:10px"><button class="btn-buy" onclick="trade('${esc(m.sym)}','BUY',${b?b.h:0})">▲ شراء</button><button class="btn-sell" onclick="trade('${esc(m.sym)}','SELL',${b?b.h:0})">▼ بيع</button></div></div>`}).join("");
  d.markets.forEach((m,i)=>drawCandles($("cv"+i),m.candles));box.querySelectorAll("details").forEach(e=>e.ontoggle=()=>{OPEN_D[e.dataset.s]=e.open})}}
 if(tab=="tr"){$("trS").textContent=d.today.n+" صفقة · "+money(d.today.pnl);
  $("trs").innerHTML=d.trades.map(r=>{const res=r.result=="win"?`<span class="up">+${r.profit}$</span>`:r.result=="loss"?`<span class="dn">${r.profit}$</span>`:r.result=="tie"?"تعادل":r.status=="rejected"||r.status=="noreply"?'<span class="warn">رفض</span>':'<span class="mut">⏳ مفتوحة</span>';
   return `<div class="it"><div class="ic ${r.sig}">${r.sig=="BUY"?"▲":"▼"}</div><div class="m"><b>${esc(r.asset)} · ${durL(r.dur)}</b><span class="mut">${r.t} · ${r.kind=="auto"?"🤖 تلقائي":"👆 يدوي"} · ${r.amount}$${r.msg&&(r.status=="rejected"||r.status=="noreply")?" · "+esc(r.msg):""}</span>${r.why?`<div class="mut">💡 ${esc(r.why)}</div>`:""}</div><div class="r">${res}</div></div>`}).join("")||'<div class="mut">ما فيه صفقات اليوم</div>'}
 if(tab=="br")drawBrain();
 if(tab=="se")drawSeLive()}
function drawBrain(){const d=D,b=d.brain;$("lnS").textContent="مواقف: "+b.samples.toLocaleString()+(b.pre_samples?" · من التاريخ: "+b.pre_samples.toLocaleString():"")+" · ذاكرة: "+b.mem;
 $("hzs").innerHTML=b.horizons.map(h=>`<tr><td><b>${dur(h.h)}</b></td><td>${h.acc!=null?h.acc+"%":"—"}${h.pre_acc!=null?'<div class="mut">تاريخ: '+h.pre_acc+"%</div>":""}</td><td>${h.recent!=null?h.recent+"%":"—"}</td><td>${h.n}</td><td>${h.trades[1]?h.trades[0]+"/"+h.trades[1]:"—"}</td><td>${h.blocked?'<span class="tag r">موقوفة</span>':h.ready?'<span class="tag g">✅ جاهزة</span>':'<span class="tag">⏳ باقي '+h.need+"</span>"}</td></tr>`).join("");
 const j=d.journal;if(j){const st=k=>{const x=j[k];return `<div class="chip"><span>${x.name}</span><b>${x.rate!=null?x.rate+"%":"—"}</b><span>✅${x.w} · ❌${x.l}</span></div>`};
  $("jst").innerHTML=st("signal")+st("trade");if(d.local){$("jcsv").classList.remove("hide");$("jcsv").href="/journal.csv?k="+TOKEN}
  const lst=(t,a)=>`<div class="case" style="background:#f7f5ff"><b>${t}</b><ul>${a.map(x=>"<li>"+esc(x.name)+` <span class="mut">(${x.n})</span></li>`).join("")||'<li class="mut">لسا</li>'}</ul></div>`;
  $("jls").innerHTML=lst("🏅 نجحوا أكثر",j.credit)+lst("⚠️ خذلوه أكثر",j.blame)+lst("🕯 أنماط خذلته",j.badpat);
  $("jrs").innerHTML=j.rows.map(r=>`<div class="it"><div class="ic ${r.dir}">${r.result=="win"?"✅":r.result=="loss"?"❌":r.result?"🤝":"⏳"}</div><div class="m"><b>${esc(r.asset)} · ${r.dir=="BUY"?"▲ شراء":"▼ بيع"} ${dur(r.h)}${r.conf?" · "+r.conf+"%":""}</b><span class="mut">${r.t} · ${r.kind=="trade"?"🤖 صفقة":"🔔 إشارة"}</span><div>${r.result?esc(r.lesson):'<span class="mut">ينتظر النتيجة</span>'}</div>${r.story.length||r.judge.length?`<details><summary>التفكير</summary><ul>${r.story.concat(r.judge).map(x=>"<li>"+esc(x)+"</li>").join("")}</ul></details>`:""}</div></div>`).join("")||'<div class="mut">الدفتر فاضي — يمتلي لحاله</div>'}
 $("bts").innerHTML=b.bots.map(x=>`<tr><td>${esc(x.name)}</td><td>${x.acc!=null?(x.acc>=50?'<span class="up">'+x.acc+"%</span>":'<span class="warn">عكسي '+(100-x.acc).toFixed(1)+"%</span>")+' <span class="mut">('+dur(x.best_h)+")</span>":'<span class="mut">يتعلّم…</span>'}</td><td><div class="bar"><i style="width:${Math.min(100,x.weight*3)}%"></i></div></td><td class="mut">${x.n}</td></tr>`).join("");
 $("pts").innerHTML=b.patterns.map(p=>`<tr><td>${esc(p.k)}</td><td>${dur(p.tf)}</td><td>${dur(p.h)}</td><td class="${p.acc>=55?"up":p.acc<=45?"dn":""}">${p.acc}%</td><td class="mut">${p.n}</td></tr>`).join("")||'<tr><td colspan="5" class="mut">لسا يجمع (40 مرة لكل نمط)</td></tr>';
 const pc=v=>v&&v.n?`${v.rate}% <span class="mut">(${v.n})</span>`:'<span class="mut">—</span>';
 $("tms").innerHTML=(d.timer||[]).map(r=>`<tr><td><b>${dur(r.h)}</b></td><td>${pc(r.now)}</td><td>${pc(r.pullback)}</td><td>${pc(r.candle)}</td><td>${esc(r.best)}</td></tr>`).join("");
 if(d.full){$("ars").innerHTML=(d.archive||[]).map(a=>`<tr><td>${esc(a.sym)}</td><td>${a.n.toLocaleString()} (${dur(a.per)})</td><td>${a.hours}</td><td class="mut">${a.from}</td><td class="mut">${a.to}</td></tr>`).join("")||'<tr><td colspan="5" class="mut">الأرشيف فاضي — يمتلي لحاله</td></tr>';
  $("dpM").textContent=d.deep.running?"⏳ "+d.deep.msg:d.deep.msg;$("dp").disabled=d.deep.running;
  $("preM").textContent=d.pre.running?("⏳ "+d.pre.pct+"% — "+d.pre.msg):d.pre.msg;$("l60").disabled=$("l100").disabled=$("lpo").disabled=d.pre.running;
  const bt=d.bt||{};$("btB").disabled=!!bt.running;$("btR").innerHTML=bt.running?"⏳ يختبر…":bt.verdict?`<b>${esc(bt.verdict)}</b><br>صفقات على بيانات ما شافها: ${bt.trades} · فوز ${bt.rate??"—"}% (أسوأ تقدير ${bt.lo95??"—"}%) · التعادل ${bt.breakeven}% · الربح لكل 1$: ${bt.pnl}`:""}}
const STEP={AMOUNT:1,MAX_OPEN:1,MAX_PER_HOUR:1,DAILY_STOP_LOSS:10,DAILY_TAKE_PROFIT:10,LOSS_STREAK_PAUSE:1,PAUSE_MIN:5,MIN_PAYOUT:.01,MIN_CONF:.01};
function setRow(k,v,lbl,grp){if(typeof v=="boolean")return `<div class="set"><span>${esc(lbl)}</span><label class="sw"><input type="checkbox" data-${grp}="${k}" ${v?"checked":""}><i></i></label></div>`;
 const st=STEP[k];return `<div class="set"><span>${esc(lbl)}</span>`+(st?`<div class="step"><button type="button" onclick="bump(this,-${st})">−</button><input data-${grp}="${k}" value="${v}" inputmode="decimal"><button type="button" onclick="bump(this,${st})">+</button></div>`:`<input data-${grp}="${k}" value="${v}" style="width:100px;text-align:center" inputmode="decimal">`)+"</div>"}
function bump(b,s){const i=b.parentNode.querySelector("input");i.value=+(+i.value+s).toFixed(2)}
function drawSet(){const d=D,me=d.me||{};if(!me.settings)return;$("mys").innerHTML=Object.entries(me.settings).filter(([k])=>k!="AUTO").map(([k,v])=>setRow(k,v,d.labels[k]||k,"u")).join("");
 if(d.full&&d.gsettings)$("gs").innerHTML=Object.entries(d.gsettings).map(([k,v])=>setRow(k,v,d.labels[k]||k,"g")).join("");
 if(d.local&&d.tg){$("tgA").value=(d.tg.admins||[]).join(", ");$("tun").checked=!!(d.tunnel&&d.tunnel.on);$("pub").value=(d.tunnel&&d.tunnel.public)||""}drawSeLive()}
function drawSeLive(){const d=D,me=d.me||{};$("acS").textContent=d.sim?"محاكاة":me.authed?"✅ متصل":me.linked?"🟡 "+me.conn:"⚪ مو مربوط";
 if(d.full&&d.users)$("users").innerHTML=d.users.map(u=>{const a=[];if(u.uid!=me.uid){if(u.role=="pending")a.push(`<button class="btn-main" onclick="uact('${esc(u.uid)}','approve')">✅ موافقة</button>`,`<button onclick="uact('${esc(u.uid)}','delete')">❌ رفض</button>`);
   else if(u.role=="user")a.push(`<button onclick="uact('${esc(u.uid)}','block')">⛔ إيقاف</button>`);else if(u.role=="blocked")a.push(`<button onclick="uact('${esc(u.uid)}','approve')">♻️ رجّع</button>`,`<button onclick="uact('${esc(u.uid)}','delete')">🗑</button>`)}
   return `<div class="user"><div class="av">${esc((u.name||"?").trim().charAt(0))}</div><div class="m"><b>${esc(u.name)}</b> <span class="tag ${u.role=="admin"?"o":u.role=="user"?"g":u.role=="blocked"?"r":""}">${esc(u.role_ar)}</span><div class="mut">${u.tg?"✈️ تيليجرام":"💻 هذا الجهاز"} · ${u.authed?"🟢 متصل":u.linked?"🟡 "+esc(u.conn):"⚪ مو مربوط"} · ${u.private?"🔒 صفقاته خاصة فيه":(u.auto?"🤖 تلقائي":"⏸")+" · اليوم "+money(u.today.pnl)}</div></div><div class="acts">${a.join("")}</div></div>`}).join("");
 if(d.local&&d.tg){$("tgS").textContent=d.tg.on?(d.tg.ok?"✅ شغّال"+(d.tg.bot?" @"+d.tg.bot:""):"⏳ "+(d.tg.err||"يتصل…")):"غير مربوط";
  $("tuS").textContent=d.tunnel?(d.tunnel.state+(d.tunnel.err?" — "+d.tunnel.err:"")):"";$("appU").innerHTML=d.app_url?'الرابط الحالي: <code>'+esc(d.app_url)+"</code><br>زر «📱 التطبيق» بتيليجرام يتحدّث لحاله.":"الرابط يطلع هنا لما يشتغل."}}
async function realOk(on){if(on&&!confirm("متأكد؟ البوت بيتداول بفلوسك الحقيقية (بحدودك من الإعدادات)."))return;
 const r=await post({set:{REAL_OK:on}});toast(r.ok?(on?"✅ وافقت":"⛔ وقف التداول بالحقيقي"):"❌ "+r.msg);tick()}
async function uact(uid,act){if(act=="delete"&&!confirm("متأكد؟"))return;const r=await post({user:{uid,act}});toast(r.ok?"تم ✓":"❌ "+r.msg);tick()}
function collect(g){const s={};document.querySelectorAll(`[data-${g}]`).forEach(e=>s[e.dataset[g]]=e.type=="checkbox"?e.checked:e.value);return s}
$("mysB").onclick=async()=>{const r=await post({set:collect("u")});toast(r.ok?"تم الحفظ ✓":"❌ "+r.msg);await tick();drawSet()};
$("gsB").onclick=async()=>{const r=await post({set:collect("g")});toast(r.ok?"تم الحفظ ✓":"❌ "+r.msg);await tick();drawSet()};
$("auto").onchange=async e=>{const on=e.target.checked;const r=await post({set:{AUTO:on}});if(!r.ok)e.target.checked=!on;toast(r.ok?(on?"🤖 التلقائي شغّال — يكمل لحاله":"⏸ التلقائي واقف"):"❌ "+r.msg);tick()};
$("relink").onclick=()=>{go("home");$("linkCard").classList.remove("hide");$("ssid").focus()};
$("unlink").onclick=async()=>{if(!confirm("تفصل حساب بوكت؟"))return;const r=await post({unlink:1});toast(r.msg);tick()};
$("linkB").onclick=async()=>{const v=$("ssid").value.trim();if(!v){$("linkM").textContent="الصق رسالة auth أو التوكن";return}
 $("linkM").textContent="⏳ يدخل المنصة ويتأكد… (لين 45 ثانية)";$("linkB").disabled=true;const r=await post({po:{ssid:v}});
 $("linkB").disabled=false;$("linkM").textContent=(r.ok?"✅ ":"❌ ")+r.msg;if(r.ok){$("ssid").value="";setTimeout(tick,800)}};
$("blB").onclick=async()=>{$("blB").disabled=true;const r=await post({pologin:{mode:$("blMode").value,email:$("blE").value.trim(),password:$("blP").value}});
 $("blP").value="";$("blS").textContent=(r.ok?"":"❌ ")+r.msg;setTimeout(()=>{$("blB").disabled=false},4000)};
$("chkB").onclick=async()=>{$("chkB").disabled=true;$("chkR").classList.remove("hide");$("chkR").textContent="⏳ يفحص الاتصال بالمنصة… (لين دقيقة)";
 const r=await post({pocheck:1});$("chkB").disabled=false;$("chkR").textContent=r.msg||"تعذّر الفحص"};
$("addU").onclick=async()=>{const r=await post({add:{name:$("newU").value}});toast(r.ok?"انضاف ✓":"❌ "+r.msg);if(r.ok){$("newU").value="";U=r.uid;try{localStorage.setItem("zp_u",U)}catch(_){}}tick()};
$("tgB").onclick=async()=>{const r=await post({tg:{token:$("tgT").value.trim(),admins:$("tgA").value}});toast((r.ok?"✅ ":"❌ ")+r.msg);if(r.ok)$("tgT").value="";tick()};
$("tun").onchange=async e=>{const r=await post({app:{tunnel:e.target.checked}});toast(r.msg);tick()};
$("pubB").onclick=async()=>{const r=await post({app:{public_url:$("pub").value.trim()}});toast(r.msg);tick()};
$("usel").onchange=e=>{U=e.target.value;try{localStorage.setItem("zp_u",U)}catch(_){}tick().then(()=>{if(tab=="se")drawSet()})};
$("dp").onclick=async()=>{const r=await post({deep:0});toast(r.msg);tick()};$("lpo").onclick=async()=>{const r=await post({learn_po:1});toast(r.msg);tick()};$("btB").onclick=async()=>{const r=await post({backtest:1});toast(r.msg);tick()};
$("l60").onclick=async()=>{const r=await post({learn:60});toast(r.msg);tick()};$("l100").onclick=async()=>{const r=await post({learn:100});toast(r.msg);tick()};
function gate(e,t,m){$("app").classList.add("hide");$("tabs").classList.add("hide");$("gate").classList.remove("hide");$("gate").querySelector(".e").textContent=e;$("gateT").textContent=t;$("gateM").textContent=m||""}
async function tick(){try{let r;
  if(W)r=await fetch("/tapi",{headers:{"X-Init-Data":W.initData}});
  else if(!TOKEN){gate("✈️","افتح التطبيق من بوت تيليجرام","هذي الصفحة تشتغل داخل تيليجرام بس (زر 📱 التطبيق بالبوت).");return}
  else r=await fetch("/api?u="+encodeURIComponent(U),{headers:{"X-Token":TOKEN}});
  const j=await r.json();if(r.status==403){gate(j.err=="pending"?"⏳":"🔒",j.msg||"ممنوع","");return}
  $("app").classList.remove("hide");$("tabs").classList.remove("hide");$("gate").classList.add("hide");
  const first=!D;D=j;if(D.me&&!W)U=D.me.uid;render();if(first&&tab=="se")drawSet()}catch(e){$("st").textContent="● البوت مو شغّال";$("st").className="pill bad"}}
tick();setInterval(tick,2500);
</script></body></html>"""


# ============ 🧠 ZINTCHI AUTONOMOUS TRADING INTELLIGENCE (zintchi_ai) ============
# الطبقات: بيانات السوق (هذا المحوّل يقرأ الأرشيف والأسعار الحية) ← التحليل والاستراتيجيات (zintchi_ai) ← المخاطر (وكيل المخاطر + LIMITS المحمية
# + حدود حسابك اليومية) ← التداول المباشر (core.live_step) ← المنفّذ (نفس place() اللي يستخدمها البوت — على حسابك التجريبي).
AI = [None]
RESTART_REQ = [False]
AI_DB = "zintchi_ai_sim.db" if SIM else "zintchi_ai.db"     # المحاكاة ما تختلط بمعرفة السوق الحقيقي


class AIHost:
    """محوّل بين نظام الذكاء والبوت: البيانات الحقيقية، الحسابات، وتنفيذ الصفقات. ما يخترع أي سعر."""
    DAYS = 4

    def __init__(s):
        s._lb = {}

    def now(s):
        return srv()

    def datasets(s):
        out = []
        try:
            _bars_table()
            since = int(time.time()) - s.DAYS * 86400
            for sym, src, n in db_rows("SELECT sym, CASE WHEN src='sim' THEN 'sim' ELSE src END, COUNT(*) FROM bars WHERE per=5 AND t>=? "
                                       "GROUP BY sym, CASE WHEN src='sim' THEN 'sim' ELSE src END ORDER BY COUNT(*) DESC LIMIT 8", (since,)):
                if n < 2000:
                    continue
                if src == "sim":
                    rows = db_rows("SELECT t, o, h, l, c FROM bars WHERE sym=? AND per=5 AND t>=? AND src='sim' ORDER BY t", (sym, since))
                else:
                    rows = db_rows("SELECT t, o, h, l, c FROM bars WHERE sym=? AND per=5 AND t>=? AND src!='sim' ORDER BY t", (sym, since))
                f = FEED_REF[0]
                pay = f.payout(sym) if f is not None and src != "sim" else None
                out.append(("%s:%s" % (src, sym), sym, "po" if src in ("po", "live") else src, [list(r) for r in rows], pay))
        except sqlite3.Error:
            pass
        if os.path.isdir(HIST_DIR):           # تاريخ عالمي حقيقي (Dukascopy/Binance) لو حمّلته
            for nm in sorted(os.listdir(HIST_DIR))[:4]:
                d = os.path.join(HIST_DIR, nm)
                files = sorted(f for f in os.listdir(d) if f.endswith(".z"))[-3:] if os.path.isdir(d) else []
                rows = []
                for fn in files:
                    try:
                        with open(os.path.join(d, fn), "rb") as fh:
                            rows += json.loads(zlib.decompress(fh.read()).decode())
                    except (OSError, ValueError, zlib.error):
                        continue
                if len(rows) >= 2000:
                    src = "binance" if nm.startswith(("BTC", "ETH")) else "duka"
                    out.append(("hist:%s" % nm, nm, src, rows, None))
        return out

    def live_symbols(s):
        f = FEED_REF[0]
        return [x for x in list(f.watch) if f.fresh(x, 20)] if f is not None else []

    def live_bars(s, sym):
        """أرشيف آخر 12 ساعة (من قاعدة البيانات، يتحدّث كل دقيقة) + آخر الشموع الحية من الذاكرة."""
        f = FEED_REF[0]
        c = s._lb.get(sym)
        if c is None or time.time() - c[0] > 60:
            try:
                rows = db_rows("SELECT t, o, h, l, c FROM bars WHERE sym=? AND per=5 AND t>=? ORDER BY t", (sym, int(time.time()) - 43200))
            except sqlite3.Error:
                rows = []
            c = s._lb[sym] = (time.time(), [list(r) for r in rows])
        rows = c[1]
        live = [list(x) for x in f.ser(sym).candles(5, 400, closed=True)] if f is not None else []
        last = rows[-1][0] if rows else 0
        return rows + [b for b in live if b[0] > last]

    def price_at(s, sym, t):
        f = FEED_REF[0]
        if f is None:
            return None
        ser = f.ser(sym)
        lt, _ = ser.last()
        if lt is None or lt < t:
            return None
        return ser.price_at(t)

    def ai_accounts(s):
        return [a for a in accounts() if a.can_trade() and a.get("AI_TRADE") and (a.authed() or SIM) and not a.real_block()]

    def acc_state(s, acc):
        now = time.time()
        real = acc.is_real()
        return {"connected": SIM or acc.authed(), "real": real, "real_ok": bool(acc.get("REAL_OK")) or not real,
                "demo": (SIM or acc.authed()) and not real, "ai_hour": len([t for t in acc.ai_hour if now - t < 3600]), "open": len(acc.open) + len(acc.pending),
                "pnl": today_stats(acc.uid)["pnl"], "stop_loss": acc.get("DAILY_STOP_LOSS")}

    def acc_id(s, acc):
        return acc.uid

    def place(s, acc, sym, sig, dur, why):
        blk = risk_block(acc, srv())            # حدود حسابك (الخسارة اليومية، الهدف، الراحة…) تنطبق على الذكاء بعد
        if blk:
            return False, None, blk
        o = place(acc, sym, sig, dur, None, "ai", why)
        return o["status"] != "rejected", o["id"], o.get("msg") or o["status"]

    def trade_result(s, tid):
        r = db_rows("SELECT result FROM trades WHERE id=?", (tid,))
        return r[0][0] if r and r[0][0] in ("win", "loss", "tie") else None

    def payout_ref(s):
        return PAYOUT_REF[0]

    def button(s, t, d):
        return B(t, d)

    def set_user_ai(s, uid, on):
        acc = get_acc(uid)
        if acc is None:
            return False, "حساب غير موجود"
        if on and not (acc.authed() or SIM):
            return False, "اربط حساب بوكت أول"
        if on and acc.real_block():
            return False, "حسابك المربوط حقيقي — وافق على التداول بالحقيقي أول (/real)"
        ok, msg = acc.set("AI_TRADE", bool(on))
        return ok, ("✅ تنفيذ صفقات الذكاء مفعّل (%s، بعد فحص المخاطر وحدودك)" % acc_mode_ar(acc) if on else "⏹ تنفيذ صفقات الذكاء مطفي") if ok else msg

    def toggle_ai(s, key):
        if key not in ("AI_ENABLED", "AI_ONLINE", "AI_LLM", "AI_EVOLVE", "AI_CODE_EVOLVE"):
            return False, "إعداد غير معروف"
        apply_setting(key, not globals()[key])
        save_settings()
        ai_apply()
        return True, "%s: %s" % (SETTINGS[key][3], "✓" if globals()[key] else "✗")

    def restart(s):
        """إعادة تشغيل لتطبيق تعديل كود — تشتغل بس لو البوت شغّال تحت الحارس (guardian.py)."""
        if os.environ.get("ZINTCHI_GUARDIAN") != "1":
            return False, "البوت مو شغّال تحت الحارس — قفله وشغّله من START.bat عشان يطبّق التحديث"
        RESTART_REQ[0] = True
        return True, "🔄 يعيد التشغيل خلال ثواني…"

    def await_text(s, uid, what):
        acc = get_acc(uid)
        if acc is not None:
            acc.ui["await"] = what


def ai_apply():
    c = AI[0]
    if c is None:
        return
    c.enabled, c.online, c.evo_enabled, c.code_evo = AI_ENABLED, AI_ONLINE, AI_EVOLVE, AI_CODE_EVOLVE
    c.research.online = AI_ONLINE
    c.router.enabled = AI_LLM
    c.router.t_probe = 0


def qwen_setup_loop(c):
    """Qwen 3.5: لو Ollama موجود وما فيه النموذج ← ينزّله بالخلفية. ولو Ollama لسا يتثبّت (أول تشغيل) يعيد المحاولة كل 5 دقايق."""
    while AI[0] is c:
        try:
            if AI_LLM and c.router.auto_pull()["state"] in ("done", "pulling"):
                if c.router.pull["state"] == "done":
                    return
        except Exception:
            pass
        for _ in range(300):
            if AI[0] is not c:
                return
            time.sleep(1)


def ai_start(start_threads=True):
    """يشغّل نظام الذكاء (لو فشل لأي سبب، البوت الأساسي يكمل عادي ويظهر الخطأ)."""
    try:
        import zintchi_ai
        c = zintchi_ai.Core(host=AIHost(), path=AI_DB, online=AI_ONLINE and not SMOKE, llm=AI_LLM and not SMOKE, inbox="inbox", backup_dir="ai_backups",
                            evo=AI_EVOLVE and not SMOKE, enabled=AI_ENABLED, code_evo=AI_CODE_EVOLVE and not SMOKE,
                            code_root=os.path.dirname(os.path.abspath(__file__)))
        AI[0] = c
        if start_threads and SMOKE:
            c.start()
        elif start_threads:
            c.start()
            threading.Thread(target=qwen_setup_loop, args=(c,), name="qwen-setup", daemon=True).start()
        return c
    except Exception as e:
        import traceback
        traceback.print_exc()
        STATE["error"] = "نظام الذكاء ما اشتغل: %s" % e
        return None


def ai_view():
    c = AI[0]
    if c is None:
        return None
    try:
        d = c.dashboard()
    except Exception as e:
        return {"err": str(e)}
    st = d["strategies"]
    return {"enabled": d["enabled"], "agents": d["agents"], "active": d["active"], "trial": d["trial"], "specialists": d["specialists"],
            "queued": d["queued"], "done_24h": d["done_24h"], "failed_24h": d["failed_24h"], "knowledge": d["knowledge"]["total"],
            "skills": d["skills"]["approved"], "strategies": d["n_strat"], "promising": st.get("promising", 0), "validated": st.get("validated", 0),
            "forward": st.get("forward", 0), "live": st.get("live", 0), "experiments": d["experiments"], "hypotheses": d["hypotheses"],
            "live_paper": d["live_paper"], "live_exec": d["live_exec"], "data": d["data"], "model": [m["name"] for m in d["model"]["models"]],
            "ram_free": d["res"]["ram_free"], "gpu": d["res"].get("gpu"), "last_learn": d["last_learn"], "last_evolution": d["last_evolution"],
            "log": [[i, hms(ts), k, a, m[:140]] for i, ts, k, a, ref, m in c.st.activity(8)]}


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


def running_instance(port=None):
    """لو البوت شغّال أصلاً (ضغطت الملف مرتين) ← رقم المنفذ حقه، عشان نفتح صفحته بدل ما نشغّل نسخة ثانية."""
    for p in ([port] if port else (PORT, PORT + 1, PORT + 2, PORT + 3)):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/ping" % p, timeout=0.6) as r:
                if b"zintchi" in r.read(200):
                    return p
        except Exception:
            continue
    return None


def start_tg():
    global TGBOT
    TGBOT = TGBot(TG_TOKEN) if TG_TOKEN else None
    return TGBOT


def main():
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
    if "--po-check" in sys.argv:
        load_settings()
        ss = PO_SSID
        try:
            users_load(start=False)
            ss = ss or next((a.ssid for a in sorted(ACCOUNTS.values(), key=lambda a: a.role != "admin") if a.ssid), "")
        except Exception:
            pass
        rep = po_check(ss or None)
        print(rep)
        try:
            open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "po_check.txt"), "w", encoding="utf-8").write(rep)
        except OSError:
            pass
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
    old = running_instance(PORT if "--port" in sys.argv else None)
    if old:                      # البوت شغّال من قبل ← نفتح صفحته بس (ما نشغّل نسخة ثانية تتعارض معه)
        print("البوت شغّال أصلاً — فتحت صفحته: http://localhost:%d" % old)
        if "--no-browser" not in sys.argv:
            webbrowser.open("http://localhost:%d" % old)
        return
    t_start = time.time()
    users_load()
    port = serve()
    url = "http://localhost:%d" % port
    if "--no-browser" not in sys.argv:          # الصفحة أول شي — والباقي يحمّل وراها
        threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    print(brand("✅ Zintchi Pocket %s جاهز خلال %.1f ثانية — الصفحة: %s %s" % (VERSION, time.time() - t_start, url, "(محاكاة)" if SIM else "")) + (" · المنصة: Expert Option" if PLATFORM[0] == "expert" else ""))
    print("الحسابات: %d · تيليجرام: %s" % (len(ACCOUNTS), "شغّال" if TG_TOKEN else "غير مربوط (من الصفحة ← الإعدادات)"))
    start_tg()
    threading.Thread(target=loop, daemon=True).start()
    threading.Thread(target=tunnel_loop, args=(port,), daemon=True).start()
    if AI_ENABLED and "--no-ai" not in sys.argv:
        def _ai_bg():
            c = ai_start()
            print("🧠 نظام الذكاء: %s" % ("شغّال — %d وكيل" % len(c.agents) if c else "ما اشتغل (شوف الخطأ فوق) — البوت يكمل بدونه"))
        threading.Thread(target=_ai_bg, name="ai-boot", daemon=True).start()
    notify_admins("🚀 <b>Zintchi Pocket %s اشتغل</b>\nاكتب /start للقائمة · التطبيق يجهز خلال ثواني (زر 📱 التطبيق)." % VERSION)
    try:
        while not RESTART_REQ[0]:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        print("يحفظ التعلّم…")
        brain_save()
        if AI[0] is not None:
            AI[0].stop(5)
        p = TUN.get("proc")
        if p is not None:
            try:
                p.terminate()
            except Exception:
                pass
    if RESTART_REQ[0]:
        print("إعادة تشغيل لتطبيق التحديث…")
        sys.exit(3)          # الحارس (guardian.py) يشغّله من جديد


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


def _fake_eo_server(got, ev):
    """سيرفر وهمي بنفس بروتوكول Expert Option (JSON على WebSocket — نص، أو ثنائي مُرمّز للنسخ القديمة)."""
    import socketserver

    def ws_send(sock, data, op):
        b = data.encode() if isinstance(data, str) else data
        hdr = bytes([0x80 | op]) + (bytes([len(b)]) if len(b) < 126 else bytes([126]) + struct.pack(">H", len(b)) if len(b) < 65536 else bytes([127]) + struct.pack(">Q", len(b)))
        sock.sendall(hdr + b)

    ASSETS = [{"id": 245, "symbol": "EURUSD", "name": "EUR/USD OTC", "is_otc": 1, "profit": 86, "is_active": 1, "expiration_step": 5},
              {"id": 142, "symbol": "EURUSD", "name": "EUR/USD", "profit": 0.79, "is_active": 1},
              {"id": 250, "symbol": "GBPUSD_OTC", "name": "GBP/USD (OTC)", "rates": [{"profit": 88}], "is_active": 1},
              {"id": 160, "symbol": "BTCUSD", "name": "Bitcoin", "profit": 70, "is_active": 0}]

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
            rest = b""
            ctx = {"demo": 1, "bin": False}

            def rd(n):
                nonlocal rest
                while len(rest) < n:
                    c = sk.recv(65536)
                    if not c:
                        raise ConnectionError()
                    rest += c
                o, rest = rest[:n], rest[n:]
                return o

            def out(action, message, ns=None):
                t = json.dumps({"action": action, "message": message, "ns": ns})
                if ctx["bin"]:
                    ws_send(sk, urllib.parse.quote(t).encode(), 2)
                else:
                    ws_send(sk, t, 1)

            def one(m):
                a, ns, msg = m.get("action"), m.get("ns"), m.get("message") or {}
                tok = m.get("token") or ""
                if a not in ("ping",) and "badtok" in tok:
                    out("error", {"reason": "Token is invalid"}, ns)
                    return
                if a == "setContext":
                    ctx["demo"] = msg.get("is_demo")
                    got.append(("ctx", msg.get("is_demo")))
                elif a == "multipleAction":
                    for x in msg.get("actions") or []:
                        one(x)
                elif a == "profile":
                    out("profile", {"profile": {"id": 77, "demo_balance": 10000, "real_balance": 55.5, "currency": "USD"}}, ns)
                elif a == "assets":
                    out("assets", {"assets": ASSETS}, ns)
                elif a == "subscribeCandles":
                    got.append(("sub", [x["id"] for x in msg["assets"]]))
                    for x in msg["assets"]:
                        for k in range(3):
                            now = time.time()
                            out("candles", {"assetId": x["id"], "candles": [{"tf": 5, "t": int(now) // 5 * 5, "v": [1.08, 1.081, 1.079, 1.0805 + 0.0001 * k]},
                                                                           {"tf": 0, "t": now, "v": 1.0805 + 0.0001 * k}]})
                elif a == "assetHistoryCandles":
                    (t0, t1), = msg["periods"]
                    tf = msg["timeframes"][0]
                    rows = [[1.08, 1.0802, 1.0799, 1.0801] for _ in range(int((t1 - t0) // tf))]
                    out("assetHistoryCandles", {"assetId": msg["assetid"], "candles": [{"tf": tf, "periods": [[t0, rows]]}]}, ns)
                elif a == "buyOption":
                    got.append(("order", msg))
                    if msg["amount"] == 13:
                        out("error", {"reason": "ERROR_AMOUNT_LOW"}, ns)
                    elif msg["amount"] == 12 and "expiration_time" in msg:
                        out("error", {"reason": "ERROR_EXPIRATION_INVALID"}, ns)
                    else:
                        tid = 900000 + len(got)
                        ex = msg.get("expiration_time") or msg["strike_time"] + msg.get("expiration_shift", 60)
                        out("buySuccessful", {"trade": {"id": tid, "asset_id": msg["assetid"], "amount": msg["amount"], "type": msg["type"],
                                                        "strike_rate": 1.08, "exp_time": ex, "is_demo": msg["is_demo"]}}, ns)
                        out("optionFinished", {"trades": [{"id": tid, "status": "win" if msg["type"] == "call" else "loss",
                                                           "win_amount": round(msg["amount"] * 1.86, 2), "close_rate": 1.081}]})
            try:
                while True:
                    h = rd(2)
                    op, ln = h[0] & 0x0F, h[1] & 0x7F
                    if ln == 126:
                        ln = struct.unpack(">H", rd(2))[0]
                    elif ln == 127:
                        ln = struct.unpack(">Q", rd(8))[0]
                    mk = rd(4)
                    d = bytes(b ^ mk[i % 4] for i, b in enumerate(rd(ln)))
                    if op == 8:
                        return
                    if op == 1 and ev.get("binonly"):
                        continue
                    ctx["bin"] = op == 2
                    t = d.decode()
                    if t[:1] == "%":
                        t = urllib.parse.unquote(t)
                    got.append(("in", t))
                    try:
                        one(json.loads(t))
                    except ValueError:
                        pass
            except Exception:
                return

    srv_ = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
    srv_.daemon_threads = True
    threading.Thread(target=srv_.serve_forever, daemon=True).start()
    return srv_, "ws://127.0.0.1:%d/" % srv_.server_address[1]


def _test_expert(check, tmp):
    """🟦 Expert Option: نفس البوت، طبقة الاتصال بس."""
    old_plat = PLATFORM[0]
    PLATFORM[0] = "expert"
    old_urls = EO_URLS[:]
    TOK = "0123456789abcdef0123456789abcdef"
    got, ev = [], {}
    srv_, url = _fake_eo_server(got, ev)
    try:
        a = eo_auth(TOK)
        check(a == {"token": TOK, "is_demo": 1}, "Expert: التوكن بس = تجريبي")
        check(eo_auth(TOK + " real")["is_demo"] == 0 and eo_auth(TOK + " حقيقي")["is_demo"] == 0, "Expert: كلمة real/حقيقي = الحساب الحقيقي")
        check(eo_auth('{"action":"setContext","message":{"is_demo":0},"token":"%s","ns":1}' % TOK) == {"token": TOK, "is_demo": 0},
              "Expert: يقرأ رسالة الموقع نفسها (التوكن ونوع الحساب)")
        check(eo_auth(urllib.parse.quote('{"action":"profile","token":"%s"}' % TOK))["token"] == TOK, "Expert: الرسائل المُرمّزة")
        check(eo_auth(eo_ssid(TOK, False))["is_demo"] == 0, "Expert: الحفظ والقراءة")
        for bad in ("", "hello world", '{"x":1}', "abc"):
            try:
                eo_auth(bad)
                check(False, "Expert: نص بدون توكن ← رفض")
            except ValueError:
                pass
        check(TOK not in redact('{"token":"%s"}' % TOK) and TOK not in redact("tok " + TOK), "Expert: التوكن ما يظهر بالسجلات")
        check(eo_url_ok("wss://fr24g1eu.expertoption.com/") and not eo_url_ok("wss://evil.com/") and not eo_url_ok("ws://fr24g1eu.expertoption.com/"),
              "Expert: التوكن ينرسل لسيرفرات المنصة الرسمية بس")
        check(brand("افتح pocketoption.com ← Pocket Option ← بوكت") == "افتح expertoption.com ← Expert Option ← إكسبرت", "Expert: النصوص باسم المنصة")
        check(isinstance(make_feed(TOK, connect=False), EOFeed), "Expert: البوت يختار اتصال Expert Option")

        # الاتصال الكامل بسيرفر وهمي بنفس البروتوكول
        f = EOFeed(TOK, urls=[url], wait=5, pref={}, on_pref=lambda: None)
        check(f.authed and f.balance == 10000 and ("ctx", 1) in got and ("origin", EO_ORIGIN) in got, "Expert: دخل الحساب التجريبي (setContext) والرصيد وصل")
        check(f.catalog.get("EURUSD_otc", {}).get("pay") == 0.86 and f.catalog["EURUSD"]["pay"] == 0.79 and f.catalog["GBPUSD_otc"]["pay"] == 0.88
              and f.catalog["BTCUSD"]["open"] is False and f.ids["EURUSD_otc"] == 245, "Expert: الأسواق والعائد (OTC وعادي) بنفس أسماء البوت")
        for _ in range(60):
            if f.fresh("EURUSD_otc", 30) and f.ser("EURUSD_otc").hist:
                break
            time.sleep(0.1)
        check(f.watch[:2] == ["GBPUSD_otc", "EURUSD_otc"] and any(k == "sub" and 245 in v for k, v in got), "Expert: يراقب الأعلى عائدًا ويشترك بأسعارها")
        check(f.fresh("EURUSD_otc", 30), "Expert: الأسعار اللحظية توصل")
        check(len(f.ser("EURUSD_otc").hist) > 1000, "Expert: تاريخ الشموع وصل")
        o = f.buy("EURUSD_otc", "BUY", 10, 60)
        for _ in range(50):
            if o.get("closed"):
                break
            time.sleep(0.1)
        om = [m for k, m in got if k == "order"][-1]
        check(om["type"] == "call" and om["assetid"] == 245 and om["is_demo"] == 1 and om["expiration_time"] - om["strike_time"] in range(60, 66),
              "Expert: أمر الشراء (call، السوق، تجريبي، المدة)")
        check(o["status"] == "accepted" and o["open_price"] == 1.08 and o.get("closed") and abs(o["profit"] - 8.6) < 0.01 and o["close_price"] == 1.081,
              "Expert: الصفقة انقبلت والنتيجة وصلت (ربح %.2f)" % (o.get("profit") or 0))
        o2 = f.buy("EURUSD_otc", "SELL", 10, 30)
        for _ in range(50):
            if o2.get("closed"):
                break
            time.sleep(0.1)
        check(o2.get("closed") and o2["profit"] == -10, "Expert: البيع والخسارة")
        o3 = f.buy("EURUSD_otc", "BUY", 13, 60)
        for _ in range(30):
            if o3["status"] != "sent":
                break
            time.sleep(0.1)
        o4 = f.buy("EURUSD_otc", "BUY", 12, 60)
        for _ in range(30):
            if o4["status"] == "accepted":
                break
            time.sleep(0.1)
        check(o3["status"] == "rejected" and "AMOUNT" in o3["msg"], "Expert: رفض المنصة يوصل")
        check(o4["status"] == "accepted" and "expiration_shift" in [m for k, m in got if k == "order"][-1], "Expert: لو رفضت صيغة الانتهاء يجرب الصيغة الثانية بنفسه")
        check(f.buy("NOPE_otc", "BUY", 5, 60)["status"] == "rejected", "Expert: سوق مو موجود ← ما يرسل")
        n_deep = f.fetch_deep("EURUSD_otc", hours=0.5)
        check(n_deep > 1000, "Expert: يجيب تاريخ أقدم للأرشيف (%d)" % n_deep)
        f.close()

        fr = EOFeed(TOK + " real", urls=[url], wait=5, pref={}, on_pref=lambda: None)
        check(fr.authed and fr.real_seen and fr.balance == 55.5 and ("ctx", 0) in got, "Expert: الحساب الحقيقي (setContext=0) ورصيده")
        fr.close()
        fb = EOFeed("badtok" + "0" * 26, urls=[url], wait=3, pref={}, on_pref=lambda: None)
        check(not fb.authed and fb.unauth and "رفضت" in fb.err, "Expert: توكن مرفوض ← يقول بوضوح")
        fb.close()
        ev["binonly"] = True
        pref = {}
        fx = EOFeed(TOK, urls=[url], wait=2, pref=pref, on_pref=lambda: None)
        check(fx.authed and fx.binmode and pref.get("v") == 1, "Expert: لو السيرفر يبي الصيغة الثنائية القديمة يتحول لها بنفسه ويتذكرها")
        fx.close()
        ev.pop("binonly")

        if find_browser():     # 📧 الدخول بالإيميل: متصفح حقيقي ← صفحة دخول ← التطبيق يتصل بالسيرفر الوهمي ← البوت يلتقط التوكن
            import http.server as _hs
            _tb = "fedcba9876543210fedcba9876543210"
            _app = ("<html><body>app<script>var w=new WebSocket(%s);w.onopen=function(){"
                    "w.send(JSON.stringify({action:'setContext',message:{is_demo:1},token:'%s',ns:1}));"
                    "w.send(JSON.stringify({action:'profile',token:'%s',ns:2}));};</script></body></html>") % (json.dumps(url), _tb, _tb)
            _login = ("<html><body><form id=f><input name=email type=email><input name=password type=password><button type=submit>go</button></form>"
                      "<script>document.getElementById('f').onsubmit=function(ev){ev.preventDefault();"
                      "location.href=(this.email.value=='me@x.com'&&this.password.value=='pw#1')?'/app/':'/login/?bad=1';};</script></body></html>")

            class _HH(_hs.BaseHTTPRequestHandler):
                def do_GET(self):
                    b_ = (_app if self.path.startswith("/app") else _login).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    self.wfile.write(b_)

                def log_message(self, *a_):
                    pass
            _hsrv = _hs.ThreadingHTTPServer(("127.0.0.1", 0), _HH)
            threading.Thread(target=_hsrv.serve_forever, daemon=True).start()
            _base = "http://127.0.0.1:%d" % _hsrv.server_address[1]
            _prof0 = globals()["po_profile_dir"]
            _tmpd = os.path.join(tmp, "eo_browser")
            globals()["po_profile_dir"] = lambda key="": os.path.join(_tmpd, "u_" + key) if key else _tmpd
            try:
                _r = po_browser_login("real", "me@x.com", "pw#1", timeout=40, start_url=_base + "/login/", site="127.0.0.1", hidden=True, profile="55")
                check(_r["ok"] and eo_auth(_r["ssid"]) == {"token": _tb, "is_demo": 0},
                      "Expert 📧: متصفح حقيقي عبّى البريد وكلمة السر والبوت التقط التوكن (للحساب الحقيقي المطلوب)")
                _r2 = po_browser_login("demo", "me@x.com", "wrong", timeout=40, start_url=_base + "/login/", site="127.0.0.1", hidden=True)
                check(not _r2["ok"], "Expert 📧: كلمة سر غلط ← يقول ما قبل الدخول (ما يعلق)")
            finally:
                globals()["po_profile_dir"] = _prof0
                _hsrv.shutdown()

        # الربط بالحساب كامل (نفس مسار تيليجرام والصفحة)
        EO_URLS[:] = [url]
        acc = Account("eo1", "tester", "admin")
        ACCOUNTS[acc.uid] = acc
        r = link_account(acc, TOK, wait=20)
        check(r["ok"] and "التجريبي" in r["msg"] and acc.feed is not None and isinstance(acc.feed, EOFeed), "Expert: ربط الحساب من البوت يدخل ويتصل")
        acc.dead = True
        time.sleep(0.6)
        ACCOUNTS.pop(acc.uid, None)
        txt = po_check(TOK)
        check("✅ التوكن مقروء" in txt and "الدخول نجح" in txt, "Expert: فحص الاتصال")
    finally:
        EO_URLS[:] = old_urls
        PLATFORM[0] = old_plat
        srv_.shutdown()


def _mk(cs):
    return [[i * 15] + list(c) for i, c in enumerate(cs)]


def _test_multi(check, an12, br):
    import http.client
    global TGBOT, TG_TOKEN
    # الاستنتاج: قضية الشراء/البيع + المستوى اللي يلغي الفكرة
    pr12, _b = br.predict(an12, 0.9)
    Lc = {"an": dict(an12, price=1.0, levels={"sup": 0.99, "res": 1.01, "atr": 0.001}), "pred": pr12, "best": 60, "judge": {"ok": True}}
    c = conclude(Lc)
    check(c["summary"] and c["dir"] in ("BUY", "SELL") and isinstance(c["bull"], list) and ("الدعم" in c["invalid"] or "المقاومة" in c["invalid"]),
          "الاستنتاج: قضيتين + مستوى الإلغاء")
    check(CF_RE.search("INF |  https://abc-def-12.trycloudflare.com  |").group(0) == "https://abc-def-12.trycloudflare.com"
          and not CF_RE.search("https://api.trycloudflare.com/tunnel"), "يلقط رابط التطبيق العام")
    ACCOUNTS.clear()
    tok = "123456:" + "A" * 35
    old_tok, old_adm = TG_TOKEN, TG_ADMINS[:]
    TG_TOKEN = tok
    TG_ADMINS[:] = ["111"]
    calls = []
    try:
        db_exec("DELETE FROM users")
        users_load(start=False)
        check(get_acc("111") is not None and get_acc("111").role == "admin" and "local" not in ACCOUNTS, "المسؤول من الإعدادات")
        bot = TGBot(tok, start=False)
        bot.api = lambda m, p=None, timeout=35: (calls.append((m, p or {})), {"ok": True, "result": {}})[1]
        TGBOT = bot

        def upd(uid, text, mid=1):
            return {"update_id": 1, "message": {"message_id": mid, "chat": {"id": int(uid), "type": "private"},
                                                "from": {"id": int(uid), "first_name": "صديق"}, "text": text}}

        def cbq(uid, data, mid=5):
            return {"update_id": 2, "callback_query": {"id": "q", "from": {"id": int(uid)}, "data": data, "message": {"message_id": mid}}}
        sent = lambda: [p for m, p in calls if m == "sendMessage"]
        bot.handle(upd("222", "/start"))
        a2 = get_acc("222")
        check(a2 is not None and a2.role == "pending" and "صديق" in a2.name, "شخص جديد = ينتظر موافقة المسؤول")
        check(any(p["chat_id"] == "111" and "ap:222" in json.dumps(p["reply_markup"]) for p in sent()), "المسؤول يوصله الطلب بزر موافقة")
        calls.clear()
        bot.handle(cbq("222", "auto"))
        check(not a2.get("AUTO") and any(m == "answerCallbackQuery" for m, _ in calls), "قبل الموافقة ما يقدر يتحكم بشي")
        bot.handle(cbq("111", "ap:222"))
        check(a2.role == "user" and any(p["chat_id"] == "222" and "الموافقة" in p["text"] for p in sent()), "الموافقة وإشعار الصديق")
        calls.clear()
        bot.handle(upd("222", "/start"))
        check(any(p["chat_id"] == "222" and "auto" in json.dumps(p["reply_markup"]) for p in sent()), "القائمة الرئيسية بالأزرار")
        bot.handle(cbq("222", "auto"))
        check(not a2.get("AUTO") and a2.ui.get("await") == "ssid", "التلقائي يطلب ربط الحساب أول")
        calls.clear()
        bot.handle(upd("222", "not a valid token !!", 9))
        check(any(m == "deleteMessage" and p["message_id"] == 9 for m, p in calls) and any("❌" in p["text"] for p in sent()),
              "يحذف رسالة التوكن (خصوصية) ويرد بالنتيجة")

        class St(BaseFeed):
            def __init__(s):
                BaseFeed.__init__(s)
                s.authed, s.balance = True, 777.0
        a2.feed = St()
        calls.clear()
        bot.handle(cbq("222", "auto", 5))
        check(a2.get("AUTO") is True and not get_acc("111").get("AUTO"), "كل حساب له تداول تلقائي خاص")
        check(any(m == "editMessageText" and p["message_id"] == 5 and "777" in p["text"] for m, p in calls), "الشاشة تتحدّث بنفس الرسالة")
        bot.handle(cbq("222", "cfg:AMOUNT:+"))
        check(a2.get("AMOUNT") > AMOUNT and get_acc("111").get("AMOUNT") == AMOUNT, "مبلغ خاص لكل حساب")
        check(not a2.set("MIN_CONF", MIN_CONF - 0.02)[0] and a2.set("MIN_CONF", MIN_CONF + 0.03)[0] and a2.get("MIN_CONF") > MIN_CONF,
              "الحساب يشدّد الثقة بس، ما ينزلها")
        _ua = Account("unl", "x", "user")
        _ua.open.update({i: {} for i in range(30)}) if isinstance(_ua.open, dict) else _ua.open.extend([{}] * 30)
        _ua.hour.extend([time.time()] * 200)
        check(MAX_OPEN == 0 and DAILY_STOP_LOSS == 0 and risk_block(_ua, time.time()) is None and lim_txt(0) == "∞ بدون حد"
              and _ua.set("MAX_OPEN", 25)[0] and _ua.set("DAILY_STOP_LOSS", 500)[0] and _ua.set("AMOUNT", 20000)[0]
              and risk_block(_ua, time.time()) is not None and _ua.set("MAX_OPEN", 0)[0],
              "بدون حد (الأساس): 30 مفتوحة و200 بالساعة ما يمنع — وتقدر تحط أي حد (25 مفتوحة، خسارة 500$، مبلغ 20000$)")
        _sf0, _am0 = SETTINGS_FILE, AMOUNT
        _tf = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".test_settings_mig.json")
        try:
            json.dump({"ver": 40, "settings": {"MAX_OPEN": 1, "DAILY_STOP_LOSS": 50, "AMOUNT": 7}}, open(_tf, "w"))
            globals()["SETTINGS_FILE"] = _tf
            load_settings()
            _m1 = (MAX_OPEN, DAILY_STOP_LOSS, AMOUNT, LIMITS_MIGRATE[0])
            LIMITS_MIGRATE[0] = False
            apply_setting("MAX_OPEN", 3)
            save_settings()
            load_settings()
            _m2 = MAX_OPEN
        finally:
            globals()["SETTINGS_FILE"] = _sf0
            apply_setting("MAX_OPEN", 0)
            apply_setting("AMOUNT", _am0)
            LIMITS_MIGRATE[0] = False
            if os.path.exists(_tf):
                os.remove(_tf)
        check(_m1 == (0, 0, 7, True) and _m2 == 3, "التحديث: الحدود القديمة تصير «بدون حد» مرة وحدة، وبعدها اللي تختاره ينحفظ")
        calls.clear()
        for d_ in ("home", "mk", "tr", "jr", "ln", "set", "rep", "users", "link", "an:EURUSD_otc", "bt:EURUSD_otc:B:60"):
            bot.handle(cbq("111", d_))
        check(len([1 for m, _ in calls if m == "editMessageText"]) == 11 and not bot.err, "كل شاشات البوت تشتغل")
        bot.handle(cbq("222", "users"))
        check("المستخدمين" not in json.dumps(calls[-1][1], ensure_ascii=False), "شاشة المستخدمين للمسؤول بس")
        _st = api_state(own_acc(get_acc("222")), True, True)
        _u222 = next(u for u in _st["users"] if u["uid"] == "222")
        check(_st["me"]["uid"] == own_acc(None).uid and own_acc(get_acc("222")).role == "admin" and "today" not in _u222 and "balance" not in _u222
              and "settings" not in _u222 and _u222.get("private"), "🔒 الخصوصية: صفحتك ما تفتح حساب صديقك ولا تشوف صفقاته وأرباحه")
        calls.clear()
        bot.handle(cbq("111", "users"))
        _ut = json.dumps(calls[-1][1], ensure_ascii=False)
        check("خاصة فيه" in _ut, "🔒 شاشة المستخدمين بتيليجرام: حساب الصديق بالاسم والحالة بس")
        _rs = handle_set({"set": {"AMOUNT": 7}}, own_acc(get_acc("222")), True, True)
        check(_rs["ok"] and get_acc("222").get("AMOUNT") != 7, "🔒 أوامر صفحتك ما تغيّر إعدادات حساب صديقك")
        calls.clear()
        bot.handle(cbq("222", "pe:demo"))
        _fe, _seen2 = globals()["acc_auto_login"], []
        globals()["acc_auto_login"] = lambda *a, **k: _seen2.append((a, k))
        try:
            bot.handle({"update_id": 31, "message": {"message_id": 41, "chat": {"id": 222, "type": "private"}, "from": {"id": 222}, "text": "f@x.com"}})
            bot.handle({"update_id": 32, "message": {"message_id": 42, "chat": {"id": 222, "type": "private"}, "from": {"id": 222}, "text": "secret#pw"}})
            time.sleep(0.3)
        finally:
            globals()["acc_auto_login"] = _fe
        _dels = [p_["message_id"] for m, p_ in calls if m == "deleteMessage"]
        check(_seen2 and _seen2[0][0][1:] == ("demo", "f@x.com", "secret#pw") and _seen2[0][1].get("hidden") and 41 in _dels and 42 in _dels
              and "pe_email" not in get_acc("222").ui and not any("secret#pw" in json.dumps(p_, ensure_ascii=False) for m, p_ in calls if m != "deleteMessage"),
              "📱 صديق بتيليجرام: بريد ← كلمة سر ← دخول بالخلفية، ورسائله تنحذف وكلمة السر ما تنعاد بأي رسالة")
        _pc = globals()["po_check"]
        globals()["po_check"] = lambda ssid=None, wait=12: "✅ فحص وهمي للاختبار"
        try:
            calls.clear()
            bot.sync, _sync0 = True, bot.sync
            bot.handle(cbq("111", "pochk"))
            for _ in range(30):
                if any("فحص وهمي" in p_.get("text", "") for m, p_ in calls if m == "sendMessage"):
                    break
                time.sleep(0.1)
            check(any("فحص الاتصال" in p_.get("text", "") and "فحص وهمي" in p_.get("text", "") for m, p_ in calls if m == "sendMessage"),
                  "زر «فحص الاتصال» بتيليجرام يرسل التقرير")
            check(handle_set({"pocheck": 1}, get_acc("111"), True, True)["msg"] == "✅ فحص وهمي للاختبار", "فحص الاتصال من الصفحة")
            _fb, _al, _seen = globals()["find_browser"], globals()["acc_auto_login"], []
            globals()["find_browser"] = lambda: "/x/msedge"
            globals()["acc_auto_login"] = lambda a, mode=None, email="", password="", headless=False, notify=None, **k: _seen.append((a.uid, mode, email, password, k.get("hidden")))
            try:
                _rr = handle_set({"pologin": {"mode": "real", "email": "e@x.com", "password": "p"}}, get_acc("111"), True, True)
                _ru = handle_set({"pologin": {"mode": "demo"}}, get_acc("222"), False, False)
                bot.handle(cbq("111", "pl:demo"))
                time.sleep(0.3)
                _rf = handle_set({"pologin": {"mode": "demo", "email": "f@x.com", "password": "q"}}, get_acc("222"), False, False)
                time.sleep(0.2)
                check(_rr["ok"] and not _ru["ok"] and _rf["ok"] and ("111", "real", "e@x.com", "p", False) in _seen
                      and ("111", "demo", "", "", None) in _seen and ("222", "demo", "f@x.com", "q", True) in _seen,
                      "زر «دخول تلقائي»: المسؤول بنافذة، والصديق من التطبيق بالإيميل بالخلفية (بدون نافذة على جهازك)")
            finally:
                globals()["find_browser"], globals()["acc_auto_login"] = _fb, _al
            bot.sync = _sync0
        finally:
            globals()["po_check"] = _pc

        # التطبيق: توقيع تيليجرام
        def mk_init(uid, t_, age=0, tamper=False):
            d = {"auth_date": str(int(time.time()) - age), "query_id": "AAH1", "user": json.dumps({"id": int(uid), "first_name": "x"})}
            dcs = "\n".join("%s=%s" % (k, d[k]) for k in sorted(d))
            sec = hmac.new(b"WebAppData", t_.encode(), hashlib.sha256).digest()
            d["hash"] = hmac.new(sec, dcs.encode(), hashlib.sha256).hexdigest()
            if tamper:
                d["user"] = json.dumps({"id": 111, "first_name": "x"})
            return urllib.parse.urlencode(d)
        check(init_data_user(mk_init("222", tok), tok) == "222", "التطبيق: يتعرّف على صاحب الحساب من توقيع تيليجرام")
        check(init_data_user(mk_init("222", tok, tamper=True), tok) is None and init_data_user(mk_init("222", tok, age=90000), tok) is None
              and init_data_user(mk_init("222", "999:" + "B" * 35), tok) is None and init_data_user("hash=x", tok) is None,
              "التطبيق: يرفض المزوّر والقديم")
        hs = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        hs.daemon_threads = True
        threading.Thread(target=hs.serve_forever, daemon=True).start()

        def req(path, hd, body=None):
            cn = http.client.HTTPConnection("127.0.0.1", hs.server_address[1], timeout=10)
            h_ = {"Host": "localhost"}
            h_.update(hd)
            cn.request("POST" if body is not None else "GET", path, body=json.dumps(body) if body is not None else None, headers=h_)
            r = cn.getresponse()
            b = r.read().decode("utf-8")
            cn.close()
            return r.status, b
        try:
            check(req("/api?u=222", {"X-Token": API_TOKEN})[0] == 200, "الصفحة المحلية")
            check(req("/api", {"X-Token": API_TOKEN, "Cf-Connecting-Ip": "1.2.3.4"})[0] == 403 and
                  req("/api", {"X-Token": API_TOKEN, "Host": "evil.example"})[0] == 403 and req("/", {"Cf-Ray": "x"})[0] == 403,
                  "من برا (الرابط العام) ما يوصل للصفحة المحلية")
            stt, body = req("/app", {"Cf-Ray": "x", "Host": "abc.trycloudflare.com"})
            check(stt == 200 and "telegram-web-app.js" in body and API_TOKEN not in body, "التطبيق يفتح من الرابط العام بدون أسرار")
            stt, body = req("/tapi", {"X-Init-Data": mk_init("222", tok), "Cf-Ray": "x"})
            jj = json.loads(body)
            check(stt == 200 and jj["me"]["uid"] == "222" and not jj["full"] and "users" not in jj, "التطبيق: كل واحد يشوف حسابه بس")
            check(req("/tapi", {"X-Init-Data": mk_init("222", tok, tamper=True)})[0] == 403, "التطبيق: توقيع مزوّر = ممنوع")
            stt, body = req("/tset", {"X-Init-Data": mk_init("222", tok), "Cf-Ray": "x"}, {"set": {"AMOUNT": 20}})
            check(json.loads(body)["ok"] and a2.get("AMOUNT") == 20, "التطبيق يغيّر إعدادات صاحبه")
            stt, body = req("/tset", {"X-Init-Data": mk_init("222", tok)}, {"set": {"WATCH_N": 3}})
            stt2, body2 = req("/tset", {"X-Init-Data": mk_init("222", tok)}, {"user": {"uid": "111", "act": "block"}})
            check(not json.loads(body)["ok"] and not json.loads(body2)["ok"] and get_acc("111").role == "admin", "المستخدم العادي ما يغيّر العام ولا الحسابات")
            check(req("/set", {"X-Token": API_TOKEN, "Cf-Ray": "x"}, {"set": {"AMOUNT": 3}})[0] == 403, "أوامر الصفحة المحلية ممنوعة من برا")
            stt, body = req("/tapi", {"X-Init-Data": mk_init("111", tok)})
            check(stt == 200 and json.loads(body)["full"] and len(json.loads(body)["users"]) == 2, "المسؤول يشوف المستخدمين بالتطبيق")
        finally:
            hs.shutdown()
        bot.handle(cbq("111", "bl:222"))
        check(a2.role == "blocked" and not a2.get("AUTO"), "إيقاف مستخدم يوقف تداوله")
        ACCOUNTS.clear()
        users_load(start=False)
        b2 = get_acc("222")
        check(b2 is not None and b2.role == "blocked" and b2.cfg.get("AMOUNT") == 20, "الحسابات وإعداداتها تنحفظ")
    finally:
        for a in accounts():
            a.dead = True
        ACCOUNTS.clear()
        TGBOT = None
        TG_TOKEN = old_tok
        TG_ADMINS[:] = old_adm


def _test_ai(check, tmp):
    global TGBOT, TG_TOKEN, AI_DB
    import zintchi_ai.tests as ai_tests
    n = ai_tests.run(verbose=False)
    check(n >= 100, "اختبارات نظام الذكاء الكاملة (%d فحص)" % n)
    import zintchi_ai.tests_intel as intel_tests
    n2 = intel_tests.run(verbose=False)
    check(n2 >= 70, "اختبارات 5.3: التشخيص الذاتي، النقاش، التجارب، البحث، الذاكرة، تطوير الكود (مع تشغيل فعلي)، المخاطر، الموارد (%d فحص)" % n2)
    import zintchi_ai.tests_web as web_tests
    n3 = web_tests.run(verbose=False)
    check(n3 >= 25, "اختبارات 5.4: التعلّم المستمر من الإنترنت، دراسة الوكلاء، توليد مهارات بنفسه (%d فحص)" % n3)
    old_db, old_tok, old_adm = AI_DB, TG_TOKEN, TG_ADMINS[:]
    AI_DB = os.path.join(tmp, "ai_int.db")
    cwd = os.getcwd()
    os.chdir(tmp)
    try:
        c = ai_start(start_threads=False)
        check(c is not None and len(c.agents) == 16, "الذكاء يشتغل داخل البوت")
        # البيانات من أرشيف البوت (الحقيقي منفصل عن المحاكاة)
        t0 = int(time.time()) - 3 * 3600
        archive_bars("AIX_otc", [[t0 + 5 * i, 1.0, 1.001, 0.999, 1.0 + 0.0001 * ((i * 7) % 13)] for i in range(2500)], "live")
        archive_bars("AIS_otc", [[t0 + 5 * i, 1.0, 1.001, 0.999, 1.0 + 0.0001 * ((i * 5) % 11)] for i in range(2500)], "sim")
        ds = {d[0]: d for d in AIHost().datasets()}
        check("live:AIX_otc" in ds and ds["live:AIX_otc"][2] == "po" and ds["sim:AIS_otc"][2] == "sim" and len(ds["live:AIX_otc"][3]) == 2500,
              "الذكاء يقرا أرشيف البوت ويفصل الحقيقي عن المحاكاة")
        c.reload_datasets()
        check(any(d.real for d in c.datasets()) and any(not d.real for d in c.datasets()), "مجموعات البيانات موسومة حقيقي/محاكاة")

        # المنفّذ: صفقة الذكاء تمر بنفس محرك صفقات البوت + حدود الحساب
        class AF(BaseFeed):
            name = "pocket"

            def __init__(s):
                BaseFeed.__init__(s)
                s.authed, s.balance = True, 1000.0
                s.catalog["AIX_otc"] = {"id": "AIX_otc", "name": "AIX", "pay": 0.9, "open": True}

            def buy(s, sym, sig, amount, dur, why=""):
                return {"id": secrets.token_hex(4), "sym": sym, "asset": sym, "sig": sig, "amount": float(amount), "dur": int(dur), "t": srv(),
                        "exp": srv() + dur, "status": "accepted", "msg": "", "why": why, "open_price": 1.0}
        acc = Account("555", "AI tester", "user")
        acc.feed = AF()
        ACCOUNTS[acc.uid] = acc
        h = AIHost()
        check(not h.set_user_ai("nobody", True)[0] and h.set_user_ai("555", True)[0] and acc.get("AI_TRADE") and h.ai_accounts() == [acc],
              "تفعيل تنفيذ الذكاء لكل حساب لحاله")
        okp, tid, msg = h.place(acc, "AIX_otc", "BUY", 60, "🧠 test")
        row = db_rows("SELECT kind, sig, dur, uid FROM trades WHERE id=?", (tid,))
        check(okp and row and row[0] == ("ai", "BUY", 60, "555") and tid in acc.open, "صفقة الذكاء تتنفذ فعليًا عبر محرك الصفقات")
        st_ = h.acc_state(acc)
        check(st_["ai_hour"] == 1 and st_["open"] == 1 and len(acc.hour) == 1 and st_["demo"], "صفقات الذكاء تنحسب بحدود الحساب")
        check(c.agent("risk").gate(st_, 1) is not None, "المخاطر تمنع صفقة ثانية وفيه صفقة مفتوحة")
        acc.open.clear()
        acc.risk["paused_until"] = time.time() + 600
        okp2, _, why2 = h.place(acc, "AIX_otc", "SELL", 60, "x")
        check(not okp2 and "يرتاح" in why2, "حدود حسابك اليومية تنطبق على الذكاء بعد")
        acc.risk["paused_until"] = 0
        acc.feed.real_seen = True
        sr = h.acc_state(acc)
        check(acc.authed() and sr["real"] and not sr["real_ok"] and h.ai_accounts() == [] and "وافق" in (c.agent("risk").gate(sr, 1) or ""),
              "الحساب الحقيقي بدون موافقة = ما فيه تنفيذ للذكاء")
        okr, msgr = h.set_user_ai(acc.uid, True)
        check(not okr and "/real" in msgr, "تفعيل الذكاء على حقيقي يطلب الموافقة أول")
        acc.cfg["REAL_OK"] = True
        sr = h.acc_state(acc)
        check(sr["real_ok"] and h.ai_accounts() == [acc] and "وافق" not in (c.agent("risk").gate(sr, 1) or ""), "بعد الموافقة: الذكاء يتداول بالحقيقي بحدودك")
        acc.cfg.pop("REAL_OK")
        acc.feed.real_seen = False
        # تيليجرام
        tok = "123456:" + "A" * 35
        TG_TOKEN = tok
        TG_ADMINS[:] = ["111"]
        calls = []
        bot = TGBot(tok, start=False)
        bot.api = lambda m, p=None, timeout=35: (calls.append((m, p or {})), {"ok": True, "result": {}})[1]
        TGBOT = bot
        adm = user_add("111", "admin", "admin", start=False)

        def cbq(uid, data):
            return {"update_id": 2, "callback_query": {"id": "q", "from": {"id": int(uid)}, "data": data, "message": {"message_id": 5}}}
        bot.handle({"update_id": 1, "message": {"message_id": 1, "chat": {"id": 111, "type": "private"}, "from": {"id": 111}, "text": "/start"}})
        check(any("ai" in json.dumps(p.get("reply_markup", {})) and "AUTONOMOUS AI CENTER" in json.dumps(p.get("reply_markup", {}), ensure_ascii=False)
                  for m, p in calls if m == "sendMessage"), "زر 🧠 AUTONOMOUS AI CENTER بالقائمة الرئيسية")
        calls.clear()
        import zintchi_ai.tg as ai_tg
        for d_ in ["ai"] + [p_ for p_, _ in ai_tg.PAGES] + ["ai:a:risk"]:
            bot.handle(cbq("111", d_))
        edits = [p for m, p in calls if m == "editMessageText"]
        check(len(edits) == len(ai_tg.PAGES) + 2 and not bot.err and all("خطأ بلوحة الذكاء" not in p["text"] for p in edits), "كل صفحات مركز الذكاء تفتح من تيليجرام")
        calls.clear()
        bot.handle(cbq("555", "ai:ap:creator"))
        check(c.agent("creator").status == "active", "المستخدم العادي ما يقدر يوقف وكلاء")
        bot.handle(cbq("111", "ai:ks"))
        check(adm.ui.get("await") == "ai_search", "زر البحث ينتظر كلمة")
        calls.clear()
        bot.handle({"update_id": 3, "message": {"message_id": 7, "chat": {"id": 111, "type": "private"}, "from": {"id": 111}, "text": "momentum"}})
        check(any("نتائج" in p.get("text", "") for m, p in calls if m == "sendMessage") and "await" not in adm.ui, "البحث بالذاكرة من تيليجرام")
        bot.handle(cbq("111", "ai:tg:AI_ONLINE"))
        check(AI_ONLINE is False and c.online is False and c.research.online is False, "المسؤول يقفل بحث الإنترنت من تيليجرام")
        bot.handle(cbq("111", "ai:tg:AI_ONLINE"))
        check(AI_ONLINE is True and c.online, "ويرجّعه")
        # الحساب الحقيقي: التنبيه بالرئيسية + الموافقة والإيقاف من تيليجرام
        acc.feed.real_seen = True
        calls.clear()
        bot.handle(cbq("555", "home"))
        hm = [p for m, p in calls if m in ("editMessageText", "sendMessage")]
        check(hm and "حقيقي" in hm[-1]["text"] and '"real"' in json.dumps(hm[-1].get("reply_markup", {})), "الرئيسية تنبّه إن الحساب حقيقي + زر المراجعة")
        bot.handle(cbq("555", "real"))
        check("مخاطرتها عالية" in [p for m, p in calls if m == "editMessageText"][-1]["text"] and not acc.get("REAL_OK"), "شاشة الحقيقي: التحذير والحدود قبل الموافقة")
        bot.handle(cbq("555", "real:yes"))
        check(acc.get("REAL_OK") and acc.real_block() is None, "الموافقة على الحقيقي من تيليجرام")
        bot.handle(cbq("555", "real:off"))
        check(not acc.get("REAL_OK") and acc.real_block(), "إيقاف الحقيقي من تيليجرام")
        acc.feed.real_seen = False
        acc.cfg.pop("REAL_OK", None)
        bot.handle(cbq("555", "real:yes"))
        check(not acc.get("REAL_OK"), "الموافقة ما تنفع على حساب ديمو (ما فيه داعي)")
        check('id="realCard"' in PAGE and "realOk(" in PAGE, "بطاقة الحساب الحقيقي بالصفحة")
        okr_, msr_ = AIHost().restart()
        check(not okr_ and "الحارس" in msr_ and not RESTART_REQ[0], "إعادة التشغيل تحتاج الحارس")
        js = api_state(acc, full=True)
        check(js["ai"] and js["ai"]["agents"] == 16 and json.dumps(js, default=str), "الصفحة/التطبيق فيها ملخص الذكاء")
        check('id="aiCard"' in PAGE, "بطاقة الذكاء بالصفحة")
    finally:
        os.chdir(cwd)
        if AI[0] is not None:
            AI[0].close()
            AI[0] = None
        ACCOUNTS.clear()
        TGBOT = None
        TG_TOKEN = old_tok
        TG_ADMINS[:] = old_adm
        AI_DB = old_db


def run_tests():
    global DB_PATH, SETTINGS_FILE, MIN_EVAL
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

    # 1) الدخول: أي شكل + نوع الحساب (ديمو/حقيقي) من اللي تلصقه
    SSID = '42["auth",{"session":"abc123sessionXYZ","isDemo":1,"uid":777,"platform":1}]'
    a = po_auth(SSID)
    check(a["isDemo"] == 1 and a["uid"] == 777 and a["session"] == "abc123sessionXYZ", "قراءة رسالة auth")
    ar = po_auth(SSID.replace('"isDemo":1', '"isDemo":0'))
    check(ar["isDemo"] == 0 and po_is_real(ar) and all(v["isDemo"] == 0 for v in po_variants(ar)), "رسالة الحساب الحقيقي تبقى حقيقي")
    check(po_auth("  abc123sessionXYZ  ")["isDemo"] == 1, "التوكن بس = ديمو افتراضيًا")
    check(po_auth("  abc123sessionXYZ  ")["uid"] == 0, "التوكن بس")
    check(po_auth('session: "zz99tokenAAAA", uid: 55')["uid"] == 55, "نص فيه session")
    for bad in ("", "hello", '42["auth",{"isDemo":1}]'):
        try:
            po_auth(bad)
            check(False, "قبل توكن غلط %r" % bad)
        except ValueError:
            ok[0] += 1
    check(po_real_fmt(po_auth('a:4:{s:10:"session_id";s:32:"x"}')) and po_is_real(po_auth('a:4:{s:10:"session_id";s:32:"x"}')), "كشف جلسة الحقيقي")
    check(all(v["isDemo"] == 1 for v in po_variants(a)), "صيغ الدخول تحافظ على نوع الحساب")
    check(all(po_url_ok(u) for u in PO_URLS + PO_URLS_REAL) and not po_url_ok("wss://evil.example.com/po.market") and
          not po_url_ok("wss://po.market.evil.com/") and not po_url_ok("ws://api-eu.po.market/"), "يتصل بسيرفرات المنصة الرسمية بس")
    check(POFeed(SSID.replace('"isDemo":1', '"isDemo":0'), connect=False).urls == PO_URLS_REAL and POFeed(SSID, connect=False).urls[:2] == PO_URLS
          and POFeed(SSID, connect=False).urls[2:] == PO_URLS_REAL, "يختار سيرفر الحقيقي أو الديمو حسب الحساب (والديمو يجرب العامة احتياط)")
    check(len(PO_URLS_REAL) >= 15 and "wss://api-asia.po.market/socket.io/?EIO=4&transport=websocket" in PO_URLS_REAL, "قائمة سيرفرات محدّثة")
    _n0, _t0 = len(PO_LOGINS), time.time()
    _dead = ["ws://127.0.0.1:%d/socket.io/?EIO=4&transport=websocket" % pt for pt in (1, 2, 3, 4, 5, 6, 7)]
    _old_nc = globals()["net_connect"]
    globals()["net_connect"] = lambda h, pt, t=15: (_ for _ in ()).throw(ConnectionError("refused %d" % pt))
    try:
        _fd = POFeed(SSID, urls=_dead, wait=1)
    finally:
        globals()["net_connect"] = _old_nc
    check(not _fd.authed and not _fd.unauth and "تعذّر" in _fd.err and len(PO_LOGINS) == _n0 and _fd.err.count("refused") == 5
          and time.time() - _t0 < 5, "سيرفر ما يوصل: ما ينحسب محاولة دخول، ويوقف بعد 5 (مشكلة شبكة) ويقول السبب")
    _uo = urllib.request.urlopen

    class _R:
        def read(self):
            return b'{"Answer":[{"type":5,"data":"x.cdn."},{"type":1,"data":"203.0.113.7"}]}'
    urllib.request.urlopen = lambda *a, **k: _R()
    try:
        check(doh_resolve("api-eu.po.market") == ["203.0.113.7"], "DNS بديل (DoH): يقرأ عنوان السيرفر لو الـDNS محجوب")
    finally:
        urllib.request.urlopen = _uo
    _sc, _calls = socket.create_connection, []

    def _fake_cc(addr, timeout=None):
        _calls.append(addr[0])
        if addr[0] == "203.0.113.7":
            return "SOCK"
        raise socket.gaierror(-2, "Name or service not known")
    socket.create_connection, _gp, _dr = _fake_cc, urllib.request.getproxies, globals()["doh_resolve"]
    urllib.request.getproxies = lambda: {}
    globals()["doh_resolve"] = lambda h, timeout=8: ["203.0.113.7"]
    _pref = PO_NET.pop("pref", None)
    PO_NET.pop("doh_fail", None)
    try:
        _sk, _how = net_connect("api-eu.po.market", 443, 5)
    finally:
        socket.create_connection, urllib.request.getproxies, globals()["doh_resolve"] = _sc, _gp, _dr
        PO_NET.pop("pref", None)
        if _pref:
            PO_NET["pref"] = _pref
    check(_sk == "SOCK" and "DNS بديل" in _how and _calls == ["api-eu.po.market", "203.0.113.7"], "الاسم محجوب ← يتصل بالعنوان من DNS البديل")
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
    if find_browser():          # 🔑 الدخول التلقائي: متصفح حقيقي يعبّي الدخول ← صفحة تتصل بالسيرفر الوهمي ← البوت يلتقط الرسالة الكاملة
        import http.server as _hs
        _ws = url
        _cab = ("<html><body>cabinet<script>var w=new WebSocket(%s);w.onmessage=function(e){var t=e.data;if(typeof t!=='string')return;"
                "if(t[0]=='0'&&t[1]!='4')w.send('40');else if(t.indexOf('40')==0)w.send('42[\"auth\",{\"session\":\"browser_sess_abc123\",\"isDemo\":1,"
                "\"uid\":7777,\"platform\":2}]');};</script></body></html>") % json.dumps(_ws)
        _login2 = ("<html><body><form id=f><input name=email type=email><input name=password type=password><button type=submit>go</button></form>"
                   "<form id=g style='display:none'><input name=code type=text><button type=submit>ok</button></form>"
                   "<script>document.getElementById('f').onsubmit=function(ev){ev.preventDefault();this.style.display='none';"
                   "document.getElementById('g').style.display='block';};document.getElementById('g').onsubmit=function(ev){ev.preventDefault();"
                   "location.href=this.code.value=='4321'?'/cabinet/':'/login2/?bad=1';};</script></body></html>")
        _login = ("<html><body><form id=f><input name=email type=email><input name=password type=password><button type=submit>go</button></form>"
                  "<script>document.getElementById('f').onsubmit=function(ev){ev.preventDefault();var e=this.email.value,p=this.password.value;"
                  "location.href=(e=='me@x.com'&&p=='pw#1')?'/cabinet/':'/login/?bad=1';};</script></body></html>")

        class _HH(_hs.BaseHTTPRequestHandler):
            def do_GET(self):
                b = (_cab if self.path.startswith("/cabinet") else _login2 if self.path.startswith("/login2") else _login).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b)

            def log_message(self, *a):
                pass
        _hsrv = _hs.ThreadingHTTPServer(("127.0.0.1", 0), _HH)
        threading.Thread(target=_hsrv.serve_forever, daemon=True).start()
        _base = "http://127.0.0.1:%d" % _hsrv.server_address[1]
        _prof0 = globals()["po_profile_dir"]
        _tmpd = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".test_po_browser")
        globals()["po_profile_dir"] = lambda key="": os.path.join(_tmpd, "u_" + key) if key else _tmpd
        try:
            _msgs = []
            _r = po_browser_login("demo", "me@x.com", "pw#1", timeout=40, status=_msgs.append, start_url=_base + "/login/", site="127.0.0.1", hidden=True)
            check(_r["ok"] and po_auth(_r["ssid"])["uid"] == 7777 and po_auth(_r["ssid"])["session"] == "browser_sess_abc123"
                  and any("عبّيت" in m for m in _msgs), "🔑 دخول تلقائي: متصفح حقيقي عبّى البريد وكلمة السر والبوت التقط رسالة الدخول الكاملة (مع رقم الحساب)")
            _asked = []
            _rc = po_browser_login("demo", "friend@x.com", "pw", timeout=40, start_url=_base + "/login2/", site="127.0.0.1", hidden=True,
                                   profile="999", ask_code=lambda: _asked.append(1) or "4321")
            check(_rc["ok"] and _asked == [1] and os.path.isdir(os.path.join(_tmpd, "u_999")),
                  "📱 دخول صديق بالخلفية: الموقع طلب رمز تحقق ← انسأل عنه ← انكتب ← دخل (بملف متصفح منفصل له)")
            _r2 = po_browser_login("demo", timeout=8, start_url=_base + "/login/", site="127.0.0.1", headless=True)
            check(not _r2["ok"] and _r2.get("need_login"), "التجديد بالخلفية: لو الجلسة انتهت يقول لازم تدخل مرة (ما يعلق)")
            _r3 = po_browser_login("real", timeout=12, start_url=_base + "/cabinet/", site="127.0.0.1", hidden=True)
            check(not _r3["ok"], "طلبت الحقيقي والموقع أعطى تجريبي ← ما يربط الغلط")
            check("browser_sess_abc123" not in redact('x 42["auth",{"session":"browser_sess_abc123","uid":7777}]'), "رسالة الدخول الملتقطة ما تظهر بالسجلات")
        finally:
            globals()["po_profile_dir"] = _prof0
            _hsrv.shutdown()
            shutil.rmtree(_tmpd, ignore_errors=True)
    else:
        print("  (تخطيت اختبار الدخول التلقائي — ما فيه متصفح بهالجهاز)")
    old_ref = FEED_REF[0]
    try:
        f = POFeed(SSID, urls=[url], wait=5)
        FEED_REF[0] = f
        acc5 = Account("t5", "اختبار", "admin")
        acc5.feed = f
        ACCOUNTS["t5"] = acc5
        check(f.authed and f.balance == 50000, "الدخول والرصيد")
        check(("origin", PO_ORIGIN) in got and any(k == "auth" and v["isDemo"] == 1 for k, v in got), "الدخول بالديمو")
        for _ in range(50):
            if f.watch and all(f.ser(a).span() > 2000 for a in f.watch):
                break
            time.sleep(0.1)
        check(f.watch[:2] == ["EURUSD_otc", "GBPUSD_otc"], "يختار الأسواق المفتوحة بعائد عالي")
        check("AUDCAD_otc" not in f.watch and "BTCUSD" not in f.watch, "يتجاهل المقفل والعائد الضعيف")
        check(f.ser("EURUSD_otc").span() > 2000, "التاريخ وصل وانبنت منه الشموع")
        o = place(acc5, "EURUSD_otc", "BUY", 120, 0.6, "auto", "اختبار")
        time.sleep(0.4)
        orders = [v for k, v in got if k == "order"]
        check(orders and orders[-1]["time"] == 120 and orders[-1]["isDemo"] == 1 and orders[-1]["action"] == "call", "الشراء بالمدة اللي اختارها")
        o2 = place(acc5, "EURUSD_otc", "SELL", 30)
        time.sleep(0.4)
        check([v for k, v in got if k == "order"][-1]["action"] == "put", "البيع")
        settle_all(srv())
        settle_all(srv())
        r = db_rows("SELECT result, profit, status FROM trades WHERE id=?", (o["id"],))
        check(r and r[0][0] == "win" and abs(r[0][1] - 9.2) < 1e-9, "النتيجة من المنصة نفسها")
        r2 = db_rows("SELECT result FROM trades WHERE id=?", (o2["id"],))
        check(r2 and r2[0][0] == "loss", "خسارة البيع لما السعر طلع")
        check(db_rows("SELECT uid FROM trades WHERE id=?", (o["id"],))[0][0] == "t5" and today_stats("t5")["n"] == 2 and today_stats("zz")["n"] == 0,
              "كل صفقة باسم صاحبها")
        acc5.cfg["AMOUNT"] = 13
        o3 = place(acc5, "EURUSD_otc", "BUY", 60)
        time.sleep(0.4)
        settle_all(srv())
        check(db_rows("SELECT status FROM trades WHERE id=?", (o3["id"],))[0][0] == "rejected", "رفض المنصة ينسجل")
        acc5.cfg["AMOUNT"] = 11
        o4 = place(acc5, "EURUSD_otc", "BUY", 60)
        time.sleep(0.4)
        settle_all(srv())
        acc5.cfg.pop("AMOUNT")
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
        check(fr.real_seen and fr.mismatch, "المنصة قالت حقيقي ← يمشي على كلامها")
        accR = Account("tR", "حقيقي", "user")
        accR.feed = fr
        ACCOUNTS["tR"] = accR
        orr = place(accR, "EURUSD_otc", "BUY", 60)
        time.sleep(0.3)
        check(orr["status"] == "rejected" and "توافق" in orr["msg"] and len([1 for k, _ in got if k == "order"]) == n0 and accR.authed(),
              "الحقيقي: ما يتداول قبل موافقة صاحبه")
        accR.set("REAL_OK", True, save=False)
        orr = place(accR, "EURUSD_otc", "BUY", 60)
        time.sleep(0.4)
        ords = [v for k, v in got if k == "order"]
        check(orr["status"] != "rejected" and len(ords) == n0 + 1 and ords[-1]["isDemo"] == 0 and orr.get("real"), "الحقيقي بعد الموافقة: الصفقة تنرسل isDemo=0")
        check("حقيقي" in opened_msg(orr) and acc_mode_ar(accR) == "💵 حقيقي", "رسالة الصفقة توضح إنها حقيقية")
        accR.set("REAL_OK", False, save=False)
        check(accR.real_block() and not acc5.real_block(), "إيقاف التداول بالحقيقي برجعة")
        ACCOUNTS.pop("tR", None)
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
        PO_LOGINS.clear()
        old_urls = PO_URLS[:]
        PO_URLS[:] = [url]
        try:   # ربط حساب ثاني (مثل صديقك) بتوكنه: يدخل باتصال خاص فيه
            accL = Account("tl", "صديق", "user")
            ACCOUNTS["tl"] = accL
            rL = link_account(accL, '{"session":"friend_sess_777","uid":9,"platform":2}', wait=15)
            check(rL["ok"] and accL.authed() and accL.feed is not f and accL.feed.balance == 50000, "ربط حساب ثاني باتصال خاص فيه")
            rB = link_account(accL, "rejall_token_456", wait=15)
            check(not rB["ok"] and "رفض" in rB["msg"], "ربط توكن مرفوض يرجع السبب")
        finally:
            accL.dead = True
            PO_URLS[:] = old_urls
    finally:
        ACCOUNTS.pop("t5", None)
        ACCOUNTS.pop("tl", None)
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
    a6, b6 = Account("t6", "أنا", "admin"), Account("t7", "صديقي", "user")
    a6.cfg.update(MAX_OPEN=1, DAILY_STOP_LOSS=50.0)        # هالاختبار يتأكد إن الحدود تشتغل لما تحطها
    a6.feed, b6.feed = st, Stub()
    ACCOUNTS["t6"], ACCOUNTS["t7"] = a6, b6
    FEED_REF[0] = st
    an = {"votes": {b: 0.5 for b in BOT_IDS}, "notes": {b: "x" for b in BOT_IDS}, "patterns": [], "feats": {}}
    pred = {h: {"dir": "BUY", "conf": 0.6, "ev": 0.15, "ok": True} for h in HORIZONS}
    LAST.clear()
    LAST["EURUSD_otc"] = {"t": srv(), "an": an, "pred": pred, "best": 180, "prev_dir": "BUY"}
    a6.cfg["AUTO"] = False
    check(auto_step(a6, srv()) is None and not st.sent, "التلقائي واقف = ما يدخل")
    a6.cfg["AUTO"] = True
    o = auto_step(a6, srv())
    check(st.sent == [("EURUSD_otc", "BUY", 180)] and o["kind"] == "auto" and o["uid"] == "t6", "التلقائي يدخل بنفسه بالمدة اللي اختارها")
    check(not b6.feed.sent and not b6.open, "التلقائي لحساب واحد ما يدخل بحساب غيره")
    LAST["EURUSD_otc"]["t"] = srv()
    check(auto_step(a6, srv()) is None and len(st.sent) == 1, "ما يفتح صفقتين بنفس الوقت")
    a6.open.clear()
    LAST["EURUSD_otc"].update(t=srv(), prev_dir="SELL")
    check(auto_step(a6, srv()) is None, "ينتظر تأكيد الاتجاه")
    db_exec("INSERT INTO trades (id,t,sym,asset,sig,amount,dur,kind,status,result,profit,uid) VALUES ('x',?,?,?,?,?,?,?,?,?,?,?)",
            (time.time(), "EURUSD_otc", "E", "BUY", 100, 60, "auto", "closed", "loss", -51.0, "t6"))
    LAST["EURUSD_otc"].update(t=srv(), prev_dir="BUY")
    check(auto_step(a6, srv()) is None and "الخسارة" in a6.risk["why"], "يوقف عند حد الخسارة اليومي")
    b6.cfg.update(AUTO=True, AMOUNT=7)
    LAST["EURUSD_otc"].update(t=srv())
    ob = auto_step(b6, srv())
    check(ob and b6.feed.sent == [("EURUSD_otc", "BUY", 180)] and ob["amount"] == 7 and not b6.risk["why"],
          "حساب صديقك يكمل بمخاطره ومبلغه الخاص")
    a6.cfg["AUTO"] = b6.cfg["AUTO"] = False
    ACCOUNTS.pop("t6", None)
    ACCOUNTS.pop("t7", None)
    FEED_REF[0] = None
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
    s_ = api_state(Account("t8", "x", "user"), full=True)
    check(s_["markets"] and s_["brain"]["horizons"] and s_["me"]["uid"] == "t8" and json.dumps(s_, default=str), "بيانات الصفحة")
    check("__TOKEN__" in PAGE and "__TGJS__" in PAGE and "التداول التلقائي" in PAGE and "tabbar" in PAGE, "الصفحة")
    simf.close()
    FEED_REF[0] = None

    # 13) أكثر من شخص + بوت تيليجرام + التطبيق داخل تيليجرام + الاستنتاج
    _test_multi(check, an12, br)

    # 13.5) 🟦 Expert Option: نفس البوت على منصة ثانية (سيرفر وهمي بنفس البروتوكول)
    _test_expert(check, tmp)

    # 14) 🧠 نظام الذكاء الذاتي: اختباراته الكاملة + الربط مع البوت (التنفيذ الحقيقي عبر place، تيليجرام، الأرشيف، الصفحة)
    _test_ai(check, tmp)
    _DB[0] = None
    print("كل الاختبارات نجحت ✔ (%d فحص)" % ok[0])


if __name__ == "__main__":
    main()
