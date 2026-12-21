#!/usr/bin/env python3
"""rotate_drop_key.py - rotate the drop key (X-Drop-Key) on the NUC, never printing it (T0163, 2026-11-23).

    python3 rotate_drop_key.py          (on the NUC, as server)

The same 64-hex value lives in: ~/nuc-homelab/.env INTAKE_KEY (read by intake and auth-nuc) and
~/nuc-homelab/web/caddy.nuc.env DROP_KEY (Caddy adds it as X-Drop-Key). The PC's ai-stack .env INTAKE_KEY is
updated afterwards by the PC-side script (rotate_drop_key_pc.py), which reads the new value over ssh.
Steps: back up both files (700/600), write the new value, recreate intake + auth-nuc + caddy-nuc, then test:
direct to intake (192.168.1.86:8100/healthz) new key -> 200 and old key -> 403; through Caddy (the public
manifest of the drop site) -> 200. Any failure restores both files and recreates the containers again.
Garden Drop has its own key (~/.config/garden-drop) and is not touched.
Variables: H (home), FILES (file -> variable name), BK (backup folder), old / new (the key values).
"""
import datetime
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

H = Path.home()
FILES = {H / "nuc-homelab/.env": "INTAKE_KEY", H / "nuc-homelab/web/caddy.nuc.env": "DROP_KEY"}
BK = H / "archive" / datetime.date.today().isoformat() / f"drop-key-rotate-{datetime.datetime.now():%H%M%S}"


def read(path, name):
    m = re.search(rf"^{name}=(.*)$", path.read_text(encoding="utf-8"), re.M)
    return m.group(1).strip().strip('"').strip("'") if m else None


def write(path, name, value):
    t = path.read_text(encoding="utf-8")
    m = re.search(rf"^{name}=(.*)$", t, re.M)
    path.write_text(t[:m.start(1)] + value + t[m.end(1):], encoding="utf-8")
    os.chmod(path, 0o600)


def recreate():
    r = subprocess.run(["docker", "compose", "up", "-d", "intake", "auth-nuc", "caddy-nuc"], cwd=H / "nuc-homelab",
                       capture_output=True, text=True)
    for _ in range(40):
        s = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", "intake"], capture_output=True,
                           text=True).stdout.strip()
        if s == "healthy":
            break
        time.sleep(2)
    print(f"recreate intake/auth-nuc/caddy-nuc: {'ok' if r.returncode == 0 else 'FAILED'}; intake {s}")


def direct(key):
    """intake /healthz from this host (peer 192.168.1.86 must send the key); key via a curl config on stdin."""
    r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10", "-K", "-",
                        "http://192.168.1.86:8100/healthz"], input=f'header = "X-Drop-Key: {key}"\n',
                       capture_output=True, text=True)
    return r.stdout.strip()


def via_caddy():
    r = subprocess.run(["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10", "--resolve",
                        "drop.home.example.net:8543:127.0.0.1",
                        "https://drop.home.example.net:8543/manifest.webmanifest"], capture_output=True, text=True)
    return r.stdout.strip()


old = {p: read(p, n) for p, n in FILES.items()}
if None in old.values() or len(set(old.values())) != 1:
    sys.exit("the copies are missing or differ: nothing changed")
old_value = next(iter(old.values()))
print(f"before: copies agree (length {len(old_value)}); direct old -> {direct(old_value)}, via Caddy -> {via_caddy()}")
BK.mkdir(parents=True, exist_ok=True)
os.chmod(BK, 0o700)
for p in FILES:
    shutil.copy2(p, BK / p.name)
    os.chmod(BK / p.name, 0o600)
new = secrets.token_hex(32)
for p, n in FILES.items():
    write(p, n, new)
recreate()
d_new, d_old, c = direct(new), direct(old_value), via_caddy()
print(f"after: direct new -> {d_new} (want 200), direct old -> {d_old} (want 403), via Caddy -> {c} (want 200)")
if d_new != "200" or d_old != "403" or c != "200":
    for p in FILES:
        shutil.copy2(BK / p.name, p)
    recreate()
    sys.exit(f"TEST FAILED: both files restored from {BK}, containers recreated")
print(f"ROTATED (backup {BK}); now run the PC side")
