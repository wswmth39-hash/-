import re,sys
t=open(sys.argv[1],encoding="utf-8").read()
parts=t.split("\n## ")[1:]
out=[]
for i,p in enumerate(parts,1):
    head,_,body=p.partition("\n")
    q=re.search(r"\*\*السؤال:\*\*\n```\n(.*?)```",body,re.S)
    ta=re.search(r"\*\*الصحيح:\*\*.*",body)
    o=["### #%d %s"%(i,head),"Q: "+(q.group(1).strip()[:900] if q else ""),ta.group(0) if ta else ""]
    for line in body.split("\n"):
        if line.startswith("- [") and any(k in line for k in ("فهم","تنفيذ","تحقق","القرار","اختيار","تصحيح")): o.append(line[:300])
        if line.startswith("- أداة"): o.append(line[:420])
    llms=re.findall(r"<summary>LLM · (.*?)</summary>\n\n```\n(.*?)```",body,re.S)
    for s,r in llms[-1:]:
        o.append("LLM[%s]: %s"%(s.split(" · ")[0], r.strip()[-350:].replace("\n","⏎")))
    out.append("\n".join(o))
open(sys.argv[2],"w",encoding="utf-8").write("\n\n".join(out))
print(len(parts))
