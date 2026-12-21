"""pass_item_shape.py ITEM_ID - find a Proton Pass item by id in any vault and print its SHAPE only.

Prints vault name, title, item type, and each field's name + value length. Never prints a value (pass-cli-safety
rule 1). 2026-11-30: used to see which API keys Jason added for the code workers (T1137) and the MCP item (T1131).
"""
import json
import os
import subprocess
import sys

ITEM = sys.argv[1]
env = {**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"}


def run(args):
    return subprocess.run(["pass-cli", *args], capture_output=True, text=True, env=env)


def shape(obj, path=""):
    """Walk the JSON; yield (path, length) for string leaves, keep short non-secret metadata keys readable."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from shape(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from shape(v, f"{path}[{i}]")
    elif isinstance(obj, str):
        yield path, len(obj)


vaults = run(["vault", "list", "--output", "json"])
names = []
try:
    data = json.loads(vaults.stdout)
    items = data if isinstance(data, list) else data.get("vaults", [])
    names = [v.get("name") for v in items if isinstance(v, dict)]
except ValueError:
    sys.exit("vault list not JSON")
for name in names:
    if name in ("Cards and IDs", "Crypto", "Wifi"):
        continue
    r = run(["item", "view", "--vault-name", name, "--item-id", ITEM, "--output", "json"])
    if r.returncode != 0:
        continue
    d = json.loads(r.stdout)
    print("vault:", name)
    flat = dict(shape(d))
    title = next((p for p in flat if p.endswith("title") or p.endswith(".name")), None)
    for p, n in flat.items():
        print(f"  {p}: <{n} chars>")
    # title is not secret: show it
    def find(o, key):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == key and isinstance(v, str):
                    return v
                f = find(v, key)
                if f:
                    return f
        if isinstance(o, list):
            for v in o:
                f = find(v, key)
                if f:
                    return f
    print("  TITLE =", find(d, "title"))
    break
else:
    print("not found in", len(names), "vaults")
