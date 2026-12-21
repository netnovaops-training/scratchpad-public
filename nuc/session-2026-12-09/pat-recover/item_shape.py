"""Show the SHAPE of one vault item: keys, field names, value lengths. Never values. 2026-12-10."""
import json, os, subprocess, sys
env = {**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"}
p = subprocess.run(["pass-cli", "item", "view", "--vault-name", sys.argv[1], "--item-title", sys.argv[2], "--output", "json"],
                   capture_output=True, text=True, env=env, encoding="utf-8")
def shape(o, ind=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, (dict, list)): print(f"{ind}{k}:"); shape(v, ind + "  ")
            else: print(f"{ind}{k}: <{type(v).__name__} len {len(str(v))}>" if k not in ("name", "title", "field_name", "type") else f"{ind}{k}: {v}")
    elif isinstance(o, list):
        for x in o: shape(x, ind + "- ")
print("rc", p.returncode); shape(json.loads(p.stdout) if p.stdout.strip() else {})
