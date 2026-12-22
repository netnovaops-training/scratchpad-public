#!/usr/bin/env python3
"""patch_notes.py (12-22): wire Scan to notes into Print Dammit. Each edit must match exactly once; a second run changes nothing.
Run in ~/print-dammit. Backups go to ~/archive-pd/2026-12-22/pre-notes/."""
import shutil, sys
from pathlib import Path
B = Path.home() / "archive-pd/2026-12-22/pre-notes"; B.mkdir(parents=True, exist_ok=True)
E = {
 "app.py": [
  ("import jobs   # My jobs card (12-22)\n", "import jobs   # My jobs card (12-22)\nimport notes   # Scan to notes (12-22)\n"),
  ("        if cal.get(self, path, self.who()):   # /api/appts, one-event .ics (12-22)\n", "        if notes.get(self, path, self.who()):   # /api/notes, own notes only (12-22)\n            return\n        if cal.get(self, path, self.who()):   # /api/appts, one-event .ics (12-22)\n"),
  ('        if path == "/api/appts/added":   # My appointments', '''        if path in ("/api/notes/save", "/api/notes/edit", "/api/notes/again", "/api/notes/delete"):   # Scan to notes (12-22): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 400_000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            notes.post(self, path, body if isinstance(body, dict) else {}, email)
            return
        if path == "/api/appts/added":   # My appointments'''),
 ],
 "find.py": [('"/jobs.js", "/jobs.css")', '"/jobs.js", "/jobs.css", "/notes.js", "/notes.css")')],
 "Dockerfile": [
  ("cal.py jobs.py ", "cal.py jobs.py notes.py "),
  ("tesseract-ocr tesseract-ocr-eng \\\n", "tesseract-ocr tesseract-ocr-eng libzbar0 \\\n"),
  ("WORKDIR /app\n", "# pyzbar + libzbar0: QR codes on a scanned page (notes.py, 12-22)\nRUN pip install --no-cache-dir \"pyzbar==0.1.*\" pillow\nWORKDIR /app\n"),
 ],
 "static/index.html": [
  ('<link rel="stylesheet" href="/find.css?v=cp1222">', '<link rel="stylesheet" href="/notes.css?v=nt1222">\n<link rel="stylesheet" href="/find.css?v=cp1222">'),
  ('<section class="group" id="jobs"', '<section class="group" id="notes" aria-label="My notes" hidden><h2>&#128221; My notes</h2><button class="add ntscan" type="button">&#128247; Scan to notes</button>'
   '<input class="ntq" type="search" placeholder="Search my notes" aria-label="Search my notes" hidden><p class="meta ntsay" role="status" aria-live="polite"></p><div class="ntl"></div><button class="chip ntmore" type="button" hidden></button></section>\n<section class="group" id="jobs"'),
  ('<script src="/cam.js?v=wd1221"></script>', '<script src="/cam.js?v=nt1222"></script>\n<script src="/notes.js?v=nt1222"></script>'),
 ],
 "static/cam.js": [
  ('<button class="go s2read">&#10003; Done, read it</button>', '<button class="go s2read">&#10003; Done, read it</button><button class="go s2note" hidden>&#10003; Done, save my note</button>'),
  ('d.querySelector(".s2b").hidden = false; d.querySelector(".s2read").focus();', 'd.querySelector(".s2b").hidden = false; d.querySelector(".s2read").hidden = toNotes; d.querySelector(".s2note").hidden = !toNotes; d.querySelector(toNotes ? ".s2note" : ".s2read").focus();'),
  ("  async function readIt() {\n", '''  let toNotes = false;   // NOTES-12-22: "Scan to notes" keeps the page as a private note, not in the print list
  async function noteIt(btn) {
    btn.disabled = true; const err = await window.pdNotes.save(job); btn.disabled = false;
    if (err) { d.querySelector(".s2msg").textContent = err; return; }
    stop(); d.close(); job = null; pages = 0; toNotes = false;
  }
  async function readIt() {
'''),
  ('    else if (t.classList.contains("s2read")) readIt();\n', '    else if (t.classList.contains("s2read")) readIt();\n    else if (t.classList.contains("s2note")) noteIt(t);\n'),
  ('chip.onclick = () => { job = null; pages = 0; again = null; start(); };', 'chip.onclick = () => { job = null; pages = 0; again = null; toNotes = false; start(); };'),
  ('window.pdCam = {fresh() { job = null; pages = 0; },', 'window.pdCam = {notes() { job = null; pages = 0; again = null; toNotes = true; start(); }, fresh() { job = null; pages = 0; toNotes = false; },'),
 ],
}
new = {}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times, nothing changed: {a[:70]!r}")
        s = s.replace(a, b)
    new[f] = s
for f, s in new.items():
    if not (B / Path(f).name).exists(): shutil.copy2(f, B / Path(f).name)
    Path(f).write_text(s, encoding="utf-8")
print("patched", list(new))
