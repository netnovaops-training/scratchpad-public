"""rotate_secrets_key.py - rotate the secrets-page proxy key (NUC Caddy -> Pi secrets page), never printing it.

    py -3.14 -I D:/overnight/2026-11-23/keys/rotate_secrets_key.py      (from the PC: it reaches both machines)

T0023 step 1 leftover (the old key was printed in a chat on 10-28). The same value lives in:
  NUC ~/nuc-homelab/web/caddy.nuc.env  SECRETS_KEY        (Caddy sends it as X-Secrets-Key; caddy-nuc env_file)
  Pi  ~/.secrets/secrets-page/web.env   SECRETS_PROXY_KEY  (the secrets container checks it; compose ~/secrets-page/deploy)
Steps: new 48-hex value made here, in memory; each file backed up (600) next to an archive folder on its own
machine, written through a small python program that reads the value from stdin; Pi `secrets` and NUC `caddy-nuc`
recreated. Tests: on the Pi, the new key gets past the proxy check (401 = "now sign in") and the old key is
refused (403); the RUNNING caddy-nuc and secrets containers hold the same sha256 fingerprint. Any failure restores
both files and recreates both containers.
Variables: NUC / PI (ssh targets), EDIT (remote file editor, value from stdin), new / fp (key and fingerprint).
"""
import hashlib
import secrets
import subprocess
import sys

NUC = ["ssh", "server@100.64.0.10"]
PI = ["ssh", "-p", "1143", "jason@100.64.0.11"]
EDIT = r'''import os, re, shutil, sys, datetime
path, name, bk = sys.argv[1], sys.argv[2], sys.argv[3]
v = sys.stdin.read().strip()
t = open(path, encoding="utf-8").read()
m = re.search(r"^" + name + r"=(.*)$", t, re.M)
if not m or not re.fullmatch(r"[0-9a-f]{48}", v): sys.exit("bad input")
os.makedirs(bk, mode=0o700, exist_ok=True)
if not os.path.exists(os.path.join(bk, os.path.basename(path))):
    shutil.copy2(path, os.path.join(bk, os.path.basename(path)))
open(path, "w", encoding="utf-8").write(t[:m.start(1)] + v + t[m.end(1):])
os.chmod(path, 0o600)
print("written")'''
RESTORE = r'''import shutil, sys, os
shutil.copy2(os.path.join(sys.argv[3], os.path.basename(sys.argv[1])), sys.argv[1]); print("restored")'''
NUC_F = ("/home/user/nuc-homelab/web/caddy.nuc.env", "SECRETS_KEY", "/home/user/archive/2026-11-23/secrets-key-rotate")
PI_F = ("/home/user/.secrets/secrets-page/web.env", "SECRETS_PROXY_KEY", "/home/user/archive/2026-11-23/secrets-key-rotate")
FP_CONTAINER = ('docker inspect {c} --format "{{{{range .Config.Env}}}}{{{{println .}}}}{{{{end}}}}" | '
                'python3 -c "import sys,re,hashlib;m=re.search(r\'^{n}=(.*)$\',sys.stdin.read(),re.M);'
                'print(hashlib.sha256((m.group(1).strip() if m else \'\').encode()).hexdigest()[:8])"')
# OUTCOME 11-23 first run: an escaped-quote version of this line sent a malformed header (400 for every key);
# a raw string with single quotes around the printf format is what curl reads correctly (checked by hand: 401).
# Windows adds \r to text sent over ssh stdin (pass-cli-safety rule 8): keep only key characters.
PI_TEST = r"""read -r K; K=$(printf %s "$K" | tr -cd '[:alnum:]_-'); printf 'header = "X-Secrets-Key: %s"\n' "$K" | curl -s -o /dev/null -w "%{http_code}" --max-time 8 -K - http://100.64.0.11:17743/api/health"""


def run(target, cmd, stdin=None):
    return subprocess.run(target + [cmd], input=stdin, capture_output=True, text=True)


def edit(target, f, value):
    return run(target, f"python3 -c '{EDIT}' {f[0]} {f[1]} {f[2]}", value + "\n").stdout.strip()


def restore_all():
    run(PI, f"python3 -c '{RESTORE}' {PI_F[0]} {PI_F[1]} {PI_F[2]}")
    run(NUC, f"python3 -c '{RESTORE}' {NUC_F[0]} {NUC_F[1]} {NUC_F[2]}")
    run(PI, "cd ~/secrets-page/deploy && docker compose --env-file ~/.secrets/secrets-page/web.env up -d secrets")
    run(NUC, "cd ~/nuc-homelab && docker compose up -d caddy-nuc")
    print("restored both files and recreated both containers")


def fp(v):
    return hashlib.sha256(v.encode()).hexdigest()[:8]


old = run(PI, f'python3 -c "import re;print(re.search(r\'^SECRETS_PROXY_KEY=(.*)$\',open(\'{PI_F[0]}\').read(),re.M).group(1).strip())"').stdout.strip()
print(f"old key length {len(old)}; old key on the Pi -> {run(PI, PI_TEST, old + chr(10)).stdout} (401 = passes the proxy check)")
new = secrets.token_hex(24)
if edit(PI, PI_F, new) != "written" or edit(NUC, NUC_F, new) != "written":
    restore_all()
    sys.exit("could not write a file: restored")
a = run(PI, "cd ~/secrets-page/deploy && docker compose --env-file ~/.secrets/secrets-page/web.env up -d secrets").returncode
b = run(NUC, "cd ~/nuc-homelab && docker compose up -d caddy-nuc").returncode
print(f"recreate Pi secrets: {'ok' if a == 0 else 'FAILED'}, NUC caddy-nuc: {'ok' if b == 0 else 'FAILED'}")
subprocess.run(["powershell", "-NoProfile", "-Command", "Start-Sleep 6"])
t_new = run(PI, PI_TEST, new + "\n").stdout
t_old = run(PI, PI_TEST, old + "\n").stdout
f_caddy = run(NUC, FP_CONTAINER.format(c="caddy-nuc", n="SECRETS_KEY")).stdout.strip()
f_pi = run(PI, FP_CONTAINER.format(c="secrets", n="SECRETS_PROXY_KEY")).stdout.strip()
print(f"after: new -> {t_new} (want 401), old -> {t_old} (want 403); fingerprints new {fp(new)}, running caddy-nuc {f_caddy}, running secrets {f_pi}")
if t_new != "401" or t_old != "403" or not (f_caddy == f_pi == fp(new)):
    restore_all()
    sys.exit("TEST FAILED")
print("ROTATED")
