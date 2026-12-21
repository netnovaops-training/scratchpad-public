"""make_helpers_key.py - T1139: create the LiteLLM virtual key "helpers" ($3/day) and store it straight in Pass.

Run on the PC:  pass-cli run --env-file "C:/Jasons New Site/www/ai-stack/.env" -- python -I make_helpers_key.py
Reads LITELLM_MASTER_KEY from env (Pass-injected), POSTs /key/generate on 127.0.0.1:4000, and pipes the new key into
`pass-cli item create custom --from-template -` (vault "NUC services", title "LiteLLM helpers key (2026-11-30)",
hidden field "API Key"). The key is never printed or written to disk: only its length and the Pass result line.
Refuses to run if a key with alias "helpers" already exists (no duplicates).
OUTCOME 2026-11-30: see T1139 Review in TODO-ALL.md.
"""
import json
import os
import subprocess
import sys
import urllib.request

BASE = "http://127.0.0.1:4000"
MK = os.environ.get("LITELLM_MASTER_KEY", "").strip()
H = {"Authorization": f"Bearer {MK}", "Content-Type": "application/json"}


def call(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=H)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


if not MK:
    sys.exit("LITELLM_MASTER_KEY not in env (run through pass-cli run)")
try:
    existing = call("/key/list?key_alias=helpers&return_full_object=true")
    if (existing.get("keys") or []):
        sys.exit("a 'helpers' key already exists; nothing created")
except urllib.error.HTTPError:
    pass  # older LiteLLM: no filter; generate will fail on a duplicate alias anyway
res = call("/key/generate", {
    "key_alias": "helpers",
    "models": ["cheap-code", "cheap-reason", "second-opinion", "coding", "fast", "chat", "reasoning", "docs"],
    "max_budget": 3.0,
    "budget_duration": "1d",
    "rpm_limit": 60,
    "metadata": {"owner": "team-mcp", "item": "T1139", "made": "2026-11-30"},
})
key = res.get("key", "")
if not key.startswith("sk-"):
    sys.exit("generate returned no key")
tpl = {"title": "LiteLLM helpers key (2026-11-30)",
       "note": "LiteLLM virtual key 'helpers': $3/day, team MCP delegate tool (T1139). Made by make_helpers_key.py.",
       "sections": [{"section_name": "Key", "fields": [{"field_name": "API Key", "field_type": "hidden", "value": key}]}]}
p = subprocess.run(["pass-cli", "item", "create", "custom", "--from-template", "-", "--vault-name", "NUC services"],
                   input=json.dumps(tpl), capture_output=True, text=True, env={**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"})
key = None
print("key length", len(res.get("key", "")), "| budget", res.get("max_budget"), res.get("budget_duration"),
      "| pass rc", p.returncode, "|", (p.stderr or "").strip()[:150])
