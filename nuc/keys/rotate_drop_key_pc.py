"""rotate_drop_key_pc.py - PC side of the drop-key rotation (2026-11-23). Never prints the key.

    py -3.14 -I D:/overnight/2026-11-23/keys/rotate_drop_key_pc.py

Reads the NUC's new INTAKE_KEY over ssh into a variable (stdout captured, never shown), keeps only hex characters
and checks the length is 64, backs up the PC's ai-stack .env to D:/archive/2026-11-23/, writes INTAKE_KEY there,
recreates the PC's `auth` container (it sends the key to the drop for /app/file), and compares sha256 fingerprints
of the NUC and PC copies.
Variables: ENVF (PC .env), BK (backup folder), key (the new value), fp() (8-character fingerprint).
"""
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

ENVF = Path(r"C:\Jasons New Site\www\ai-stack\.env")
BK = Path(r"D:\archive\2026-11-23\drop-key-rotate-pc")
NUC_READ = ("python3 -c \"import re;t=open('/home/user/nuc-homelab/.env').read();"
            "print(re.search(r'^INTAKE_KEY=(.*)$',t,re.M).group(1).strip())\"")


def fp(v):
    return hashlib.sha256(v.encode()).hexdigest()[:8]


r = subprocess.run(["ssh", "server@100.64.0.10", NUC_READ], capture_output=True, text=True)
key = re.sub(r"[^0-9a-f]", "", r.stdout)
if len(key) != 64:
    sys.exit(f"read {len(key)} hex characters from the NUC, expected 64: nothing changed")
text = ENVF.read_text(encoding="utf-8")
m = re.search(r"^INTAKE_KEY=(.*)$", text, re.M)
if not m:
    sys.exit("INTAKE_KEY not in the PC .env: nothing changed")
BK.mkdir(parents=True, exist_ok=True)
shutil.copy2(ENVF, BK / ".env")
ENVF.write_text(text[:m.start(1)] + key + text[m.end(1):], encoding="utf-8", newline="")
print(f"PC .env updated (backup {BK}); NUC fp {fp(key)}, PC fp {fp(re.search(r'^INTAKE_KEY=(.*)$', ENVF.read_text(encoding='utf-8'), re.M).group(1).strip())}")
up = subprocess.run(["docker", "compose", "up", "-d", "auth"], cwd=ENVF.parent, capture_output=True, text=True)
print(f"recreate PC auth: {'ok' if up.returncode == 0 else 'FAILED: ' + up.stderr.strip()[-200:]}")
