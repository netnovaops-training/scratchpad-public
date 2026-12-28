#!/usr/bin/env python3
"""patch_text.py (12-22): Scan to notes becomes text only, read on the phone (textscan.js, ocrworker.js, textlayout.js, ocr/). Also fixes 4 sweep scanner faults from ticket 1440:
stuck when stitching fails, camera left on after Close, a closed scan that came back, full-size pictures kept in memory. Run in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {
"static/wand.js": [
 ('if (m.t === "error") { busy = false; dbgState?.errors.push(m.error); return; }', 'if (m.t === "error") { busy = false; dbgState?.errors.push(m.error); if (finishing) { finishing = false; say("The pieces did not join. Press Use what I have to try again, or close and start over."); } return; }'),
 ('  async function start(k) {\n', '  let textOnly = false;   // Scan to notes: the page goes to the reader on this phone, no picture is kept\n  async function start(k, text) {\n    if (text !== undefined) textOnly = text; d.querySelector(".wone").hidden = !textOnly; const me = ++turn;\n'),
 ('  let W = null, ready = false,', '  let turn = 0, W = null, ready = false,'),
 ('      v.srcObject = stream; await v.play();', '      if (!d.open || me !== turn) { if (!d.open) stop(); return; }   // closed while the phone asked about the camera: never leave it on\n      v.srcObject = stream; await v.play();'),
 ('    } catch { stop(); return say(', '    } catch { stop(); if (!d.open) return; return say('),
 ('  function handOff(m) {\n', '  function handOff(m) {\n    if (!d.open) { m.bmp?.close?.(); W?.postMessage({t: "free"}); finishing = false; return; }   // closed while the pieces were being joined\n'),
 ('const k = kind; stop(); d.close();', 'const k = kind; stop(); handed = true; d.close(); W?.postMessage({t: "free"});'),
 ('    if (!window.pdCam) return;\n', '    if (textOnly && window.pdText && m.exact && m.miss <= .02) return window.pdText.page(c, () => start(k));\n    if (!window.pdCam) return;\n'),
 ('  d.addEventListener("close", stop);\n', '  let handed = false; d.addEventListener("close", () => { stop(); if (!handed) { turn++; finishing = false; W?.postMessage({t: "free"}); } handed = false; });\n'),
 ('window.pdCam?.fresh(); start("letter"); });', 'window.pdCam?.fresh(); start("letter", false); });'),
 ('<button class="go wshut">Close</button>', '<button class="go wone" hidden>&#128247; One picture instead</button><button class="go wshut">Close</button>'),
 ('    else if (t.classList.contains("wcard"))', '    else if (t.classList.contains("wone")) { stop(); d.close(); window.pdCam?.notes(); }\n    else if (t.classList.contains("wcard"))')],
"static/wandworker.js": [('      else if (m.t === "finish") finish();', '      else if (m.t === "finish") finish();\n      else if (m.t === "free") reset(kind, false);   // page handed over or scan closed: drop the full-size pictures now')],
"static/cam.js": [
 ('  async function send(btn) {\n', '  async function send(btn) {\n    if (toNotes && window.pdText) { const c = page, back = again || (() => { toNotes = true; start(); }); stop(); d.close(); return window.pdText.page(c, back); }   // 12-22: text only, read on this phone\n'),
 ('  window.pdCam = {notes() {', '  window.pdCam = {notesMode() { job = null; pages = 0; again = null; toNotes = true; }, notes() {')],
"static/notes.js": [
 ('box.querySelector(".ntscan").onclick = () => window.pdCam?.notes ? window.pdCam.notes() :', 'box.querySelector(".ntscan").onclick = () => window.pdText ? window.pdText.start() : window.pdCam?.notes ? window.pdCam.notes() :'),
 ('  window.pdNotes = {async save(job)', '  window.pdNotes = {async opened(id) { q.value = ""; delete full[id]; await load(); await show(id); box.scrollIntoView({block: "start"}); }, async save(job)'),
 ('      <details class="ntall"><summary>${n.pages > 1 ? "Pictures of the pages"', '      ${n.wait ? `<p class="meta">Your laptop is taking a second look at ${n.wait} unclear line${n.wait > 1 ? "s" : ""}.</p>` : ""}\n      ${n.pics.length ? "" : "<!-- text only -->"}<details class="ntall"${n.pics.length ? "" : " hidden"}><summary>${n.pages > 1 ? "Pictures of the pages"')],
"static/index.html": [("/cam.js?v=nt1222", "/cam.js?v=tx1222"), ("/notes.js?v=rb1222", "/notes.js?v=tx1222"), ("/wand.js?v=wd1223", "/wand.js?v=tx1222"), ('<script src="/wandgrid.js?v=wd1221"></script>', '<script src="/textlayout.js?v=tx1222c"></script>\n<script src="/textscan.js?v=tx1222c"></script>\n<script src="/wandgrid.js?v=wd1221"></script>')],
"app.py": [("""        if path in ("/api/notes/save", "/api/notes/edit", "/api/notes/again", "/api/notes/delete"):   # Scan to notes (12-22): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 400_000)))""", """        if path in ("/api/notes/save", "/api/notes/edit", "/api/notes/again", "/api/notes/delete", "/api/notes/text"):   # Scan to notes (12-22): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2_000_000 if path.endswith("/text") else 400_000)))""")],
"find.py": [('"/notes.js", "/notes.css"):', '"/notes.js", "/notes.css", "/textscan.js", "/textlayout.js"):'),
 ('    if path == "/opencv.js":', '''    if path == "/ocrworker.js" or path in ("/ocr/PP-OCRv6_tiny_det.tar", "/ocr/PP-OCRv6_tiny_rec.tar", "/ocr/ort-wasm-simd-threaded.wasm", "/ocr/ort-wasm-simd-threaded.mjs"):   # 12-22: the phone's own text reader; big and fixed, so the phone keeps it
        kind = {"js": "text/javascript", "mjs": "text/javascript", "wasm": "application/wasm"}.get(path.rsplit(".", 1)[1], "application/octet-stream")
        h.send(200, (Path(__file__).parent / "static" / path[1:]).read_bytes(), kind, cache="private, max-age=31536000, immutable")
        return True
    if path == "/opencv.js":''')],
}
new = {}   # every edit must fit before any file is written, so a miss can never leave the page half changed
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:80]!r}")
        s = s.replace(a, b)
    new[f] = s
for f, s in new.items(): Path(f).write_text(s, encoding="utf-8")
c = Path("static/notes.css"); s = c.read_text(encoding="utf-8")
if "#tscan" not in s: c.write_text(s.rstrip() + """
/* 12-22 text-only scan (textscan.js) */
#tscan{box-sizing:border-box;width:min(640px,calc(100vw - 24px));max-height:calc(100dvh - 24px);overflow:auto;overscroll-behavior:contain;padding:20px;border:1px solid var(--line);border-radius:var(--r-box,16px);background:var(--card);color:var(--ink);font-size:18px}
#tscan::backdrop{background:rgb(0 0 0/.6)}#tscan h2{margin:0 0 8px;font-size:24px;line-height:1.2}#tscan h3{margin:14px 0 4px;font-size:18px}
#tscan pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;line-height:1.5;margin:10px 0;padding:14px;border:1px solid var(--line);border-radius:var(--r-field,12px);background:var(--field)}
#tscan mark{padding:0 6px;border-radius:6px;background:#ffd666;color:#000;font-weight:700}
#tscan .ntbtns{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:10px;margin-top:14px}
#tscan .go{min-height:52px;font:inherit;font-size:17px;font-weight:700;background:var(--btn);color:var(--ink);border:2px solid var(--btn-edge);border-radius:var(--r-field,12px);cursor:pointer}#tscan .go:disabled{opacity:.5;cursor:default}
""", encoding="utf-8")
print("patched")
