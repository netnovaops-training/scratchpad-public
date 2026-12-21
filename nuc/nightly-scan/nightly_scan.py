#!/usr/bin/env python3
"""nightly_scan.py: free nightly security scan of the NUC code that never reaches GitHub.

Ticket P2-SEC-free-nightly-scans-nuc-code-never (autopilot 2026-12-04). GitHub Actions checks the PC repos;
~/nuc-homelab (Gitea only) and ~/learning-src (no git) got no checks at all.

    python3 ~/learning-src/nightly-scan/nightly_scan.py      # writes ~/nuc-homelab/audit/scan-report.md

Three checks, report only (it never changes a scanned file):
  1. gitleaks v8.21.2 (pinned image already on the NUC): git history of ~/nuc-homelab, plain folder ~/learning-src.
     --redact, and the report keeps only file, line, rule and commit: secret values never reach the report.
  2. secret_scan.py (the PC tool, copied beside this file): KEY=value and token shapes, paths and kinds only.
  3. ruff 0.8.4 (pinned image): Python syntax errors and undefined names only (E9,F63,F7,F82), not style.
Containers run with --network none, read-only mounts, as this user. Exit 0 = clean, 1 = findings, 2 = a tool failed.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent
REPORT = HOME / "nuc-homelab/audit/scan-report.md"
GITLEAKS = "zricethezav/gitleaks:v8.21.2"
RUFF = "ghcr.io/astral-sh/ruff:0.8.4"
UID = f"{os.getuid()}:{os.getgid()}"


def docker(args: list[str], timeout: int = 1800) -> subprocess.CompletedProcess:
    """Run one throwaway container (no network) and return the finished process."""
    base = ["docker", "run", "--rm", "--network", "none", "--user", UID]
    try:
        return subprocess.run(base + args, capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError) as e:
        # A hung or missing docker must show as a tool error (exit 2) in the report, not a bare traceback.
        return subprocess.CompletedProcess(base + args, 124, "", f"{type(e).__name__}: {e}")


def gitleaks(label: str, src: Path, git: bool) -> tuple[list[str], str | None]:
    """Scan one tree with gitleaks; return (table rows, error or None). Rows never hold the secret."""
    with tempfile.TemporaryDirectory() as out:
        os.chmod(out, 0o777)
        mode = ["detect"] if git else ["detect", "--no-git"]
        p = docker(["-v", f"{src}:/src:ro", "-v", f"{out}:/out", GITLEAKS, *mode, "--source", "/src",
                    "--redact", "--no-banner", "--exit-code", "0", "--report-format", "json",
                    "--report-path", "/out/r.json"])
        rp = Path(out, "r.json")
        if p.returncode != 0 or not rp.exists():
            return [], f"gitleaks {label}: exit {p.returncode}: {p.stderr.strip()[-300:]}"
        rows = []
        for f in json.loads(rp.read_text() or "[]"):
            commit = (f.get("Commit") or "")[:8] or "-"
            rows.append(f"| gitleaks {label} | `{f.get('File')}`:{f.get('StartLine')} | {f.get('RuleID')} | {commit} |")
        return rows, None


def secret_scan(roots: list[Path]) -> list[str]:
    """Run the PC secret_scan.py logic in-process with Linux path rules; return table rows."""
    sys.path.insert(0, str(HERE))
    import secret_scan as ss  # copied from D:\scratchpad\tools\secret_scan.py (Windows paths there)
    # The PC SKIP regex matches folder names between backslashes; on Linux the same names sit between "/".
    skip = re.compile(ss.SKIP.pattern.replace(r"\\", "/"))
    # First run 2026-12-04 22:15: all 20 KEY=value hits in ~/learning-src were code, not values (checked by
    # character shape, values never printed): `key = load_key(...)`, Caddy env refs `{$NOTES_KEY}`, an env var
    # NAME, and test_notes_baseline.py's FAKE_KEY. ASSIGN is case-insensitive, so lower-case Python matches.
    # Treat those shapes as placeholders here only; the PC copy keeps its own rules.
    ss.PLACEHOLDER = re.compile(ss.PLACEHOLDER.pattern + r"|^\{\$|^\(|^[A-Za-z_][\w.\[\]]*[(\[.]|^[A-Z][A-Z0-9_]+=?$"
                                r"|^fake|^test")
    rows = []
    for root in roots:
        for p in root.rglob("*"):
            s = str(p)
            if skip.search(s + "/") or "/.git/" in s + "/" or not p.is_file():
                continue
            if p.suffix.lower() not in ss.TEXT_EXT and not p.name.startswith(".env"):
                continue
            h = ss.scan(p)
            # test_notes_baseline.py: FAKE_KEY is a made-up test value (read 2026-12-04); the name, not the
            # value, says so, and PLACEHOLDER only sees values. Any other hit in the file still counts.
            if p.name == "test_notes_baseline.py" and h == {"KEY=value": 1}:
                continue
            if h:
                rows.append(f"| secret_scan | `{s.replace(str(HOME), '~')}` | {', '.join(sorted(h))} | {sum(h.values())} |")
    return rows


def ruff(src: Path) -> tuple[list[str], str | None]:
    """Syntax errors and undefined names in ~/learning-src Python; return (rows, error or None)."""
    p = docker(["-v", f"{src}:/src:ro", RUFF, "check", "--no-cache", "--select", "E9,F63,F7,F82",
                "--output-format", "concise", "/src"], timeout=600)
    if p.returncode not in (0, 1):
        return [], f"ruff: exit {p.returncode}: {p.stderr.strip()[-300:]}"
    # notes_api.py (and its stock-test copy): `PEOPLE_NAMES.get(person) if "PEOPLE_NAMES" in globals() else None`
    # is guarded, so ruff's F821 there cannot fire at run time (read 2026-12-04). Skipped here rather than editing
    # the live notes_api for a lint-only change.
    known = re.compile(r"notes_api\.py:\d+:\d+: F821 Undefined name `PEOPLE_NAMES`")
    rows = [f"| ruff | `{ln.split(': ', 1)[0].replace('/src/', '~/learning-src/')}` | {ln.split(': ', 1)[-1]} | - |"
            for ln in p.stdout.splitlines() if ln.startswith("/src/") and not known.search(ln)]
    return rows, None


def main() -> int:
    """Run every check, write the report, print one summary line, exit 0/1/2."""
    started = datetime.now()
    rows, errors = [], []
    for label, src, git in (("nuc-homelab", HOME / "nuc-homelab", True), ("learning-src", HOME / "learning-src", False)):
        r, e = gitleaks(label, src, git)
        rows += r
        errors += [e] if e else []
    rows += secret_scan([HOME / "learning-src"])
    r, e = ruff(HOME / "learning-src")
    rows += r
    errors += [e] if e else []
    took = int((datetime.now() - started).total_seconds())
    lines = [f"# NUC nightly scan, {started:%Y-%m-%d %H:%M}", "",
             f"Written by `~/learning-src/nightly-scan/nightly_scan.py` in {took}s. Values are never shown.",
             f"Findings: {len(rows)}. Tool errors: {len(errors)}.", ""]
    lines += [f"- ERROR {e}" for e in errors] + ([""] if errors else [])
    lines += ["| Check | Where | What | Commit / count |", "|---|---|---|---|", *sorted(rows)]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    verdict = "ERROR" if errors else ("FAIL" if rows else "PASS")
    print(f"{verdict} {len(rows)} findings, {len(errors)} tool errors, {took}s -> {REPORT}")
    kuma(verdict, f"{len(rows)} findings, {len(errors)} errors")
    return 2 if errors else (1 if rows else 0)


def kuma(verdict: str, msg: str) -> None:
    """Push the result to an Uptime Kuma push monitor, if ~/.config/nightly-scan/kuma-push-url exists.

    No Kuma push monitor existed on 2026-12-04 (break_finder notes the same for auto-update), and making one needs
    a Kuma sign-in, so the file is optional: without it the run is report-only. The URL holds a token: never printed.
    A push monitor alerts both on status=down and when no push arrives, so a dead cron is caught too.
    """
    f = HOME / ".config/nightly-scan/kuma-push-url"
    if not f.exists():
        return
    import urllib.parse
    import urllib.request
    base = f.read_text().strip().split("?", 1)[0]
    q = urllib.parse.urlencode({"status": "up" if verdict == "PASS" else "down", "msg": f"{verdict} {msg}"})
    try:
        urllib.request.urlopen(f"{base}?{q}", timeout=20).read()
    except OSError as e:
        print(f"kuma push failed: {type(e).__name__}")  # the reason only; the URL is not echoed


if __name__ == "__main__":
    sys.exit(main())
