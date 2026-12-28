#!/usr/bin/env python3
"""patch_rebuild.py (12-22): camera OCR also keeps where each line sat (.tsv); rebuild.py joins the image. Run in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {"camread.py": [('"txt", "pdf"], capture_output', '"txt", "pdf", "tsv"], capture_output')], "Dockerfile": [("notes.py ", "notes.py rebuild.py ")], "static/index.html": [("/notes.js?v=pdf1222", "/notes.js?v=rb1222")]}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:60]!r}")
        s = s.replace(a, b)
    Path(f).write_text(s, encoding="utf-8")
print("patched")
