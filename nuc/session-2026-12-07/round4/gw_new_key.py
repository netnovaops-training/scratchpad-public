#!/usr/bin/env python3
"""gw_new_key.py - make one least-privilege LiteLLM gateway key and store it in Proton Pass, never shown (2026-12-07).

    python3 gw_new_key.py ALIAS MODEL[,MODEL] BUDGET_USD
e.g. gw_new_key.py tickets-brief private 1   (ticket_brief.py: summaries on the PC GPU tier only, no cloud model)

Reads the gateway master key from Pass ("NUC services" / "LiteLLM gateway master key (NUC, 2026-12-01)"), calls
POST 127.0.0.1:4100/key/generate with only the given models and a 30-day budget, then saves the new key as a Login
item "LiteLLM gateway key ALIAS (NUC, <date>)" (password field) in "NUC services", reads it back and compares.
Prints lengths and OK only. Stops if an item with that title already exists.
OUTCOME 2026-12-07: written for ticket_brief.py (the helpers key correctly has no "private" access). Running it from a
Claude session was blocked by the safety check (it creates a credential), so Jason runs it once by hand.
"""
import datetime as dt
import json
import pathlib
import subprocess
import sys
import urllib.request

PASS = str(pathlib.Path.home() / "bin" / "pass")
VAULT = "NUC services"
MASTER = "LiteLLM gateway master key (NUC, 2026-12-01)"


def field(title, name):
    """One field of a Pass item ('' when missing); the value stays in memory."""
    r = subprocess.run([PASS, "item", "view", "--vault-name", VAULT, "--item-title", title, "--field", name],
                       capture_output=True, text=True, timeout=60)
    return r.stdout.strip() if r.returncode == 0 else ""


def main(alias, models, budget):
    """Make, store and read back one key; exit 0 only when the stored copy matches."""
    title = f"LiteLLM gateway key {alias} (NUC, {dt.date.today()})"
    if field(title, "password"):
        sys.exit(f"'{title}' already exists; nothing done")
    master = field(MASTER, "API Key") or field(MASTER, "password")
    if not master:
        sys.exit("could not read the master key from Pass")
    body = {"key_alias": alias, "models": models.split(","), "max_budget": float(budget), "budget_duration": "30d",
            "metadata": {"made_by": "gw_new_key.py", "made": str(dt.date.today())}}
    req = urllib.request.Request("http://127.0.0.1:4100/key/generate", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {master}", "Content-Type": "application/json"})
    master = None
    with urllib.request.urlopen(req, timeout=60) as r:
        key = json.load(r).get("key", "")
    if not key.startswith("sk-"):
        sys.exit("gateway did not return a key")
    tpl = json.dumps({"title": title, "username": alias, "email": None, "password": key, "totp_uri": None,
                      "urls": ["http://127.0.0.1:4100"]})
    r = subprocess.run([PASS, "item", "create", "login", "--from-template", "-", "--vault-name", VAULT],
                       input=tpl, capture_output=True, text=True, timeout=60)
    tpl = None
    if r.returncode:
        sys.exit(f"Pass could not save the item (exit {r.returncode}); the gateway key exists under alias {alias}: "
                 "delete it in the gateway UI and run again")
    ok = field(title, "password") == key
    print(f"key length {len(key)}, models {models}, budget ${budget}/30d, saved to '{VAULT}' / '{title}':",
          "read back OK" if ok else "READ BACK DIFFERS")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:4])
