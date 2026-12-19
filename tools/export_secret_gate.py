"""Secret gate for the project-base export: drop every file that might hold a secret, list it, re-check until clean.

Ticket P1-BAK-export-whole-project-base-media-private (Jason 2026-12-13, private GitHub snapshot).
Usage: python -I export_secret_gate.py EXPORT_DIR
Flags a file when ANY of these hit (values are never printed or written):
  1 gitleaks dir finding (redacted run)
  2 a token shape from secret_scan.py SHAPES (private key, ghp_, sk-ant-, sk-, AKIA, AIza, telegram/slack, url:pw@)
  3 strict KEY=value: a key-like NAME (case-sensitive upper, or quoted key in yaml/json) set to a literal of
    16+ chars from [A-Za-z0-9_+/=-] with letters AND digits and entropy > 3.5 (code like os.environ.get(...) is not
    a literal, so secret_scan.py's 1,405 Python false alarms of 2026-12-13 do not count here)
Flagged files are removed from the export copy (the originals are untouched) and listed in LEFT-OUT.md
(path + reason only). Then gitleaks runs again; exit 0 only when it reports 0.
Outcome 2026-12-13: see the run note in the ticket.
"""
import json
import math
import os
import re
import subprocess
import sys
from collections import Counter

GL = r"C:\Users\USER\.local\share\checks\bin\gitleaks.exe"
sys.path.insert(0, r"D:\scratchpad\tools")
from secret_scan import SHAPES  # noqa: E402

NAME = r"[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASS|PASSWORD|PWD|AUTH|CREDENTIAL|BEARER)[A-Z0-9_]*"
STRICT = re.compile(r"(?m)(?:^|[\s\"'{,])\"?(" + NAME + r"|[a-z_]*(?:api_key|token|secret|password))\"?\s*[=:]\s*"
                    r"['\"]?([A-Za-z0-9_+/=-]{16,})['\"]?\s*(?:$|[,}#])")


def entropy(s):
    c = Counter(s)
    return -sum(n / len(s) * math.log2(n / len(s)) for n in c.values())


def gitleaks(root, report):
    subprocess.run([GL, "dir", root, "--no-banner", "--redact", "-f", "json", "-r", report, "--exit-code", "0",
                    "--log-level", "error"], check=True)
    with open(report, encoding="utf-8") as f:
        return {os.path.normpath(x["File"]) for x in json.load(f)}


def scan(p):
    try:
        if os.path.getsize(p) > 2_000_000:
            return None
        t = open(p, encoding="utf-8", errors="strict").read()
    except (OSError, UnicodeDecodeError):
        return None
    for kind, rx in SHAPES.items():
        if rx.search(t):
            return kind
    for _n, v in STRICT.findall(t):
        if re.search(r"[A-Za-z]", v) and re.search(r"\d", v) and entropy(v) > 3.5 and not v.isupper():
            return "KEY=value"
    return None


def main():
    root = os.path.normpath(sys.argv[1])
    report = root + "-gitleaks.json"
    flagged = {p: "gitleaks" for p in gitleaks(root, report)}
    for d, _, fs in os.walk(root):
        for f in fs:
            p = os.path.normpath(os.path.join(d, f))
            if p not in flagged:
                k = scan(p)
                if k:
                    flagged[p] = k
    for p in flagged:
        if os.path.exists(p):
            os.remove(p)
    left = os.path.join(root, "LEFT-OUT.md")
    with open(left, "w", encoding="utf-8") as f:
        f.write("# Files left out of this snapshot (possible secrets)\n\nWritten by `tools/export_secret_gate.py`. "
                "Paths and reason only; the originals are unchanged on their machines. Fix: move the value to "
                "Proton Pass and leave a `pass://` reference, then the file comes back next export.\n\n"
                "| File | Why |\n|---|---|\n")
        for p, k in sorted(flagged.items()):
            f.write(f"| `{os.path.relpath(p, root)}` | {k} |\n")
    print("removed", len(flagged), Counter(flagged.values()).most_common())
    again = gitleaks(root, report)
    print("gitleaks after:", len(again))
    return 0 if not again else 1


if __name__ == "__main__":
    sys.exit(main())
