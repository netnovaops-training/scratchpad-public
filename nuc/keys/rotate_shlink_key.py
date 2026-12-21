#!/usr/bin/env python3
"""rotate_shlink_key.py - rotate the Shlink API key, never printing a key or a key name (T0163, 2026-11-23).

    python3 rotate_shlink_key.py          (on the NUC, as server)

Why: Shlink 5 only reads INITIAL_API_KEY (compose, from ~/nuc-homelab/.env SHLINK_API_KEY) at FIRST boot; after
that the keys live in Shlink's own database. So a rotation happens inside Shlink: generate a new key, check it
works, write it to .env (so .env matches the live key), disable every OTHER enabled key by name, then check the
old key is refused and the new one still works. Nothing else on the NUC calls the Shlink API (checked 11-23).
Keys and key names travel only through variables and stdin (never a command line: `ps` shows command lines).
On any failure before the old key is disabled, nothing is changed except a new extra key (disabled again).
Prints statuses and lengths only.
Variables: ENVF (.env), BK (backup folder), NAME (the new key's name), old / new (key values), others (names).
"""
import datetime
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ENVF = Path.home() / "nuc-homelab" / ".env"
stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
BK = Path.home() / "archive" / datetime.date.today().isoformat() / f"shlink-key-rotate-{stamp}"
NAME = f"rotated-{stamp}"


def sh(args, stdin=None):
    return subprocess.run(args, input=stdin, capture_output=True, text=True)


def works(key: str) -> int:
    """HTTP code for GET /rest/v3/short-urls with this key, from inside the container (key via stdin)."""
    r = sh(["docker", "exec", "-i", "shlink", "sh", "-c",
            'read -r K; curl -s -o /dev/null -w "%{http_code}" -H "X-Api-Key: $K" http://127.0.0.1:8080/rest/v3/short-urls'],
           stdin=key + "\n")
    return int(r.stdout.strip() or 0)


def enabled_names():
    """Names of enabled keys, parsed from `api-key:list` (kept in memory, never printed)."""
    out = sh(["docker", "exec", "shlink", "shlink", "api-key:list"]).stdout
    names = []
    for line in out.splitlines():
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) >= 2 and cols[1] == "+++" and cols[0] and cols[0] != "Name":
            names.append(cols[0])
    return names


text = ENVF.read_text(encoding="utf-8")
m = re.search(r"^SHLINK_API_KEY=(.*)$", text, re.M)
if not m:
    sys.exit("SHLINK_API_KEY not in .env: nothing changed")
old = m.group(1).strip().strip('"').strip("'")
print(f"old key length {len(old)}; old key works: {works(old)} (200 = yes)")
before = set(enabled_names())
print(f"enabled keys before: {len(before)}")

gen = sh(["docker", "exec", "shlink", "shlink", "api-key:generate", f"--name={NAME}"]).stdout
mk = re.search(r'Generated API key:\s*"([^"]+)"', gen)
if not mk:
    sys.exit("could not read the new key from api-key:generate: nothing else changed")
new = mk.group(1)
print(f"new key generated, length {len(new)}; new key works: {works(new)}")
if works(new) != 200:
    sh(["docker", "exec", "shlink", "shlink", "api-key:disable", NAME])
    sys.exit("new key did not work: it was disabled again; .env and the old key unchanged")

BK.mkdir(parents=True, exist_ok=True)
os.chmod(BK, 0o700)
shutil.copy2(ENVF, BK / ".env")
os.chmod(BK / ".env", 0o600)
ENVF.write_text(text[:m.start(1)] + new + text[m.end(1):], encoding="utf-8")
os.chmod(ENVF, 0o600)
print(f".env updated (backup in {BK})")

others = [n for n in enabled_names() if n != NAME]
for n in others:
    sh(["docker", "exec", "shlink", "shlink", "api-key:disable", n])
print(f"disabled {len(others)} other key(s)")
o, n2 = works(old), works(new)
print(f"after: old key -> {o} (want 401), new key -> {n2} (want 200), enabled keys now: {len(enabled_names())}")
if o == 200 or n2 != 200:
    sys.exit("CHECK FAILED: look before going on (backup above)")
print("ROTATED")
