# -*- coding: utf-8 -*-
"""ربط تيليجرام: يسأل عن توكن البوت و Chat ID ويحفظهم في settings.json (مرة وحدة)."""
import json, os, sys, urllib.request, urllib.error

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "settings.json")


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(d):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def api(token, method):
    url = "https://api.telegram.org/bot%s/%s" % (token, method)
    with urllib.request.urlopen(url, timeout=15) as r:
        return json.load(r)


def mask(t):
    return (t[:6] + "…" + t[-4:]) if len(t) > 12 else ("(فاضي)" if not t else "***")


def find_chat(token):
    """يلقط Chat ID من آخر رسالة وصلت للبوت."""
    try:
        for u in reversed(api(token, "getUpdates").get("result", [])):
            m = u.get("message") or u.get("edited_message") or (u.get("callback_query") or {}).get("message")
            if m and m.get("chat"):
                return str(m["chat"]["id"])
    except Exception:
        pass
    return ""


d = load()
tg = d.get("telegram") or {}
old_token, old_chat = str(tg.get("token", "")), str(tg.get("chat", ""))

print("=" * 46)
print("            ربط تيليجرام")
print("=" * 46)
print("الحالي:  توكن =", mask(old_token), "|  Chat ID =", old_chat or "(فاضي)")
print("(اضغط Enter عشان تبقي القيمة الحالية)\n")

# ---- التوكن ----
token = old_token
while True:
    t = input("توكن البوت (من @BotFather): ").strip()
    if not t:
        if token:
            break
        print("لازم توكن.")
        continue
    try:
        me = api(t, "getMe")["result"]
        print("✅ البوت صحيح: @%s" % me.get("username"))
        token = t
        break
    except urllib.error.HTTPError as e:
        if e.code in (401, 404):
            print("❌ التوكن غلط أو ملغي، جرّب مرة ثانية.")
            continue
        print("⚠️ ما قدرت أتحقق (%s) — بحفظه على أي حال." % e)
        token = t
        break
    except Exception:
        print("⚠️ ما قدرت أتحقق (ما فيه اتصال؟) — بحفظه على أي حال.")
        token = t
        break

# ---- Chat ID ----
chat = old_chat
c = input("Chat ID (اتركه فاضي وأنا ألقطه تلقائيًا): ").strip()
if c:
    chat = c
elif not chat:
    input("افتح بوتك في تيليجرام واكتب له /start ثم اضغط Enter هنا... ")
    chat = find_chat(token)
    if chat:
        print("✅ لقيت Chat ID:", chat)
    else:
        print("❌ ما لقيت رسالة. شغّل الخيار مرة ثانية بعد ما تكتب للبوت.")
        sys.exit(1)

if not chat.lstrip("-").isdigit():
    print("❌ Chat ID لازم يكون أرقام فقط (يمكن يبدأ بـ -).")
    sys.exit(1)

d.setdefault("telegram", {})
d["telegram"]["token"], d["telegram"]["chat"] = token, chat
save(d)
print("\n✅ انحفظ في settings.json — ما تحتاج تدخلهم مرة ثانية.")
