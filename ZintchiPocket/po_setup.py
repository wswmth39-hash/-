# -*- coding: utf-8 -*-
"""ربط حساب Pocket Option (ديمو أو حقيقي) — يحفظ الـSSID في settings.json بجانب البوت."""
import json, os, re, sys

HELP = """
كيف تجيب الـSSID (مرة وحدة):
 1) افتح pocketoption.com بالكمبيوتر، سجّل دخول، واختار الحساب اللي تبيه (Demo تجريبي أو Real حقيقي).
 2) اضغط F12 ← Network ← WS ← حدّث الصفحة F5.
 3) اضغط على socket.io ← Messages.
 4) اكتب auth بخانة الفلتر ← رسالة تبدأ بـ 42["auth" ← كليك يمين ← Copy message.
 يقبل الرسالة كاملة أو التوكن بس (القيمة اللي بعد "session":).
 بعد الربط لا تسوي تسجيل خروج من الموقع.
"""


def main():
    print(HELP)
    raw = input("الصق الرسالة هنا ثم Enter:\n> ").strip()
    if not raw:
        sys.exit("❌ ما لصقت شي.")
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except ValueError:
        d = None
    tok = raw.strip("'\"` ")
    ok = (isinstance(d, dict) and d.get("session")) or re.search(r'"?session"?\s*[:=]\s*"', raw) \
        or re.fullmatch(r"[A-Za-z0-9_\-.]{10,300}", tok) or (tok.startswith("a:") and "session_id" in tok)
    if not ok:
        sys.exit("❌ ما لقيت التوكن. الصق رسالة auth كاملة أو التوكن بس.")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = {}
    cfg.setdefault("pocket", {})["ssid"] = raw
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    print("✅ تم الربط وحفظته. البوت يتصل بسيرفر نوع حسابك (ديمو/حقيقي). لو حقيقي: ما يتداول لين توافق من الرئيسية أو /real.")
    print("شغّل البوت الحين (الخيار 1).")


if __name__ == "__main__":
    main()
