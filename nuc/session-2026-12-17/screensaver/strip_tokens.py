"""Remove query strings (tokens) from every URL value in the station JSON files."""
import json, re, sys
def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list): return [clean(v) for v in o]
    if isinstance(o, str) and o.startswith("http") and "?" in o: return o.split("?", 1)[0]
    return o
for f in sys.argv[1:]:
    d = json.load(open(f, encoding="utf-8")); json.dump(clean(d), open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f, "cleaned")
