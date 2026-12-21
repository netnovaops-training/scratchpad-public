"""make_gw_keys.py - T1156: make the NUC gateway's virtual keys (one per caller, each with a daily $ cap) and put each
straight into Pass (vault "NUC services", hidden field "API Key"). Nothing printed except lengths and pass-cli rc.

Run on the PC with a tunnel to the NUC gateway (loopback-only there):
  ssh -N -L 14100:127.0.0.1:4100 server@100.64.0.10   (in the background)
  pass-cli run --env-file gw-master.refs -- python -I make_gw_keys.py
gw-master.refs: GW_MASTER_KEY=pass://NUC services/LiteLLM gateway master key (NUC, 2026-12-01)/API Key
Caps (Jason 12-01: images $1/day; the others are defaults he can change on the gateway):
  studio-pi $1/day images only; helpers $3/day (same as the PC key it replaces); hermes $1/day; n8n $1/day.
Skips an alias that already exists. OUTCOME: see T1156 Review in TODO-ALL.md.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:14100"
MK = os.environ.get("GW_MASTER_KEY", "").strip()
H = {"Authorization": f"Bearer {MK}", "Content-Type": "application/json"}
NORMAL = ["fast", "chat", "coding", "docs", "reasoning", "vision", "cheap-code", "cheap-reason", "second-opinion",
          "cloud-vision"]
KEYS = [
    ("studio-pi", ["image", "image-lite"], 1.0, "Pi studio MCP (T1154): images only, $1/day"),
    ("helpers", NORMAL, 3.0, "team MCP delegate tool (T1139/T1140), $3/day"),
    ("hermes", NORMAL + ["private", "private-long", "embed", "image", "image-lite"], 1.0, "Hermes, $1/day"),
    ("n8n", NORMAL + ["private", "image", "image-lite"], 1.0, "n8n on the Pi, $1/day"),
]


def call(path, body=None):
    """GET or POST one gateway admin path with the master key; returns parsed JSON."""
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=H)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


if not MK:
    sys.exit("GW_MASTER_KEY not in env (run through pass-cli run)")
rc = 0
for alias, models, cap, note in KEYS:
    if call(f"/key/list?key_alias={alias}&return_full_object=true").get("keys"):
        print(f"{alias}: exists, skipped")
        continue
    res = call("/key/generate", {"key_alias": alias, "models": models, "max_budget": cap, "budget_duration": "1d",
                                 "rpm_limit": 60, "metadata": {"item": "T1156", "made": "2026-12-01"}})
    key = res.get("key", "")
    if not key.startswith("sk-"):
        sys.exit(f"{alias}: generate returned no key")
    title = f"LiteLLM gateway key {alias} (NUC, 2026-12-01)"
    tpl = {"title": title, "note": f"NUC LiteLLM gateway virtual key '{alias}': {note}. Made by make_gw_keys.py (T1156).",
           "sections": [{"section_name": "Key", "fields": [{"field_name": "API Key", "field_type": "hidden",
                                                             "value": key}]}]}
    p = subprocess.run(["pass-cli", "item", "create", "custom", "--from-template", "-", "--vault-name", "NUC services"],
                       input=json.dumps(tpl), capture_output=True, text=True,
                       env={**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"})
    key = None
    print(f"{alias}: length {len(res.get('key', ''))} | cap ${res.get('max_budget')}/{res.get('budget_duration')} "
          f"| pass rc {p.returncode} {(p.stderr or '').strip()[:100]}")
    rc |= p.returncode
sys.exit(rc)
