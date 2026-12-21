"""Recreate CIFS docker volumes with the NAS 'homelab' password from env NAS_HOMELAB_PASSWORD.

Written 2026-12-09 for P1-SEC-pc-old-env-backups-hold-every (NAS password rotation).
Run under a pass-run env so the value never sits in a file:
    ~/bin/pass run --env-file refs -- python3 nas_vol_repoint.py VOL [VOL...]     (NUC / Pi)
    pass-cli run --env-file refs -- python nas_vol_repoint.py VOL                  (PC)
Per volume: keeps driver, type, device, every other mount option and every label; swaps only
password=. Refuses (no change) while any container holds a volume; remove them first, run this,
then compose up -d. Prints names only, never options.
"""
import json
import os
import re
import subprocess
import sys


def dk(*args, check=True):
    """Run a docker command; return stdout text. Never echoes args (they hold the password)."""
    r = subprocess.run(["docker", *args], capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"docker {args[0]} {args[1] if len(args) > 1 else ''} failed: {r.stderr.strip()[:200]}")
    return r.stdout


def main(vols):
    pw = os.environ.get("NAS_HOMELAB_PASSWORD", "")
    if not re.fullmatch(r"[A-Za-z0-9]{24,}", pw):
        sys.exit("NAS_HOMELAB_PASSWORD missing or not the expected alnum form")
    specs = {}
    for v in vols:
        info = json.loads(dk("volume", "inspect", v))[0]
        o = info["Options"].get("o", "")
        if "username=homelab" not in o or "password=" not in o:
            sys.exit(f"{v}: not a homelab CIFS volume, stopping before any change")
        specs[v] = info
    # 2026-12-09 audit fix: the first version stopped the users and then hit "volume is in use", because a
    # STOPPED container still holds its volume. That left 7 NUC services down mid-run. Now: refuse before any
    # change while any container (running or not) holds a volume. Caller removes them first (compose
    # `stop` + `rm -f`, or `docker rm`), runs this, then `compose up -d` (with -y if compose asks to recreate).
    holders = set()
    for v in vols:
        holders |= set(dk("ps", "-a", "--filter", f"volume={v}", "--format", "{{.Names}}").split())
    if holders:
        sys.exit(f"containers still hold these volumes: {sorted(holders)}. Remove them first. No change made.")
    for v, info in specs.items():
        opts = dict(info["Options"])
        opts["o"] = re.sub(r"password=[^,]*", "password=" + pw, opts["o"])
        args = ["volume", "create", "--driver", info["Driver"]]
        for k, val in opts.items():
            args += ["--opt", f"{k}={val}"]
        for k, val in (info.get("Labels") or {}).items():
            args += ["--label", f"{k}={val}"]
        dk("volume", "rm", v)
        dk(*args, v)
        print("recreated", v)
    print("done; now start the services again with compose up -d")


if __name__ == "__main__":
    main(sys.argv[1:])
