"""patch_tolerant.py (2026-12-03): "All the contacts" came out with 1 fact: the model answered facts/rows in other
shapes (objects instead of [label,value] / lists). Accept the common shapes instead of silently dropping them."""
from pathlib import Path
p = Path(__file__).resolve().parent.parent / "skills.py"; s = p.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]; s = s.replace(a, b)
rep('''    for f in (d.get("facts") or [])[:10]:
        if isinstance(f, dict) and s(f.get("value")):''',
'''    facts = d.get("facts") or []
    if isinstance(facts, dict):   # {"Phone": "702..."} instead of [{"label":..., "value":...}]
        facts = [{"label": k, "value": v} for k, v in facts.items()]
    for f in facts[:14]:
        if isinstance(f, (list, tuple)) and len(f) == 2:
            f = {"label": f[0], "value": f[1]}
        if isinstance(f, dict) and "value" not in f and len(f) == 1:
            f = {"label": next(iter(f)), "value": next(iter(f.values()))}
        if isinstance(f, dict) and s(f.get("value")):''')
rep('''        for r in t["rows"][:60]:
            if not isinstance(r, list):
                continue''',
'''        for r in t["rows"][:60]:
            if isinstance(r, dict):   # row as {"Who": ..., "Phone": ...}
                cols = cols or [s(k, 40) for k in r][:6]
                r = list(r.values())
            if not isinstance(r, list):
                continue''')
p.write_text(s, encoding="utf-8", newline="\n"); print("patched")
