#!/usr/bin/env python3
"""github_new_findings.py - file NEW GitHub code-scanning / Dependabot findings on T0067 (T0870 step 2, 2026-11-24).

Reads every ~/nuc-homelab/audit/github/<repo>.json that github_pull.py writes (06:00 + 20:00), compares each
open alert's URL with the last run's list (~/nuc-homelab/audit/github-new/seen.json), and adds ONE Review line
on T0067 through todo_note.py naming the new critical/high ones (counts per repo + up to 8 examples). Lower
severities are only counted. No new alerts -> nothing written to the list.

    python3 github_new_findings.py          compare, write the Review line, update seen.json
    python3 github_new_findings.py --dry    print what it would add, change nothing

First run (no seen.json yet) records a baseline and writes no Review line: T0067's 11-21 Review already
covers what was open then. Alert URLs are GitHub's own ids (html_url), so a fixed-and-reopened alert gets a new
URL and is reported again, which is what we want. Values are file paths and rule ids only (no secrets; the
repos' JSON is already committed in nuc-homelab).
Outcome: baseline run 2026-11-24 autopilot, see the T0870 Review line of that day.
"""
import glob
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOME = Path.home()
SRC = HOME / "nuc-homelab/audit/github"
STATE = HOME / "nuc-homelab/audit/github-new/seen.json"
NOTE = HOME / "learning-src/todo_note.py"
TOP = ("critical", "high")
MAX_EXAMPLES = 8


def current():
    """{url: (repo, kind, severity, rule_or_package, path)} for every open alert in every repo file."""
    out = {}
    for f in sorted(glob.glob(str(SRC / "*.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        repo = d.get("repo") or Path(f).stem
        for a in d.get("code_scanning") or []:
            out[a["url"]] = (repo, "code", (a.get("severity") or "").lower(), a.get("rule"), a.get("path"))
        for a in d.get("dependabot") or []:
            out[a["url"]] = (repo, "dep", (a.get("severity") or "").lower(), a.get("package"), a.get("path"))
    return out


def main(dry):
    """Compare with seen.json, write one Review line for new critical/high alerts, save the new seen list."""
    now = current()
    if not STATE.exists():
        print(f"baseline: {len(now)} open alerts recorded, no Review line")
        if not dry:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps(sorted(now), indent=0), encoding="utf-8")
        return
    seen = set(json.loads(STATE.read_text(encoding="utf-8")))
    new = {u: v for u, v in now.items() if u not in seen}
    top = [v for v in new.values() if v[2] in TOP]
    gone = len(seen - set(now))
    print(f"open {len(now)}, new {len(new)} (critical/high {len(top)}), closed since last run {gone}")
    if top:
        per = {}
        for v in top:
            per[v[0]] = per.get(v[0], 0) + 1
        ex = "; ".join(f"{r} {s} {k} {rule} {p}" for r, k, s, rule, p in sorted(top)[:MAX_EXAMPLES])
        line = (f"Review: ({time.strftime('%Y-%m-%d %H:%M')} github_new_findings) new critical/high GitHub findings "
                f"since last pull: {dict(sorted(per.items()))}; e.g. {ex}. / counts: open {len(now)}, new {len(new)}, "
                f"closed {gone} / source: ~/nuc-homelab/audit/github/<repo>.json")
        print(line)
        if not dry:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as t:
                json.dump({"T0067": [line]}, t)
            subprocess.run([sys.executable, str(NOTE), t.name], check=True)
            Path(t.name).unlink()
    if not dry:
        STATE.write_text(json.dumps(sorted(now), indent=0), encoding="utf-8")


if __name__ == "__main__":
    main("--dry" in sys.argv)
