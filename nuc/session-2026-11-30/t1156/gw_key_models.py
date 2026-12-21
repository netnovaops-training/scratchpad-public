#!/usr/bin/env python3
"""gw_key_models.py ALIAS MODEL... - T1156: add models to a gateway virtual key's allowed list (by alias). Master key
from env GW_MASTER_KEY (Pass-injected); prints only alias and the new model list. OUTCOME: T1156 Review."""
import json, os, sys, urllib.request
B, H = "http://127.0.0.1:4100", {"Authorization": "Bearer " + os.environ["GW_MASTER_KEY"].strip(),
                                 "Content-Type": "application/json"}
def call(path, body=None):
    r = urllib.request.Request(B + path, data=json.dumps(body).encode() if body is not None else None, headers=H)
    return json.load(urllib.request.urlopen(r, timeout=30))
alias, add = sys.argv[1], sys.argv[2:]
keys = call(f"/key/list?key_alias={alias}&return_full_object=true")["keys"]
if len(keys) != 1:
    sys.exit(f"{alias}: {len(keys)} keys found; nothing changed")
k = keys[0]
models = k["models"] + [m for m in add if m not in k["models"]]
call("/key/update", {"key": k["token"], "models": models})
print(alias, models)
