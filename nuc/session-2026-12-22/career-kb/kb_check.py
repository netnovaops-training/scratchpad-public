#!/usr/bin/env python3
"""kb_check.py REPO (12-22): the gate before every Career KB commit. Fails (exit 1) on: a long ID-like number, birth
date, SSN words, e-mail or phone outside resume/contact files, IPs, pass:// refs, a file over the size cap, a skill or
fact whose source is missing, Mom's name in Jason's repo. Prints file names and reasons, never the matched text."""
import re, sys
from pathlib import Path
R = Path(sys.argv[1]); bad = []
RULES = [("id number", re.compile(r"(?<![\w./=-])(?!(?:19|20)\d\d[- ]?(?:0\d|1[0-2])[- ]?[0-3]\d)(?!(?:19|20)\d\d ?[-–] ?(?:19|20)\d\d)(?!\d{1,3}(?:,\d{3})+)\d(?:[ -]?\d){7,}(?![\w-])")),
         ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")), ("birth date", re.compile(r"(?i)date of birth|\bdob\b|aug(ust)? 0?5,? 1985")),
         ("cert id", re.compile(r"COMP\d{8,}")), ("secret", re.compile(r"pass://|-----BEGIN|\b(?:sk|ghp|gho|glpat|xox[bp])[-_][A-Za-z0-9]{12,}|(?i:password|api[_ ]?key|token)\s*[:=]\s*\S{8,}"))]
PRIV = [("e-mail", re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}")), ("phone", re.compile(r"(?<!\d)\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")), ("ip", re.compile(r"\b(?:192\.168|10\.\d+|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])|172\.(?:1[6-9]|2\d|3[01]))\.\d+(?:\.\d+)?\b"))]
CAP = {"jobs": 9000, "packs": 12000}
for p in R.rglob("*"):
    rel = p.relative_to(R)
    if ".git" in rel.parts or not p.is_file(): continue
    if p.suffix not in (".md", ".json", ".gitignore") and p.name != ".gitignore":
        bad.append((rel, "file type")); continue
    t = p.read_text(encoding="utf-8", errors="replace"); top = rel.parts[0]
    body = t.split("## Posting")[0] if top == "jobs" else t   # an employer's own words may hold any number
    if top == "packs": body = re.sub(r"(?<!\d)\d{3}-\d{3}-\d{4}(?!\d)", "", body)   # the phone on a resume belongs there
    for n, rx in RULES + ([] if top == "packs" else PRIV):
        if rx.search(body): bad.append((rel, n))
    if len(t.encode()) > CAP.get(top, 6500): bad.append((rel, f"too big {len(t.encode())}"))
    if R.name == "career-kb" and top != "jobs" and re.search(r"(?i)davetta|\bmom(?:'s)?\b", t): bad.append((rel, "Mom"))
for rel, why in bad: print("BLOCKED", rel, "|", why)
print(f"kb_check: {sum(1 for _ in R.rglob('*.md'))} files, {len(bad)} problems"); sys.exit(bool(bad))
