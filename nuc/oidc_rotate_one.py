#!/usr/bin/env python3
"""Rotate ONE OIDC client secret in auth.nuc.env, never printing a value (T0045).

Usage:
  python3 oidc_rotate_one.py <client id>                 rotate it in ~/nuc-homelab/auth.nuc.env
  python3 oidc_rotate_one.py --list                      ids, and which ones have a secret (no values)
  python3 oidc_rotate_one.py --env FILE --out DIR <id>   work on a copy (how it was tested)

What it does: backs the env file up (<file>.bak-<time>, same mode), swaps the one client's
"secret" for secrets.token_urlsafe(32), keeps every other byte of the line (quoting, order,
other clients), and writes the new value to <out>/<id>.secret (dir 700, file 600). It prints
only the id and the new length. The app side is a person's job: paste the value into that app's
own SSO page, then `~/bin/dc up -d auth-nuc <app>` (env_file is read only at creation).
NOTE 2026-11-25 (T0991, autopilot): since 2026-11-24 OIDC_CLIENTS is built from Pass refs
(docker-compose.yml + secrets.refs), no longer from auth.nuc.env. Restart ONLY with ~/bin/dc: plain
`docker compose up` starts auth-nuc with those secrets empty and the clients vanish from sign-in.
Edits to auth.nuc.env by this script no longer reach the running auth; rotate in Pass instead.

OUTCOME 2026-11-20 (autopilot, from todo-code/T0045.md): built and tested ONLY on a copy of
auth.nuc.env with --env/--out in a temp folder: --list gave 13 ids, 11 with a secret; a rotate
changed exactly that client's secret (all other clients and every other line equal), public
clients are refused, an unknown id is refused, the copy still parses. The real file was NOT
touched; no real secret was rotated (each app needs its admin sign-in, so Jason does that part).
"""
import argparse
import json
import os
import secrets
import shutil
import sys
import time

DEFAULT_ENV = os.path.expanduser("~/nuc-homelab/auth.nuc.env")
DEFAULT_OUT = os.path.expanduser("~/oidc-new")
KEY = "OIDC_CLIENTS="


def read_clients(path):
    """Return (lines, index of the OIDC_CLIENTS line, quote char or "", parsed client list)."""
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    idx = [n for n, l in enumerate(lines) if l.startswith(KEY)]
    if len(idx) != 1:
        sys.exit("expected exactly one OIDC_CLIENTS= line, found %d" % len(idx))
    i = idx[0]
    raw = lines[i][len(KEY):]
    # Keep the original quoting: env files may wrap the JSON in ' or ".
    wrap = raw[0] if raw[:1] in ("'", '"') and raw[-1:] == raw[:1] else ""
    clients = json.loads(raw[1:-1] if wrap else raw)
    return lines, i, wrap, clients


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("client", nargs="?")
    ap.add_argument("--env", default=DEFAULT_ENV)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    lines, i, wrap, clients = read_clients(a.env)
    if a.list:
        for c in clients:
            print(c.get("id"), "secret" if "secret" in c else "public")
        print("total", len(clients), "with secret", sum("secret" in c for c in clients))
        return
    if not a.client:
        sys.exit("give a client id (see --list)")
    match = [c for c in clients if c.get("id") == a.client]
    if not match:
        sys.exit("no client with id " + a.client)
    c = match[0]
    if "secret" not in c:
        sys.exit(a.client + " is a public client: nothing to rotate")

    new = secrets.token_urlsafe(32)
    c["secret"] = new
    # Back up first (copy2 keeps the 600 mode), then write in place of the one line only.
    shutil.copy2(a.env, a.env + ".bak-" + time.strftime("%Y%m%d%H%M%S"))
    lines[i] = KEY + wrap + json.dumps(clients, separators=(",", ":")) + wrap
    tmp = a.env + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    os.replace(tmp, a.env)

    os.makedirs(a.out, mode=0o700, exist_ok=True)
    fd = os.open(os.path.join(a.out, a.client + ".secret"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, new.encode())
    os.close(fd)
    print("rotated", a.client, "length", len(new), "new value in", os.path.join(a.out, a.client + ".secret"))


if __name__ == "__main__":
    main()
