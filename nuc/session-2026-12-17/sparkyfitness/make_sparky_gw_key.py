"""One NUC gateway virtual key for SparkyFitness ($1/day), straight into Pass ("NUC services", hidden field "API Key").
Same pattern as session-2026-11-30/t1156/make_gw_keys.py. Nothing printed except length, cap and pass rc.
Run on the PC:  ssh -N -L 14100:127.0.0.1:4100 server@100.64.0.10  (background), then
  pass-cli run --env-file D:/scratchpad/nuc/session-2026-11-30/t1156/gw-master.refs -- python -I make_sparky_gw_key.py"""
import json
import os
import subprocess
import sys
import urllib.request

BASE = "http://127.0.0.1:14100"
MK = os.environ.get("GW_MASTER_KEY", "").strip()
H = {"Authorization": f"Bearer {MK}", "Content-Type": "application/json"}
ALIAS = "sparkyfitness"
MODELS = ["fast", "chat", "vision", "claude", "claude-vision", "cloud-vision"]


def call(path, body=None):
    """GET or POST one gateway admin path with the master key; returns parsed JSON."""
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=H)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


if not MK:
    sys.exit("GW_MASTER_KEY not in env")
if call(f"/key/list?key_alias={ALIAS}&return_full_object=true").get("keys"):
    sys.exit(f"{ALIAS}: exists, skipped")
res = call("/key/generate", {"key_alias": ALIAS, "models": MODELS, "max_budget": 1.0, "budget_duration": "1d",
                             "rpm_limit": 30, "metadata": {"made": "2026-12-17", "for": "SparkyFitness AI + food photos"}})
key = res.get("key", "")
if not key.startswith("sk-"):
    sys.exit("generate returned no key")
tpl = {"title": "LiteLLM gateway key sparkyfitness (NUC, 2026-12-17)",
       "note": "NUC LiteLLM gateway virtual key 'sparkyfitness': fast/chat/vision (PC GPU), claude, cloud-vision. $1/day.",
       "sections": [{"section_name": "Key", "fields": [{"field_name": "API Key", "field_type": "hidden", "value": key}]}]}
p = subprocess.run(["pass-cli", "item", "create", "custom", "--from-template", "-", "--vault-name", "NUC services"],
                   input=json.dumps(tpl), capture_output=True, text=True,
                   env={**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"})
print(f"{ALIAS}: length {len(key)} | cap ${res.get('max_budget')}/{res.get('budget_duration')} | pass rc {p.returncode}")
key = None
sys.exit(p.returncode)
