# -*- coding: utf-8 -*-
"""🌌 مركز قيادة 5.8 بتيليجرام — صفحات أنظمة الكون الذاتي. كل رقم من قاعدة البيانات (ما فيه أرقام شكلية).
الصفحات للقراءة بس (ما تغيّر حالة النظام) — الأوامر للمسؤول بس عبر ADMIN_ACTIONS."""
import time

from .store import jl
from .tg import ADMIN_ACTIONS, EVO_PAGES, PAGE_FN, ago, back, e

U_PAGES = [("ai:tk", "🧠 فكّر وحل (منسّق التفكير)"), ("ai:ach:h", "⏱ وش أنجز آخر ساعة"), ("ai:ach:d", "📅 آخر يوم"), ("ai:ach:w", "🗓 آخر أسبوع"), ("ai:dy", "🌅 الدورة اليومية"),
           ("ai:br", "🧠 الدماغ الفوقي"), ("ai:tm", "👥 الأدوار والفرق"), ("ai:pj", "📋 المشاريع"), ("ai:gl", "🧭 الأهداف والاكتشافات"),
           ("ai:sci", "🔬 المحرك العلمي"), ("ai:m2", "🗂 الذاكرة 2.0"), ("ai:tl", "🔨 مصنع الأدوات"), ("ai:en", "💻 الهندسة الذاتية"),
           ("ai:tw", "🪞 التوأم والسيناريوهات"), ("ai:gn", "🧬 الجينوم واللعب الذاتي"), ("ai:zc", "🧪 مقياس القدرات Z-CAP"),
           ("ai:r2", "🖥 الموارد والقواطع"), ("ai:dl", "📜 سجل القرارات"), ("ai:mon", "🔌 مراقب النماذج (محلي)")]
WIN = {"h": (3600, "آخر ساعة"), "d": (86400, "آخر يوم"), "w": (7 * 86400, "آخر أسبوع")}
ROLE_STATE = {"promoted": "🏅 مرقّى", "developing": "🛠 قيد التطوير", "paused": "⏸ موقوف", "normal": "🙂 عادي"}
P_STATUS = {"active": "🔄 شغّال", "blocked": "⛔ متوقف", "delivered": "📦 مسلَّم", "failed": "❌ فشل القبول"}
G_STATUS = {"proposed": "💡 مقترح", "trial": "🧪 قيد التجربة", "adopted": "✅ معتمد", "rejected": "❌ مرفوض"}
SCI = {"refuted": "مدحوضة", "unsupported": "غير مدعومة", "supported": "مدعومة بدون تكرار", "replicated": "متكررة على بيانات مستقلة"}


def _kb(x, pages, per=2, to="ai:uc"):
    kb, row = [], []
    for cb, nm in pages:
        row.append(x.B(nm, cb))
        if len(row) == per:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append(back(x.B, to))
    return kb


def page_hub(x, arg):
    c = x.core
    a = c.u.achievements(86400)
    D = c.st.kv_get("daily") or {}
    L = ["🌌 <b>مركز قيادة ZintchiBot 5.8</b>",
         "أنظمة الكون الذاتي: دماغ فوقي · 10 أدوار · مشاريع · أهداف ذاتية · علم وسببية · أدوات · توأم رقمي · هندسة ذاتية · ذاكرة 7 طبقات.",
         "كل رقم من السجل الفعلي. الاستنتاجات العلمية «فرضيات» لين تتكرر على بيانات مستقلة.", "",
         "📅 <b>آخر 24 ساعة:</b> مهام ✅%d ❌%d · معرفة +%d · أدوات +%d · مشاريع مسلّمة %d · أهداف ✅%d ❌%d · اعتراضات المتحقق %d" % (
             a["tasks_done"], a["tasks_failed"], a["knowledge"], a["tools"], a["projects_delivered"], a["goals_adopted"], a["goals_rejected"],
             a["objections"]),
         "🔌 <b>النماذج:</b> %s" % _mon_line(c),
         "🌅 الدورة اليومية: %s" % ("⏸ موقوفة" if D.get("paused") else "🔄 #%d بالخطوة %d/12" % (D["cycle"], D["step"]) if D.get("running")
                                    else "آخر دورة #%d %s" % (D.get("cycle", 0), ago(D.get("finished"))) if D else "لسا ما بدأت")]
    return "\n".join(L), _kb(x, U_PAGES, to="ai:ec")


def _mon_line(c):
    try:
        snap = c.aimon.snapshot()
        t = (snap.get("tokens") or {}).get("today") or {}
        a = snap.get("active") or {}
        return "%s · %s · رموز اليوم %s · مدفوع 0" % ("Ollama ✅" if snap["ollama"]["connected"] else "Ollama ❌", e(a.get("name") or "بدون نموذج"),
                                                      t.get("total", 0))
    except Exception as ex:                                     # noqa: BLE001
        return "ما قدرت أقرا الحالة: %s" % e(str(ex)[:80])


def page_aimon(x, arg):
    from .aimon import short_text
    c = x.core
    snap = c.aimon.snapshot()
    L = ["🔌 <b>مراقب النماذج — محلي فقط</b>", "", e(short_text(snap)), ""]
    act = [g for g in snap["agents"] if g["calls"]]
    if act:
        L.append("<b>مين استخدم النماذج</b> (استدعاءات · رموز · آخر نموذج):")
        L += ["• %s: %d · %s · %s" % (e(g["name"]), g["calls"], g["tokens"], e(g["last_model"] or "—")) for g in sorted(act, key=lambda g: -g["calls"])[:8]]
    on = sum(1 for g in snap["agents"] if g["status"] == "active")
    L.append("🤖 الوكلاء: %d شغّال من %d" % (on, sum(1 for g in snap["agents"] if g["kind"] != "system")))
    if snap["picks"]:
        k, v = next(iter(snap["picks"].items()))
        L.append("🧭 آخر اختيار للموجّه: %s ← %s (%s)" % (e(k), e(v["model"]), e(v["reason"])))
    if snap["excluded_cloud"]:
        L.append("☁️ مستبعد (سحابي): %s" % " · ".join(e(m["name"]) for m in snap["excluded_cloud"]))
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:mon")], back(x.B, "ai:uc")]


def page_ach(x, arg):
    sec, nm = WIN.get(arg or "d", WIN["d"])
    a = x.core.u.achievements(sec)
    L = ["⏱ <b>وش أنجز تلقائيًا — %s</b>" % nm, "",
         "• مهام خلصت: <b>%d</b> · فشلت: %d" % (a["tasks_done"], a["tasks_failed"]),
         "• استراتيجيات انختبرت بالبحث: %d" % a["strategies_tested"],
         "• معرفة جديدة بالذاكرة: %d" % a["knowledge"],
         "• أدوات جديدة انعتمدت (بعد اختبارها): %d" % a["tools"],
         "• مشاريع انسلّمت (عدّت اختبار القبول): %d" % a["projects_delivered"],
         "• أهداف ذاتية: اعتُمدت %d · انرفضت %d" % (a["goals_adopted"], a["goals_rejected"]),
         "• خطوات فرق: %d · اعتراضات المتحقق المستقل: %d" % (a["team_steps"], a["objections"]), "", "<b>أبرز الأحداث:</b>"]
    L += ["• " + e(m[:150]) for m in a["highlights"]] or ["• ما فيه أحداث بهالفترة"]
    kb = [[x.B("⏱ ساعة", "ai:ach:h"), x.B("📅 يوم", "ai:ach:d"), x.B("🗓 أسبوع", "ai:ach:w")], back(x.B, "ai:uc")]
    return "\n".join(L), kb


def page_daily(x, arg):
    from .universe import STEPS
    c = x.core
    D = c.st.kv_get("daily") or {}
    L = ["🌅 <b>دورة التطور اليومية (12 خطوة)</b>", "تنحفظ بعد كل خطوة ← تكمل بعد إعادة التشغيل. ميزانية وقت لكل دفعة، وتتأجل التجارب الثقيلة لو الجهاز مضغوط.", ""]
    if not D:
        L.append("لسا ما بدأت أول دورة.")
    else:
        L.append("الدورة #%d · %s · الخطوة %d/12" % (D.get("cycle", 0), "⏸ موقوفة" if D.get("paused") else "🔄 شغّالة" if D.get("running") else "✅ خلصت",
                                                    D.get("step", 0)))
        done = {g["step"]: g for g in D.get("log", [])}
        for i, nm in enumerate(STEPS, 1):
            g = done.get(i)
            L.append("%s %d. %s%s" % ("✅" if g else "▫️", i, e(nm), (" — " + e(g["note"][:110]) + " (%.1fث)" % g["sec"]) if g else ""))
    H = c.st.kv_get("daily_reports", []) or []
    if H:
        L.append("\n<b>دورات سابقة:</b> " + " · ".join("#%d %s" % (h["cycle"], ago(h["finished"])) for h in H[-5:]))
    kb = []
    if x.adm:
        kb.append([x.B("▶️ استئناف" if D.get("paused") else "⏸ إيقاف", "ai:dyp"), x.B("🚀 شغّل دفعة الحين", "ai:dyr")])
    kb += [[x.B("🔄 تحديث", "ai:dy")], back(x.B, "ai:uc")]
    return "\n".join(L), kb


def page_brain(x, arg):
    c = x.core
    v = c.brain.view()
    L = ["🧠 <b>الدماغ الفوقي</b>", "يختار طريقة الحل حسب نجاحها المتحقق منه سابقًا، ويحلل الأخطاء المتكررة بأسبابها.", "", "<b>أفضل الطرق (من المتحقق المستقل):</b>"]
    for p, ms in list(v["methods"].items())[:8]:
        L.append("• %s ← %s" % (e(p[:40]), " · ".join("%s %.0f%% (n=%d)" % (e(m), 100 * r, n) for r, n, m in ms[:3])))
    if not v["methods"]:
        L.append("• لسا ما فيه أدلة كافية (≥3 محاولات لكل طريقة)")
    L.append("\n<b>أخطاء متكررة (7 أيام):</b>")
    L += ["• %s ×%d — %s" % (e(f["sig"][:80]), f["n"], e(f.get("cause", "")[:80])) for f in v["failures"]] or ["• ما فيه"]
    L.append("\n<b>صحة المهام (7 أيام):</b> " + " · ".join("%s %.0f%%" % (e(k), 100 * h["ok_rate"]) for k, h in
                                                            sorted(v["health"].items(), key=lambda z: z[1]["ok_rate"])[:8] if h["n"] >= 3))
    if v["timeline"]:
        L.append("\n<b>خط تطور القدرات:</b>")
        L += ["• %s v%s · Z-CAP %s · Z-IQ %s · نجاح المهام %s" % (time.strftime("%m-%d", time.localtime(t["ts"])), e(t.get("version")), e(t.get("zcap")),
                                                                 e(t.get("ziq")), "%.0f%%" % (100 * t["task_ok"]) if t.get("task_ok") is not None else "—")
              for t in v["timeline"][-6:]]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:br")], back(x.B, "ai:uc")]


def page_teams(x, arg):
    from .teams import ROLES
    c = x.core
    L = ["👥 <b>حضارة الوكلاء — 10 أدوار</b>", "كل نتيجة يراجعها متحقق مستقل؛ الاعتراض ينحفظ ويعاد التوزيع مرة وحدة.",
         "التقييم: ≥80%% نجاح ← مرقّى · <50%% ← تطوير · <20%% على 10+ ← إيقاف.", ""]
    for rid, R in ROLES.items():
        a = c.agent("role_" + rid)
        if a is None:
            continue
        n = a.stats.get("done", 0) + a.stats.get("failed", 0)
        L.append("• %s — %s · %s" % (e(R[0]), ROLE_STATE.get(a.params.get("state", "normal"), "🙂"),
                                         "نجاح %.0f%% من %d" % (100.0 * a.stats.get("done", 0) / n, n) if n else "لسا ما اشتغل"))
    ob = c.st.rows("SELECT ts, frm, content FROM messages WHERE kind='objection' ORDER BY id DESC LIMIT 4")
    L.append("\n<b>آخر اعتراضات المتحقق:</b>")
    L += ["• %s %s: %s" % (ago(t), e(f), e((m or "")[:100])) for t, f, m in ob] or ["• ما فيه"]
    soc = c.st.rows("SELECT title FROM knowledge WHERE layer='social' ORDER BY id DESC LIMIT 4")
    if soc:
        L.append("\n<b>ذاكرة التعاون:</b>")
        L += ["• " + e(t[:110]) for (t,) in soc]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:tm")], back(x.B, "ai:uc")]


def page_projects(x, arg):
    c = x.core
    if arg:
        P = c.pm.get(int(arg))
        if not P:
            return "المشروع غير موجود", [back(x.B, "ai:pj")]
        L = ["📋 <b>مشروع #%d: %s</b>" % (P["id"], e(P["name"])), "النوع %s · %s · الإنجاز %.0f%% · الأدوار: %s" % (
            e(P["kind"]), P_STATUS.get(P["status"], P["status"]), 100 * P["progress"], e("، ".join(P["roles"]))),
             "الموعد: %s" % time.strftime("%Y-%m-%d %H:%M", time.localtime(P["deadline"])), ""]
        for t in c.pm.tasks(P["id"]):
            L.append("%s %s (%s)%s%s" % ({"done": "✅", "failed": "❌", "running": "🔄", "queued": "▫️"}.get(t["status"], "•"), e(t["key"]), e(t["role"]),
                                          " ⏰" if t["delayed"] else "", (" — " + e(t["why"][:80])) if t["why"] else ""))
        return "\n".join(L), [[x.B("🔄 تحديث", "ai:pj:%d" % P["id"])], back(x.B, "ai:pj")]
    Ps = c.pm.list(12)
    L = ["📋 <b>مدير المشاريع</b>", "كل مشروع بمجلد وذاكرة وصلاحيات منفصلة. التسليم بس بعد اختبار قبول مستقل.", ""]
    L += ["• #%d %s — %s %.0f%%" % (p["id"], e(p["name"][:50]), P_STATUS.get(p["status"], p["status"]), 100 * p["progress"]) for p in Ps] or ["لسا ما فيه مشاريع."]
    kb = [[x.B("#%d %s" % (p["id"], p["name"][:20]), "ai:pj:%d" % p["id"])] for p in Ps[:8]]
    if x.adm:
        L.append("\n➕ <b>مشروع جديد</b> (قالب أصلي ← فريق ← اختبارات ← حزمة ZIP بمجلد projects/):")
        kb += [[x.B(nm, "ai:pjn:%s" % k) for k, nm in NEW_P[i:i + 3]] for i in range(0, len(NEW_P), 3)]
    return "\n".join(L), kb + [back(x.B, "ai:uc")]


NEW_P = [("game", "🎮 لعبة"), ("website", "🌐 موقع"), ("app", "📱 تطبيق"), ("analysis", "📊 تحليل"), ("automation", "⚙️ أتمتة"),
         ("ai_system", "🤖 نظام ذكاء"), ("tool", "🔧 أداة"), ("research", "🔬 بحث A/B"), ("science", "🧪 بحث سببي")]


def page_goals(x, arg):
    c = x.core
    L = ["🧭 <b>مولّد الأهداف الذاتي</b>", "الأهداف تطلع من فجوات مقاسة (اختبار ضعيف، خطأ متكرر، تعارض بالذاكرة، حاجة أداة…) — وتنعتمد بس لو عدّت اختبار القبول.", ""]
    st = dict(c.st.rows("SELECT status, COUNT(*) FROM goals GROUP BY status"))
    L.append(" · ".join("%s %d" % (G_STATUS.get(k, k), v) for k, v in st.items()) or "لسا ما فيه أهداف")
    for g in c.disc.list(limit=10):
        L.append("• %s %s — %s" % (G_STATUS.get(g["status"], g["status"]), e(g["title"][:70]), e((g["why"] or "")[:70])))
    un = c.forge.needs("unmet")[:4]
    if un:
        L.append("\n<b>حاجات غير ملبّاة (صريحة، مو مخفية):</b>")
        L += ["• " + e(n["text"][:80]) for n in un]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:gl")], back(x.B, "ai:uc")]


def page_science(x, arg):
    H = x.core.st.kv_get("science_history", []) or []
    L = ["🔬 <b>المحرك العلمي</b>", "فرضية ← تصميم مسبق (مع تصحيح المقارنات المتعددة) ← تحليل بنصف البيانات ← تكرار على النصف المستقل.",
         "⚠️ «متكررة» = دليل قوي على ارتباط ثابت بعد التحكم بالعوامل المقاسة — <b>مو إثبات سببية</b> (عامل مخفي ممكن).", ""]
    for h in H[-6:][::-1]:
        L.append("<b>%s</b> %s" % (e(h["question"][:80]), ago(h.get("ts"))))
        L += ["  • %s ← %s (دليل %s)" % (e(r["x"]), SCI.get(r["status"], r["status"]), e(r.get("evidence"))) for r in h.get("results", [])] or ["  • ما فيه فرضيات كافية"]
    if not H:
        L.append("لسا ما فيه أبحاث.")
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:sci")], back(x.B, "ai:uc")]


def page_mem2(x, arg):
    from .memory2 import LAYERS
    c = x.core
    S = c.mem2.stats()
    L = ["🗂 <b>الذاكرة 2.0 — 7 طبقات</b>", "مصادر ضعيفة ← حجر صحي · التعارض مع معلومة أقوى ← حجر · الأرشفة بدون حذف · لكل معلومة مصدر وتاريخ.", ""]
    for k in LAYERS:
        L.append("• %s: %d" % (e(LAYERS[k] if isinstance(LAYERS, dict) else k), S["layers"].get(k, 0)))
    L.append("الحالات: " + " · ".join("%s %d" % (e(k), v) for k, v in S["status"].items()))
    L.append("نطاقات (مشتركة/وكيل/مشروع): %d" % S["scopes"])
    cf = c.mem2.conflicts(300)[:4]
    L.append("\n<b>تعارضات مكتشفة:</b> %d" % len(c.mem2.conflicts(300)))
    for f in cf:
        L.append("• #%s ↔ #%s" % (f["a"], f["b"]))
    q = c.st.rows("SELECT title, source FROM knowledge WHERE status='quarantine' ORDER BY id DESC LIMIT 4")
    if q:
        L.append("\n<b>بالحجر الصحي:</b>")
        L += ["• %s (%s)" % (e(t[:90]), e(s_)) for t, s_ in q]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:m2")], back(x.B, "ai:uc")]


def page_tools(x, arg):
    c = x.core
    lib = c.forge.library()
    L = ["🔨 <b>مصنع الأدوات</b>", "حاجة ← وصفة/نموذج ← فحص ثابت (بدون import/ملفات/شبكة) ← اختبار ضد مرجع مستقل ← اعتماد بس لو 100%.", "",
         "<b>المكتبة (%d):</b>" % len(lib)]
    L += ["• %s v%d — %s · استُخدمت %d" % (e(t["name"]), t["version"], e(t["purpose"][:60]), t["uses"] or 0) for t in lib] or ["• فاضية"]
    L.append("\n<b>آخر الحاجات:</b>")
    L += ["• %s ← %s %s" % (e(n["text"][:60]), e(n["status"]), e((n["why"] or "")[:50])) for n in c.forge.needs()[:6]] or ["• ما فيه"]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:tl")], back(x.B, "ai:uc")]


def page_eng(x, arg):
    c = x.core
    L = ["💻 <b>الهندسة الذاتية</b>", "مراجعة كود · تحليل معمارية · مصحح من الـ traceback · اختبارات مولّدة مع فحص التحوّر · مدير إصدارات يمنع الأسرار.", ""]
    try:
        a = c.res2.cached("eng_arch", lambda: {k: v for k, v in c.eng.architecture().items() if k in ("cycles", "modules", "lines", "functions",
                                                                                                    "most_complex")}, 6 * 3600)
        L.append("وحدات: %s · أسطر: %s · دوال: %s" % (e(a.get("modules")), e(a.get("lines")), e(a.get("functions"))))
        L.append("الأعقد: " + " · ".join("%s.%s (%s)" % (e(f), e(n), cx) for f, n, cx in (a.get("most_complex") or [])[:3]))
        L.append("دورات استيراد: " + (" · ".join(" ← ".join(cy) for cy in a.get("cycles", [])[:3]) or "ما فيه"))
    except Exception as ex:                                   # noqa: BLE001 — الصفحة ما تطيح
        L.append("تحليل المعمارية غير متاح: %s" % e(ex))
    R = c.st.kv_get("releases", []) or []
    if R:
        L.append("\n<b>آخر الإصدارات:</b>")
        L += ["• %s %s %s" % (e(r["version"]), "✅" if r["ok"] else "⛔ " + " ".join(k for k, v in r["checks"].items() if not v["ok"]), ago(r["ts"]))
              for r in R[-4:]]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:en")], back(x.B, "ai:uc")]


def page_twin(x, arg):
    c = x.core
    L = ["🪞 <b>التوأم الرقمي + محاكي العوالم</b>", "⚠️ كل النتائج هنا <b>محاكاة</b> — تُستخدم للمقارنة قبل التطبيق، مو بديل عن القياس الحقيقي.", ""]
    cal = c.st.kv_get("twin_calib") or {}
    L.append("معايرة التوأم مقابل الواقع: %s" % (("توقع %.0fث مقابل فعلي %.0fث (خطأ %.0f%%) — الثقة: %s" % (
        cal["predicted_wait"], cal["actual_wait"], 100 * cal["rel_error"], cal["trust"])) if cal.get("ok") else "لسا (يحتاج سجل مهام كافي)"))
    try:
        P = c.res2.cached("twin_profile", c.twin.profile, 3600)
        if P:
            f = c.twin.failure_scenarios(4, profile=P)
            L.append("\n<b>سيناريوهات فشل (4 ساعات محاكاة):</b>")
            for k, v in f.items():
                if isinstance(v, dict):
                    L.append("• %s: انتظار %.0fث · خلص %d · متراكم %d" % (e(k), v.get("wait") or 0, v.get("done") or 0, v.get("backlog") or 0))
        else:
            L.append("ما فيه سجل مهام كافي لبناء ملف الحمل.")
    except Exception as ex:                                   # noqa: BLE001
        L.append("التوأم غير متاح: %s" % e(ex))
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:tw")], back(x.B, "ai:uc")]


def page_genome(x, arg):
    c = x.core
    g = c.st.kv_get("genome") or {}
    L = ["🧬 <b>جينوم الاستراتيجيات + اللعب الذاتي</b>", "تحليل للقراءة بس — ما يغيّر حدود المخاطر ولا الإعدادات.", ""]
    if g:
        L.append("استراتيجيات محللة: %s · نسبة الواعدة: %s · فجوة البحث←الاحتياط: %s" % (e(g.get("n")), e(g.get("base_rate")), e(g.get("oos_gap"))))
        for m, v in list((g.get("mutations") or {}).items())[:6]:
            L.append("• طفرة %s: %s" % (e(m), e(v)))
    else:
        L.append("لسا ما انحلل.")
    lg = c.selfplay.league()
    if lg:
        L.append("\n<b>دوري اللعب الذاتي</b> (الحَكَم يقيّم على مستقبل ما شافه أحد):")
        L += ["• %s: فاز %d/%d · حلول حقيقية %d" % (e(k), v["wins"], v["games"], v["real"]) for k, v in sorted(lg.items(), key=lambda z: -z[1]["wins"])]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:gn")], back(x.B, "ai:uc")]


def page_zcap(x, arg):
    H = x.core.st.kv_get("bench2_history", []) or []
    L = ["🧪 <b>مقياس القدرات Z-CAP</b>", "مهام حقيقتها معروفة مسبقًا، بذور ثابتة. ما يكافئ عدد الوكلاء أو المهارات. الملف تحت الحارس (التطوير الذاتي ما يعدّله).",
         "⚠️ المهام انصممت مع النظام — يقيس وجود القدرة وصحتها، مو ذكاء عام.", ""]
    if not H:
        L.append("لسا ما انقاس (يشتغل مرة بالأسبوع بعملية منفصلة).")
    else:
        h = H[-1]
        L.append("<b>آخر قياس</b> %s — الإصدار %s: <b>%.1f / 100</b>" % (ago(h["ts"]), e(h["version"]), h["score"]["total"]))
        for k, v in (h.get("tests") or {}).items():
            L.append("• %s: %.0f%% — %s" % (e(k), 100 * v["score"], e(v["note"][:70])))
        if len(H) > 1:
            L.append("\n<b>التطور:</b> " + " ← ".join("%.0f" % z["score"]["total"] for z in H[-10:]))
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:zc")], back(x.B, "ai:uc")]


def page_res2(x, arg):
    c = x.core
    s = c.res2.snapshot()
    m = s.get("models") or {}
    L = ["🖥 <b>ذكاء الموارد 2.0</b>", "",
         "ذاكرة متاحة: %s MB · ضغط: %s" % (e(s.get("ram_free")), e(s.get("pressure") or "لا")),
         "Ollama: %s · نماذج محمّلة: %s" % ("✅" if m.get("ollama") else "غير شغّال (النظام يكمل بدون نموذج لغوي)",
                                           " · ".join("%s (%d MB)" % (e(z["name"]), z["vram_mb"]) for z in m.get("loaded", [])) or "ولا واحد"),
         "", "<b>قواطع الدائرة</b> (نوع مهمة فشل 3 مرات بنفس الخطأ ← يتوقف ساعة):"]
    L += ["• %s حتى %s — %s" % (e(k), time.strftime("%H:%M", time.localtime(v["until"])), e(v["sig"][:80])) for k, v in (s.get("breakers") or {}).items()] \
        or ["• ما فيه (كل شي طبيعي)"]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:r2")], back(x.B, "ai:uc")]


def page_decisions(x, arg):
    rows = x.core.st.rows("SELECT ts, kind, agent, msg FROM activity WHERE kind IN ('goal','project','forge','science','selfplay','daily','team',"
                          "'resources','decision','agents','memory','bench') ORDER BY id DESC LIMIT 25")
    L = ["📜 <b>سجل القرارات الذاتية</b> (مين قرر وليش)", ""]
    L += ["%s [%s] %s: %s" % (time.strftime("%m-%d %H:%M", time.localtime(t)), e(k), e(a), e(m[:120])) for t, k, a, m in rows] or ["لسا ما فيه."]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:dl")], back(x.B, "ai:uc")]


def page_think(x, arg):
    c = x.core
    x.host.await_text(x.acc["uid"], "ai_think")
    ms = [m["name"] for m in c.router.probe()]
    L = ["🧠 <b>فكّر وحل — منسّق التفكير العميق</b>",
         "اكتب الحين سؤال أو مسألة (رياضيات، منطق، جدول بيانات CSV، دالة فيها خطأ، مصادر متعارضة، مهام بمدد واعتماديات…).",
         "المنسّق يمر بـ12 مرحلة: فهم ← سياق ← تفكيك ← فرضيات ← أدلة ← مسارات ← خطة ← أدوات ← تحقق مستقل ← تصحيح ← قرار ← تعلّم.",
         "النماذج المتاحة: %s" % (" · ".join(e(m) for m in ms) or "❌ ما فيه نموذج (شغّل Ollama) — المنسّق يحتاج نموذج لغوي"),
         "⏱ على المعالج ممكن ياخذ دقيقة لعدة دقايق."]
    H = c.st.kv_get("think_history", []) or []
    if H:
        L.append("\n<b>آخر الأسئلة:</b>")
        L += ["• %s ← %s %s" % (e(h["q"][:60]), e(str(h["a"])[:40]), "✅" if h["verified"] else "⚠️") for h in H[-5:][::-1]]
    return "\n".join(L), [back(x.B, "ai:uc")]


def think_reply(core, q):
    """يشغّل المنسّق على سؤال حر ويرجع ملخص (الجواب + التحقق + مراحل مختصرة) — بدون تفكير داخلي."""
    out = core.reasoner.solve({"id": "tg-%d" % time.time(), "kind": "user", "question": q[:6000]})
    H = core.st.kv_get("think_history", []) or []
    H.append({"ts": time.time(), "q": q[:200], "a": str(out["answer"])[:200], "verified": out["verified"], "model": out["model"], "calls": out["llm_calls"]})
    core.st.kv_set("think_history", H[-50:])
    L = ["🧠 <b>الجواب:</b> %s" % e(str(out["answer"])[:1500] if out["answer"] is not None else "ما قدرت أوصل لجواب مدعوم بأدلة"),
         "%s · النماذج: %s · استدعاءات %d · أدوات: %s" % ("✅ متحقق منه" if out["verified"] else "⚠️ غير متحقق منه (ثقة منخفضة)", e(out["model"] or "—"),
                                                       out["llm_calls"], e(", ".join(sorted(set(out["tools"]))) or "—")), "", "<b>المراحل:</b>"]
    L += ["%s. %s: %s" % (s_["n"], e(s_["stage"]), e(s_["summary"][:160])) for s_ in out["steps"]]
    return "\n".join(L)[:3990]


# ---------- أوامر المسؤول ----------
def _dyp(x, arg):
    D = x.core.st.kv_get("daily") or {}
    x.core.u.pause(not D.get("paused"))
    x.core.st.log("daily", "%s الدورة اليومية (بأمر المسؤول)" % ("▶️ استُؤنفت" if D.get("paused") else "⏸ أُوقفت"), agent="admin:" + x.acc["uid"])
    return ("▶️ استُؤنفت" if D.get("paused") else "⏸ أُوقفت"), "dy", ""


def _dyr(x, arg):
    t = x.core.submit("daily_cycle", {"budget": 240}, 4, "admin", key="daily_cycle:admin:%d" % (time.time() // 120))
    return "🚀 دفعة من الدورة انطلبت" if t else "انطلبت قبل شوي", "dy", ""


def _pjn(x, arg):
    nm = dict(NEW_P).get(arg)
    if not nm:
        return "نوع غير معروف", "pj", ""
    c = x.core
    if arg == "science":
        pid = c.pm.create("بحث سببي على بيانات مولّدة حقيقتها معروفة", "research", {"n": 2400}, origin="admin")
    else:
        pid = c.pm.create("%s أصلي من القالب" % nm, "software", {"kind": arg, "title": "Zintchi %s" % arg.title()}, origin="admin")
    c.submit("project_tick", {}, 3, "admin", key="project_tick:admin:%d" % (time.time() // 60))
    return "📋 مشروع #%d انضاف — يتنفّذ على دفعات" % pid, "pj", str(pid)


ADMIN_ACTIONS.update({"dyp": _dyp, "dyr": _dyr, "pjn": _pjn})
PAGE_FN.update({"tk": page_think, "uc": page_hub, "ach": page_ach, "dy": page_daily, "br": page_brain, "tm": page_teams, "pj": page_projects, "gl": page_goals,
                "sci": page_science, "m2": page_mem2, "tl": page_tools, "en": page_eng, "tw": page_twin, "gn": page_genome, "zc": page_zcap,
                "r2": page_res2, "dl": page_decisions, "mon": page_aimon})
if ("ai:uc", "🌌 مركز قيادة 5.8") not in EVO_PAGES:
    EVO_PAGES.append(("ai:uc", "🌌 مركز قيادة 5.8"))
