"""authentik_env_to_pass.py - move the plain secrets of the PARKED Authentik stack into Proton Pass (PC).

Ticket P1-SEC-move-every-live-plain-text-env (autopilot 2026-12-08). Copy of the NUC pattern in
~/learning-src/save_retired_keys_to_pass.py, ported to the PC's plain `pass-cli` (PROTON_PASS_KEY_PROVIDER=fs is set
for the user). Authentik is profile-gated in ai-stack/docker-compose.web.yml (`--profile authentik`) and has no
containers (docker ps -a, 2026-12-08); the Rust auth service at /auth/oidc replaced it.

    py -3.14 -I D:\\scratchpad\\tools\\security\\authentik_env_to_pass.py           # save to Pass + read back only
    py -3.14 -I D:\\scratchpad\\tools\\security\\authentik_env_to_pass.py --swap    # then comment the plain lines

What it does:
  1. Reads ai-stack/authentik/secrets.env in memory. The three Postgres lines (PG_PASS, POSTGRES_PASSWORD,
     AUTHENTIK_POSTGRESQL__PASSWORD) must hold ONE value; it is saved once. AUTHENTIK_SECRET_KEY and
     AUTHENTIK_EMAIL__PASSWORD are saved as their own items. EMAIL__USERNAME / EMAIL__FROM are addresses, not
     secrets: they stay.
  2. Each value goes in as a login item "PC <NAME> (YYYY-MM-DD)" in vault "NUC services" through
     `pass-cli item create login --from-template -` (stdin, never argv), then is read back with --field password and
     compared in memory. An existing item is skipped (safe to re-run).
  3. --swap (only when every read back matched): each plain line becomes
     `# NAME=pass://NUC services/<title>/password   (moved to Pass ...)`. Commented, not live: compose env_file
     would hand Authentik the ref TEXT as its password / secret key (fail open). With the lines commented the stack
     cannot start without them (fail closed); to revive, start it through `pass-cli run --env-file`.
Prints titles, lengths and matches/DIFFERS only. Never a value.
Backup before --swap: D:\\archive\\<date>\\authentik-secrets.env.before-passref (made by hand, see ticket).
"""
import json
import os
import re
import subprocess
import sys
import time

ENV = r"C:\Jasons New Site\www\ai-stack\authentik\secrets.env"
VAULT = "NUC services"
DATE = time.strftime("%Y-%m-%d")
PG_KEYS = ("PG_PASS", "POSTGRES_PASSWORD", "AUTHENTIK_POSTGRESQL__PASSWORD")
# item name -> env keys whose value it holds
ITEMS = {"AUTHENTIK_PG_PASS": PG_KEYS, "AUTHENTIK_SECRET_KEY": ("AUTHENTIK_SECRET_KEY",),
         "AUTHENTIK_EMAIL__PASSWORD": ("AUTHENTIK_EMAIL__PASSWORD",)}


def pas(*args, inp=None):
    """Run pass-cli with fs key provider; output captured, never echoed."""
    env = dict(os.environ, PROTON_PASS_KEY_PROVIDER="fs")
    return subprocess.run(["pass-cli", *args], input=inp, capture_output=True, text=True, env=env)


def read_env():
    """Return {KEY: value} for the plain (non-comment) lines."""
    out = {}
    for line in open(ENV, encoding="utf-8-sig"):
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=(.*)$", line)
        if m:
            out[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return out


def main():
    vals = read_env()
    titles = {}
    ok = True
    for item, keys in ITEMS.items():
        missing = [k for k in keys if k not in vals]
        if missing:
            print(f"{item}: keys not plain in file ({', '.join(missing)}), skipped")
            ok = False
            continue
        group = {vals[k] for k in keys}
        if len(group) != 1:
            print(f"{item}: the {len(keys)} lines hold DIFFERENT values, stopped (no save)")
            ok = False
            continue
        value = group.pop()
        title = f"PC {item} ({DATE})"
        titles[item] = title
        if pas("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "username").returncode != 0:
            tpl = {"title": title, "username": item, "email": None, "password": value, "totp_uri": None,
                   "urls": [], "extra_fields": []}
            r = pas("item", "create", "login", "--vault-name", VAULT, "--from-template", "-", inp=json.dumps(tpl))
            if r.returncode != 0:
                print(f"{title}: create failed (rc {r.returncode})")
                ok = False
                continue
            state = "saved"
        else:
            state = "already in Pass"
        back = pas("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "password").stdout.strip()
        same = back == value
        ok &= same
        print(f"{title}: {state}, read back {'matches' if same else 'DIFFERS'} (len {len(value)})")
    if "--swap" not in sys.argv:
        return
    if not ok:
        print("swap skipped: not every item saved and matched")
        return
    key_item = {k: item for item, keys in ITEMS.items() for k in keys}
    lines = open(ENV, encoding="utf-8-sig").read().splitlines(keepends=True)
    changed = 0
    for i, line in enumerate(lines):
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=", line)
        if m and m.group(1) in key_item:
            k = m.group(1)
            lines[i] = (f"# {k}=pass://{VAULT}/{titles[key_item[k]]}/password   "
                        f"(moved to Pass {DATE}; start through pass-cli run --env-file to revive)\n")
            changed += 1
    with open(ENV, "w", encoding="utf-8", newline="") as f:
        f.writelines(lines)
    print(f"swap: {changed} lines now commented pass:// refs")


if __name__ == "__main__":
    main()
