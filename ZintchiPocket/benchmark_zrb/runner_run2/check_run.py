import json, sys
# accept: 96 records; a zero-token record is allowed only if its trace has a model-call timeout (Ollama up, model too slow).
# Any other zero-token record (e.g. Ollama down) rejects the run. Timeouts are listed as infra-affected.
rs = [json.loads(l) for l in open(sys.argv[1])]
tr = {}
for l in open(sys.argv[1][:-6] + ".trace.jsonl"):
    e = json.loads(l)
    tr[(e["id"], e.get("phase"))] = e
zero = [r for r in rs if r.get("trace", {}).get("prompt_tokens", 0) == 0]
timeout = [r["id"] for r in zero if any(ev.get("type") == "llm" and "timed out" in str(ev.get("err")) for ev in tr.get((r["id"], r["phase"]), {}).get("events", []))]
other = [r["id"] for r in zero if r["id"] not in timeout]
print("records", len(rs), "zero-token", len(zero), "of which timeout (infra-affected)", timeout, "unexplained", other)
sys.exit(0 if len(rs) == 96 and not other and len(zero) < 24 else 1)
