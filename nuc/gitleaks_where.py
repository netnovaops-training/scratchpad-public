#!/usr/bin/env python3
"""gitleaks_where.py GITLEAKS_JSON - where gitleaks found something: rule, file, line. Never reads Match or Secret.
2026-12-07, for the CVE-watch ticket part 9 (decide what to ticket before the first weekly baseline)."""
import collections
import json
import os
import sys

g = json.load(open(sys.argv[1], encoding="utf-8"))
print("fields:", [k for k in g[0] if k not in ("Match", "Secret")] if g else [])


def where(x):
    f = x.get("File") or (x.get("Fingerprint") or "?").split(":")[0]
    return f, x.get("StartLine")


for x in g:
    if x.get("RuleID") != "generic-api-key":
        f, ln = where(x)
        print(f"  {x.get('RuleID')}: {f}:{ln}")
c = collections.Counter(os.path.dirname(where(x)[0]) or "." for x in g if x.get("RuleID") == "generic-api-key")
print("generic-api-key by folder:", c.most_common(8))
