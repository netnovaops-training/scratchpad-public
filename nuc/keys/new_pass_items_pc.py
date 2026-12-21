"""new_pass_items_pc.py - make NEW Proton Pass items for the PC's LiteLLM master key and SERVICE_KEY and point the
ai-stack .env at them (2026-11-23, T0023 leftovers, Jason: "rotate all 4"). Never prints a value.

    py -3.14 -I D:/scratchpad/nuc/keys/new_pass_items_pc.py
    then: py -3.14 -I D:/scratchpad/nuc/keys/finish_pass_rotation_pc.py

Why new items instead of editing the old ones: `pass-cli item update --field name=value` takes the value on the
command line, and the pass-cli-safety rule is "secrets via stdin only". `item create login --from-template -`
reads the whole item from stdin (the pattern rotate_garden_dbadmin.py proved on 11-19). The old items stay in
the vault untouched (Jason can delete them once the new ones work).
Steps: create "ai-stack LITELLM_MASTER_KEY (2026-11-23)" and "ai-stack SERVICE_KEY (2026-11-23)" in vault
"API keys"; read each back with `--field password` into a variable and compare fingerprints; back up the .env
to D:/archive/<date>/pass-items/; change only the two pass:// references to the new titles.
Variables: AI (ai-stack folder), ITEMS (env name -> new value), fp().
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

AI = Path(r"C:\Jasons New Site\www\ai-stack")
VAULT = "API keys"
DATE = time.strftime("%Y-%m-%d")
ENV = dict(os.environ, PROTON_PASS_KEY_PROVIDER="fs")


def fp(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()[:8]


def pass_cli(*args, inp=None):
    return subprocess.run(["pass-cli", *args], input=inp, capture_output=True, text=True, env=ENV)


def main() -> int:
    items = {"LITELLM_MASTER_KEY": "sk-" + secrets.token_urlsafe(36), "SERVICE_KEY": secrets.token_urlsafe(48)}
    envf = AI / ".env"
    text = envf.read_text(encoding="utf-8")
    for name in items:
        if len(re.findall(rf'^{name}="pass://{re.escape(VAULT)}/ai-stack {name}/password"', text, re.M)) != 1:
            print(f"{name}: .env reference is not the expected pass:// line: nothing changed")
            return 1
    for name, value in items.items():
        title = f"ai-stack {name} ({DATE})"
        if pass_cli("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "username").returncode == 0:
            print(f"{title} already exists: nothing changed (delete it or rerun tomorrow)")
            return 1
        tpl = {"title": title, "username": name, "email": None, "password": value, "totp_uri": None,
               "urls": [], "extra_fields": []}
        r = pass_cli("item", "create", "login", "--vault-name", VAULT, "--from-template", "-", inp=json.dumps(tpl))
        if r.returncode != 0:
            print(f"{title}: create failed (rc {r.returncode}); nothing else changed")
            return 1
        back = pass_cli("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "password").stdout.strip()
        if fp(back) != fp(value):
            print(f"{title}: read-back does not match (fp {fp(back)} vs {fp(value)}): stopping before the .env")
            return 1
        print(f"{title}: saved and read back (len {len(value)}, fp {fp(value)})")
    bk = Path(r"D:\archive") / DATE / "pass-items"
    bk.mkdir(parents=True, exist_ok=True)
    shutil.copy2(envf, bk / ".env")
    for name in items:
        text = re.sub(rf'^{name}="pass://{re.escape(VAULT)}/ai-stack {name}/password"',
                      f'{name}="pass://{VAULT}/ai-stack {name} ({DATE})/password"', text, flags=re.M)
    envf.write_bytes(text.encode("utf-8"))
    print(f".env now points at the new items (backup {bk}). Next: finish_pass_rotation_pc.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
