"""Parse the noip-duc.env backup note: print variable NAMES, value lengths, and hostnames (not secret). 2026-12-10."""
import json, os, subprocess
env = {**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"}
p = subprocess.run(["pass-cli", "item", "view", "--vault-name", "NUC services", "--item-title",
                    "env-backup 2026-12-07 nuc noip-duc.env", "--output", "json"], capture_output=True, text=True, env=env, encoding="utf-8")
note = json.loads(p.stdout)["item"]["content"]["note"]
for line in note.splitlines():
    if "=" not in line or line.lstrip().startswith("#"): print("(line)", len(line)); continue
    k, v = line.split("=", 1)
    print(k, "=", v if "HOST" in k.upper() else f"<len {len(v)}>")
