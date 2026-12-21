#!/usr/bin/env python3
"""write_litellm_master.py - NUC side of finish_pass_rotation_pc.py (2026-11-23). Value on STDIN, never printed.

    printf %s "$NEW" | python3 ~/learning-src/write_litellm_master.py

Writes the new LiteLLM master key to ~/nuc-homelab/auth.nuc.env (LITELLM_MASTER_KEY) and ~/nuc-homelab/.env
(LITELLM_KEY), in place (same inode: auth.nuc.env is also a single-file bind mount). Backups first, mode 600,
in ~/archive/<date>/keys/. Stray characters from Windows stdin are dropped (pass-cli-safety rule 8).
Variables: v (the value), p (each file), t (its text).
"""
import pathlib
import re
import sys
import time

v = re.sub(r"[^A-Za-z0-9_\-]", "", sys.stdin.read())
if not (v.startswith("sk-") and len(v) > 20):
    sys.exit("bad value on stdin: nothing written")
arch = pathlib.Path.home() / "archive" / time.strftime("%F") / "keys"
arch.mkdir(parents=True, exist_ok=True)
arch.chmod(0o700)
for f, n in (("auth.nuc.env", "LITELLM_MASTER_KEY"), (".env", "LITELLM_KEY")):
    p = pathlib.Path.home() / "nuc-homelab" / f
    t = p.read_text()
    if len(re.findall(rf"^{n}=", t, re.M)) != 1:
        sys.exit(f"{f}: expected one {n}= line: nothing written")
    b = arch / f"{f}.{n}.before"
    b.write_text(t)
    b.chmod(0o600)
    with open(p, "r+") as h:
        h.write(re.sub(rf"^{n}=.*$", lambda _m: f"{n}={v}", t, flags=re.M))
        h.truncate()
print(f"nuc files written (length {len(v)})")
