#!/usr/bin/env python3
"""config_export.py: write a secret-free copy of the NUC's and Pi's config into ~/config-export.

T0004 step 3 (2026-11-18 autopilot): "Daily: crontab + compose + unit files exported to the
Scratchpad (no secrets)." Kopia already carries the REAL files (with secrets) encrypted; this is the
readable, versioned copy so a rebuild or a "what changed?" question can be answered from git.

    python3 ~/bin/config_export.py          # NUC cron 01:25, after backup-meta.sh (01:20)

Output ~/config-export/ (mode 700):
    nuc/crontab.txt, nuc/crontab-root.txt (root's, since 2026-11-21), nuc/systemd-system/*,
    nuc/docker-containers.tsv, nuc/docker-volumes.txt, nuc/compose/<path with __>
    pi/crontab.txt  (from ~/pi-backup/crontab.txt, pulled 01:00 by pi-backup-pull.sh)
    REDACTIONS.txt  (file + line number + kind, never the value; MISSING rows for absent inputs)
A missing input is not an error: it is counted in the "N missing" of the done line and listed as MISSING.
The PC pulls it with D:\\scratchpad\\tools\\config_export_pull.py, which scans it AGAIN with
secret_scan.py and refuses to commit on any hit (two gates; the commit hook's gitleaks is the third).

Redaction rule: a value is replaced by <redacted> when its key names a secret (KEY/TOKEN/SECRET/PASS/
AUTH/CREDENTIAL/COOKIE/SALT), when it sits in a URL as a password or a query token, or when it is a
long random-looking word anywhere (entropy > 3.5, 24+ chars; image digests after sha256: are kept).

Settings (module constants):
    HOME           the server user's home folder
    OUT            ~/config-export, the finished export (swapped in whole at the end)
    META           ~/.backup-meta, filled by backup-meta.sh at 01:20 (crontabs, units, container lists)
    COMPOSE_ROOTS  folders searched for compose files
    COMPOSE_NAME   which file names count as compose files (docker-compose*.yml, compose*.yml, compose-block.yml)
    SKIP_DIRS      folder names never searched (archives, git, build and venv folders)
Redaction patterns:
    SECRET_KEY     a key name that holds a secret (…KEY, …TOKEN, …PASS, …AUTH, …COOKIE, …SALT, …)
    ASSIGN         KEY=value / KEY: value with a secret key name
    FLAG           --secret-flag value / --secret-flag=value
    URL_PASS       the password part of scheme://user:password@host
    URL_QUERY      ?token=, &key=, &password= and similar URL parameters
    LONG_WORD      any 24+ character word (then kept only if it is not random-looking)
    PLACEHOLDER    values that are clearly not secrets (pass:// refs, ${VAR}, <...>, changeme, true, paths)
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

HOME = Path.home()
OUT = HOME / "config-export"
META = HOME / ".backup-meta"
COMPOSE_ROOTS = [HOME / "nuc-homelab", HOME / "backlog-page", HOME / "weather-validation-src"]
COMPOSE_NAME = re.compile(r"^(docker-)?compose[\w.-]*\.ya?ml$|^compose-block\.yml$")
SKIP_DIRS = {"archive", ".git", "node_modules", "target", ".venv", "venv", "__pycache__"}

SECRET_KEY = r"[A-Za-z0-9_.-]*(?:KEY|TOKEN|SECRET|PASS|PASSWD|PASSWORD|PWD|AUTH|CREDENTIAL|COOKIE|SALT)[A-Za-z0-9_.-]*"
# KEY=value, KEY: value, - KEY=value, export KEY=value, --key value / --key=value
ASSIGN = re.compile(r"(?i)(\b" + SECRET_KEY + r"\b\s*[=:]\s*['\"]?)([^\s'\"#,}]{4,})")
FLAG = re.compile(r"(?i)(--" + SECRET_KEY + r"[= ]['\"]?)([^\s'\"]{4,})")
URL_PASS = re.compile(r"(\b[a-z][a-z0-9+.-]*://[^\s:/@]+:)([^\s@/]+)(@)")
URL_QUERY = re.compile(r"(?i)([?&](?:token|key|apikey|api_key|secret|sig|signature|auth|password|pass)=)([^&\s'\"]+)")
LONG_WORD = re.compile(r"(?<![\w:/.-])([A-Za-z0-9_+/=-]{24,})")
PLACEHOLDER = re.compile(r"(?i)^(pass://|\$\{|\$\(|\$[A-Z_]|<|changeme|example|your[_-]|xxx|placeholder|none|null|true|false|/)")


def entropy(s: str) -> float:
    """Shannon entropy in bits per character (same measure secret_scan.py uses)."""
    c = Counter(s)
    return -sum(n / len(s) * math.log2(n / len(s)) for n in c.values())


def redact_line(line: str) -> tuple[str, list[str]]:
    """Return the line with secret values replaced, and the kinds replaced (for REDACTIONS.txt)."""
    kinds: list[str] = []

    def sub(kind: str, rx: re.Pattern, text: str, value_group: int) -> str:
        def repl(m: re.Match) -> str:
            val = m.group(value_group)
            if PLACEHOLDER.match(val) or val == "<redacted>":
                return m.group(0)
            kinds.append(kind)
            g = list(m.groups())
            g[value_group - 1] = "<redacted>"
            return "".join(x or "" for x in g)
        return rx.sub(repl, text)

    line = sub("url password", URL_PASS, line, 2)
    line = sub("url token", URL_QUERY, line, 2)
    line = sub("key=value", ASSIGN, line, 2)
    line = sub("flag value", FLAG, line, 2)

    def long_repl(m: re.Match) -> str:
        w = m.group(1)
        start = m.start(1)
        if line[max(0, start - 7):start].endswith("sha256:") or "/" in w.strip("/") and w.count("/") > 1:
            return w  # image digests and plain paths are not secrets
        if entropy(w) > 3.5 and any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w):
            kinds.append("random word")
            return "<redacted>"
        return w
    line = LONG_WORD.sub(long_repl, line)
    return line, kinds


def export_file(src: Path, dst: Path, log: list[str]) -> None:
    """Copy one text file through redact_line(); unreadable or binary files are listed, not copied."""
    try:
        text = src.read_text("utf-8", "strict")
    except (OSError, UnicodeDecodeError) as e:
        log.append(f"{src}\tSKIPPED\t{type(e).__name__}")
        return
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        new, kinds = redact_line(line)
        for k in kinds:
            log.append(f"{src}\t{n}\t{k}")
        out.append(new)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(out) + "\n", encoding="utf-8")


def compose_files() -> list[Path]:
    """Every compose file under COMPOSE_ROOTS, skipping archives and build folders."""
    found = []
    for root in COMPOSE_ROOTS:
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith("_")]
            found += [Path(dirpath) / f for f in filenames if COMPOSE_NAME.match(f)]
    return sorted(found)


def main() -> int:
    """Build the export in ~/config-export.new, then swap it in for ~/config-export; return 0.

    Locals: tmp = the folder being built; log = REDACTIONS.txt rows; jobs = (source, destination) pairs;
    missing = inputs that did not exist; red = values redacted (printed in the done line).
    """
    tmp = OUT.with_name("config-export.new")
    if tmp.exists():  # leftover from a failed run
        # T0963 (2026-11-21): this used trash-put unchecked, so without trash-put it crashed here instead of
        # reaching the .prev fallback below. Now: trash it if trash-put exists, else rename it aside (never deleted).
        if shutil.which("trash-put"):
            subprocess.run(["trash-put", str(tmp)], check=True)
        else:
            tmp.rename(tmp.with_name(f"config-export.new.leftover-{int(time.time())}"))
    tmp.mkdir(mode=0o700)
    log: list[str] = []
    jobs: list[tuple[Path, Path]] = [
        (META / "crontab-server.txt", tmp / "nuc" / "crontab.txt"),
        # T0004 2026-11-21: root's crontab too (from root-sbin-export via backup-meta.sh), so a lost root
        # line shows as a git diff. On 11-19 two root lines vanished and nothing noticed for two days.
        (META / "crontab-root.txt", tmp / "nuc" / "crontab-root.txt"),
        (META / "docker-containers.tsv", tmp / "nuc" / "docker-containers.tsv"),
        (META / "docker-volumes.txt", tmp / "nuc" / "docker-volumes.txt"),
        (HOME / "pi-backup" / "crontab.txt", tmp / "pi" / "crontab.txt"),
    ]
    jobs += [(p, tmp / "nuc" / "systemd-system" / p.name) for p in sorted((META / "systemd-system").glob("*"))]
    jobs += [(p, tmp / "nuc" / "compose" / str(p.relative_to(HOME)).replace("/", "__")) for p in compose_files()]
    missing = 0
    for src, dst in jobs:
        if src.is_file():
            export_file(src, dst, log)
        else:
            missing += 1
            log.append(f"{src}\tMISSING\t-")
    (tmp / "REDACTIONS.txt").write_text(
        "# file<TAB>line<TAB>kind (values are never written here)\n" + "\n".join(log) + "\n", encoding="utf-8")
    # Swap only after the new copy is complete; the old copy goes to the 30-day trash, not deleted.
    # House rule: never delete a variable path outright, so no rmtree on OUT; trash-put keeps it 30 days
    # (about 100 KB a day). Without trash-put the old copy is kept as config-export.prev instead.
    if OUT.exists():
        if shutil.which("trash-put"):
            subprocess.run(["trash-put", str(OUT)], check=True)
        else:
            prev = OUT.with_name("config-export.prev")
            if prev.exists():
                raise SystemExit(f"{prev} exists and trash-put is missing; move it away by hand")
            OUT.rename(prev)
    tmp.rename(OUT)
    red = sum(1 for x in log if "\tSKIPPED\t" not in x and "\tMISSING\t" not in x)
    print(f"config-export done: {len(jobs)} files, {red} values redacted, {missing} missing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
