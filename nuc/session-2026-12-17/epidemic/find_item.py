"""find_item.py - find which Proton Pass vault/item has a given item id; print title, vault and FIELD NAMES +
value lengths only (never values). 2026-12-17, for the Epidemic Sound API key item Jason named by id.
Usage: python -I find_item.py ITEM_ID
"""
import json, subprocess, sys

want = sys.argv[1]
def run(*a):
    r = subprocess.run(["pass-cli", *a], capture_output=True, text=True)
    return r.stdout
vaults = json.loads(run("vault", "list", "--output", "json") or "[]")
vaults = vaults.get("vaults", vaults) if isinstance(vaults, dict) else vaults
for v in vaults:
    name = v.get("name") or v.get("title")
    if name in ("Cards and IDs", "Crypto", "Wifi"):
        continue
    data = json.loads(run("item", "list", "--vault-name", name, "--output", "json") or "[]")
    items = data.get("items", data) if isinstance(data, dict) else data
    for it in items:
        if want in json.dumps({k: it.get(k) for k in ("id", "item_id", "itemId")}):
            def shape(o, path=""):
                if isinstance(o, dict):
                    for k, x in o.items():
                        yield from shape(x, f"{path}.{k}" if path else k)
                elif isinstance(o, list):
                    for i, x in enumerate(o):
                        yield from shape(x, f"{path}[{i}]")
                else:
                    yield path, (len(str(o)) if o is not None else 0)
            print("vault:", name)
            print("title:", (it.get("content") or {}).get("title") or it.get("title"))
            for p, n in shape(it):
                if any(w in p.lower() for w in ("title", "type", "name", "field")) and n < 40:
                    print(" ", p, "(len", n, ")")
            sys.exit(0)
print("not found in", len(vaults), "vaults")
