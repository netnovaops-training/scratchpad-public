"""make_pd_key.py (2026-12-03): the NUC LLM gateway key for Print Dammit on pat, $1/day, private tiers + "docs".
Stores the key in Pass ("NUC services" / "LiteLLM gateway key printdammit (NUC, 2026-12-03)", hidden "API Key") and
writes it to pat as ~/print-dammit/llm.env (mode 600) over ssh stdin. Prints only lengths and return codes.
Run on the PC:
  ssh -N -L 14100:127.0.0.1:4100 server@100.64.0.10   (background)
  pass-cli run --env-file gw-master.refs -- python -I make_pd_key.py
Models: private/private-long/private-vision (PC GPU only, never cloud) for Mom's papers; "docs" (PC, cloud fallback)
only for flyers she explicitly asks for. Skips making a key if the alias exists.
"""
import json
import os
import subprocess
import sys
import urllib.request

BASE = "http://127.0.0.1:14100"
MK = os.environ.get("GW_MASTER_KEY", "").strip()
H = {"Authorization": f"Bearer {MK}", "Content-Type": "application/json"}
ALIAS, TITLE = "printdammit", "LiteLLM gateway key printdammit (NUC, 2026-12-03)"


def call(path, body=None):
    """GET/POST one gateway admin path with the master key."""
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=H)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


if not MK:
    sys.exit("GW_MASTER_KEY not in env (run through pass-cli run)")
if call(f"/key/list?key_alias={ALIAS}&return_full_object=true").get("keys"):
    sys.exit(f"{ALIAS}: exists already; not making another")
res = call("/key/generate", {"key_alias": ALIAS, "models": ["private", "private-long", "private-vision", "docs"],
                             "max_budget": 1.0, "budget_duration": "1d", "rpm_limit": 30,
                             "metadata": {"item": "P2-API-print-dammit-stage-2", "made": "2026-12-03"}})
key = res.get("key", "")
if not key.startswith("sk-"):
    sys.exit("generate returned no key")
tpl = {"title": TITLE, "note": "Print Dammit on pat (Mom's Pi): $1/day, private tiers + docs. make_pd_key.py.",
       "sections": [{"section_name": "Key", "fields": [{"field_name": "API Key", "field_type": "hidden",
                                                         "value": key}]}]}
p = subprocess.run(["pass-cli", "item", "create", "custom", "--from-template", "-", "--vault-name", "NUC services"],
                   input=json.dumps(tpl), capture_output=True, text=True,
                   env={**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"})
print(f"key length {len(key)} | cap ${res.get('max_budget')}/{res.get('budget_duration')} | pass rc {p.returncode} "
      f"{(p.stderr or '').strip()[:100]}")
w = subprocess.run(["ssh", "jason@100.64.0.17",
                    "umask 077; K=$(cat | tr -cd '[:alnum:]_-'); printf 'LLM_KEY=%s\n' \"$K\" > ~/print-dammit/llm.env;"
                    " echo pat got length ${#K}"], input=key, capture_output=True, text=True)
key = None
print(f"pat write rc {w.returncode}: {w.stdout.strip()}")
