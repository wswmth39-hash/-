# -*- coding: utf-8 -*-
"""الحارس — يشغّل البوت ويراقبه (جزء من «الحارس» اللي التطور الذاتي ما يقدر يعدّله).
• لو البوت طاح خلال أول 3 دقايق بعد ما النظام عدّل كوده ← يرجّع التعديل من النسخة الاحتياطية ويشغّله من جديد.
• لو طاح بعدين (انقطاع، خطأ عابر) ← يعيد تشغيله (بانتظار يزيد تدريجيًا).
• لو قفلته أنت (Ctrl+C أو قفلت النافذة) أو خلص طبيعي ← يوقف.
• رمز الخروج 3 = البوت طلب إعادة تشغيل (عشان يطبّق تعديل كود جديد).
الاستخدام: python guardian.py [نفس خيارات pocket_bot.py]"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
RESTART = 3


def ai_db(args):
    return os.path.join(ROOT, "zintchi_ai_sim.db" if "--sim" in args else "zintchi_ai.db")


def main(args):
    sys.path.insert(0, ROOT)
    from zintchi_ai.codevo import boot_guard     # بس هالدالة (ما تعتمد على باقي النظام)
    delay, fails = 5, []
    env = dict(os.environ, ZINTCHI_GUARDIAN="1")
    while True:
        t0 = time.time()
        try:
            p = subprocess.Popen([sys.executable, os.path.join(ROOT, "pocket_bot.py")] + args, cwd=ROOT, env=env)
            code = p.wait()
        except KeyboardInterrupt:
            try:
                p.wait(timeout=15)
            except Exception:
                p.kill()
            print("الحارس: وقفت (أنت قفلته).")
            return 0
        up = time.time() - t0
        if code == 0:
            print("الحارس: البوت خلص طبيعي.")
            return 0
        if code == RESTART:
            print("الحارس: البوت طلب إعادة تشغيل (تطبيق تحديث) — يرجع يشتغل…")
            delay = 5
            continue
        rb = None
        try:
            rb = boot_guard(ROOT, ai_db(args), code=code, uptime=up)
        except Exception as e:
            print("الحارس: تعذّر فحص تعديلات الكود: %s" % e)
        if rb:
            print("الحارس: ↩️ البوت طاح بعد %.0f ثانية من تعديل كود جديد — رجّعت التعديل #%s على %s" % (up, rb["rolled_back"], rb["file"]))
            delay = 3
            continue
        fails = [t for t in fails if time.time() - t < 600] + [time.time()]
        if len(fails) >= 5:
            print("الحارس: البوت طاح 5 مرات خلال 10 دقايق (رمز %s) — وقفت. شوف الخطأ فوق." % code)
            return code
        print("الحارس: البوت وقف (رمز %s بعد %.0f ثانية) — يعيد التشغيل بعد %d ثانية…" % (code, up, delay))
        try:
            time.sleep(delay)
        except KeyboardInterrupt:
            return 0
        delay = min(delay * 2, 120)


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--test" in a or "--help" in a:
        sys.exit(subprocess.call([sys.executable, os.path.join(ROOT, "pocket_bot.py")] + a, cwd=ROOT))
    sys.exit(main(a))
