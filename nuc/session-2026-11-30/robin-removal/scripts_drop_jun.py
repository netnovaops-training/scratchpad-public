#!/usr/bin/env python3
"""scripts_drop_jun.py - 2026-12-02: stop the NUC jobs that build Robin's pages or email Robin.

Part of Jason's "remove Robin's information from my website, all of it" (2026-12-02). Run on the NUC.
Removes the "robin" person from the people tables of the scheduled scripts in ~/learning-src (shelf, notes_sync,
digest, weekly_family, apology_send, email_notify, make_share, paperless_family), his address from
family-emails.json, and robin-photo-backup from github_stable.py's repo list. Jason's own pages stay; Jason's shelf
keeps its own wording. Copies of every file go to ~/archive/2026-12-02/learning-src/ first (learning-src has no git).
Each edit must match exactly once, or that file is left unchanged and reported. Then every edited .py must compile.
OUTCOME: see the session README, "Robin removal".
"""
import json
import py_compile
import re
import shutil
import sys
from pathlib import Path

SRC = Path.home() / "learning-src"
BAK = Path.home() / "archive/2026-12-02/learning-src"
BAK.mkdir(parents=True, exist_ok=True)


def drop_dict_entry(text, key_line_start):
    """Remove one `"robin": {...},` entry: from the line that starts with key_line_start to its matching brace."""
    i = text.find(key_line_start)
    if i < 0 or text.count(key_line_start) != 1:
        raise ValueError("entry start not unique")
    line_start = text.rfind("\n", 0, i) + 1
    j = text.index("{", i)
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                break
    end = k + 1
    if text[end:end + 1] == ",":
        end += 1
    if text[end:end + 1] == "\n":
        end += 1
    return text[:line_start] + text[end:]


def exact(old, new):
    """An edit that replaces one exact piece."""
    def f(t):
        if t.count(old) != 1:
            raise ValueError(f"piece found {t.count(old)} times: {old[:50]!r}")
        return t.replace(old, new)
    return f


EDITS = {
    "shelf.py": [lambda t: drop_dict_entry(t, '"robin": {"name": "Robin", "other": "jason"')],
    "notes_sync.py": [lambda t: drop_dict_entry(t, '"robin": {\n        "name": "Robin", "local": True')],
    "digest.py": [lambda t: drop_dict_entry(t, '"robin": {\n        "name": "Robin", "remote": None')],
    "weekly_family.py": [lambda t: drop_dict_entry(t, '"robin": {"name": "Robin", "link"'),
                         exact('GARDEN_FOR = {"jason", "robin"}', 'GARDEN_FOR = set()')],
    "apology_send.py": [exact('PEOPLE = ["casey", "jason", "robin"]', 'PEOPLE = ["casey", "jason"]')],
    "email_notify.py": [exact('NAMES = {"mom": "Mom", "robin": "Robin", ', 'NAMES = {"mom": "Mom", ')],
    "make_share.py": [exact('NAMES = {"mom": "Mom", "robin": "Robin", ', 'NAMES = {"mom": "Mom", ')],
    "paperless_family.py": [exact(', "mom": "Mom", "robin": "Robin"}', ', "mom": "Mom"}')],
    "github_stable.py": [exact('"portfolio", "robin-photo-backup",', '"portfolio",')],
}

bad = 0
for name, edits in EDITS.items():
    p = SRC / name
    t = p.read_text(encoding="utf-8")
    try:
        new = t
        for e in edits:
            new = e(new)
    except ValueError as err:
        print(f"SKIPPED {name}: {err}")
        bad += 1
        continue
    shutil.copy2(p, BAK / name)
    p.write_text(new, encoding="utf-8")
    try:
        py_compile.compile(str(p), doraise=True)
        print(f"edited {name}")
    except py_compile.PyCompileError as err:
        shutil.copy2(BAK / name, p)
        print(f"RESTORED {name}: does not compile: {err}")
        bad += 1

fe = SRC / "family-emails.json"
d = json.loads(fe.read_text(encoding="utf-8"))
if "robin" in d:
    shutil.copy2(fe, BAK / fe.name)
    del d["robin"]
    fe.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("removed robin from family-emails.json")
left = [f"{n}:{i}" for n in EDITS for i, l in enumerate((SRC / n).read_text().splitlines(), 1)
        if re.search(r'"robin"', l)]
print("lines still quoting \"robin\":", left)
sys.exit(1 if bad else 0)
