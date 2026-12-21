#!/usr/bin/env python3
"""auto_update.py - keep the non-critical containers on one machine current, with roll-back (T0878 step 2).

Reads ~/nuc-homelab/update-policy.tsv (machine, container, image, policy, reason). Only rows with
policy "auto" for this machine are touched; every other container is left alone (fail closed: a
container not in the file is "notify", so it is never updated here; Diun + the Tuesday email cover it).

For each auto container:
  1. Skip if it is not compose-managed (no recreate recipe; `docker run` args are not reconstructed).
  2. Skip if its compose config hash differs from the running one (someone edited the compose file
     and has not applied it; an update must never ship an unrelated config change).
  3. Tag the running image id as <repo>:rollback, then `docker pull` the image reference.
  4. Same image id after the pull = nothing new, no-op.
  5. Otherwise `docker compose up -d --no-deps <service>` and wait up to --wait seconds:
     with a healthcheck it must report healthy; without one it must stay running with no restarts.
  6. Unhealthy -> point the image reference back at the old id and recreate again (roll back).
One log line per container in ~/auto-update.log; an optional Kuma push at the end of a run.

Default is a dry run (prints what it would do, changes nothing). --apply makes changes.
Usage: auto_update.py [--apply] [--only NAME] [--machine nuc|pi] [--wait 90]

Kuma push: the push URL holds a token, so it is read from ~/.config/auto-update/kuma-push-url
(chmod 600, never printed or logged). Missing file = push skipped, noted in the log.
"""
from __future__ import annotations

import argparse
try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
import json
import os
import shlex
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

HOME = Path.home()
POLICY = HOME / "nuc-homelab" / "update-policy.tsv"
LOG = HOME / "auto-update.log"
LOCK = HOME / ".cache" / "auto-update.lock"
BAD = HOME / ".cache" / "auto-update-bad.json"
KUMA_URL_FILE = HOME / ".config" / "auto-update" / "kuma-push-url"


def run(cmd: list[str], check: bool = False) -> subprocess.CompletedProcess:
    """Run a command, capture text output; raise only when check=True and it fails."""
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def log(line: str) -> None:
    """Print one line and append it, time-stamped, to ~/auto-update.log."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(line)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"{stamp} {line}\n")


def machine_name() -> str:
    """Guess this machine's name in the policy file from the hostname (nuc or pi)."""
    host = socket.gethostname().lower()
    if os.name == "nt":
        return "pc"
    return "pi" if ("pi" in host or "alex" in host) else "nuc"


def auto_rows(machine: str, policy: Path) -> list[tuple[str, str]]:
    """Return (container, image) for every policy=auto row of this machine; comments skipped."""
    rows = []
    for raw in policy.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        parts = raw.split("\t")
        if len(parts) >= 4 and parts[0] == machine and parts[3] == "auto":
            rows.append((parts[1], parts[2]))
    return rows


def inspect(name: str) -> dict | None:
    """docker inspect one container; None when it does not exist."""
    res = run(["docker", "inspect", name])
    if res.returncode != 0:
        return None
    return json.loads(res.stdout)[0]


def image_id(ref: str) -> str | None:
    """Local image id behind a reference like repo:tag, or None if not present."""
    res = run(["docker", "image", "inspect", "-f", "{{.Id}}", ref])
    return res.stdout.strip() if res.returncode == 0 else None


def load_bad() -> dict:
    """Image ids that failed health here before, per container (~/.cache/auto-update-bad.json)."""
    try:
        return json.loads(BAD.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_bad(bad: dict) -> None:
    """Write the failed-image memory back."""
    BAD.parent.mkdir(parents=True, exist_ok=True)
    BAD.write_text(json.dumps(bad, indent=1), encoding="utf-8")


WRAP: list[str] = []  # set from --wrap; prefix for every compose call


def compose_cmd(labels: dict) -> list[str]:
    """Build the `docker compose` prefix that manages this container, from its compose labels.

    --wrap puts a command in front, e.g. on the Pi `~/bin/pass run --env-file ~/stack/secrets.refs --`.
    Found 2026-11-24: the Pi stack's compose.yml needs N8N_ENCRYPTION_KEY and other values that exist only
    when injected from Proton Pass (same as ~/bin/dc-stack); without the wrapper `config --hash` failed and
    every Pi container was (correctly) skipped as drift.
    """
    cmd = WRAP + ["docker", "compose", "-p", labels["com.docker.compose.project"]]
    workdir = labels.get("com.docker.compose.project.working_dir")
    if workdir:
        # --project-directory so the project's .env is found the same way as by hand.
        cmd += ["--project-directory", workdir]
    for cfg in labels.get("com.docker.compose.project.config_files", "").split(","):
        if cfg:
            cmd += ["-f", cfg]
    return cmd


def config_drift(labels: dict, service: str) -> bool:
    """True when the compose file's hash for this service differs from the running container's."""
    res = run(compose_cmd(labels) + ["config", "--hash", service])
    if res.returncode != 0:
        return True  # cannot tell = treat as drift, skip (fail closed)
    # Output is "<service> <hash>".
    want = res.stdout.strip().split()[-1] if res.stdout.strip() else ""
    return want != labels.get("com.docker.compose.config-hash", "")


def wait_ok(name: str, wait: int) -> tuple[bool, str]:
    """Wait for the recreated container: healthy (if it has a healthcheck) or running without restarts."""
    deadline = time.time() + wait
    first = inspect(name)
    start_restarts = first["RestartCount"] if first else 0
    while time.time() < deadline:
        info = inspect(name)
        if info is None:
            return False, "container missing after recreate"
        state = info["State"]
        if not state.get("Running"):
            return False, f"not running (status {state.get('Status')}, exit {state.get('ExitCode')})"
        if info["RestartCount"] > start_restarts:
            return False, "restarted while waiting"
        health = (state.get("Health") or {}).get("Status")
        if health == "healthy":
            return True, "healthy"
        if health == "unhealthy":
            return False, "unhealthy"
        time.sleep(5)
    info = inspect(name)
    health = ((info or {}).get("State", {}).get("Health") or {}).get("Status")
    if health:  # has a healthcheck but never reached healthy inside the window
        return False, f"health still '{health}' after {wait}s"
    return True, f"running {wait}s, no restarts (no healthcheck)"


def update_one(name: str, ref: str, apply: bool, wait: int) -> str:
    """Update one auto container; returns the result word (ok/same/skip/rolled-back/failed/dry)."""
    info = inspect(name)
    if info is None:
        log(f"{name}: skip, container not found")
        return "skip"
    labels = info["Config"].get("Labels") or {}
    service = labels.get("com.docker.compose.service")
    if not service or "com.docker.compose.project" not in labels:
        log(f"{name}: skip, not compose-managed (no recreate recipe)")
        return "skip"
    running_ref = info["Config"]["Image"]
    if running_ref != ref:
        # The policy file and the live container disagree: someone changed the image. Do not guess.
        log(f"{name}: skip, policy image {ref} but container runs {running_ref}")
        return "skip"
    if "@sha256:" in ref:
        log(f"{name}: skip, digest-pinned reference")
        return "skip"
    if config_drift(labels, service):
        log(f"{name}: skip, compose config changed since it was started (apply by hand first)")
        return "skip"
    old_id = info["Image"]
    repo = ref.rsplit(":", 1)[0] if ":" in ref.split("/")[-1] else ref
    rollback_ref = f"{repo}:rollback"
    if not apply:
        log(f"{name}: dry, would tag {old_id[:19]} as {rollback_ref}, pull {ref}, recreate {service}")
        return "dry"

    run(["docker", "tag", old_id, rollback_ref], check=True)
    pull = run(["docker", "pull", "-q", ref])
    if pull.returncode != 0:
        log(f"{name}: failed, pull error: {pull.stderr.strip()[-200:]}")
        return "failed"
    new_id = image_id(ref)
    if new_id == old_id:
        log(f"{name}: same, already newest")
        return "same"
    bad = load_bad()
    if bad.get(name) == new_id:
        # Found in the 2026-11-24 rollback test: after a roll-back the reference points at the old id
        # again, so every later run re-pulled the same broken image and recreated/rolled back again.
        # Remember the failed id and wait for the NEXT upstream image instead.
        run(["docker", "tag", old_id, ref], check=True)
        log(f"{name}: skip, newest image {new_id[:19]} already failed here once")
        return "skip"

    up = run(compose_cmd(labels) + ["up", "-d", "--no-deps", service])
    ok, why = (False, f"compose up error: {up.stderr.strip()[-200:]}") if up.returncode else wait_ok(name, wait)
    if ok:
        log(f"{name}: ok, {old_id[:19]} -> {(new_id or '')[:19]} ({why}); rollback kept as {rollback_ref}")
        return "ok"

    # Roll back: point the reference at the old id again so compose recreates from it.
    run(["docker", "tag", old_id, ref], check=True)
    back = run(compose_cmd(labels) + ["up", "-d", "--no-deps", service])
    ok2, why2 = (False, "compose up error") if back.returncode else wait_ok(name, wait)
    bad[name] = new_id
    save_bad(bad)
    state = "rolled-back" if ok2 else "failed"
    log(f"{name}: {state}, new image {(new_id or '')[:19]} {why}; old image {why2}")
    return state


def kuma_push(counts: dict) -> None:
    """Send one push to Uptime Kuma (status down if anything failed); skipped if no URL file."""
    if not KUMA_URL_FILE.exists():
        log("kuma: push skipped, no ~/.config/auto-update/kuma-push-url")
        return
    base = KUMA_URL_FILE.read_text(encoding="utf-8").strip().split("?")[0]
    status = "down" if counts.get("failed") else "up"
    msg = " ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    url = base + "?" + urllib.parse.urlencode({"status": status, "msg": msg})
    try:
        urllib.request.urlopen(url, timeout=15).read()
    except OSError as err:  # never print the URL: it holds the push token
        log(f"kuma: push failed ({type(err).__name__})")


def main() -> int:
    """Parse args, take the lock, update every auto container of this machine, summarise."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="make changes (default: dry run)")
    ap.add_argument("--only", help="one container name")
    ap.add_argument("--machine", default=machine_name())
    ap.add_argument("--wait", type=int, default=90, help="seconds to wait for health")
    ap.add_argument("--policy", type=Path, default=POLICY, help="policy file (tests use a scratch one)")
    ap.add_argument("--wrap", default="", help="command put before each docker compose call (secrets)")
    args = ap.parse_args()
    WRAP[:] = shlex.split(os.path.expanduser(args.wrap)) if args.wrap else []

    LOCK.parent.mkdir(parents=True, exist_ok=True)
    lock_fh = LOCK.open("w")
    try:
        if fcntl:
            fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:  # Windows (PC, step 5): no fcntl; msvcrt locks the first byte instead
            import msvcrt
            msvcrt.locking(lock_fh.fileno(), msvcrt.LK_NBLCK, 1)
    except (BlockingIOError, OSError):
        print("another auto_update run holds the lock; exiting")
        return 0

    rows = auto_rows(args.machine, args.policy)
    if args.only:
        rows = [r for r in rows if r[0] == args.only]
    mode = "apply" if args.apply else "dry"
    log(f"run start: machine={args.machine} mode={mode} containers={len(rows)}")
    counts: dict[str, int] = {}
    for name, ref in rows:
        try:
            res = update_one(name, ref, args.apply, args.wait)
        except subprocess.CalledProcessError as err:
            log(f"{name}: failed, {err.cmd[:3]} exit {err.returncode}")
            res = "failed"
        counts[res] = counts.get(res, 0) + 1
    log("run end: " + " ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    if args.apply:
        kuma_push(counts)
    return 1 if counts.get("failed") else 0


if __name__ == "__main__":
    sys.exit(main())
