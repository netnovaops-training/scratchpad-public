#!/usr/bin/env python3
"""drafts_drop_jun.py - 2026-12-02: Jason: "Do not send any more emails to robin".

Run on the NUC. jun_welcome.py (Robin's one-time welcome mailer) went to the 30-day trash first.
This removes Robin from the two Gmail-draft makers in ~/learning-src that still addressed him:
make_drafts.py (the Robin welcome draft block + its jun_welcome import) and make_welcome_drafts.py
(Robin's address and "robin" from the default people list). Copies go to ~/archive/2026-12-02/learning-src/
first. Each edit must match exactly once or the file is left unchanged; each edited file must compile.
Checked the same day: no drafts or scheduled mail to Robin in Gmail; family-emails.json has only jason, mom;
Gitea has no Robin user and its mailer is off; auth-nuc's allowlist has no Robin address.
OUTCOME: see the session README, "Robin removal" (no-more-email check).
"""
import py_compile
import re
import shutil
from pathlib import Path

SRC = Path.home() / "learning-src"
BAK = Path.home() / "archive/2026-12-02/learning-src"
BAK.mkdir(parents=True, exist_ok=True)


def once(t, old, new):
    """Replace one exact piece; refuse unless it occurs exactly once."""
    if t.count(old) != 1:
        raise ValueError(f"piece found {t.count(old)} times: {old[:60]!r}")
    return t.replace(old, new)


def edit_make_drafts(t):
    """Drop the Robin draft block (from his build call to the blank line before Casey's) and the import."""
    i = t.find("    html, text = jun_welcome.build(")
    j = t.find("    html, text = weekly_email.build()", i)
    if i < 0 or j < 0 or t.count("jun_welcome.build(") != 1:
        raise ValueError("robin block not found exactly once")
    t = t[:i] + t[j:]
    t2 = re.sub(r"^import jun_welcome.*\n", "", t, count=1, flags=re.M)
    t2 = re.sub(r"^(import .*), jun_welcome(.*)$", r"\1\2", t2, count=1, flags=re.M)
    return t2


def edit_welcome(t):
    """Drop Robin's address and his name from the default list."""
    t = once(t, ', "robin": ["user6@example.com"]', "")
    return once(t, '["mom", "casey", "robin"]', '["mom", "casey"]')


def edit_intro(t):
    """Drop Robin's entry from intro_email.py PEOPLE (from its key line to its closing brace)."""
    key = '    "robin": {"name": "Robin", "color"'
    i = t.find(key)
    if i < 0 or t.count(key) != 1:
        raise ValueError("robin entry not found exactly once")
    depth, k = 0, t.index("{", i)
    for k in range(k, len(t)):
        depth += {"{": 1, "}": -1}.get(t[k], 0)
        if depth == 0:
            break
    end = k + 1 + (t[k + 1:k + 2] == ",")
    end += t[end:end + 1] == "\n"
    return t[:i] + t[end:]


# Second run the same day added intro_email.py (its PEOPLE still had Robin); the first two then SKIP as done.
for name, fn in (("make_drafts.py", edit_make_drafts), ("make_welcome_drafts.py", edit_welcome),
                 ("intro_email.py", edit_intro)):
    p = SRC / name
    try:
        new = fn(p.read_text(encoding="utf-8"))
    except ValueError as err:
        print(f"SKIPPED {name}: {err}")
        continue
    shutil.copy2(p, BAK / name)
    p.write_text(new, encoding="utf-8")
    try:
        py_compile.compile(str(p), doraise=True)
        print(f"edited {name}; still names kopoboi85: {'kopoboi85' in new}; imports jun_welcome: "
              f"{'jun_welcome' in new}")
    except py_compile.PyCompileError as err:
        shutil.copy2(BAK / name, p)
        print(f"RESTORED {name}: {err}")
