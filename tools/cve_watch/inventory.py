"""Patch + CVE watch, part 1/9: read-only inventory of every machine.

Ticket: P1-SEC-patch-cve-watch-every-machine-container (ID 1094) on the NUC.

Runs on the PC (it has winget and Windows Update) and reaches the NUC and the
Pi over Tailscale SSH with the existing keys. Nothing here installs, upgrades,
needs sudo, or reads a secret: every command is a list/query command.

Output: one JSON file per run, default
D:/scratchpad/audit/cve-watch/inventory-YYYY-MM-DD_HHMM.json, with
  machines.<name>.packages   installed packages (name, version, source)
  machines.<name>.upgrades   packages with a newer version (installed, candidate, security flag)
  machines.<name>.images     docker images (repo:tag, id, digest, created) + running flag
  machines.<name>.errors     anything that could not be read (a machine being down is
                             an error row, never a crash)
Part 2 (the OSV / USN / KEV matcher) reads this file; only package names and
versions ever leave the house, and that happens in part 2, not here.

Usage:  python inventory.py [--out PATH] [--skip-wu]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

NUC = ["ssh", "-o", "ConnectTimeout=15", "-o", "BatchMode=yes", "server@100.64.0.10"]
PI = ["ssh", "-o", "ConnectTimeout=15", "-o", "BatchMode=yes", "-p", "1143", "jason@100.64.0.11"]
OUT_DIR = Path("D:/scratchpad/audit/cve-watch")

# dpkg-query gives the full installed set for OSV matching; apt list --upgradable
# gives what has a newer candidate. "-security" in the suite name marks a security
# pocket (Ubuntu "noble-security"-style, Debian "bookworm-security"-style).
APT_CMD = (
    "dpkg-query -W -f '${Package}\\t${Version}\\t${Architecture}\\n'; echo '@@UPG'; "
    "apt list --upgradable 2>/dev/null; echo '@@OS'; . /etc/os-release; echo \"$ID $VERSION_ID\""
)
# {{json .}} per image; a second list of running container image refs marks "running".
DOCKER_CMD = (
    "docker image ls --digests --no-trunc --format '{{json .}}' 2>&1; echo '@@RUN'; "
    "docker ps --format '{{.Image}}' 2>&1"
)


def run(cmd: list[str], timeout: int = 180) -> tuple[int, str]:
    """Run one command, return (exit code, stdout+stderr text). Never raises."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        return p.returncode, p.stdout + p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, f"{type(e).__name__}: {e}"


def parse_apt(text: str) -> dict:
    """Split APT_CMD output into packages, upgrades and the OS string."""
    pkgs, upg, os_name = [], [], ""
    part = "pkg"
    for line in text.splitlines():
        if line == "@@UPG":
            part = "upg"
            continue
        if line == "@@OS":
            part = "os"
            continue
        if part == "pkg":
            f = line.split("\t")
            if len(f) == 3:
                pkgs.append({"name": f[0], "version": f[1], "arch": f[2], "source": "apt"})
        elif part == "upg":
            # e.g. "openssl/noble-security 3.0.13-0ubuntu3.5 amd64 [upgradable from: 3.0.13-0ubuntu3.4]"
            if "/" not in line or "upgradable from:" not in line:
                continue
            name, rest = line.split("/", 1)
            f = rest.split()
            suite, cand = f[0], f[1]
            inst = line.rsplit("upgradable from:", 1)[1].strip(" ]")
            upg.append({"name": name, "installed": inst, "candidate": cand, "suite": suite,
                        "security": "-security" in suite, "source": "apt"})
        elif part == "os" and line.strip():
            os_name = line.strip()
    return {"os": os_name, "packages": pkgs, "upgrades": upg}


def parse_docker(text: str) -> tuple[list, list]:
    """Return (images, errors) from DOCKER_CMD output."""
    images, errors, running = [], [], set()
    head, _, tail = text.partition("@@RUN")
    for line in tail.splitlines():
        if line.strip():
            running.add(line.strip())
    for line in head.splitlines():
        if not line.startswith("{"):
            if line.strip():
                errors.append(f"docker: {line.strip()[:200]}")
            continue
        d = json.loads(line)
        ref = f"{d.get('Repository')}:{d.get('Tag')}"
        images.append({"ref": ref, "id": d.get("ID", "")[:19], "digest": d.get("Digest", ""),
                       "created": d.get("CreatedAt", ""), "size": d.get("Size", ""),
                       "running": ref in running or d.get("Repository") in running})
    return images, errors


def linux_machine(ssh: list[str]) -> dict:
    """Inventory one Linux box over SSH: apt + docker. Unreachable -> errors only."""
    m: dict = {"errors": []}
    rc, out = run(ssh + [APT_CMD])
    if rc != 0 and "@@UPG" not in out:
        m["errors"].append(f"apt/ssh failed rc={rc}: {out.strip()[-200:]}")
        return m
    m.update(parse_apt(out))
    rc, out = run(ssh + [DOCKER_CMD])
    m["images"], errs = parse_docker(out)
    m["errors"] += errs
    return m


def parse_winget_table(text: str) -> list[dict]:
    """Parse `winget upgrade` / `winget list` fixed-width tables by header columns.

    winget has no JSON output for these commands (checked 2026-12-06: `winget export`
    gives ids + versions but not the available version), so columns are cut at the
    header's start offsets. Lines before the '----' rule (progress spinners) are ignored.
    """
    lines = text.splitlines()
    rule = next((i for i, l in enumerate(lines) if l.startswith("---")), None)
    if rule is None or rule == 0:
        return []
    header = lines[rule - 1]
    # The header can carry spinner junk before "Name"; cut from there.
    start = header.find("Name")
    header = header[start:]
    cols = []
    for key in ("Name", "Id", "Version", "Available", "Source"):
        idx = header.find(key)
        if idx >= 0:
            cols.append((key.lower(), idx))
    rows = []
    for l in lines[rule + 1:]:
        if not l.strip() or "upgrades available" in l or "package(s)" in l:
            continue
        l = l[start:] if len(l) > start else l
        r = {}
        for i, (k, s) in enumerate(cols):
            e = cols[i + 1][1] if i + 1 < len(cols) else None
            r[k] = l[s:e].strip() if e else l[s:].strip()
        if r.get("id"):
            rows.append(r)
    return rows


def pc_machine(skip_wu: bool) -> dict:
    """Inventory the PC: winget list/upgrade, Windows Update (pending), docker images."""
    m: dict = {"errors": [], "os": "Windows"}
    rc, out = run(["winget", "list", "--accept-source-agreements", "--disable-interactivity"], 300)
    m["packages"] = [{"name": r.get("name"), "id": r.get("id"), "version": r.get("version"),
                      "winget_source": r.get("source", ""), "source": "winget"}
                     for r in parse_winget_table(out)]
    if not m["packages"]:
        m["errors"].append(f"winget list parsed 0 rows rc={rc}")
    rc, out = run(["winget", "upgrade", "--include-unknown", "--accept-source-agreements",
                   "--disable-interactivity"], 300)
    m["upgrades"] = [{"name": r.get("name"), "id": r.get("id"), "installed": r.get("version"),
                      "candidate": r.get("available"), "source": "winget"}
                     for r in parse_winget_table(out) if r.get("available")]
    if not skip_wu:
        # Read-only COM search of pending updates; installs nothing.
        ps = ("$s=(New-Object -ComObject Microsoft.Update.Session).CreateUpdateSearcher();"
              "$r=$s.Search('IsInstalled=0 and IsHidden=0');"
              "$r.Updates | ForEach-Object { [pscustomobject]@{title=$_.Title;"
              "kb=($_.KBArticleIDs -join ',');severity=$_.MsrcSeverity;"
              "cves=($_.CveIDs -join ',')} } | ConvertTo-Json -Compress")
        rc, out = run(["powershell", "-NoProfile", "-Command", ps], 600)
        try:
            wu = json.loads(out) if out.strip() else []
            wu = wu if isinstance(wu, list) else [wu]
            m["upgrades"] += [{"name": u["title"], "kb": u["kb"], "severity": u["severity"],
                               "cves": [c for c in (u["cves"] or "").split(",") if c],
                               "source": "windows-update"} for u in wu]
        except (json.JSONDecodeError, KeyError, TypeError):
            m["errors"].append(f"windows update search failed rc={rc}: {out.strip()[-200:]}")
    rc, out = run(["powershell", "-NoProfile", "-Command",
                   "docker image ls --digests --no-trunc --format '{{json .}}'; echo '@@RUN'; "
                   "docker ps --format '{{.Image}}'"])
    m["images"], errs = parse_docker(out)
    m["errors"] += errs
    return m


def main() -> int:
    """Collect every machine, write one dated JSON, print a one-line summary."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--skip-wu", action="store_true", help="skip the slow Windows Update search")
    a = ap.parse_args()
    now = dt.datetime.now()
    inv = {"taken": now.isoformat(timespec="seconds"), "machines": {
        "nuc": linux_machine(NUC),
        "pi": linux_machine(PI),
        "pc": pc_machine(a.skip_wu),
        # NAS: key-based SSH is not set up (BatchMode probe 2026-12-06 got no shell) and DSM's
        # API needs a sign-in, which the autopilot never does. Recorded as a gap, not guessed.
        "nas": {"errors": ["not collected: no key SSH; DSM version needs Jason (Control Panel > Info)"]},
    }}
    # cloudflared runs as a NUC container; surface its version so part 2 checks it explicitly.
    inv["cloudflared"] = [i["ref"] for i in inv["machines"]["nuc"].get("images", [])
                          if "cloudflared" in i["ref"]]
    out = Path(a.out) if a.out else OUT_DIR / f"inventory-{now:%Y-%m-%d_%H%M}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(inv, indent=1), encoding="utf-8")
    parts = []
    for k, m in inv["machines"].items():
        parts.append(f"{k}: pkgs {len(m.get('packages', []))} upg {len(m.get('upgrades', []))} "
                     f"sec {sum(1 for u in m.get('upgrades', []) if u.get('security'))} "
                     f"img {len(m.get('images', []))} err {len(m['errors'])}")
    print(f"{out} | " + " | ".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
