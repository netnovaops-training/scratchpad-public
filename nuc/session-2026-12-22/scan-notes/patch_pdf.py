#!/usr/bin/env python3
"""patch_pdf.py (12-22): PDFs and photos from the phone become notes. Run in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {"app.py": [("        if camread.put(self, urlparse(self.path).path, email):   # CAM-12-21: /api/cam/page\n", "        if notes.put(self, urlparse(self.path).path, email):   # /api/notes/file (12-22)\n            return\n        if camread.put(self, urlparse(self.path).path, email):   # CAM-12-21: /api/cam/page\n")],
 "static/index.html": [('&#128247; Scan to notes</button>', '&#128247; Scan to notes</button><button class="add ntadd" type="button">&#128196; Add a PDF or photo</button><input class="ntfile" type="file" accept="application/pdf,image/jpeg,image/png" multiple hidden>'), ("/notes.js?v=nt1222", "/notes.js?v=pdf1222"), ("/notes.css?v=nt1222", "/notes.css?v=pdf1222")]}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:60]!r}")
        s = s.replace(a, b)
    Path(f).write_text(s, encoding="utf-8")
print("patched")
