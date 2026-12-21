"""print_pdf.py - ticket PDFs in the Tickets app's own look, Letter size, made by the Pi's Chromium (2026-12-08).
Jason: "The reason I wanted my maker was to not have the information cut off and allow the page of an 8x11 to be
formatted neatly"; "I will want to share recipes and other things later as PDFs" (this is the ticket part).

How:
  1. ASSETS: the app files from ~/nuc-homelab/tickets-app/preview (index.html turned into the print page, data.js,
     app.css, ticket.js, graphs.js, app.js, print.js) + the card art (img/*.jpg, flattened: Gotenberg takes one flat
     folder) + pi_print.sh. Version = sha256 of all of it. Kept on the Pi in ~/print-assets/<version>/ (sent once
     per version over the existing ssh; the last 3 versions are kept).
  2. Per PDF only ticket-data.js goes over: window.PRINT {id, share, made} + DATA.full[id] = the same JSON the app
     gets (tickets_app.ticket_json), screenshots inlined as data: URLs. Share mode also drops the Hermes Q&A, Jason's
     notes and the AI file from the JSON before it leaves the NUC (print.js removes them from the page too).
  3. pi_print.sh hands the folder to Gotenberg (127.0.0.1:3006 on the Pi, the JS-on print instance): it waits for window.status === "ready"
     (print.js), prints with backgrounds, Letter from the CSS (@page in app.css html.print).
make(tid, share) -> PDF bytes, raises on any failure (callers fall back to the old Markdown PDF in closed_pdf).
OUTCOME 2026-12-08: see D:\\scratchpad\\nuc\\session-2026-12-08\\print\\README.md."""
import base64
import datetime as dt
import hashlib
import io
import json
import pathlib
import re
import subprocess
import tarfile

H = pathlib.Path.home()
SRC = H / "nuc-homelab/tickets-app/preview"
HELPER = H / "learning-src/pi_print.sh"
PI = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-p", "1143", "jason@100.64.0.11"]
FILES = ["app.css", "data.js", "ticket.js", "graphs.js", "app.js", "print.js", "footer.html"]   # footer.html: Gotenberg page footer (12-08)
_ready = set()   # versions known to be on the Pi (this process)


def _page():
    """index.html -> the print page: class print, data.js + ticket-data.js, print.js after app.js."""
    s = (SRC / "index.html").read_text(encoding="utf-8")
    s = s.replace('<html lang="en">', '<html lang="en" class="print">', 1)   # app.js setNova() adds "nova" next to it
    s = s.replace('<script src="data.js"></script>', '<script src="data.js"></script><script src="ticket-data.js"></script>', 1)
    s = s.replace('<script src="app.js"></script>', '<script src="app.js"></script><script src="print.js"></script>', 1)
    assert 'class="print"' in s and "ticket-data.js" in s and "print.js" in s, "index.html changed: fix _page()"
    return s.encode()


def assets():
    """[(name, bytes)] + version."""
    items = [("index.html", _page()), ("pi_print.sh", HELPER.read_bytes())]
    items += [(n, (SRC / n).read_bytes()) for n in FILES]
    items += [(p.name, p.read_bytes()) for p in sorted((SRC / "img").glob("*.jpg"))]
    h = hashlib.sha256()
    for n, b in items:
        h.update(n.encode() + b"\0" + b)
    return items, h.hexdigest()[:12]


def _ensure(items, ver):
    """Put this asset version on the Pi once (tar over ssh); keep the newest 3."""
    if ver in _ready:
        return
    r = subprocess.run(PI + [f"test -d print-assets/{ver}"], capture_output=True, timeout=60)
    if r.returncode != 0:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            for n, b in items:
                ti = tarfile.TarInfo(n)
                ti.size, ti.mode = len(b), 0o755 if n.endswith(".sh") else 0o644
                tf.addfile(ti, io.BytesIO(b))
        cmd = (f"set -e; mkdir -p print-assets/.in-{ver}; tar -xz -C print-assets/.in-{ver}; "
               f"mv print-assets/.in-{ver} print-assets/{ver}; cp print-assets/{ver}/pi_print.sh print-assets/pi_print.sh; "
               "cd print-assets; ls -1dt [0-9a-f]*/ | tail -n +4 | xargs -r rm -rf")
        r = subprocess.run(PI + [cmd], input=buf.getvalue(), capture_output=True, timeout=180)
        if r.returncode != 0:
            raise RuntimeError(f"asset copy failed: {r.stderr.decode(errors='replace')[-200:]}")
    _ready.add(ver)


def ticket_data(tid, share):
    """ticket-data.js for one ticket."""
    import tickets_app
    code, body, _ = tickets_app.ticket_json(int(tid))
    if code != 200:
        raise LookupError(f"no ticket {tid}")
    j = json.loads(body)
    for s in j.get("shots") or []:   # screenshots: inline them, the page cannot call the API inside Gotenberg
        m = tickets_app._SHOT.fullmatch("/beta/" + str(s.get("src", "")))
        if m:
            sc, b, _ct = tickets_app.shot(m)
            if sc == 200:
                s["src"] = "data:image/jpeg;base64," + base64.b64encode(b).decode()
    if share:   # never send what a shared copy must not hold (print.js removes it from the page as well)
        j["asks"] = []
        j.pop("ai_text", None)
        if isinstance(j.get("case"), dict):
            j["case"]["jason"] = []
    made = dt.date.today().strftime("%b %-d, %Y")
    js = (f"window.PRINT = {json.dumps({'id': int(tid), 'share': bool(share), 'made': made})};\n"
          "DATA.rows = []; DATA.full = {}; DATA.full[PRINT.id] = " + json.dumps(j, ensure_ascii=False) + ";\n"
          "for (const k in DATA.pool || {}) DATA.pool[k] = DATA.pool[k].map(p => p.replace(/^img\\//, ''));\n")
    return js.encode()


def make(tid, share=False):
    """PDF bytes for ticket tid (share=True: the public copy). Raises on failure."""
    items, ver = assets()
    _ensure(items, ver)
    r = subprocess.run(PI + [f"print-assets/pi_print.sh {ver}"], input=ticket_data(tid, share),
                       capture_output=True, timeout=240)
    if r.returncode != 0 or not r.stdout.startswith(b"%PDF"):
        if b"NO-ASSETS" in r.stderr:
            _ready.discard(ver)
        raise RuntimeError(f"Pi print failed rc {r.returncode}: {r.stderr.decode(errors='replace')[-200:]}")
    return r.stdout


def version():
    """Asset version (part of the PDF cache key: new app files = new PDFs)."""
    return assets()[1]
