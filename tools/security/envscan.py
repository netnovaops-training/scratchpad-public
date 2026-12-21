#!/usr/bin/env python3
"""envscan.py ROOT [ROOT ...] - list .env files: plain-text secret values vs pass:// references (counts only).

2026-12-07 (Jason: remove/clean the .env files on every machine). Never prints a value: per file it prints how many
secret-looking KEY=value lines hold a plain value and how many are already pass:// references. A "secret-looking"
line has KEY/TOKEN/SECRET/PASS/PWD/AUTH/CRED/SALT/DSN in its name and a value of 8+ characters that is not a
placeholder and looks random (Shannon entropy over 3.0). Skips dependency, cache, trash and system folders.
Works on Windows and Linux (paths are compared with forward slashes).
"""
import math
import os
import re
import sys
from collections import Counter

ASSIGN = re.compile(r"^\s*(?:export\s+)?([A-Za-z0-9_]+)\s*=\s*['\"]?([^\s'\"#]*)")
PLACEHOLDER = re.compile(r"(?i)^(pass://|\$\{|\$\(|<|changeme|example|your[_-]|xxx|placeholder|none|null|true|false)")
SECRETY = re.compile(r"(?i)(KEY|TOKEN|SECRET|PASS|PASSWORD|PWD|AUTH|CRED|SALT|DSN)")
SKIP = re.compile(r"/(node_modules|\.git|site-packages|venv|\.venv|archive|\.cache|Trash|snap|\$RECYCLE\.BIN|target|"
                  r"AppData|Windows|Program Files[^/]*|ProgramData)(/|$)", re.I)


def entropy(s):
    c = Counter(s)
    return -sum(n / len(s) * math.log2(n / len(s)) for n in c.values()) if s else 0.0


def main(roots):
    for root in roots:
        for dp, dn, fn in os.walk(root):
            if SKIP.search(dp.replace("\\", "/")):
                dn[:] = []
                continue
            for f in fn:
                if not (f == ".env" or f.startswith(".env.") or f.endswith(".env")):
                    continue
                p = os.path.join(dp, f)
                try:
                    lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
                except OSError:
                    continue
                refs = plain = 0
                for ln in lines:
                    m = ASSIGN.match(ln)
                    if not m:
                        continue
                    k, v = m.groups()
                    if v.startswith("pass://"):
                        refs += 1
                    elif SECRETY.search(k) and len(v) >= 8 and not PLACEHOLDER.match(v) and entropy(v) > 3.0:
                        plain += 1
                if plain or refs:
                    print(f"{plain:3d} plain | {refs:3d} pass:// | {p}")


if __name__ == "__main__":
    main(sys.argv[1:])
