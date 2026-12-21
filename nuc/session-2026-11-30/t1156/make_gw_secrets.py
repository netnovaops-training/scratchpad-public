"""make_gw_secrets.py - T1156: make the three secrets the NUC LiteLLM gateway needs and put them straight into Pass.

Run on the PC:  pass-cli run --env-file "C:/Jasons New Site/www/ai-stack/.env" -- python -I make_gw_secrets.py
1. "LiteLLM gateway master key (NUC, 2026-12-01)": random sk-... for the new NUC gateway (admin only).
2. "LiteLLM gateway DB password (NUC, 2026-12-01)": random password for its own Postgres.
3. "LiteLLM PC key for NUC gateway (2026-12-01)": a PC LiteLLM virtual key "nuc-gateway" allowed ONLY the local
   (Ollama/colibri) tiers, so the gateway can reach the PC's GPU models and can never spend cloud money there.
All go to vault "NUC services", hidden field "API Key" (the NUC Pass token already reads that vault).
Nothing is printed or written to disk except lengths and the pass-cli result lines.
Refuses to make the PC key if a "nuc-gateway" key exists already.
OUTCOME: see T1156 Review in TODO-ALL.md on the NUC.
"""
import json
import os
import secrets
import subprocess
import sys
import urllib.error
import urllib.request

VAULT = "NUC services"
BASE = "http://127.0.0.1:4000"
MK = os.environ.get("LITELLM_MASTER_KEY", "").strip()
H = {"Authorization": f"Bearer {MK}", "Content-Type": "application/json"}
LOCAL_TIERS = ["fast", "chat", "coding", "docs", "reasoning", "long-context", "big-context", "vision", "mama",
               "phone", "embed", "big-local"]


def call(path, body=None):
    """POST (body) or GET one PC LiteLLM admin path with the master key; returns parsed JSON."""
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=H)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def store(title, note, value):
    """Create one Pass custom item with a hidden "API Key" field; returns pass-cli's exit code."""
    tpl = {"title": title, "note": note,
           "sections": [{"section_name": "Key", "fields": [{"field_name": "API Key", "field_type": "hidden",
                                                             "value": value}]}]}
    p = subprocess.run(["pass-cli", "item", "create", "custom", "--from-template", "-", "--vault-name", VAULT],
                       input=json.dumps(tpl), capture_output=True, text=True,
                       env={**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"})
    print(f"{title}: length {len(value)} | pass rc {p.returncode} | {(p.stderr or '').strip()[:120]}")
    return p.returncode


if not MK:
    sys.exit("LITELLM_MASTER_KEY not in env (run through pass-cli run)")
try:
    if call("/key/list?key_alias=nuc-gateway&return_full_object=true").get("keys"):
        sys.exit("a 'nuc-gateway' key already exists on the PC; nothing created")
except urllib.error.HTTPError:
    pass
rc = store("LiteLLM gateway master key (NUC, 2026-12-01)",
           "Master key of the NUC LiteLLM gateway (T1156). Admin only; apps get virtual keys.",
           "sk-" + secrets.token_urlsafe(36))
rc |= store("LiteLLM gateway DB password (NUC, 2026-12-01)",
            "Postgres password for litellm-gw-db on the NUC (T1156).", secrets.token_urlsafe(30))
res = call("/key/generate", {"key_alias": "nuc-gateway", "models": LOCAL_TIERS, "rpm_limit": 120,
                             "metadata": {"owner": "NUC LiteLLM gateway", "item": "T1156", "made": "2026-12-01"}})
key = res.get("key", "")
if not key.startswith("sk-"):
    sys.exit("PC /key/generate returned no key")
rc |= store("LiteLLM PC key for NUC gateway (2026-12-01)",
            "PC LiteLLM virtual key 'nuc-gateway': local tiers only (T1156). Used by the NUC gateway.", key)
key = None
sys.exit(rc)
