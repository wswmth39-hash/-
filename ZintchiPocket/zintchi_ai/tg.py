# -*- coding: utf-8 -*-
"""🧠 AUTONOMOUS AI CENTER — لوحة تيليجرام. كل الأرقام من قاعدة البيانات الحقيقية (ما فيه أرقام شكلية).
screen(core, host, data, acc) ← (النص، الأزرار، رسالة قصيرة). أزرار الإدارة للمسؤول بس."""
import html
import json
import time

from . import security
from .core import STATUS_AR
from .memory import KINDS
from .models import RECOMMENDED
from .store import jl

PAGES = [("ai:ag", "🤖 الوكلاء النشطون"), ("ai:fa", "🏭 مصنع الوكلاء"), ("ai:cv", "💬 محادثات الوكلاء"), ("ai:lc", "🎓 مركز التعلّم"),
         ("ai:sk", "🧩 مكتبة المهارات"), ("ai:kb", "📚 قاعدة المعرفة"), ("ai:rs", "🔬 مركز البحث"), ("ai:sl", "⚗️ مختبر الاستراتيجيات"),
         ("ai:bt", "🧪 الاختبار التاريخي"), ("ai:lv", "💹 التداول المباشر"), ("ai:pa", "📈 تحليل الأداء"), ("ai:me", "🗂 مستكشف الذاكرة"),
         ("ai:ev", "🧬 سجل التطور"), ("ai:cd", "🧬💻 تطوير الكود"), ("ai:hl", "🩺 صحة النظام"), ("ai:rm", "🖥 الموارد"), ("ai:log", "📜 سجل النشاط"), ("ai:se", "⚙️ الإعدادات")]
VERDICT = {"pass": "✅", "fail": "❌", "promising": "🟡", "validated": "🟢", "rejected": "🔴", "insufficient_data": "⚪", "approve": "✅", "veto": "🛑"}


def e(t):
    return html.escape(str(t if t is not None else "—"), quote=False)


def ago(ts):
    if not ts:
        return "أبدًا"
    d = time.time() - float(ts)
    return "قبل %d ث" % d if d < 60 else "قبل %d د" % (d // 60) if d < 3600 else "قبل %.1f س" % (d / 3600) if d < 86400 else "قبل %d يوم" % (d // 86400)


def mb(v):
    return "—" if v is None else ("%.1f GB" % (v / 1024.0) if v >= 1024 else "%d MB" % v)


def back(B, to="ai"):
    return [B("⬅️ رجوع", to), B("🏠 الرئيسية", "home")]


def screen(core, host, data, acc):
    """data = 'ai' أو 'ai:<صفحة>:<معامل>'. acc = {'uid','admin','ai_trade'}."""
    from types import SimpleNamespace
    B = host.button
    p = data.split(":")
    k = p[1] if len(p) > 1 else ""
    arg = p[2] if len(p) > 2 else ""
    adm = acc["admin"]
    toast = ""
    ctx = SimpleNamespace(core=core, host=host, B=B, acc=acc, adm=adm)
    # ---------- أوامر ----------
    if k in ADMIN_ACTIONS:
        if not adm:
            return None, None, "للمسؤول بس"
        toast, k, arg = ADMIN_ACTIONS[k](ctx, arg)
    elif k == "lt":                    # تفعيل/إيقاف تنفيذ صفقات الذكاء على حسابي
        on = not acc["ai_trade"]
        ok, msg = host.set_user_ai(acc["uid"], on)
        acc["ai_trade"] = on if ok else acc["ai_trade"]
        toast, k = msg, "lv"
    fn = PAGE_FN.get(k, page_dashboard)
    text, kb = fn(ctx, arg)
    if len(text) > 4000:
        text = text[:3990] + "…"
    return text, kb, toast


# ================= الصفحات =================
def page_dashboard(x, arg):
    c = x.core
    d = c.dashboard()
    kn, sk, r = d["knowledge"], d["skills"], d["res"]
    g = r.get("gpu") or {}
    st = d["strategies"]
    L = ["🧠 <b>ZINTCHI AUTONOMOUS TRADING INTELLIGENCE</b>", "━━━━━━━━━━━━━━",
         "⚡ الحالة: %s · الإنترنت للبحث: %s" % ("<b>شغّال</b>" if d["enabled"] else "متوقف ⏸", "مسموح" if d["online"] else "مقفل"),
         "🤖 الوكلاء: <b>%d</b> (نشط %d · متوقف %d · تحت التجربة %d · متخصصين %d)" % (d["agents"], d["active"], d["paused"], d["trial"], d["specialists"]),
         "📋 المهام: بالطابور %d · شغّالة %d · خلصت اليوم %d · فشلت %d" % (d["queued"], d["running"], d["done_24h"], d["failed_24h"]),
         "🧩 المهارات: <b>%d</b> معتمدة (%d مولّدة · %d فشلت الاختبار)" % (sk["approved"], sk["generated"], sk["failed"]),
         "📚 المعرفة: <b>%d</b> (%s)" % (kn["total"], " · ".join("%s %d" % (KINDS.get(a, a), b) for a, b in sorted(kn["by_kind"].items())) or "لسا فاضية"),
         "⚗️ الاستراتيجيات: <b>%d</b> · واعدة %d · مثبتة %d · اختبار مباشر %d · تنفيذ %d" % (
             d["n_strat"], st.get("promising", 0), st.get("validated", 0), st.get("forward", 0), st.get("live", 0)),
         "🧪 التجارب: %d (الفاشلة محفوظة) · 💡 فرضيات: %d" % (d["experiments"], d["hypotheses"]),
         "📡 إشارات مباشرة: %d اختبار · %d صفقة منفّذة" % (d["live_paper"], d["live_exec"]),
         "🖥 RAM: %s متاح من %s · البوت %s%s" % (mb(r["ram_free"]), mb(r["ram_total"]), mb(r["proc_mb"]),
                                              (" · GPU %s: %s/%s" % (e(g.get("name", "")), mb(g.get("used")), mb(g.get("total")))) if g else " · GPU: غير مكتشف"),
         "🤖 النموذج اللغوي: %s" % (", ".join(m["name"] for m in d["model"]["models"]) or "بدون (يشتغل بالقواعد والإحصاء — %s)" % e(d["model"]["err"] or "Ollama مو مثبت")),
         "🎓 آخر تعلّم: %s · 🔬 آخر بحث: %s" % (ago(d["last_learn"]), ago(d["last_research"])),
         "🧬 آخر تطور: %s" % ("%s — %s (%s)" % (ago(d["last_evolution"][0]), e(d["last_evolution"][1]), e(d["last_evolution"][2])) if d["last_evolution"] else "لسا"),
         ]
    if not d["data"]["ok"]:
        L.append("⚠️ <b>البيانات:</b> %s" % e(d["data"]["why"]))
    elif not d["data"]["real"]:
        L.append("⚠️ كل البيانات الحالية <b>محاكاة</b> — ما ينبني عليها حكم على السوق الحقيقي")
    kb, row = [], []
    for cb, nm in PAGES:
        row.append(x.B(nm, cb))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append([x.B("🔄 تحديث", "ai"), x.B("🏠 الرئيسية", "home")])
    return "\n".join(L), kb


def page_agents(x, arg):
    c = x.core
    L = ["🤖 <b>الوكلاء</b> — اضغط أي وكيل تشوف هويته وذاكرته ومهامه وتقييمه", ""]
    kb = []
    order = {"active": 0, "trial": 1, "paused": 2, "rejected": 3, "retired": 4}
    for a in sorted(c.agent_objs(), key=lambda a: (order.get(a.status, 5), not a.is_core, a.name)):
        if a.status in ("rejected", "retired") and arg != "all":
            continue
        ic = {"active": "🟢", "trial": "🧪", "paused": "⏸", "rejected": "❌", "retired": "⚫"}.get(a.status, "•")
        r = a.stats.get("rating")
        L.append("%s <b>%s</b> — %s · مهام %d%s" % (ic, e(a.name), e(a.role), a.stats.get("done", 0), (" · تقييم %s" % r) if r is not None else ""))
        kb.append([x.B("%s %s" % (ic, a.name[:40]), "ai:a:" + a.id)])
    kb.append([x.B("👁 عرض الكل (مع المرفوضين)", "ai:ag:all")])
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_agent(x, aid):
    c = x.core
    a = c.agent(aid)
    if a is None:
        return "وكيل غير موجود", [back(x.B, "ai:ag")]
    st = a.stats
    tasks = c.st.rows("SELECT kind, status, finished FROM tasks WHERE agent=? ORDER BY id DESC LIMIT 6", (aid,))
    msgs = c.st.rows("SELECT frm, to_, kind, content, ts FROM messages WHERE frm=? OR to_=? ORDER BY id DESC LIMIT 5", (aid, aid))
    q = st.get("quality")
    L = ["🤖 <b>%s</b>%s" % (e(a.name), " (أساسي)" if a.is_core else " (صنعه المصنع)"),
         "🆔 %s · إصدار %d · الحالة: %s" % (e(a.id), a.version, e(a.status)),
         "🎯 <b>التخصص:</b> %s" % e(a.role), "🏁 <b>الهدف:</b> %s" % e(a.goal), "📜 <b>التعليمات:</b> %s" % e(a.instructions),
         "🔐 <b>الصلاحيات:</b> %s" % e(", ".join(a.perms)), "🧩 <b>المهارات:</b> %s" % e(", ".join(a.skills))]
    if a.params.get("focus"):
        L.append("🔭 <b>التركيز:</b> %s" % e(a.params["focus"]))
    if st.get("trial"):
        t = st["trial"]
        L.append("🧪 <b>التجربة المعزولة:</b> %s (هو %s مقابل الأساس %s)" % (e(t["why"]), t["score"], t["baseline"]))
    L += ["", "📊 <b>الأداء:</b> أنجز %d · فشل %d · متوسط %s ms · آخر عمل %s" % (st.get("done", 0), st.get("failed", 0), st.get("ms", "—"), ago(st.get("last"))),
          "⭐ <b>التقييم:</b> %s%s" % (st.get("rating", "لسا ما انقيّم"), (" · جودة النتائج %.0f%%" % (100 * q)) if q is not None else "")]
    if a.private:
        L.append("\n🧠 <b>ذاكرته الخاصة:</b>")
        for key, items in list(a.private.items())[:5]:
            if items:
                L.append("• %s (%d): %s" % (e(key), len(items), e(str(items[-1][1])[:110])))
    if tasks:
        L.append("\n📋 <b>آخر مهامه:</b>")
        L += ["• %s — %s %s" % (e(k), e(s_), ago(f)) for k, s_, f in tasks]
    if msgs:
        L.append("\n💬 <b>محادثاته:</b>")
        L += ["• %s → %s [%s]: %s" % (e(f), e(t), e(kd), e(str(m)[:100])) for f, t, kd, m, _ in msgs]
    kb = []
    if x.adm:
        row = []
        if a.status == "active":
            row.append(x.B("⏸ إيقاف", "ai:ap:" + aid))
        elif a.status in ("paused",):
            row.append(x.B("▶️ تشغيل", "ai:ar:" + aid))
        if a.version > 1 or not a.is_core:
            row.append(x.B("↩️ رجوع لإصدار سابق", "ai:arb:" + aid))
        if row:
            kb.append(row)
    kb.append(back(x.B, "ai:ag"))
    return "\n".join(L), kb


def page_factory(x, arg):
    c = x.core
    rows = c.st.rows("SELECT id, name, status, stats, created FROM agents WHERE kind='specialist' ORDER BY created DESC LIMIT 12")
    gaps = c.factory.detect_gaps()
    L = ["🏭 <b>مصنع الوكلاء</b>", "يكتشف الفجوة ← يقرر وكيل أو مهارة ← مواصفات ← تجربة معزولة ← مقارنة بخط الأساس ← تفعيل بس لو تفوّق (وإلا يرفض ويحفظ السجل).",
         "الحد حسب الموارد الحالية: %d متخصصين نشطين (ديناميكي: يزيد مع الذاكرة المتاحة، ويدمج المتشابهين ويقاعد الضعيفين)." % c.factory.cap(), ""]
    if not rows:
        L.append("لسا ما صنع وكلاء — يحتاج يجرب 20 استراتيجية على الأقل عشان يشوف وين الفجوات.")
    kb = []
    for aid, nm, stt, stats, ts in rows:
        t = jl(stats, {}).get("trial") or {}
        L.append("%s <b>%s</b> — %s · %s%s" % ({"active": "🟢", "trial": "🧪", "rejected": "❌", "paused": "⏸", "retired": "⚫", "merged": "🔗"}.get(stt, "•"), e(nm), e(stt), ago(ts),
                                             (" · %s" % e(t.get("why"))) if t else ""))
        kb.append([x.B(nm[:45], "ai:a:" + aid)])
    L.append("\n🔎 <b>الفجوات الحالية:</b>")
    L += ["• [%s] %s" % ("مهارة" if g["type"] == "skill" else "وكيل", e(g["why"])) for g in gaps] or ["• ما فيه فجوات واضحة حاليًا"]
    if x.adm:
        kb.append([x.B("🔎 افحص الفجوات ونفّذ الحين", "ai:fx")])
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_conv(x, arg):
    rows = x.core.st.rows("SELECT ts, frm, to_, kind, content FROM messages ORDER BY id DESC LIMIT 18")
    L = ["💬 <b>محادثات الوكلاء</b> (طلبات مساعدة، ملاحظات، قرارات)", ""]
    L += ["%s · <b>%s → %s</b> [%s]\n   %s" % (ago(ts), e(f), e(t), e(k), e(str(cn)[:160])) for ts, f, t, k, cn in rows] or ["لسا ما فيه محادثات."]
    return "\n".join(L), [back(x.B)]


def page_learning(x, arg):
    c = x.core
    Lw = c.st.kv_get("learn", {}) or {}
    names = c.names()
    fam = sorted([(k[4:], v) for k, v in Lw.items() if k.startswith("fam:")], key=lambda z: -z[1]["n"])
    fs = sorted([(k[2:], v) for k, v in Lw.items() if k.startswith("f:") and v["n"]], key=lambda z: -(z[1]["pos"] + 1) / (z[1]["n"] + 2))
    tested = c.st.val("SELECT COUNT(*) FROM strategies WHERE status NOT IN ('draft','critic_ok','critic_rejected')", (), 0)
    L = ["🎓 <b>مركز التعلّم</b>", "الدورة: بحث ← فهم ← فرضية ← تجربة ← قياس ← تقييم ← حفظ ← تحسين.",
         "التعلّم هنا يغيّر سلوك المبتكر فعليًا: المؤشرات اللي تطلع واعدة تنختار أكثر (مع نسبة استكشاف %.0f%%)." % (100 * c.cfg.get("explore", 0.3)),
         "", "📊 استراتيجيات انختبرت: <b>%d</b>" % tested]
    if fam:
        L.append("\n<b>العائلات (اختبارات · واعدة · متوسط EV):</b>")
        L += ["• %s: %d · %d · %+.3f" % (e(f), v["n"], v["pos"], v["ev"] / v["n"] if v["n"] else 0) for f, v in fam[:9]]
    if fs:
        L.append("\n<b>أفضل المؤشرات حسب الأدلة:</b>")
        L += ["• %s: %d/%d واعدة" % (e(names.get(f, f)), v["pos"], v["n"]) for f, v in fs[:6]]
    sn = c.learn.snapshot()
    L.append("\n🧠 <b>محرك التعلّم v2</b> (Thompson Sampling + نسيان تدريجي — %d ذراع):" % sn["arms"])
    if sn["best"]:
        L.append("🟢 الأقوى احتمالًا: " + "، ".join("%s %.0f%%" % (e(names.get(f, f)), 100 * m) for f, m, n in sn["best"][:4]))
    if sn["worst"]:
        L.append("🔴 الأضعف: " + "، ".join("%s %.0f%%" % (e(names.get(f, f)), 100 * m) for f, m, n in sn["worst"][:3]))
    if sn["tfh"]:
        L.append("⏱ أفضل إطار/مدة: " + "، ".join("%sث←%sث %.0f%%" % (k.split(":")[0], k.split(":")[1], 100 * m) for k, m, n in sn["tfh"]))
    cal = sn["calib"]
    L.append("📐 المعايرة الذاتية: %s" % ("المباشر يعطي %.0f%% من EV الاختبار (على %d استراتيجية) — يُستخدم بقرار الانتقال للمباشر"
                                         % (100 * cal["shrink"], cal["n"]) if cal["n"] else "تنتظر استراتيجيات تخلص اختبار مباشر"))
    if sn["curve"]:
        L.append("📈 منحنى التعلّم (نسبة الواعدة يوميًا): " + " → ".join("%s%%" % round(100 * d["yield"]) for d in sn["curve"]))
    L.append("🔎 كشف التدهور (CUSUM) يراقب كل استراتيجية على الهواء · 🧬 تهجين جيني + طفرات · 🪞 تأمل ودروس كل ساعتين%s"
             % (" (بـ Qwen 3.5)" if c.router.enabled and c.router.models else ""))
    les = c.st.rows("SELECT ts, msg FROM activity WHERE kind IN ('knowledge','learning') ORDER BY id DESC LIMIT 5")
    if les:
        L.append("\n<b>آخر الدروس:</b>")
        L += ["• %s" % e(m[:150]) for _, m in les]
    if not fam:
        L.append("\nلسا ما فيه نتائج — يتعلّم بعد أول تجارب (يحتاج بيانات كافية).")
    kb = [[x.B("🪞 تأمل الحين (دروس + فرضيات)", "ai:rf")]] if x.adm else []
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_skills(x, arg):
    c = x.core
    if arg:
        sk = c.skills.get(arg) or (c.skills.get(arg, 1))
        if not sk:
            return "مهارة غير موجودة", [back(x.B, "ai:sk")]
        t = sk["tests"] or {}
        L = ["🧩 <b>%s</b> (%s v%d)" % (e(sk["name"]), e(sk["id"]), sk["version"]), "📝 %s" % e(sk["descr"]), "🎯 الهدف: %s" % e(sk["goal"]),
             "📥 المدخلات: شموع (t,o,h,l,c) · 📤 المخرجات: قيمة لكل شمعة" if sk["kind"] == "feature" else "🛠 أداة نظام",
             "📚 المصدر: %s · الثقة: %.0f%% · بواسطة: %s" % (e(sk["source"]), 100 * (sk["confidence"] or 0), e(sk["author"])),
             "✅ الحالة: %s" % e(sk["status"]), "🧪 الاختبارات: %s" % e(", ".join("%s=%s" % (a, "✓" if b is True else b) for a, b in (t.get("checks") or {}).items()) or t.get("note", "—")),
             "📈 الأداء: %s" % e(sk["perf"] or "لسا")]
        if sk.get("code"):
            L.append("<pre>%s</pre>" % e(sk["code"][:900]))
        return "\n".join(L), [back(x.B, "ai:sk")]
    rows = c.skills.listing(80)
    st = c.skills.stats()
    L = ["🧩 <b>مكتبة المهارات</b> — %d معتمدة · %d مولّدة · %d فشلت (محفوظة)" % (st["approved"], st["generated"], st["failed"]),
         "ما تنعتمد أي مهارة بدون اختبارات: الطول، القيم، الحتمية، وعدم رؤية المستقبل.", ""]
    kb, row = [], []
    for sid, ver, nm, kind, status, src, conf, author in rows:
        ic = "✅" if status == "approved" else "❌" if status == "failed" else "🧪"
        if kind == "feature":
            row.append(x.B("%s %s" % (ic, nm[:22]), "ai:sk:" + sid))
            if len(row) == 2:
                kb.append(row)
                row = []
        else:
            L.append("🛠 %s" % e(nm))
    if row:
        kb.append(row)
    if x.adm:
        kb.append([x.B("🛠 اصنع مهارة جديدة الحين", "ai:sx")])
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_knowledge(x, arg):
    c = x.core
    stt = c.mem.stats()
    kind = arg or None
    rows = c.st.rows("SELECT id, ts, kind, title, source, confidence, version FROM knowledge WHERE status='active'%s ORDER BY id DESC LIMIT 10" %
                     (" AND kind=?" if kind else ""), (kind,) if kind else ())
    L = ["📚 <b>قاعدة المعرفة</b> — %d معلومة نشطة (%d إصدار محفوظ)" % (stt["total"], stt["versions"]),
         "الأنواع منفصلة: مثبتة / تجريبية / فرضية / رأي / غير مؤكدة / مدحوضة. كل معلومة بمصدرها وتاريخها وثقتها.", ""]
    L += ["#%d %s <b>%s</b>\n   📎 %s · ثقة %.0f%% · v%d · %s" % (i, e(KINDS.get(kd, kd)), e(t[:140]), e(src[:60]), 100 * (cf or 0), v, ago(ts))
          for i, ts, kd, t, src, cf, v in rows] or ["لسا فاضية."]
    kb = [[x.B("%s %d" % (KINDS.get(kd, kd), n), "ai:kb:" + kd) for kd, n in list(stt["by_kind"].items())[i:i + 3]] for i in range(0, len(stt["by_kind"]), 3)]
    kb.append([x.B("🔎 بحث بالمعنى", "ai:ks")])
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_research(x, arg):
    c = x.core
    srcs = c.research.sources(10)
    last = c.st.one("SELECT finished, result FROM tasks WHERE kind='research' AND status='done' ORDER BY id DESC LIMIT 1")
    L = ["🔬 <b>مركز البحث</b>", "المصادر: arXiv (أوراق علمية مفتوحة) · Wikipedia · ملفاتك بمجلد <code>inbox</code> (txt/md).",
         "الإنترنت للبحث: %s · آخر خطأ: %s" % ("مسموح" if c.online else "مقفل من الإعدادات", e(c.research.last_err or "لا")),
         "💡 الفرضيات: %d جديدة · %d تحت الاختبار · %d مدعومة · %d مدحوضة" % tuple(
             c.st.val("SELECT COUNT(*) FROM hypotheses WHERE status=?", (s_,), 0) for s_ in ("new", "testing", "supported", "refuted"))]
    if last:
        r = jl(last[1], {})
        L.append("آخر دورة %s: %s مستند · %s معرفة جديدة · %s فرضية (%s)" % (ago(last[0]), r.get("docs"), r.get("knowledge"), r.get("hypotheses"), e(r.get("source"))))
    from .research import TOPIC_AR
    rn = c.st.kv_get("research_now") or {}
    if rn:
        L.append("🔎 الحين/آخر موضوع: «%s» [%s] — %s" % (e(rn.get("q")), e(TOPIC_AR.get(rn.get("cat"), rn.get("cat"))), e(rn.get("why"))))
    ag = c.research.agenda()
    L.append("📋 أجندة البحث (من الفجوات ونقاط الضعف): %s" % ("، ".join("«%s»" % e(a["q"]) for a in ag[:4]) or "فاضية — يختار الفئة بسحب Thompson من عائدها"))
    ty = c.research.topic_yield()
    if ty:
        L.append("📊 عائد الفئات (فرضيات صمدت/انحسمت): " + " · ".join("%s %d/%d" % (e(TOPIC_AR.get(k, k)), v["supported"], v["tested"]) for k, v in ty.items()))
    L.append("♻️ مرات استخدم المعرفة الموجودة بدل بحث جديد: %d · 🔁 فرضيات تأكدت من أكثر من مصدر: %d" % (
        int(c.st.kv_get("research_reuse", 0) or 0), c.st.val("SELECT COUNT(*) FROM hypotheses WHERE COALESCE(sources,1)>1", (), 0)))
    L.append("\n<b>آخر المصادر (الموثوقية):</b>")
    L += ["• [%s %.0f%%] %s" % (e(tp), 100 * (rel or 0), e((t or u)[:90])) for u, t, tp, rel, f, n in srcs] or ["• لسا ما فيه"]
    hy = c.st.rows("SELECT text, status FROM hypotheses ORDER BY id DESC LIMIT 5")
    if hy:
        L.append("\n<b>آخر الفرضيات:</b>")
        L += ["• [%s] %s" % (e(s_), e(t[:120])) for t, s_ in hy]
    kb = [[x.B("🔬 ابحث الحين", "ai:rx")]] if x.adm else []
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_lab(x, arg):
    c = x.core
    st = dict(c.st.rows("SELECT status, COUNT(*) FROM strategies GROUP BY status"))
    L = ["⚗️ <b>مختبر الاستراتيجيات</b>", "المسار: مبتكر ← ناقد ← تصميم تجربة ← اختبار البحث ← إحصاء ← مخاطر ← العينة المحجوزة ← إحصاء ← مخاطر ← قرار القائد",
         " · ".join("%s %d" % (STATUS_AR.get(k, k), v) for k, v in sorted(st.items(), key=lambda z: -z[1])) or "لسا ما فيه", ""]
    since = time.time() - 7 * 86400
    srch = c.st.val("SELECT COUNT(*) FROM experiments WHERE stage='search' AND sandbox=0 AND status='done' AND ts>?", (since,), 0)
    if srch:
        ins = c.st.val("SELECT COUNT(*) FROM experiments WHERE stage='search' AND sandbox=0 AND verdict='insufficient_data' AND ts>?", (since,), 0)
        ff = c.st.val("SELECT COUNT(*) FROM experiments WHERE stage='search' AND sandbox=0 AND design LIKE '%freq_fit%' AND ts>?", (since,), 0)
        L.insert(3, "🎯 آخر 7 أيام: %d اختبار بحث · ضاع %d%% «بيانات غير كافية» · %d فكرة انضبط تكرارها قبل الاختبار (من فترة التعدين بس)" % (
            srch, round(100.0 * ins / srch), ff))
    rows = c.st.rows("SELECT id, name, status FROM strategies WHERE status IN ('live','forward','validated','promising','risk_vetoed','suspended') "
                     "ORDER BY CASE status WHEN 'live' THEN 0 WHEN 'forward' THEN 1 WHEN 'validated' THEN 2 WHEN 'promising' THEN 3 ELSE 4 END, id DESC LIMIT 10")
    kb = [[x.B("%s %s" % (STATUS_AR.get(s_, s_), n[:38]), "ai:st:%d" % i)] for i, n, s_ in rows]
    if not rows:
        L.append("لسا ما فيه استراتيجية واعدة. هذا طبيعي: أغلب الأفكار ما فيها أفضلية حقيقية، والنظام يرفضها بدل ما يخدعك.")
    last = c.st.rows("SELECT id, name, status FROM strategies ORDER BY id DESC LIMIT 5")
    L.append("<b>آخر المبتكَر:</b>")
    L += ["• %s — %s" % (e(n[:90]), e(STATUS_AR.get(s_, s_))) for i, n, s_ in last]
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_strategy(x, sid):
    c = x.core
    st = c.strat(int(sid)) if str(sid).isdigit() else None
    if not st:
        return "غير موجودة", [back(x.B, "ai:sl")]
    L = ["⚗️ <b>%s</b>" % e(st["name"]), "الحالة: <b>%s</b> · الأصل: %s · بواسطة %s · الجيل %d" % (
        e(STATUS_AR.get(st["status"], st["status"])), e(st["origin"]), e(st["agent"]), st["generation"]),
         "<code>%s</code>" % e(json.dumps(st["spec"], ensure_ascii=False)[:500])]
    for stage, m in st["metrics"].items():
        L.append("📊 %s: %s صفقة · فوز %s%% (ثقة ≥%s%%) · تعادل %s%% · EV %+.3f · تراجع %s · ثبات %s · p=%s" % (
            e(stage), m.get("n"), m.get("wr"), m.get("wilson_lo"), m.get("breakeven"), m.get("ev") or 0, m.get("max_dd"), m.get("fold_pos"), m.get("p_value")))
    L.append("\n<b>الأدلة (التجارب):</b>")
    for i, stage, v, notes in c.st.rows("SELECT id, stage, verdict, notes FROM experiments WHERE strategy_id=? AND sandbox=0 ORDER BY id", (st["id"],)):
        L.append("#%d %s %s: %s" % (i, VERDICT.get(v, "•"), e(stage), e((notes or "")[:120])))
    if st["status"] in ("forward", "live"):
        fw = c.forward_stats(st["id"])
        L.append("\n📡 مباشر (اختبار): %d صفقة · فوز %s%% · EV %+.3f" % (fw["n"], fw["wr"], fw["ev"]))
    if st["notes"]:
        L.append("📝 %s" % e(st["notes"][:300]))
    kb = []
    if x.adm and st["status"] in ("promising", "validated"):
        kb.append([x.B("📡 اختبار مباشر على الهواء (بدون فلوس)", "ai:sf:%d" % st["id"])])
    if x.adm and st["status"] in ("forward", "live"):
        kb.append([x.B("⏹ إيقاف الاستراتيجية", "ai:ss:%d" % st["id"])])
    kb.append(back(x.B, "ai:sl"))
    return "\n".join(L), kb


def page_backtests(x, arg):
    rows = x.core.st.rows("SELECT e.id, e.ts, e.stage, e.verdict, e.result, s.name FROM experiments e LEFT JOIN strategies s ON s.id=e.strategy_id "
                          "WHERE e.stage IN ('search','holdout') AND e.sandbox=0 AND e.status='done' ORDER BY e.id DESC LIMIT 10")
    L = ["🧪 <b>الاختبار التاريخي</b>", "بدون تسرّب مستقبل · دخول بعد 5ث بسعر حقيقي · عائد المنصة · صفقات غير متداخلة · Walk-Forward على 3 فترات · "
         "عينة محجوزة 25%% · مجموعة ضابطة عشوائية · تصحيح الاختبارات المتعددة. الحدود: %d صفقة للبحث، %d للمحجوزة." % (
             security.LIMITS["min_trades_validation"], security.LIMITS["min_trades_holdout"]), ""]
    for i, ts, stage, v, res, nm in rows:
        r = jl(res, {})
        L.append("#%d %s <b>%s</b> [%s]\n   %s صفقة · فوز %s%% · EV %+.3f · ضابطة %+.3f · %s" % (
            i, VERDICT.get(v, "•"), e((nm or "")[:60]), e(stage), r.get("n"), r.get("wr"), r.get("ev") or 0, (r.get("control") or {}).get("ev") or 0,
            "بيانات حقيقية" if r.get("real_data") else "محاكاة"))
    if not rows:
        L.append("لسا ما فيه اختبارات.")
    return "\n".join(L), [back(x.B)]


def page_live(x, arg):
    c = x.core
    rows = c.st.rows("SELECT id, name, status FROM strategies WHERE status IN ('forward','live') ORDER BY status DESC, id")
    sig = c.st.rows("SELECT ts, sym, dir, h, result, mode, uid FROM live_signals ORDER BY id DESC LIMIT 8")
    L = ["💹 <b>التداول المباشر</b>",
         "• «اختبار مباشر»: الاستراتيجية المثبتة تتابع الأسعار الحية وتسجل إشاراتها ونتائجها بدون فلوس (أقل شي %d صفقة)." % security.LIMITS["min_forward_trades"],
         "• «تنفيذ»: لو نجحت مباشر، تدخل صفقات على <b>الحساب المربوط</b> (ديمو، أو حقيقي لو صاحبه وافق) للحسابات المفعّلة — بعد فحص مدير المخاطر لكل صفقة.",
         "• حدود الذكاء الحالية: %s صفقة/ساعة · %s مفتوحة · توقف عند %.0f%% من حد خسارتك اليومي (لو حاط حد) — 0 = بدون حد." % (
             security.LIMITS["ai_max_trades_hour"] or "∞", security.LIMITS["ai_max_open"] or "∞", 100 * security.LIMITS["ai_daily_loss_frac"]),
         "", "حسابك: تنفيذ صفقات الذكاء %s" % ("<b>مفعّل ✅</b>" if x.acc["ai_trade"] else "مطفي"), ""]
    for i, n, s_ in rows:
        fw = c.forward_stats(i)
        L.append("%s <b>%s</b>: %d صفقة مباشرة · فوز %s%% · EV %+.3f" % ("💹" if s_ == "live" else "📡", e(n[:60]), fw["n"], fw["wr"], fw["ev"]))
    if not rows:
        L.append("ما فيه استراتيجية مثبتة حاليًا — فما فيه تنفيذ. (النظام ما يتداول بأفكار ما أثبتت نفسها.)")
    if sig:
        L.append("\n<b>آخر الإشارات:</b>")
        L += ["%s %s %s %ds → %s [%s%s]" % (ago(ts), e(sym), "⬆️" if d == "BUY" else "⬇️", h, e(r or "⏳"), "تنفيذ" if m == "exec" else "اختبار",
                                          (" " + e(u)) if u else "") for ts, sym, d, h, r, m, u in sig]
    kb = [[x.B("⏹ إيقاف تنفيذ الذكاء على حسابي" if x.acc["ai_trade"] else "✅ فعّل تنفيذ الذكاء على حسابي", "ai:lt")]]
    kb += [[x.B(n[:45], "ai:st:%d" % i)] for i, n, s_ in rows[:5]]
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_perf(x, arg):
    c = x.core
    ag = sorted(c.agent_objs(), key=lambda a: -(a.stats.get("rating") or -1))
    L = ["📈 <b>تحليل الأداء</b>", "<b>تقييم الوكلاء</b> (40% موثوقية + 60% جودة النتائج حيث تنقاس):"]
    L += ["• %s: %s (أنجز %d · فشل %d%s)" % (e(a.name[:34]), a.stats.get("rating", "—"), a.stats.get("done", 0), a.stats.get("failed", 0),
                                          (" · جودة %.0f%%" % (100 * a.stats["quality"])) if a.stats.get("quality") is not None else "") for a in ag if a.status == "active"]
    by = c.st.rows("SELECT origin, COUNT(*), SUM(CASE WHEN status IN ('promising','validated','forward','live') THEN 1 ELSE 0 END) FROM strategies "
                   "WHERE status NOT IN ('draft','critic_ok') GROUP BY origin")
    if by:
        L.append("\n<b>مصدر الاستراتيجيات ← نسبة الواعدة:</b>")
        L += ["• %s: %d/%d" % (e(o), p or 0, n) for o, n, p in by]
    ex = c.st.rows("SELECT uid, COUNT(*), SUM(result='win'), SUM(result='loss') FROM live_signals WHERE mode='exec' GROUP BY uid")
    if ex:
        L.append("\n<b>صفقات الذكاء المنفّذة:</b>")
        L += ["• %s: %d صفقة · ✅%d ❌%d" % (e(u), n, w or 0, lo or 0) for u, n, w, lo in ex]
    return "\n".join(L), [back(x.B)]


def page_memory(x, arg):
    c = x.core
    s = c.mem.stats()
    stm = c.mem.stm_get(limit=6)
    L = ["🗂 <b>مستكشف الذاكرة</b> (محلية بالكامل — <code>zintchi_ai.db</code>)",
         "1️⃣ قصيرة المدى (STM): %d عنصر فعّال" % s["stm"], "2️⃣ طويلة المدى (LTM): %d معلومة · %d إصدار" % (s["total"], s["versions"]),
         "3️⃣ ذاكرة التجارب: %d تجربة (%d فاشلة — ما تنحذف)" % (s["experiments"], s["failed"]), "4️⃣ ذاكرة المهارات: %d مهارة معتمدة" % s["skills"],
         "البحث بالمعنى: متجهات محلية%s · منع التكرار: تطابق ≥ %.0f%%" % (" + Embedding من Ollama" if c.router.embed_model else "", 100 * c.mem.dedupe), ""]
    if stm:
        L.append("<b>آخر ما في الذاكرة القصيرة:</b>")
        L += ["• %s [%s] %s" % (e(a), e(k), e(str(v)[:100])) for ts, a, k, v in stm]
    kb = [[x.B("🔎 بحث بالمعنى", "ai:ks"), x.B("📚 المعرفة", "ai:kb")]]
    if x.adm:
        kb.append([x.B("💾 نسخة احتياطية الحين", "ai:bk")])
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_evolution(x, arg):
    c = x.core
    rows = c.evo.history(10)
    L = ["🧬 <b>سجل التطور الذاتي</b>", "نسخة احتياطية ← تغيير متغيّر واحد مسموح ← تجربة معزولة بنفس البذرة والبيانات ← قبول لو أفضل وإلا رجوع تلقائي.",
         "• حدود الذكاء تتضبط من نتائج صفقاته الفعلية (تتشدد لو خسر، تتوسّع بحذر لو ربح). معايير الإثبات تتشدد بس.",
         "• تعديل الكود نفسه: صفحة «🧬💻 تطوير الكود».",
         "🔒 ما يلمسه أبدًا: حدود حسابك أنت، المفاتيح والتوكنات، صلاحيات الحسابات، موافقة الحساب الحقيقي، والحارس.",
         "الإعداد الحالي: <code>%s</code>" % e(json.dumps(c.cfg)), ""]
    L += ["#%d %s %s: %s (%s → %s)" % (i, ago(ts), {"accepted": "✅", "rolled_back": "↩️", "auto_rollback": "↩️⚠️", "reverted": "↩️👤"}.get(s_, s_), e(ch),
                                      so, sn) for i, ts, ch, so, sn, s_ in rows] or ["لسا ما صار تطوير."]
    kb = [[x.B("🧬 جرّب تطوير الحين", "ai:ex"), x.B("↩️ تراجع عن آخر تطوير", "ai:erb")]] if x.adm else []
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_code(x, arg):
    c = x.core
    cv = c.codevo
    stt = cv.status()
    rows = cv.history(10)
    llm = bool(c.router.enabled and c.router.models)
    L = ["🧬💻 <b>تطوير الكود الذاتي</b> — %s" % ("مفعّل" if c.code_evo and c.evo_enabled else "مطفي"),
         "اقتراح تعديل ← فحص ← نسخة معزولة من المشروع ← <b>كل اختبارات البوت</b> ← نجحت؟ نسخة احتياطية + تطبيق ← يشتغل بعد إعادة التشغيل "
         "← لو طاح أو زادت الأخطاء ← رجوع تلقائي.",
         "مصدر التعديلات: %s · وملفات JSON بمجلد <code>inbox/patches</code>." % (
             "النموذج اللغوي المحلي ✓" if llm else "⚠️ ما فيه نموذج لغوي (Ollama) — فما فيه توليد كود تلقائي"),
         "🔒 الحارس (ما يتعدّل): %s" % e("، ".join(stt["guardian"])),
         "اليوم: %d من %d تعديل" % (stt["today"], stt["max_day"])]
    if stt["pending"]:
        L.append("⏳ تعديل #%d ينتظر إعادة التشغيل." % stt["pending"]["id"])
    if stt["watch"]:
        L.append("👀 تعديل #%d تحت المراقبة من %s." % (stt["watch"]["id"], ago(stt["watch"]["boot"])))
    if stt["last_skip"]:
        L.append("آخر محاولة (%s): %s" % (ago(stt["last_skip"]["ts"]), e(stt["last_skip"]["why"])))
    L.append("")
    icons = {"applied": "🟡", "active": "✅", "failed_tests": "❌", "refused": "🔒", "rolled_back": "↩️", "auto_rollback": "↩️⚠️"}
    L += ["#%d %s %s %s [%s] %s" % (i, ago(ts), icons.get(s_, s_), e(f), e(src), e((w or "")[:90])) for i, ts, f, w, src, s_ in rows] or ["لسا ما صار تعديل كود."]
    kb = []
    if x.adm:
        kb.append([x.B("🧬 جرّب تطوير الكود الحين", "ai:cx"), x.B("↩️ تراجع عن آخر تعديل", "ai:crb")])
        kb.append([x.B("🔄 إعادة تشغيل (تطبيق التحديث)", "ai:rst"),
                   x.B("💻 تطوير الكود: %s" % ("✓" if c.code_evo else "✗"), "ai:tg:AI_CODE_EVOLVE")])
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_health(x, arg):
    c = x.core
    d = c.dashboard()
    errs = c.st.rows("SELECT ts, msg FROM activity WHERE kind IN ('error','research_error') ORDER BY id DESC LIMIT 6")
    L = ["🩺 <b>صحة النظام</b>", "العمّال: %d · مهام شغّالة %d · بالطابور %d" % (len([t for t in c.threads if t.is_alive()]), d["running"], d["queued"]),
         "فشل اليوم: %d مهمة · تكرار انمنع: %d · تعارض انمنع: %d · تأجيل لقلة الذاكرة: %d" % (d["failed_24h"], d["counters"]["dup"], d["counters"]["conflicts"],
                                                                                    d["res"]["deferred"]),
         "البيانات: %s" % ("✅ %d مجموعة صالحة (%d حقيقية)" % (d["data"]["n"], d["data"]["real"]) if d["data"]["ok"] else "⚠️ " + e(d["data"]["why"])),
         "طبقة التداول المباشر: %s" % ("✅ سليمة" if not d["live_err"] else "❗ " + e(d["live_err"]))]
    if errs:
        L.append("\n<b>آخر الأخطاء (ما تنخفى):</b>")
        L += ["• %s: %s" % (ago(ts), e(m[:160])) for ts, m in errs]
    return "\n".join(L), [back(x.B)]


def page_resources(x, arg):
    c = x.core
    r = c.res.snapshot()
    g = r.get("gpu") or {}
    m = c.router.status()
    L = ["🖥 <b>مراقب الموارد</b>", "RAM: %s متاح من %s · البوت يستخدم %s" % (mb(r["ram_free"]), mb(r["ram_total"]), mb(r["proc_mb"])),
         "GPU: %s" % ("%s · %s/%s · حمل %s%%" % (e(g.get("name")), mb(g.get("used")), mb(g.get("total")), g.get("util")) if g else "غير مكتشف (nvidia-smi)"),
         "المعالج: %d أنوية · الاستخدام: الجهاز %s · البوت %s" % (r["cpu"], "%s%%" % r["cpu_sys"] if r.get("cpu_sys") is not None else "—",
                                                               "%s%%" % r["cpu_proc"] if r.get("cpu_proc") is not None else "—"),
         "عمّال الذكاء: %d فعّال من %d · مهمة ثقيلة وحدة بنفس الوقت · نموذج لغوي واحد بنفس الوقت" % (r["active_workers"], r["workers"]),
         "الضغط: %s · تأجيل مهام قليلة الأولوية: %d" % (e(r["pressure"]) or "ما فيه ✅", r["deferred_low"]),
         "المهام الثقيلة تتأجل لو الذاكرة المتاحة أقل من %s (والنموذج أقل من %s)." % (mb(c.res.min_free_mb), mb(c.res.min_free_llm_mb)),
         "", "🤖 <b>النماذج المحلية (Ollama):</b> %s" % ("، ".join("%s (%sB)" % (e(a["name"]), a["b"]) for a in m["models"]) or "ما فيه — " + e(m["err"] or "مطفي")),
         "Embedding: %s" % e(m["embed"] or "—"),
         "النموذج المفضّل: <b>Qwen 3.5</b> · التنزيل التلقائي: %s" % e({"pulling": "⏬ ينزّل %s (يكمل بالخلفية)" % m["pull"]["model"],
                                                                     "done": "✅ جاهز", "failed": "❌ " + m["pull"]["err"][:80],
                                                                     "no_ollama": "Ollama مو مثبّت/مو شغّال"}.get(m["pull"]["state"], "—")),
         "<b>المقترح لجهازك (RTX 5060 + 16GB):</b>"]
    L += ["• <code>ollama pull %s</code> — %s" % (e(n), e(w)) for n, w in RECOMMENDED]
    return "\n".join(L), [back(x.B)]


def page_log(x, arg):
    rows = x.core.st.activity(16)
    L = ["📜 <b>سجل النشاط</b> (كل حدث برقم ووقت)", ""]
    L += ["#%d %s [%s%s] %s" % (i, time.strftime("%m-%d %H:%M:%S", time.localtime(ts)), e(k), ("·" + e(a)) if a else "", e(m[:170]))
          for i, ts, k, a, ref, m in rows]
    return "\n".join(L), [back(x.B)]


def page_settings(x, arg):
    c = x.core
    L = ["⚙️ <b>إعدادات الذكاء</b>", "النظام: %s · بحث الإنترنت: %s · النموذج اللغوي: %s · التطور الذاتي: %s" % (
        "شغّال" if c.enabled else "متوقف", "مسموح" if c.online else "مقفل", "مفعّل" if c.router.enabled else "مطفي", "مفعّل" if c.evo_enabled else "مطفي"),
         "", "📏 <b>حدود الذكاء الحالية</b> (التطور يضبطها بقواعد: معايير الإثبات تتشدد بس، وموافقة الحقيقي ثابتة):"]
    L += ["• %s = %s%s" % (e(k), e(v), "" if v == security.DEFAULT_LIMITS[k] else " (الأصل %s)" % e(security.DEFAULT_LIMITS[k]))
          for k, v in security.LIMITS.items()]
    kb = []
    if x.adm:
        kb += [[x.B("⏸ إيقاف النظام" if c.enabled else "▶️ تشغيل النظام", "ai:tg:AI_ENABLED"), x.B("🌐 بحث الإنترنت: %s" % ("✓" if c.online else "✗"), "ai:tg:AI_ONLINE")],
               [x.B("🤖 النموذج اللغوي: %s" % ("✓" if c.router.enabled else "✗"), "ai:tg:AI_LLM"), x.B("🧬 التطور: %s" % ("✓" if c.evo_enabled else "✗"), "ai:tg:AI_EVOLVE")],
               [x.B("💾 نسخة احتياطية", "ai:bk")]]
    else:
        L.append("\n(الإعدادات للمسؤول)")
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_search_prompt(x, arg):
    x.host.await_text(x.acc["uid"], "ai_search")
    return "🔎 اكتب الحين اللي تبي تبحث عنه بالذاكرة (بالعربي أو الإنجليزي)، مثل: <i>RSI oversold</i> أو <i>الارتداد للمتوسط</i>", [back(x.B, "ai:me")]


def search_reply(core, q):
    res = core.mem.search(q, k=8)
    L = ["🔎 <b>نتائج «%s»</b>" % e(q[:60]), ""]
    L += ["%s <b>%s</b> (تطابق %.0f%%)\n   📎 %s · ثقة %.0f%%" % (e(KINDS.get(r["kind"], r["kind"])), e(r["title"][:140]), 100 * r["score"], e(r["source"][:60]),
                                                             100 * (r["confidence"] or 0)) for r in res] or ["ما لقيت شي قريب."]
    return "\n".join(L)


# ================= أوامر المسؤول =================
def _pause(x, aid):
    ok, msg = x.core.factory.pause(aid, "يدوي من تيليجرام", by="admin:" + x.acc["uid"])
    return msg, "a", aid


def _resume(x, aid):
    ok, msg = x.core.factory.resume(aid, by="admin:" + x.acc["uid"])
    return msg, "a", aid


def _arb(x, aid):
    ok, msg = x.core.factory.rollback(aid, by="admin:" + x.acc["uid"])
    return msg, "a", aid


def _fx(x, arg):
    c = x.core
    n = 0
    for g in c.factory.detect_gaps():
        if g["type"] == "skill":
            n += bool(c.submit("skill_request", {"why": g["why"]}, 6, "admin", key="skill_request:admin:%d" % (time.time() // 60), agent="skill_creator"))
        else:
            n += bool(c.submit("agent_need", g, 6, "admin", key="agent_need:" + g["key"], agent="architect"))
    return ("أُرسلت %d مهمة للمصنع" % n) if n else "ما فيه فجوة جديدة (أو انطلبت قبل)", "fa", ""


def _sx(x, arg):
    t = x.core.submit("skill_request", {"why": "طلب يدوي من المسؤول"}, 6, "admin", key="skill_request:admin:%d" % (time.time() // 60), agent="skill_creator", heavy=True)
    return "🛠 صانع المهارات بدأ" if t else "انطلبت قبل شوي", "sk", ""


def _rx(x, arg):
    t = x.core.submit("research", {}, 7, "admin", key="research:admin:%d" % (time.time() // 60), agent="research")
    return "🔬 الباحث بدأ" if t else "انطلب قبل شوي", "rs", ""


def _ex(x, arg):
    t = x.core.submit("evolve_system", {}, 6, "admin", key="evolve_system:admin:%d" % (time.time() // 300), heavy=True)
    return "🧬 التطوير بدأ (يأخذ دقيقة)" if t else "انطلب قبل شوي", "ev", ""


def _erb(x, arg):
    ok, msg = x.core.evo.rollback_last("admin:" + x.acc["uid"])
    return msg, "ev", ""


def _cx(x, arg):
    t = x.core.submit("evolve_code", {}, 6, "admin", key="evolve_code:admin:%d" % (time.time() // 300), heavy=True)
    return "🧬💻 تطوير الكود بدأ (الاختبارات تاخذ دقيقة تقريبًا)" if t else "انطلب قبل شوي", "cd", ""


def _crb(x, arg):
    ok, msg = x.core.codevo.rollback(why="يدوي من المسؤول " + x.acc["uid"])
    return msg + (" — اضغط «إعادة تشغيل» عشان يطبّق" if ok else ""), "cd", ""


def _rst(x, arg):
    ok, msg = x.host.restart()
    return msg, "cd", ""


def _rf(x, arg):
    t = x.core.submit("reflect", {}, 6, "admin", key="reflect:admin:%d" % (time.time() // 120), agent="learning")
    return "🪞 التأمل بدأ" if t else "انطلب قبل شوي", "lc", ""


def _bk(x, arg):
    zp = x.core.backup("manual")
    return "💾 %s" % zp.replace("\\", "/").split("/")[-1], "me", ""


def _sf(x, sid):
    c = x.core
    st = c.strat(int(sid))
    if st and st["status"] in ("promising", "validated"):
        c.strat_set(st["id"], status="forward", notes="اختبار مباشر بقرار المسؤول (بدون فلوس — التنفيذ يحتاج نجاح الاختبار المباشر + المخاطر)")
        c.st.log("decision", "📡 المسؤول حوّل «%s» لاختبار مباشر (بدون فلوس)" % st["name"], agent="admin:" + x.acc["uid"], ref=st["id"])
        return "📡 صارت تحت الاختبار المباشر", "st", sid
    return "ما ينفع لهالحالة", "st", sid


def _ss(x, sid):
    c = x.core
    st = c.strat(int(sid))
    if st:
        c.strat_set(st["id"], status="suspended", notes="أوقفها المسؤول")
        c.st.log("decision", "⏹ المسؤول أوقف «%s»" % st["name"], agent="admin:" + x.acc["uid"], ref=st["id"])
    return "⏹ وقفت", "st", sid


def _tg(x, key):
    ok, msg = x.host.toggle_ai(key)
    return msg, "se", ""


ADMIN_ACTIONS = {"ap": _pause, "ar": _resume, "arb": _arb, "fx": _fx, "sx": _sx, "rx": _rx, "ex": _ex, "erb": _erb, "bk": _bk, "sf": _sf, "ss": _ss, "tg": _tg,
                 "cx": _cx, "crb": _crb, "rst": _rst, "rf": _rf}
PAGE_FN = {"": page_dashboard, "ag": page_agents, "a": page_agent, "fa": page_factory, "cv": page_conv, "lc": page_learning, "sk": page_skills,
           "kb": page_knowledge, "rs": page_research, "sl": page_lab, "st": page_strategy, "bt": page_backtests, "lv": page_live, "pa": page_perf,
           "me": page_memory, "ev": page_evolution, "cd": page_code, "hl": page_health, "rm": page_resources, "log": page_log, "se": page_settings, "ks": page_search_prompt}


# ================= 🧬 مركز التطور (5.3) =================
EVO_PAGES = [("ai:wl", "📚 التعلّم المستمر"), ("ai:iq", "🧪 مقياس الذكاء المستقل"), ("ai:wm", "🌍 نموذج العالم"), ("ai:mx", "🧬 مصفوفة التطور"), ("ai:now", "⚡ وش يسوي الحين"), ("ai:ie", "🧬🧠 تطور الذكاء"), ("ai:rs", "🔬 البحث الذاتي"), ("ai:fa", "🏭 مصنع الوكلاء"),
             ("ai:pf", "📊 أداء الوكلاء"), ("ai:db", "🗣 نقاش الوكلاء"), ("ai:sv", "📈 تطور الاستراتيجيات"), ("ai:sk", "🧩 تطور المهارات"),
             ("ai:me", "🗂 مستكشف الذاكرة"), ("ai:xc", "🧪 مركز التجارب"), ("ai:cd", "🧬💻 تطوير الكود"), ("ai:rk", "🛡 ذكاء المخاطر"),
             ("ai:rm", "🖥 الموارد"), ("ai:log", "📜 السجل المباشر")]


def _wr(m):
    from .analytics import fmt
    return fmt(m)


def _ci(d):
    if not d:
        return "—"
    return "%.1f%% (n=%d، ثقة %.0f–%.0f%%)%s" % (d["rate"], d["n"], d["ci"][0], d["ci"][1], " ⚠️ عينة صغيرة" if d["small"] else "")


def page_evo_center(x, arg):
    c = x.core
    xs = c.xlab.stats()
    cyc = dict(c.st.rows("SELECT status, COUNT(*) FROM dev_cycles GROUP BY status"))
    weak = [k for k, v in c.diag.latest().items() if v["weak"]]
    from .diagnostics import METRIC_AR
    L = ["🧬 <b>مركز التطور الذاتي</b>", "كل رقم هنا من قاعدة البيانات — النتائج السلبية تنعرض مثل الإيجابية.",
         "🩺 نقاط ضعف حالية: %s" % ("، ".join(METRIC_AR.get(w, w) for w in weak) or "ما فيه (أو البيانات ما تكفي للحكم)"),
         "🔁 دورات التطوير: %s" % (" · ".join("%s %d" % (k, v) for k, v in cyc.items()) or "لسا"),
         "🧪 تجارب التحسين: %s" % (" · ".join("%s %d" % (k, v) for k, v in xs.items()) or "لسا"),
         "🗣 نقاشات: %(n)d (ادخل %(take)d · جولتين %(two_rounds)d · محسومة %(settled)d)" % c.debate.stats()]
    kb, row = [], []
    for cb, nm in EVO_PAGES:
        row.append(x.B(nm, cb))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append(back(x.B))
    return "\n".join(L), kb


def page_now(x, arg):
    c = x.core
    run = c.st.rows("SELECT kind, agent, started FROM tasks WHERE status='running' ORDER BY started")
    q = c.st.rows("SELECT kind, COUNT(*) FROM tasks WHERE status='queued' GROUP BY kind ORDER BY 2 DESC LIMIT 6")
    rn = c.st.kv_get("research_now") or {}
    from .research import TOPIC_AR
    L = ["⚡ <b>وش يسوي النظام الحين</b>", "<b>شغّال:</b>"]
    L += ["• %s ← %s (من %s)" % (e(k), e(a), ago(t)) for k, a, t in run] or ["• ولا مهمة بهاللحظة (ينتظر الدورة الجاية)"]
    L.append("<b>بالطابور:</b> " + (" · ".join("%s %d" % (e(k), n) for k, n in q) or "فاضي"))
    if rn:
        L.append("🔬 <b>يبحث عن:</b> «%s» [%s] — %s %s" % (e(rn.get("q")), e(TOPIC_AR.get(rn.get("cat"), rn.get("cat"))), e(rn.get("why")), ago(rn.get("ts"))))
    oc = c.st.rows("SELECT id, problem, status, stages FROM dev_cycles WHERE status IN ('open','applied','waiting') ORDER BY updated DESC LIMIT 3")
    if oc:
        L.append("🧬 <b>يطوّر:</b>")
        for i, p, s_, sg in oc:
            st_ = jl(sg, [])
            L.append("• #%d %s ← المرحلة: %s" % (i, e(p[:90]), e(st_[-1]["s"] if st_ else "—")))
    le = c.st.one("SELECT id, metric, decision, ts FROM improvements ORDER BY id DESC LIMIT 1")
    if le:
        L.append("🧪 آخر تجربة: #%d %s ← %s (%s)" % (le[0], e(le[1]), e(le[2]), ago(le[3])))
    ld = c.st.one("SELECT id, sym, decision, p_final, breakeven, ts FROM debates ORDER BY id DESC LIMIT 1")
    if ld:
        L.append("🗣 آخر نقاش: #%d %s ← %s (%.1f%% مقابل %.1f%%) %s" % (ld[0], e(ld[1]), "ادخل" if ld[2] == "take" else "لا", 100 * ld[3], 100 * ld[4], ago(ld[5])))
    lc = c.st.one("SELECT id, file, status, ts FROM code_versions ORDER BY id DESC LIMIT 1")
    if lc:
        L.append("💻 آخر تعديل كود: #%d %s ← %s (%s)" % (lc[0], e(lc[1]), e(lc[2]), ago(lc[3])))
    Y = c.st.kv_get("sched") or {}
    if Y:
        L.append("🧠 <b>الجدولة المتعلّمة</b> (عائد كل مصدر أفكار ← فاصله): البحث ×%s · التطوير ×%s %s" % (
            Y.get("research", 1.0), Y.get("evolve", 1.0), "(أقل من 1 = يتكرر أكثر لأنه منتج)"))
        bo = Y.get("by_origin") or {}
        if bo:
            L.append("   " + " · ".join("%s %d/%d" % (e(o), v[1], v[0]) for o, v in sorted(bo.items(), key=lambda z: -z[1][0])[:6]))
    led = c.st.rows("SELECT kind, COUNT(*), SUM(finished-started), SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) FROM tasks "
                    "WHERE finished > ? AND started IS NOT NULL GROUP BY kind ORDER BY 3 DESC LIMIT 6", (time.time() - 86400,))
    if led:
        L.append("⏱ <b>وين راح وقت المعالج</b> (24 ساعة): " + " · ".join(
            "%s %d× %.0fث%s" % (e(k), n, t or 0, (" ❗%d" % f) if f else "") for k, n, t, f in led))
    ag = [a for a in c.agent_objs() if a.kind == "specialist" and a.status in ("active", "trial")]
    L.append("🏭 متخصصين نشطين: %d من حد %d (حسب الموارد)" % (len(ag), c.factory.cap()))
    L.append("\n📜 <b>السجل المباشر:</b>")
    L += ["%s [%s] %s" % (time.strftime("%H:%M:%S", time.localtime(ts)), e(k), e(m[:120])) for i, ts, k, a, ref, m in c.st.activity(10)]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:now")], back(x.B, "ai:ec")]


def page_intel(x, arg):
    c = x.core
    from .diagnostics import METRIC_AR, STAGE_AR
    L = ["🧬🧠 <b>تطور الذكاء — التشخيص الذاتي</b>", "يقيس جودة تفكيره كل ساعة ← نقطة ضعف ← سبب ← تجربة ← يتبنّى اللي ثبت ← يتحقق على بيانات جديدة ← يرجع لو ساء.", ""]
    for k, v in c.diag.latest().items():
        L.append("%s <b>%s</b>: %s" % ("🔴" if v["weak"] else "🟢" if v["value"] is not None else "⚪", e(METRIC_AR.get(k, k)), e(v["detail"])))
    L.append("\n<b>دورات التطوير:</b>")
    kb = []
    for cy in c.diag.cycles(6):
        L.append("#%d [%s] %s — %d مرحلة" % (cy["id"], e(cy["status"]), e(cy["problem"][:80]), len(cy["stages"])))
        kb.append([x.B("🔁 دورة #%d" % cy["id"], "ai:cy:%d" % cy["id"])])
    if len(L) and L[-1] == "<b>دورات التطوير:</b>":
        L.append("لسا ما فيه — تبدأ لما يلقى نقطة ضعف بعينة كافية.")
    _ = STAGE_AR
    if x.adm:
        kb.append([x.B("🩺 شخّص الحين", "ai:dg")])
    kb.append(back(x.B, "ai:ec"))
    return "\n".join(L), kb


def page_cycle(x, cid):
    from .diagnostics import STAGE_AR
    cy = x.core.diag.cycle(int(cid or 0))
    if not cy:
        return "ما لقيت الدورة", [back(x.B, "ai:ie")]
    L = ["🔁 <b>دورة تطوير #%d</b> — %s" % (cy["id"], e(cy["status"])), e(cy["problem"]), "القيمة عند البداية: %s" % e(cy["value0"]), ""]
    L += ["%s <b>%s</b>: %s" % (time.strftime("%m-%d %H:%M", time.localtime(s_["t"])), e(STAGE_AR.get(s_["s"], s_["s"])), e(s_["d"])) for s_ in cy["stages"]]
    return "\n".join(L), [back(x.B, "ai:ie")]


def page_xc(x, arg):
    c = x.core
    L = ["🧪 <b>مركز التجارب (تحسين النظام نفسه)</b>", "كل تجربة: مشكلة ← فرضية ← طريقة ← بيانات ← ذراعين (أساس/مرشّح) بنفس البذور ← قرار ← حفظ. المقبول والمرفوض والمرجوع عنه كله هنا.", ""]
    rows = c.xlab.history(12)
    for i, ts, metric, dec, b, r, w, n, stt, prob in rows:
        L.append("#%d %s %s <b>%s</b>: أساس %s ← مرشّح %s · فاز %s/%s · %s" % (
            i, ago(ts), {"adopt": "✅", "reject": "❌", "insufficient_data": "⚪", "refused": "🔒"}.get(dec, "•"), e(metric),
            "—" if b is None else "%.4f" % b, "—" if r is None else "%.4f" % r, w if w is not None else "—", n if n is not None else "—",
            {"rolled_back": "↩️ انرجع عنه", "applied": "مطبّق", "done": "منتهي", "running": "شغّالة"}.get(stt, stt)))
    if not rows:
        L.append("لسا ما فيه تجارب تحسين — تبدأ من التشخيص الذاتي.")
    return "\n".join(L), [back(x.B, "ai:ec")]


def page_debates(x, arg):
    c = x.core
    from .debate import ROLE_AR
    acc = c.debate.role_accuracy()
    W = c.debate.weights()
    L = ["🗣 <b>نقاش الوكلاء</b>", "6 أدوار تناقش كل إشارة. القرار = أدلة موزونة بالجودة (العينة، خارج العينة، حقيقية) × دقة الدور — مو تصويت.",
         "الإحصاء: %(n)d نقاش · ادخل %(take)d · احتاج جولة ثانية %(two_rounds)d · محسوم %(settled)d" % c.debate.stats(), "",
         "<b>دقة كل دور على النتائج الفعلية</b> (Brier: أقل = أدق، 0.25 = عملة):"]
    L += ["• %s: %.4f (n=%d) · الوزن %.2f" % (e(ROLE_AR.get(r, r)), v["brier"], v["n"], W.get(r, 1.0)) for r, v in acc.items()] or ["• لسا ما انحسم شي"]
    kb = []
    rows = c.st.rows("SELECT id, ts, sym, decision, p_final, breakeven, confidence, rounds, outcome FROM debates ORDER BY id DESC LIMIT 6")
    if rows:
        L.append("\n<b>آخر النقاشات:</b>")
    for i, ts, sym, d, p, be, cf, rd, oc in rows:
        L.append("#%d %s %s ← %s %.1f%% (التعادل %.1f%%، ثقة %.2f، %d جولة) %s" % (i, ago(ts), e(sym), "✅ادخل" if d == "take" else "⛔لا", 100 * p, 100 * be, cf,
                                                                            rd, ("النتيجة: " + e(oc)) if oc else "⏳"))
        kb.append([x.B("🗣 نقاش #%d" % i, "ai:dx:%d" % i)])
    kb.append(back(x.B, "ai:ec"))
    return "\n".join(L), kb


def page_debate(x, did):
    from .debate import ROLE_AR
    r = x.core.st.one("SELECT id, ts, strategy_id, sym, dir, rounds, opinions, decision, p_final, breakeven, confidence, reasons, outcome FROM debates WHERE id=?",
                      (int(did or 0),))
    if not r:
        return "ما لقيت النقاش", [back(x.B, "ai:db")]
    L = ["🗣 <b>نقاش #%d</b> — استراتيجية #%d على %s (%s)" % (r[0], r[2], e(r[3]), e(r[4])), ""]
    for o in jl(r[6], []):
        L.append("<b>%s</b>%s: %s" % (e(ROLE_AR.get(o["role"], o["role"])), " (جولة 2)" if o.get("round") else "", e(o.get("text", ""))))
        if o.get("weak"):
            L.append("   ⚠️ " + e("؛ ".join(o["weak"])[:200]))
        if o.get("p") is not None and o["role"] != "final":
            L.append("   احتمال %.1f%% · جودة الدليل %.2f" % (100 * o["p"], o.get("q", 0)))
    L.append("\n<b>القرار:</b> %s · احتمال %.1f%% مقابل تعادل %.1f%% · ثقة %.2f" % ("✅ ادخل" if r[7] == "take" else "⛔ لا", 100 * r[8], 100 * r[9], r[10]))
    L += ["• " + e(z) for z in jl(r[11], [])]
    L.append("النتيجة الفعلية: %s" % e(r[12] or "لسا"))
    return "\n".join(L), [back(x.B, "ai:db")]


def page_strat_evo(x, arg):
    c = x.core
    from .lab import REGIMES
    lg = c.analytics.strategy_league(8)
    con = c.analytics.concentration()
    L = ["📈 <b>تطور الاستراتيجيات</b>", "دوري بثلاث مراحل: البحث (داخل العينة) · المحجوزة (خارج العينة) · المباشر. فجوة كبيرة بين البحث والمحجوزة = إفراط تحسين.",
         "الاعتماد على وحدة: %s" % ("أكبر استراتيجية %.0f%% من %d صفقة تنفيذ (%d استراتيجية)" % (100 * con["top_share"], con["n"], con["strategies"]) if con["n"] else "ما فيه تنفيذ بعد"),
         ""]
    kb = []
    for r in lg:
        se, ho = r["search"], r["holdout"]
        L.append("<b>#%d</b> [%s · جيل %d%s] %s" % (r["id"], e(STATUS_AR.get(r["status"], r["status"])), r["gen"] or 0,
                                                ("، من #%d" % r["parent"]) if r["parent"] else "", e(r["name"][:60])))
        L.append("   بحث: %s · محجوزة: %s" % ("فوز %s%% n=%s EV %s" % (se.get("wr"), se.get("n"), se.get("ev")) if se else "—",
                                            "فوز %s%% n=%s EV %s [%s–%s%%]" % (ho.get("wr"), ho.get("n"), ho.get("ev"), ho.get("wilson_lo"), ho.get("wilson_hi")) if ho else "—"))
        L.append("   مباشر: %s%s" % (_wr(r["live"]), (" · فجوة %.3f" % r["oos_gap"]) if r["oos_gap"] is not None else ""))
        rg = r["regimes"]
        if rg:
            L.append("   حسب نظام السوق: " + " · ".join("%s %s%% (n=%d)" % (e(REGIMES.get(k, k)), v.get("wr"), v.get("n", 0)) for k, v in rg.items() if k != "unknown"))
        kb.append([x.B("🧬 سلالة #%d" % r["id"], "ai:ln:%d" % r["id"])])
    if not lg:
        L.append("لسا ما فيه استراتيجيات واعدة.")
    kb.append(back(x.B, "ai:ec"))
    return "\n".join(L), kb


def page_lineage(x, sid):
    rows = x.core.analytics.lineage(int(sid or 0))
    L = ["🧬 <b>سلالة الاستراتيجية #%s</b> (من الأحدث للأصل)" % e(sid), ""]
    L += ["جيل %d · #%d [%s · %s] %s" % (g or 0, i, e(STATUS_AR.get(s_, s_)), e(o), e(n[:70])) for i, n, s_, o, p, g in rows] or ["ما لقيت"]
    return "\n".join(L), [[x.B("📄 التفاصيل", "ai:st:%s" % sid)], back(x.B, "ai:sv")]


def page_agent_perf(x, arg):
    c = x.core
    a = c.analytics
    L = ["📊 <b>أداء الوكلاء والمهارات والأسواق</b>", "كل نسبة معها n وفترة ثقة 95%. «عينة صغيرة» = لا تعتمد عليها.", "", "<b>الوكلاء</b> (نسبة الأفكار الواعدة · فشل المهام · الزمن):"]
    for ag, v in sorted(a.by_agent().items(), key=lambda z: -(z[1]["tasks"] or 0))[:10]:
        L.append("• %s: %s · فشل %s · %s" % (e(ag), _ci(v["ideas"]), "%s%% من %d" % (v["fail_rate"], v["tasks"]) if v["fail_rate"] is not None else "—",
                                            "%dms" % v["ms"] if v["ms"] else "—"))
    sk = sorted(a.by_skill().items(), key=lambda z: -z[1]["n"])[:6]
    if sk:
        L.append("\n<b>المهارات (المؤشرات) الأكثر استخدامًا:</b>")
        L += ["• %s: %s" % (e(k), _ci(v)) for k, v in sk]
    for title, d in (("الأسواق (مباشر)", a.by_asset()), ("الإطار/المدة (مباشر)", a.by_timeframe())):
        if d:
            L.append("\n<b>%s:</b>" % title)
            L += ["• %s: %s" % (e(k), e(_wr(v))) for k, v in sorted(d.items(), key=lambda z: -z[1]["n"])[:5]]
    cv = a.by_code_version()
    if cv:
        L.append("\n<b>إصدارات الكود (الأخطاء/ساعة قبل ← بعد):</b>")
        L += ["• #%d %s [%s]: %s ← %s" % (i, e(v["file"]), e(v["status"]), e(v["err_before"]), e(v["err_after"])) for i, v in list(cv.items())[:5]]
    return "\n".join(L), [back(x.B, "ai:ec")]


def page_web_learning(x, arg):
    """📚 التعلّم المستمر من الإنترنت: مين يدرس الحين، المصادر وعائدها، مستوى كل وكيل (بالفرق)، والمهارات اللي بناها من قراءته."""
    from .webintel import SRC_AR, TEAMS
    c = x.core
    v = c.web.view()
    now = v["now"] or {}
    L = ["📚 <b>التعلّم المستمر (من نفسه — بدون أزرار)</b>",
         "كل 5 دقايق وكيل يدرس من الإنترنت بالدور · كل 15 دقيقة دورة بحث · كل ساعتين مهارة جديدة · كل ساعة تشخيص ذاتي.",
         "الإنترنت للبحث: %s" % ("✅ مسموح" if c.online else "⛔ مقفل (من الإعدادات)"), ""]
    if now:
        L.append("⚡ آخر دراسة: <b>%s</b> درس «%s» من %s (%s)" % (e(now.get("name", "")), e(now.get("q", "")), e(SRC_AR.get(now.get("src"), now.get("src", ""))),
                                                              e(now.get("why", ""))))
    L.append("\n<b>المصادر</b> (مستندات · مفيدة · فشل متتالي):")
    for k, d in v["sources"].items():
        L.append("• %s: %d · %d%s" % (SRC_AR.get(k, k), d.get("docs", 0), d.get("useful", 0), (" · ⚠️ %d (%s)" % (d["err"], e(d.get("last_err", "")[:40]))) if d.get("err") else ""))
    lv = {a[0]: a for a in v["agents"]}
    L.append("\n<b>الوكلاء بالفرق</b> (المستوى · الخبرة · مرات الدراسة):")
    for team, ids in TEAMS.items():
        ms = [lv[i] for i in lv if (i in ids) or (team.endswith("الابتكار") and i.startswith("sp_"))]
        if ms:
            L.append("%s: %s" % (team, " · ".join("%s L%d (%d xp، %d)" % (e(m[1]), m[2], m[3], m[4]) for m in ms[:6])))
    L.append("\n<b>🧩 مكتبة المؤشرات</b> — يبنيها بنفسه لما يقرأ عنها: %d من %d انبنت" % (len(v["built"]), len(v["lib"])))
    if v["built"]:
        L.append("✅ " + "، ".join(e(v["lib"].get(b, b)) for b in v["built"]))
    ag = c.research.agenda()
    if ag:
        L.append("\n<b>أجندة البحث القادمة:</b>")
        L += ["• %s — %s" % (e(a["q"]), e(a["why"])) for a in ag[:5]]
    rows = c.st.rows("SELECT ts, msg FROM activity WHERE kind IN ('study','discovery') ORDER BY id DESC LIMIT 6")
    if rows:
        L.append("\n<b>آخر التعلّم:</b>")
        L += ["• %s" % e(m[:160]) for _, m in rows]
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:wl")], back(x.B, "ai:ec")]


def page_bench(x, arg):
    """🧪 مقياس الذكاء المستقل (Z-IQ): هل النظام يكتشف أفضلية حقيقية أكثر ويغلط أقل؟ — على عوالم نعرف حقيقتها."""
    from .bench import WORLD_AR
    c = x.core
    H = c.st.kv_get("bench_history", []) or []
    L = ["🧪 <b>مقياس الذكاء المستقل (Z-IQ)</b>",
         "عوالم سوق اصطناعية نعرف حقيقتها (بدون أفضلية · أفضلية بسيطة · مشروطة بنظام السوق · أفضلية تختفي). النظام يدوّر فيها بمساره "
         "الحقيقي كامل، وكل اللي يعتمده ينفحص على مستقبل العالم اللي ما شافه. المقياس محمي: التطوير الذاتي ما يقدر يعدّله.",
         "يشتغل مرة باليوم لحاله (عملية منفصلة بأولوية منخفضة).", ""]
    if not H:
        L.append("لسا ما انقاس — أول قياس بعد 12 ساعة تشغيل.")
    else:
        h = H[-1]
        sc = h["score"]
        L.append("<b>آخر قياس</b> %s (الكود %s · بذرة %s · %.0f دقيقة):" % (ago(h["ts"]), e(h["code"]), h["seeds"], h["sec"] / 60.0))
        L.append("🧠 <b>Z-IQ = %.1f / 100</b>" % sc["ziq"])
        L.append("• قوة الاكتشاف: %.0f%% (لقى الأفضلية الحقيقية بكم عالم)" % (100 * sc["power"]))
        L.append("• الاكتشافات الكاذبة: %.0f%% (%d صح · %d كاذب)" % (100 * sc["fdr"], sc["tp"], sc["fp"]))
        L.append("• جودة البحث: %.0f%% (%d من %d فكرة عدّت البحث أفضليتها حقيقية)" % (
            100 * sc.get("search_quality", 0), sc.get("prom_tp", 0), sc.get("promising", 0)))
        L.append("• الكفاءة: %.0f%%" % (100 * sc["efficiency"]))
        for w in h.get("worlds", []):
            L.append("  %s: اختبر %s · واعدة %s · اعتمد %s · ✅ %s · ❌ %s" % (e(WORLD_AR.get(w["world"], w["world"])), w["tested"], w["promising"],
                                                                         w["validated"], w["tp"], w["fp"]))
        if len(H) > 1:
            L.append("\n<b>التطور</b> (أقدم ← أحدث): " + " ← ".join("%.0f" % z["score"]["ziq"] for z in H[-10:]))
    return "\n".join(L), [[x.B("🔄 تحديث", "ai:iq")], back(x.B, "ai:ec")]


def page_world(x, arg):
    """🌍 نموذج العالم (5.6): حالة السوق، توقعها مقابل خط أساس، والمحاكاة المضادة."""
    from .world_model import state_ar
    c = x.core
    m = c.world.latest()
    L = ["🌍 <b>نموذج العالم</b>", "نموذج تجريبي لحالة السوق (التقلب × الترند). ما يدّعي يعرف المستقبل: كل توقع ينقاس على بيانات ما شافها "
         "مقابل خط أساس بسيط — ولو ما تفوّق ينكتب كذا.", ""]
    if not m.get("ts"):
        L.append("لسا ما اشتغل (كل 6 ساعات لما فيه بيانات صالحة).")
    else:
        L.append("آخر تحديث %s (%.1fث)" % (ago(m["ts"]), m.get("sec", 0)))
        if m.get("n_test"):
            sk = m["skill"]
            L.append("📐 <b>توقع الحالة بعد 30 دقيقة</b> (n=%d على بيانات ما شافها):" % m["n_test"])
            L.append("• Brier النموذج %.3f · «تبقى كما هي» %.3f · «التوزيع العام» %.3f" % (m["brier_model"], m["brier_persist"], m["brier_clim"]))
            L.append("• الدقة: النموذج %.0f%% مقابل «تبقى كما هي» %.0f%%" % (100 * m["acc_model"], 100 * m["acc_persist"]))
            L.append("• %s مهارة %+.0f%% على أفضل خط أساس" % ("✅" if sk > 0.02 else "⚪", 100 * sk))
            if m.get("vol_mae_ratio") is not None:
                L.append("• توقع التقلب: خطأ %.2f× من «نفس الحالي» %s" % (m["vol_mae_ratio"], "✅" if m["vol_mae_ratio"] < 0.97 else "(ما يتفوق)"))
            L.append("\n📍 <b>الحالة الآن</b>:")
            for sym, n in list((m.get("now") or {}).items())[:6]:
                L.append("• %s: %s · يبقى %.0f%% · الأرجح بعدها: %s" % (e(sym), state_ar(n["state"]), 100 * n["stay"],
                                                                        "، ".join("%s %.0f%%" % (state_ar(a), 100 * p) for a, p in n["next"][:2])))
        g = m.get("gate") or {}
        if g:
            t, k = g.get("take", {}), g.get("skip", {})
            L.append("\n🔀 <b>محاكاة مضادة: هل نقاش الوكلاء يضيف قيمة؟</b>")
            L.append("• نفّذ: n=%s · فوز %s%% · EV %s" % (t.get("n"), e(t.get("wr")), e(t.get("ev"))))
            L.append("• رفض (لو نفّذها): n=%s · فوز %s%% · EV %s" % (k.get("n"), e(k.get("wr")), e(k.get("ev"))))
            L.append("• الحكم: %s" % {"adds": "✅ النقاش يحسّن النتيجة", "hurts": "⚠️ النقاش يرفض صفقات أفضل من اللي ينفّذها",
                                     "neutral": "⚪ ما فيه فرق واضح", "insufficient": "⚪ عينة صغيرة (20 لكل جهة على الأقل)"}[g.get("verdict", "insufficient")])
        rs = [r for r in m.get("restrict") or [] if r.get("best")]
        if rs:
            L.append("\n🧭 <b>ماذا لو كل استراتيجية اشتغلت بس بأفضل حالة سوق؟</b>")
            for r in rs[:5]:
                b = r["best"]
                L.append("• #%s: الكل EV %.3f (n=%d) ← %s EV %.3f (n=%d)" % (r["sid"], r["ev_all"], r["n"], e(b[0]), b[1], b[2]))
        if m.get("stressed"):
            L.append("\n🧯 <b>سيناريوهات الضغط</b> (تأخير 10ث + عائد أقل 10%%): " + " · ".join(
                "#%s %s" % (z["sid"], "✅ تصمد" if z["robust"] else "⚠️ تنهار") for z in m["stressed"]))
    disc = c.st.rows("SELECT ts, msg FROM activity WHERE kind='discovery' ORDER BY id DESC LIMIT 4")
    if disc:
        L.append("\n🧭 <b>آخر الاكتشافات المشروطة</b>:")
        L += ["• %s %s" % (ago(ts), e(msg[:200])) for ts, msg in disc]
    kb = [[x.B("🔄 تحديث", "ai:wm")] + ([x.B("🌍 شغّله الحين", "ai:wr")] if x.adm else []), back(x.B, "ai:ec")]
    return "\n".join(L), kb


def page_matrix(x, arg):
    """🧬 مصفوفة التطور + 📈 تقييم التعلّم (5.6): التطوير يحكم عليه المقياس المستقل، مو النظام نفسه."""
    from .matrix import MARGIN
    c = x.core
    H = c.st.kv_get("matrix_history", []) or []
    L = ["🧬 <b>مصفوفة التطور</b>", "الإعداد الحالي ضد نسخ مرشّحة (كل وحدة تغيّر شي واحد) على نفس عوالم المقياس المستقل ونفس البذرة. "
         "التبنّي بس لو Z-IQ أعلى بـ %.0f+ وما زاد الكاذب وصفر كاذب بالعالم العشوائي. كل 3 أيام لما الجهاز فاضي." % MARGIN, ""]
    if not H:
        L.append("لسا ما اشتغلت (أول مرة بعد يوم ونص تشغيل).")
    for h in H[-3:][::-1]:
        L.append("<b>%s</b> (بذرة %s · %.0f دقيقة): الحالية Z-IQ %.1f" % (ago(h["ts"]), h["seed"], h["sec"] / 60.0, h["base"]["score"]["ziq"]))
        for v in h["variants"]:
            L.append("  • %s ← %.1f %s" % (e(v["change"]), v["score"]["ziq"], "✅ مؤهلة" if v["eligible"] else ""))
        a = h.get("adopted")
        L.append("  ⇐ %s" % (("تبنّت «%s»: %s%s" % (e(a["change"]), e(a["why"]), " · ↩️ رجعنا عنها" if a.get("rolled_back") else ""))
                              if a else "الحالية بقت الأفضل"))
    E = c.st.kv_get("learn_eval", []) or []
    L.append("\n📈 <b>تقييم التعلّم الحقيقي</b> (هل يتعلّم أو بس يخزّن؟)")
    L.append("يتعلّم بعالم، وبعدين يواجه عالم جديد من نفس النوع مرة بخبرته ومرة من الصفر — بنفس الميزانية. مرة بالأسبوع.")
    if not E:
        L.append("لسا ما انقاس.")
    for o in E[-3:][::-1]:
        L.append("• %s: الفرق %+.1f%% بمعدل الاكتشاف الحقيقي (%d من %d) ← %s" % (
            ago(o["ts"]), 100 * o["gain"], o["wins"], o["n"], {"learns": "✅ تعلّم فعلي", "mixed": "⚪ مختلط", "storage": "⚠️ تخزين بدون تعلّم"}[o["verdict"]]))
        for r in o["rows"][:2]:
            L.append("   %s: بارد %d · دافئ %d" % (e(r["world"]), r["cold"]["prom_tp"], r["warm"]["prom_tp"]))
    sm = c.st.rows("SELECT ts, msg FROM activity WHERE kind IN ('skill_merged','skill_retired') ORDER BY id DESC LIMIT 3")
    if sm:
        L.append("\n🧩 <b>صيانة المهارات</b>:")
        L += ["• %s %s" % (ago(ts), e(m[:160])) for ts, m in sm]
    kb = [[x.B("🔄 تحديث", "ai:mx")]]
    if x.adm:
        kb.append([x.B("🧬 شغّل المصفوفة", "ai:mxr"), x.B("📈 قيّم التعلّم", "ai:lre")])
        if any(h.get("adopted") and not h["adopted"].get("rolled_back") for h in H):
            kb.append([x.B("↩️ ارجع عن آخر تبنّي", "ai:mxb")])
    kb.append(back(x.B, "ai:ec"))
    return "\n".join(L), kb


def _mx_run(x, arg):
    t = x.core.submit("matrix", {}, 6, "admin", key="matrix:admin:%d" % (time.time() // 600), agent="evaluator", heavy=True)
    return "🧬 المصفوفة بدأت (تاخذ وقت — بعملية منفصلة)" if t else "انطلبت قبل شوي", "mx", ""


def _lre_run(x, arg):
    t = x.core.submit("learn_eval", {}, 6, "admin", key="learn_eval:admin:%d" % (time.time() // 600), agent="evaluator", heavy=True)
    return "📈 التقييم بدأ (بعملية منفصلة)" if t else "انطلب قبل شوي", "mx", ""


def _mx_back(x, arg):
    from .matrix import Matrix
    r = Matrix(x.core).rollback(by="admin:" + x.acc["uid"])
    return ("↩️ رجعنا عن «%s»" % r["change"]) if r["ok"] else r["why"], "mx", ""


def _wm_run(x, arg):
    t = x.core.submit("world_model", {}, 7, "admin", key="world_model:admin:%d" % (time.time() // 120), agent="market", heavy=True)
    return "🌍 نموذج العالم بدأ" if t else "انطلب قبل شوي", "wm", ""


LIMIT_STEP = {"ai_max_trades_hour": 1, "ai_max_open": 1, "ai_daily_loss_frac": 0.1, "ai_max_consec_losses": 1, "min_trades_validation": 20,
              "min_trades_holdout": 20, "min_forward_trades": 10, "alpha": 0.01, "min_folds_positive": 0.05, "max_drawdown_units": 5.0}


def page_risk(x, arg):
    c = x.core
    L = ["🛡 <b>ذكاء المخاطر</b>", "مستقل: يراجع القرارات، يوقف بعد خسائر متتالية، يفحص البيانات، والفيتو ما يتجاوزه أحد.",
         "🔒 حدود حسابك أنت (المبلغ، حد الخسارة اليومي…) من ⚙️ الإعدادات بالبوت — النظام ما يلمسها.", ""]
    pause = c.st.kv_get("risk_pause") or {}
    if pause.get("until", 0) > time.time():
        L.append("⏸ <b>تنفيذ الذكاء موقوف</b> لين %s: %s" % (time.strftime("%H:%M", time.localtime(pause["until"])), e(pause.get("why"))))
    au = c.st.kv_get("risk_audit") or {}
    if au:
        L.append("آخر مراجعة %s: %d قرار بأدلة ضعيفة · بيانات حقيقية: %s" % (ago(au.get("ts")), au.get("flags", 0), au.get("data_real")))
    for f in (c.st.kv_get("risk_flags") or [])[:3]:
        L.append("⚠️ نقاش #%s: %s" % (f["debate"], e(f["why"])))
    L.append("\n📏 <b>الحدود</b> (القاعدة):")
    for k, v in security.LIMITS.items():
        rule = security.LIMIT_RULES.get(k, ("?",))
        rs = {"range": "نطاق %s–%s" % rule[1:] if len(rule) == 3 else "", "tighten": "تتشدد بس", "fixed": "ثابت"}.get(rule[0], "")
        L.append("• %s = <b>%s</b> (%s%s)" % (e(k), e(v), rs, "" if v == security.DEFAULT_LIMITS[k] else "، الأصل %s" % e(security.DEFAULT_LIMITS[k])))
    rows = c.st.rows("SELECT ts, key, old, new, by, why, status FROM limit_changes ORDER BY id DESC LIMIT 8")
    L.append("\n📜 <b>سجل تغيير الحدود</b> (مين طلب ولماذا — ما ينحذف):")
    L += ["• %s %s: %s ← %s · %s · %s%s" % (ago(ts), e(k), e(o), e(n), e(by), {"applied": "✅", "refused": "🔒 مرفوض", "same": "="}.get(s_, s_),
                                         (" — " + e(w[:80])) if w else "") for ts, k, o, n, by, w, s_ in rows] or ["• لسا ما تغيّر شي"]
    kb = []
    if x.adm:
        for k in LIMIT_STEP:
            kb.append([x.B("➖ %s" % k[:22], "ai:lm:%s|-" % k), x.B("➕ %s" % k[:22], "ai:lm:%s|+" % k)])
        kb.append([x.B("🛡 راجع الحين", "ai:ra")] + ([x.B("▶️ ألغِ التوقف المؤقت", "ai:rp")] if pause.get("until", 0) > time.time() else []))
    kb.append(back(x.B, "ai:ec"))
    return "\n".join(L), kb


def _lm(x, arg):
    k, _, d = (arg or "").partition("|")
    if k not in LIMIT_STEP:
        return "حد غير معروف", "rk", ""
    v = security.LIMITS[k] + (LIMIT_STEP[k] if d == "+" else -LIMIT_STEP[k])
    v = round(v, 4) if isinstance(security.LIMITS[k], float) else int(v)
    ok, msg = x.core.change_limit(k, v, by="admin:" + x.acc["uid"], why="من تيليجرام")
    return ("✅ %s = %s" % (k, msg)) if ok else ("🔒 " + str(msg)), "rk", ""


def _ra(x, arg):
    t = x.core.submit("risk_audit", {}, 7, "admin", key="risk_audit:admin:%d" % (time.time() // 60))
    return "🛡 المراجعة بدأت" if t else "انطلبت قبل شوي", "rk", ""


def _rp(x, arg):
    x.core.st.kv_set("risk_pause", {"until": 0, "why": "ألغاه المسؤول", "ts": time.time()})
    x.core.st.log("risk", "▶️ المسؤول ألغى التوقف المؤقت لتنفيذ الذكاء", agent="admin:" + x.acc["uid"])
    return "▶️ انلغى التوقف", "rk", ""


def _dg(x, arg):
    t = x.core.submit("diagnose", {}, 7, "admin", key="diagnose:admin:%d" % (time.time() // 120), heavy=True)
    return "🩺 التشخيص بدأ" if t else "انطلب قبل شوي", "ie", ""


PAGES.insert(0, ("ai:ec", "🧬 مركز التطور الذاتي"))
ADMIN_ACTIONS.update({"lm": _lm, "ra": _ra, "rp": _rp, "dg": _dg, "wr": _wm_run, "mxr": _mx_run, "lre": _lre_run, "mxb": _mx_back})
PAGE_FN.update({"ec": page_evo_center, "now": page_now, "ie": page_intel, "cy": page_cycle, "xc": page_xc, "db": page_debates, "dx": page_debate,
                "sv": page_strat_evo, "ln": page_lineage, "pf": page_agent_perf, "rk": page_risk, "wl": page_web_learning, "iq": page_bench, "wm": page_world, "mx": page_matrix})

from . import tg58  # noqa: E402,F401 — مركز قيادة 5.8 (يسجّل صفحاته بـ PAGE_FN/EVO_PAGES)
PAGES.insert(0, ("ai:uc", "🌌 مركز قيادة 5.8"))
