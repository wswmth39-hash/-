# -*- coding: utf-8 -*-
"""صفحة AI SYSTEM MONITOR (محلية فقط). كل القيم من /api/ai-monitor — ما فيه أي رقم ثابت أو وهمي بالصفحة.
تتحدّث كل ثانيتين بدون إعادة تحميل، وتبين الانقطاع والرجوع فورًا."""

PAGE = r"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AI System Monitor</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#2a313c;--txt:#e6edf3;--mut:#8b949e;--ok:#3fb950;--warn:#d29922;--err:#f85149;--acc:#58a6ff;--chip:#21262d}
@media (prefers-color-scheme: light){:root:not([data-theme="dark"]){--bg:#f6f8fa;--card:#fff;--line:#d0d7de;--txt:#1f2328;--mut:#59636e;--ok:#1a7f37;--warn:#9a6700;--err:#cf222e;--acc:#0969da;--chip:#eef1f4}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.5 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif}
.w{max-width:1180px;margin:0 auto;padding:16px}
h1{font-size:19px;margin:0}h2{font-size:15px;margin:0 0 10px;display:flex;align-items:center;gap:8px}
.top{display:flex;flex-wrap:wrap;align-items:center;gap:10px;justify-content:space-between;margin-bottom:12px}
.mut{color:var(--mut)}.small{font-size:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;min-width:0}
.kv{display:grid;grid-template-columns:auto 1fr;gap:4px 12px}.kv b{font-weight:600;overflow-wrap:anywhere}
.dot{width:10px;height:10px;border-radius:50%;display:inline-block;background:var(--mut)}
.ok{color:var(--ok)}.warn{color:var(--warn)}.err{color:var(--err)}
.dot.ok{background:var(--ok)}.dot.warn{background:var(--warn)}.dot.err{background:var(--err)}
.chip{display:inline-block;padding:1px 8px;border-radius:99px;background:var(--chip);font-size:12px;white-space:nowrap}
.chip.running{background:var(--ok);color:#fff}.chip.loading{background:var(--warn);color:#fff}.chip.error{background:var(--err);color:#fff}
.chip.idle{outline:1px solid var(--ok)}.chip.excluded{text-decoration:line-through}
.banner{display:none;padding:10px 14px;border-radius:10px;margin-bottom:12px;font-weight:600}
.banner.err{display:block;background:var(--err);color:#fff}.banner.warn{display:block;background:var(--warn);color:#fff}.banner.ok{display:block;background:var(--ok);color:#fff}
.tw{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:start;white-space:nowrap}th{color:var(--mut);font-weight:600}
tr.cur td{background:color-mix(in srgb,var(--acc) 12%,transparent)}
.big{font-size:22px;font-weight:700}.nums{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px}
.nums div{background:var(--chip);border-radius:10px;padding:8px}.nums small{display:block;color:var(--mut);font-size:12px}
a{color:var(--acc)}code{font-size:12px}
</style></head><body><div class="w">
<div class="top"><div><h1>AI SYSTEM MONITOR</h1><div class="mut small">ZintchiBot __VER__ · محلي فقط · يتحدّث تلقائيًا كل ثانيتين</div></div>
<div class="small"><span class="dot" id="live"></span> <span id="livet" class="mut">…</span> · <a href="/">الصفحة الرئيسية</a></div></div>
<div id="banner" class="banner"></div>
<div class="grid">
 <div class="card"><h2><span class="dot" id="oldot"></span>Ollama Status</h2><div class="kv" id="ollama"></div></div>
 <div class="card"><h2>Active Model</h2><div class="kv" id="active"></div></div>
 <div class="card"><h2>Model Router</h2><div class="kv" id="router"></div></div>
 <div class="card"><h2>Token Monitor <span class="chip">من رد Ollama — مو تقدير</span></h2><div class="nums" id="tok"></div><div class="tw" style="margin-top:10px"><table id="tokm"></table></div></div>
</div>
<div class="card" style="margin-top:12px"><h2>Installed Models</h2><div class="tw"><table id="models"></table></div><div id="cloud" class="small mut" style="margin-top:6px"></div></div>
<div class="grid" style="margin-top:12px">
 <div class="card"><h2>الوكلاء والأنظمة (حسب الاستخدام الفعلي)</h2><div class="tw"><table id="agents"></table></div></div>
 <div class="card"><h2>آخر الاستدعاءات</h2><div class="tw"><table id="recent"></table></div></div>
</div>
<div class="card" style="margin-top:12px"><h2>قرارات الموجّه (آخر اختيار لكل مهمة)</h2><div class="tw"><table id="picks"></table></div></div>
<div class="card small mut" style="margin-top:12px" id="evts"></div>
</div>
<script>
const TOKEN="__TOKEN__",$=i=>document.getElementById(i);
const ST={running:"Running — يشتغل الحين",loading:"Loading — يتحمّل للذاكرة",idle:"Idle — محمّل بالذاكرة",not_loaded:"مثبت — مو محمّل",error:"Error",excluded:"مستبعد (سحابي)"};
const esc=s=>String(s==null?"—":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const gb=b=>b?(b/1e9).toFixed(2)+" GB":"—";
const n=x=>(x||0).toLocaleString("en-US");
const t=ts=>ts?new Date(ts*1000).toLocaleTimeString("en-GB"):"—";
const ago=ts=>{if(!ts)return"—";const d=Math.max(0,Date.now()/1000-ts);return d<60?Math.round(d)+" ث":d<3600?Math.round(d/60)+" د":Math.round(d/3600)+" س"};
const kv=(id,rows)=>{$(id).innerHTML=rows.map(([k,v])=>`<span class="mut">${k}</span><b>${v}</b>`).join("")};
const chip=s=>`<span class="chip ${s}">${esc(ST[s]||s)}</span>`;
let fails=0,wasDown=null;
function render(d){
 const o=d.ollama;
 $("oldot").className="dot "+(o.connected?"ok":"err");
 if(wasDown!==null&&wasDown!==!o.connected){$("banner").className="banner "+(o.connected?"ok":"err")}
 wasDown=!o.connected;
 const lv=d.overall.level;$("banner").className="banner "+(lv=="ok"?"":lv);$("banner").textContent=lv=="ok"?"":d.overall.msg;
 kv("ollama",[["الحالة",o.connected?'<span class="ok">متصل</span>':'<span class="err">غير متصل</span>'],["العنوان المحلي",`<code>${esc(o.url)}</code> ${o.local?'<span class="chip">Local</span>':'<span class="chip error">مرفوض</span>'}`],
  ["الإصدار",esc(o.version)],["زمن الاستجابة",o.latency_ms!=null?o.latency_ms+" ms":"—"],["آخر فحص",t(o.checked)],["الخدمة",o.connected?"تعمل":"متوقفة / لا ترد"],
  ["خطأ",o.err?`<span class="err small">${esc(o.err)}</span>`:"—"],["الجهاز",d.hardware.gpu?"كرت شاشة "+d.hardware.vram_gb+" GB":"بدون كرت NVIDIA ← المعالج"]]);
 const a=d.active;
 kv("active",a?[["النموذج",esc(a.name)],["الحالة",chip(a.state)],["محمّل بالذاكرة؟",a.loaded?'<span class="ok">نعم</span>':"لا"],["المعالج",esc(a.processor||"—")],
  ["الحجم",gb(a.size)],["المعاملات / الدقة",esc(a.params)+" · "+esc(a.quant)],["الإصدار (digest)",`<code>${esc(a.digest)}</code>`],["المكان",esc(a.location)],
  ["يستخدمه الحين",a.agent?esc(a.agent)+(a.task?" ("+esc(a.task)+")":"")+" منذ "+ago(a.since):'<span class="mut">ما فيه طلب شغّال — هذا آخر نموذج اختاره الموجّه</span>']]
  :[["النموذج",'<span class="mut">ما انختار نموذج بعد (ما صار أي استدعاء منذ التشغيل)</span>']]);
 const r=d.router,lc=r.last_call,pk=Object.entries(d.picks)[0];
 kv("router",[["المختار",esc(r.selected)],["سبب آخر اختيار",pk?esc(pk[0])+" ← "+esc(pk[1].model)+"<br><span class='small mut'>"+esc(pk[1].reason)+"</span>":"—"],
  ["طلبات مفتوحة",r.inflight.length?r.inflight.map(i=>esc(i.model)+" ← "+esc(i.agent)).join("<br>"):"0"],
  ["آخر نموذج استُخدم",lc?esc(lc.model)+" · "+esc(lc.agent)+" · "+ago(lc.ts)+(lc.ok?"":' <span class="err">فشل</span>'):"—"],
  ["استدعاءات لكل نموذج",Object.entries(r.calls_per_model).map(([m,c])=>esc(m)+": "+n(c)).join("<br>")||"0"],["نموذج البحث الدلالي",esc(r.embed_model)]]);
 const T=d.tokens,tt=T.total||{},td=T.today||{};
 $("tok").innerHTML=[["Input",tt.in],["Output",tt.out],["Total",tt.total],["Calls",tt.calls],["اليوم",td.total],["Paid API Tokens",T.paid?T.paid.tokens:0]]
  .map(([k,v])=>`<div><small>${k}</small><span class="big">${n(v)}</span></div>`).join("");
 $("tokm").innerHTML="<tr><th>النموذج</th><th>استدعاءات</th><th>إدخال</th><th>إخراج</th><th>أخطاء</th><th>متوسط الزمن</th></tr>"+
  Object.entries(T.models||{}).map(([m,v])=>`<tr><td>${esc(m)}</td><td>${n(v.calls)}</td><td>${n(v.in)}</td><td>${n(v.out)}</td><td>${n(v.errors)}</td><td>${v.calls?(v.ms/v.calls/1000).toFixed(1)+" ث":"—"}</td></tr>`).join("")+
  `<tr><td colspan="6" class="small mut">منذ ${new Date(T.since*1000).toLocaleString("en-GB")} · محاولات اتصال خارجي انرفضت: ${n(T.paid?T.paid.blocked_remote_attempts:0)}</td></tr>`;
 $("models").innerHTML="<tr><th>النموذج</th><th>الحالة</th><th>المكان</th><th>الحجم</th><th>المعاملات</th><th>الدقة</th><th>المعالج</th><th>مطلوب</th><th>استدعاءات</th></tr>"+
  (o.connected?d.installed.map(m=>`<tr class="${m.selected?"cur":""}"><td>${m.selected?"▶ ":""}${esc(m.name)}</td><td>${chip(m.state)}</td><td>${esc(m.location)}</td><td>${gb(m.size)}</td><td>${esc(m.params)}</td><td>${esc(m.quant)}</td><td>${esc(m.processor||"—")}</td><td>${m.required?"✓":""}</td><td>${n(m.calls)}</td></tr>`).join(""):
  '<tr><td colspan="9" class="err">Ollama غير متصل — ما أقدر أعرض القائمة الحالية</td></tr>')+
  (d.missing.length?`<tr><td colspan="9" class="warn">مطلوب وناقص: ${d.missing.map(esc).join("، ")}${d.pull&&d.pull.state?" · التنزيل: "+esc(d.pull.state)+" "+esc(d.pull.model):""}</td></tr>`:"");
 $("cloud").textContent=d.excluded_cloud.length?"مستبعد تلقائيًا (Cloud — يشتغل على سيرفر خارجي): "+d.excluded_cloud.map(m=>m.name).join("، "):"ما فيه نماذج Cloud مثبتة.";
 $("agents").innerHTML="<tr><th>الاسم</th><th>الحالة</th><th>آخر نموذج</th><th>استدعاءات</th><th>رموز</th><th>آخر استخدام</th></tr>"+
  d.agents.sort((x,y)=>(y.calls-x.calls)).map(g=>`<tr><td>${esc(g.name)}</td><td>${esc(g.status_ar)}</td><td>${esc(g.last_model)}</td><td>${n(g.calls)}</td><td>${n(g.tokens)}</td><td>${ago(g.last)}</td></tr>`).join("");
 $("recent").innerHTML="<tr><th>الوقت</th><th>النموذج</th><th>مين</th><th>إدخال</th><th>إخراج</th><th>الزمن</th></tr>"+
  (T.recent||[]).slice().reverse().map(c=>`<tr><td>${t(c.ts)}</td><td>${esc(c.model)}</td><td>${esc(c.agent)}${c.task?" · "+esc(c.task):""}</td><td>${n(c.in)}</td><td>${n(c.out)}</td><td>${c.ok?(c.ms/1000).toFixed(1)+" ث":'<span class="err">'+esc(c.err)+"</span>"}</td></tr>`).join("");
 $("picks").innerHTML="<tr><th>المهمة</th><th>النموذج</th><th>السبب</th><th>متى</th></tr>"+Object.entries(d.picks).map(([k,v])=>`<tr><td>${esc(k)}</td><td>${esc(v.model)}</td><td>${esc(v.reason)}</td><td>${ago(v.ts)}</td></tr>`).join("");
 $("evts").innerHTML="سجل الاتصال: "+(o.events.length?o.events.slice().reverse().map(e=>t(e.ts)+" "+(e.ev=="reconnected"?'<span class="ok">رجع الاتصال</span>':'<span class="err">انقطع</span>')).join(" · "):"ما صار انقطاع منذ فتح البوت");
}
async function tick(){
 try{const r=await fetch("/api/ai-monitor",{headers:{"X-Token":TOKEN},cache:"no-store"});if(!r.ok)throw new Error("HTTP "+r.status);
  render(await r.json());fails=0;$("live").className="dot ok";$("livet").textContent="آخر تحديث "+new Date().toLocaleTimeString("en-GB");}
 catch(e){fails++;$("live").className="dot err";$("livet").textContent="البوت ما يرد ("+fails+")";$("banner").className="banner err";$("banner").textContent="انقطع الاتصال بالبوت نفسه — أحاول كل ثانيتين…";}
 setTimeout(tick,2000);
}
tick();
</script></body></html>"""
