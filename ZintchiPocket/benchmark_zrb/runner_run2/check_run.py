import json, sys
rs = [json.loads(l) for l in open(sys.argv[1])]
bad = [r["id"] for r in rs if r.get("trace", {}).get("prompt_tokens", 0) == 0]
print("records", len(rs), "zero-token", len(bad))
sys.exit(0 if len(rs) == 96 and not bad else 1)
