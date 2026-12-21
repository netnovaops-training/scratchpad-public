"""item_shape.py - print the STRUCTURE of one Pass item (key paths + value lengths), never a value. 2026-12-17.
Usage: python -I item_shape.py "VAULT" "TITLE"
"""
import json, subprocess, sys
r = subprocess.run(["pass-cli", "item", "view", "--vault-name", sys.argv[1], "--item-title", sys.argv[2],
                    "--output", "json"], capture_output=True, text=True)
def shape(o, path=""):
    if isinstance(o, dict):
        for k, x in o.items():
            yield from shape(x, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, x in enumerate(o):
            yield from shape(x, f"{path}[{i}]")
    else:
        s = "" if o is None else str(o)
        short = s if (len(s) <= 24 and path.lower().endswith(("name", "type", "title"))) else f"<len {len(s)}>"
        yield path, short
try:
    for p, v in shape(json.loads(r.stdout)):
        print(p, v)
except ValueError:
    print("no json; rc", r.returncode, "stderr len", len(r.stderr))
