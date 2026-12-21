#!/usr/bin/env python3
"""weekly_updates.py - Tuesday 10 AM (Eastern) email: ONLY the containers that have a newer image (2026-11-18).

Jason, 2026-11-18: "On the notify I need an email on Tues at 10 am every week to only tell me what need to
updated." Read-only: it never pulls or restarts anything (automatic updates are T0878).

How:
- Running containers of the NUC (local docker), the Pi 5 (ssh -p 1143 jason@100.64.0.11) and the PC
  (~/nuc-homelab/audit/pc-images.tsv, written by the PC task "Container list to NUC" Tuesday 09:30;
  used only if under 2 days old).
- Each distinct image:tag is looked up ONCE in its registry with skopeo (quay.io/skopeo/stable, one
  container for all lookups): the digest of the raw manifest is the current remote digest. If the
  image's local RepoDigests do not contain it, that container needs an update.
- Skipped, and counted in the footer: images pinned by digest (@sha256, deliberate, see compose comments),
  images built locally (no RepoDigests), and lookups that failed (rate limit, private registry).
- Containers whose name matches CRITICAL are marked "by hand" (data or sign-in; T0878 default list).
- Sends ONLY when at least one update is found, from Jason's Gmail to himself (same app password item as
  weekly_email.py, read from Proton Pass at send time, never printed). --dry prints instead of sending.
Cron (NUC clock is UTC): 0 14,15 * * 2  -> the script itself only proceeds when it is 10:xx in New York,
so it is right in both summer and winter time.
OUTCOME: (2026-11-18) first version; see the T0878 Review line for the first dry run.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import smtplib
import subprocess
import sys
import time
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path.home()
PC_LIST = HOME / "nuc-homelab/audit/pc-images.tsv"
PI = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-p", "1143", "jason@100.64.0.11"]
SKOPEO = "quay.io/skopeo/stable:v1.17.0"
CRITICAL = re.compile(r"auth|caddy|haproxy|paperless|gitea|actual|postgres|mariadb|mysql|redis|db\b|-db|secrets|vault|kopia", re.I)
GMAIL = "user3@example.com"
PASS_VAULT, PASS_ITEM = "API keys", "Gmail app password (weekly email)"
# docker ps has no ImageID field ("can't evaluate field ImageID", first run 11-18): go container ID -> image.
LISTCMD = ("docker ps --format '{{.Names}}\t{{.Image}}\t{{.ID}}' | while IFS=\"$(printf '\\t')\" read n i id; do "
           "printf '%s\\t%s\\t%s\\n' \"$n\" \"$i\" \"$(docker image inspect -f '{{json .RepoDigests}}' "
           "\"$(docker inspect -f '{{.Image}}' \"$id\")\" 2>/dev/null)\"; done")


def rows_from(text: str, machine: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            try:
                digests = json.loads(parts[2] or "[]") or []
            except json.JSONDecodeError:
                digests = []
            out.append({"machine": machine, "name": parts[0], "image": parts[1], "digests": digests})
    return out


def gather() -> tuple[list[dict], list[str]]:
    notes, rows = [], []
    rows += rows_from(subprocess.run(["sh", "-c", LISTCMD], capture_output=True, text=True).stdout, "NUC")
    r = subprocess.run(PI + [LISTCMD], capture_output=True, text=True, timeout=60)
    rows += rows_from(r.stdout, "Pi 5") if r.returncode == 0 else []
    if r.returncode != 0:
        notes.append("Pi 5 not reached")
    if PC_LIST.exists() and time.time() - PC_LIST.stat().st_mtime < 2 * 86400:
        rows += rows_from(PC_LIST.read_text(encoding="utf-8", errors="replace"), "PC")
    else:
        notes.append("PC list missing or older than 2 days (PC off?)")
    return rows, notes


def normalize(image: str) -> tuple[str, str]:
    """('docker.io/library/redis', '8-alpine') style repo + tag; tag '' when pinned by digest."""
    if "@sha256:" in image:
        return image.split("@")[0], ""
    repo, tag = (image.rsplit(":", 1) if ":" in image.split("/")[-1] else (image, "latest"))
    first = repo.split("/")[0]
    if "." not in first and ":" not in first and first != "localhost":
        repo = ("docker.io/library/" + repo) if "/" not in repo else ("docker.io/" + repo)
    return repo, tag


def remote_digests(refs: list[str]) -> dict[str, str]:
    """One skopeo container for every lookup; returns ref -> sha256 of the raw manifest (or '')."""
    script = "for r in " + " ".join(f"'{r}'" for r in refs) + \
             "; do printf '%s\\t' \"$r\"; skopeo inspect --raw \"docker://$r\" 2>/dev/null | base64 -w0; echo; done"
    r = subprocess.run(["docker", "run", "--rm", "--entrypoint", "sh", SKOPEO, "-c", script],
                       capture_output=True, text=True, timeout=1800)
    out = {}
    import base64
    for line in r.stdout.splitlines():
        ref, _, b64 = line.partition("\t")
        raw = base64.b64decode(b64) if b64 else b""
        out[ref] = ("sha256:" + hashlib.sha256(raw).hexdigest()) if raw else ""
    return out


def gmail_app_password() -> str:
    env = {"PATH": f"{HOME}/.local/bin:/usr/bin:/bin", "HOME": str(HOME), "PROTON_PASS_KEY_PROVIDER": "fs"}
    r = subprocess.run(["pass-cli", "item", "view", "--vault-name", PASS_VAULT, "--item-title", PASS_ITEM,
                        "--field", "password"], capture_output=True, text=True, env=env, timeout=60)
    pw = "".join(ch for ch in r.stdout if ch.isalnum())
    if r.returncode != 0 or len(pw) != 16:
        raise SystemExit("No usable Gmail app password in Pass; nothing sent.")
    return pw


def main(dry: bool, force: bool) -> None:
    now = datetime.now(ZoneInfo("America/New_York"))
    if not force and not (now.weekday() == 1 and now.hour == 10):
        return  # the other of the two UTC cron times; see header
    rows, notes = gather()
    # docker ps shows a digest-pinned image as its short id (e.g. 603174b77eeb = the socat pin): pinned too
    pinned = [x for x in rows if "@sha256:" in x["image"] or re.fullmatch(r"[0-9a-f]{12}", x["image"])]
    local = [x for x in rows if not x["digests"] and x not in pinned]
    check = [x for x in rows if x not in pinned and x not in local]
    refs = sorted({"{}:{}".format(*normalize(x["image"])) for x in check})
    remote = remote_digests(refs)
    stale, failed = [], 0
    for x in check:
        repo, tag = normalize(x["image"])
        d = remote.get(f"{repo}:{tag}", "")
        if not d:
            failed += 1
            continue
        if not any(rd.endswith(d) for rd in x["digests"]):
            stale.append({**x, "by_hand": bool(CRITICAL.search(x["name"]))})
    foot = (f"Checked {len(check)} containers ({len(refs)} images). Skipped: {len(pinned)} pinned by digest, "
            f"{len(local)} built locally, {failed} not found in a registry (local builds such as ai-stack/*, "
            f"or a registry that refused)." + (" " + "; ".join(notes) + "." if notes else ""))
    if not stale:
        print(now.strftime("%F %H:%M"), "no updates;", foot)
        return
    lines = []
    for m in ("NUC", "Pi 5", "PC"):
        mine = sorted([s for s in stale if s["machine"] == m], key=lambda s: (not s["by_hand"], s["name"]))
        if mine:
            lines.append(f"{m}:")
            lines += [f"  - {s['name']} ({s['image']})" + ("  [by hand: data or sign-in]" if s["by_hand"] else "")
                      for s in mine]
    text = "Containers with a newer image:\n\n" + "\n".join(lines) + "\n\n" + foot + "\n"
    if dry:
        print(text)
        return
    msg = EmailMessage()
    msg["Subject"] = f"Container updates needed: {len(stale)}"
    msg["From"] = f"Homelab <{GMAIL}>"
    msg["To"] = GMAIL
    msg.set_content(text)
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
        s.starttls()
        s.login(GMAIL, gmail_app_password())
        s.send_message(msg)
    print(now.strftime("%F %H:%M"), f"sent: {len(stale)} updates;", foot)


if __name__ == "__main__":
    main("--dry" in sys.argv, "--force" in sys.argv)
