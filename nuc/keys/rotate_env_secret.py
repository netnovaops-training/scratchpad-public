#!/usr/bin/env python3
"""rotate_env_secret.py - rotate one secret that lives as NAME=value in NUC env files (2026-11-23).

    python3 rotate_env_secret.py NAME FILE[,FILE...] SERVICE[,SERVICE...] [--bytes N]

Writes one new random value (secrets.token_urlsafe) to every FILE that has a line NAME=..., recreates the
compose SERVICEs, waits for them to be healthy, then runs the check for NAME (CHECKS below). On any failure the
old files are written back and the services recreated again, so a failed rotation leaves things as they were.
Nothing is printed but lengths and an 8-character sha256 fingerprint (pass-cli-safety: never values).
Files are rewritten IN PLACE (same inode): auth.nuc.env is also bind-mounted as a single file into
messagejay-setupbot, and a rename would leave that mount on the old copy.
Backups: ~/archive/<date>/keys/<file>.<NAME>.before (mode 600).
Used 2026-11-23 for AUTH_SECRET, PAPERLESS_SECRET_KEY and SERVICE_KEY (Jason: "rotate all 4").
The new values are NOT in Proton Pass: Jason updates the Pass copies (the secret-store write is his).
Variables: name, files, services, new (the new value, never printed), old_text (file -> previous text).
"""
import hashlib
import os
import pathlib
import re
import secrets
import subprocess
import sys
import time

COMPOSE = pathlib.Path.home() / "nuc-homelab" / "docker-compose.yml"
# Per-key check after the restart: a command whose exit status 0 means "the new value works".
CHECKS = {
    # intake asks the auth service with the service key; Jason's admin address has jellyfin=full (11-23).
    "SERVICE_KEY": ["docker", "exec", "intake", "python", "-c",
                    "import app, dropconfig, sys; ok=[e for e,p in dropconfig.WHO.items() if p=='jason' and "
                    "app.level_for(e,'jellyfin')=='full']; sys.exit(0 if ok else 1)"],
    # AUTH_SECRET and PAPERLESS_SECRET_KEY: the containers' own healthchecks (auth /healthz, paperless :8000)
    # are the check; sessions signed with the old secret simply stop working (everyone signs in once).
}


def fp(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()[:8]


def recreate(services):
    subprocess.run(["docker", "compose", "-f", str(COMPOSE), "up", "-d", "--force-recreate", *services],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def healthy(services, wait=240) -> bool:
    """True once every service's Docker healthcheck says healthy (all three used here have one)."""
    end = time.time() + wait
    while time.time() < end:
        states = [subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", s],
                                 capture_output=True, text=True).stdout.strip() for s in services]
        if all(x == "healthy" for x in states):
            return True
        time.sleep(3)
    return False


def main() -> int:
    name, files, services = sys.argv[1], [pathlib.Path(f).expanduser() for f in sys.argv[2].split(",")], sys.argv[3].split(",")
    nbytes = int(sys.argv[sys.argv.index("--bytes") + 1]) if "--bytes" in sys.argv else 48
    pat = re.compile(rf"^{re.escape(name)}=(.*)$", re.M)
    old_text, olds = {}, set()
    for f in files:
        t = f.read_text(encoding="utf-8")
        m = pat.findall(t)
        if len(m) != 1:
            print(f"{f.name}: expected one {name}= line, found {len(m)}; nothing changed")
            return 1
        old_text[f] = t
        olds.add(m[0])
    if len(olds) != 1:
        print(f"{name}: the files disagree on the current value ({len(olds)} different); nothing changed")
        return 1
    old = olds.pop()
    print(f"{name}: old length {len(old)} fp {fp(old)}")
    arch = pathlib.Path.home() / "archive" / time.strftime("%F") / "keys"
    arch.mkdir(parents=True, exist_ok=True)
    os.chmod(arch, 0o700)
    for f, t in old_text.items():
        b = arch / f"{f.name}.{name}.before"
        b.write_text(t, encoding="utf-8")
        os.chmod(b, 0o600)
    new = secrets.token_urlsafe(nbytes)
    for f, t in old_text.items():
        with open(f, "r+", encoding="utf-8") as h:          # in place: same inode for single-file bind mounts
            h.write(pat.sub(lambda _m: f"{name}={new}", t))
            h.truncate()
    print(f"{name}: new length {len(new)} fp {fp(new)} written to {', '.join(f.name for f in files)}")
    try:
        recreate(services)
        if not healthy(services):
            raise RuntimeError("not healthy after restart")
        chk = CHECKS.get(name)
        if chk and subprocess.run(chk, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
            raise RuntimeError("the check for this key failed")
    except Exception as e:  # noqa: BLE001  -- any failure: put the old value back
        print(f"{name}: FAILED ({e}); restoring the old value")
        for f, t in old_text.items():
            with open(f, "r+", encoding="utf-8") as h:
                h.write(t)
                h.truncate()
        recreate(services)
        print(f"{name}: restored, services healthy again: {healthy(services)}")
        return 1
    print(f"{name}: OK (services healthy, check passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
