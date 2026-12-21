#!/usr/bin/env python3
"""patch_progress_link.py - add an "Open case" link to the /todo/progress ticket dialog, pointing at /todo/t/<ID>
(part 4b case view). Writes progress_page.py.new; swap by hand after py_compile. Refuses if already patched."""
import pathlib
import sys

src = pathlib.Path(sys.argv[1])
text = src.read_text(encoding="utf-8")
if 'id="dcase"' in text:
    sys.exit("already patched")
edits = [
    ('<button class="ghost" id="dclose" type="button">Close</button></div>',
     '<a class="ghost" id="dcase" href="#">Open case</a>'
     '<button class="ghost" id="dclose" type="button">Close</button></div>'),
    ('async function openT(r,btn){lastBtn=btn;$("dtitle").textContent=r.title;',
     # rows with id 0 (no ID field) have no case page: hide the link rather than point at /t/0 (a 404)
     'async function openT(r,btn){lastBtn=btn;$("dtitle").textContent=r.title;'
     '$("dcase").hidden=!r.id;$("dcase").href="/todo/t/"+r.id;'),
]
for old, new in edits:
    if text.count(old) != 1:
        sys.exit(f"anchor not found exactly once: {old!r}")
    text = text.replace(old, new)
# the link sits in the dialog header beside Close; ghost buttons are display:inline-block-ish via padding already
text = text.replace("#dbody{white-space:pre-wrap;",
                    "#dcase{text-decoration:none;display:inline-flex;align-items:center;margin-left:auto}\n"
                    "#dbody{white-space:pre-wrap;", 1)
src.with_name(src.name + ".new").write_text(text, encoding="utf-8")
print("wrote", src.with_name(src.name + ".new"))
