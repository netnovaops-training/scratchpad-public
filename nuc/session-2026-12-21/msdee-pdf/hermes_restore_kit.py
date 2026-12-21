"""Hermes restore kit -> Mom's USB drive (12-21, ticket 1413 Part 9). Runs nightly on the PC (task "HermesRestoreKit").

Why: if the PC dies, the laptop can rebuild Hermes (memories + state + code) and the GPU parts of the site from this kit.
What goes in (read-only mounts): docker volumes ai-stack_hermes_memory + ai-stack_hermes_state, the hermes/ code,
the ai-stack compose files + ai-compose.cmd + config/, and RESTORE.md. No .env files: secrets come back from Pass.
How: official restic image (encrypted + authenticated + deduped repo) -> sftp to msdee
/mnt/pat-usb/restore-kit over Tailscale (ssh :850, PC key copied into the container's /tmp with 600, PC known_hosts,
so no trust-on-first-use). Mom's stick holds no readable private data. Password: Pass "NUC services" /
"Hermes restore kit (restic)", made here on first run, read back and compared by fingerprint, never printed.
Keeps 7 daily + 4 weekly snapshots. --restore-test restores the latest into D:\\restore-kit-test and compares counts.
"""
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

VAULT, TITLE = "NUC services", "Hermes restore kit (restic)"
AI = Path(r"C:\Jasons New Site\www\ai-stack")
STAGE = Path(r"D:\restore-kit-stage")
SSH = Path.home() / ".ssh"
REPO = "sftp:pat:/mnt/pat-usb/restore-kit"
SFTP = ("ssh -i /tmp/k -o UserKnownHostsFile=/tmp/kh -o StrictHostKeyChecking=yes -p 850 "
        "jason@100.64.0.16 -s sftp")
RESTORE_MD = """# Hermes restore kit (made nightly by D:\\scratchpad\\tools\\hermes_restore_kit.py on the PC)
Encrypted restic repo. Password: Proton Pass, vault "NUC services", item "Hermes restore kit (restic)".
On the laptop (Docker Desktop + Tailscale + pass-cli logged in):
1. Plug the PAT-USB stick in (ext4: read it from WSL), or reach it over Tailscale: sftp jason@100.64.0.16 -p 850.
2. restic -r <repo> snapshots ; restic -r <repo> restore latest --target C:\\hermes-restore
3. Make volumes and fill them: docker volume create ai-stack_hermes_memory (and _state), then
   docker run --rm -v ai-stack_hermes_memory:/v -v C:\\hermes-restore\\kit\\hermes_memory:/s alpine cp -a /s/. /v/
4. Copy kit\\site\\* and kit\\hermes-code into a fresh ai-stack folder, fill .env from Pass (pass:// refs),
   then ai-compose.cmd up -d hermes hermes-http (never plain docker compose).
"""


def pas(*a, inp=None):
    """pass-cli with captured output (values never printed)."""
    return subprocess.run(["pass-cli", *a], input=inp, capture_output=True, text=True, encoding="utf-8")


def fp(v):
    """Short fingerprint for compare-without-printing."""
    return hashlib.sha256(v.encode()).hexdigest()[:10]


def password():
    """Read (or on first run create) the repo password from Pass."""
    r = pas("item", "view", "--vault-name", VAULT, "--item-title", TITLE, "--field", "password")
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip()
    new = secrets.token_urlsafe(32)
    tpl = {"title": TITLE, "username": "restic", "email": None, "password": new, "totp_uri": None,
           "urls": [], "extra_fields": []}
    if pas("item", "create", "login", "--vault-name", VAULT, "--from-template", "-", inp=json.dumps(tpl)).returncode:
        sys.exit("Pass create failed; nothing backed up")
    back = pas("item", "view", "--vault-name", VAULT, "--item-title", TITLE, "--field", "password").stdout.strip()
    if fp(back) != fp(new):
        sys.exit("Pass read-back differs; nothing backed up")
    print(f"made Pass item (len {len(new)})")
    return new


def stage():
    """Copy the small non-volume parts into STAGE/site (rebuilt each run)."""
    site = STAGE / "site"
    if site.exists():
        shutil.rmtree(site)
    site.mkdir(parents=True)
    for f in ["docker-compose.yml", "docker-compose.cpu.yml", "docker-compose.labels.yml", "docker-compose.web.yml",
              "ai-compose.cmd", "README.md", "ARCHITECTURE-MAP.md"]:
        if (AI / f).is_file():
            shutil.copy2(AI / f, site / f)
    shutil.copytree(AI / "config", site / "config", ignore=shutil.ignore_patterns(".env*", "*.key", "*.pem"))
    (site / "RESTORE.md").write_text(RESTORE_MD, encoding="utf-8")


def restic(cmd, extra_mounts=()):
    """Run one restic command in the official image; returns CompletedProcess."""
    sh = ("cp /ssh/k /tmp/k && chmod 600 /tmp/k && cp /ssh/kh /tmp/kh && "
          f"restic -r {REPO} -o sftp.command='{SFTP}' {cmd}")
    args = ["docker", "run", "--rm", "-e", "RESTIC_PASSWORD",
            "-v", f"{SSH / 'id_ed25519'}:/ssh/k:ro", "-v", f"{SSH / 'known_hosts'}:/ssh/kh:ro"]
    for m in extra_mounts:
        args += ["-v", m]
    return subprocess.run(args + ["--entrypoint", "sh", "restic/restic:latest", "-c", sh],
                          capture_output=True, text=True)


def main():
    """Back up (default) or --restore-test."""
    os.environ["RESTIC_PASSWORD"] = password()
    if "--restore-test" in sys.argv:
        out = Path(r"D:\restore-kit-test")
        if out.exists():
            shutil.rmtree(out)
        r = restic("restore latest --target /out", [f"{out}:/out"])
        n = sum(1 for p in (out / "kit" / "hermes_memory").rglob("*") if p.is_file())
        print(r.returncode, r.stderr[-300:], f"hermes_memory files restored: {n}")
        return r.returncode
    if restic("cat config").returncode != 0:
        r = restic("init")
        print("init", r.returncode, r.stderr[-300:])
    stage()
    mounts = ["ai-stack_hermes_memory:/kit/hermes_memory:ro", "ai-stack_hermes_state:/kit/hermes_state:ro",
              f"{AI / 'hermes'}:/kit/hermes-code:ro", f"{STAGE / 'site'}:/kit/site:ro"]
    r = restic("backup /kit --host pc --tag hermes --exclude '.env*' --exclude __pycache__ -q --json", mounts)
    summary = next((json.loads(x) for x in r.stdout.splitlines() if '"summary"' in x), {})
    print("backup", r.returncode, {k: summary.get(k) for k in ("files_new", "total_files_processed",
                                                                 "total_bytes_processed", "snapshot_id")})
    if r.returncode:
        print(r.stderr[-500:])
        return r.returncode
    f = restic("forget --keep-daily 7 --keep-weekly 4 --prune -q")
    print("forget", f.returncode)
    return f.returncode


if __name__ == "__main__":
    sys.exit(main())
