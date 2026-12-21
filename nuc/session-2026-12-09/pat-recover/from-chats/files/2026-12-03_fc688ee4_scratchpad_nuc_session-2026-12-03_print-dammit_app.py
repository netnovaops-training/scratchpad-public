#!/usr/bin/env python3
"""Print Dammit (2026-12-03): Mom's installable print page. Runs on the Pi "pat", in Docker, host network.

Jason 12-03: "an installable webpage that works just like Novashare but it's just for documents to be printed to
her printer. She will queue up the pages she wants to print ... notification about her printer like low pages or a
jam or low ink". Public address msdee.example.com -> Cloudflare -> NUC Caddy (household sign-in, then only
Jason + Mom's emails) -> Tailscale -> this app on pat:8790.

TRUST: the NUC already checked who you are and sends X-Auth-Email. That header is only believed from the NUC's
Tailscale address (100.64.0.10, WireGuard-authenticated); every other peer gets 403. ufw on pat also only lets
port 8790 in over tailscale0. The email must be on ALLOWED, checked again here.
Writes (upload, print, delete) also need X-Requested-With: printdammit and a same-host Origin (CSRF).
FILES: names are made here (random id), never from the upload; type checked by magic bytes (PDF/JPEG/PNG only;
Word comes with the PDF tools in stage 2); 40 MB max. Stored in /data (Pi: ~/print-files, later the USB drive).
PRINTING: `lp` to CUPS on localhost (pat's own print server). Printer alerts read with ipptool every 30 s.
Status: written 2026-12-03; tested on pat without the printer attached (queue only). Stdlib only.
"""
import json
import os
import re
import secrets
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

DATA = Path(os.environ.get("DATA", "/data"))
FILES = DATA / "files"
QUEUE = DATA / "queue.json"
PRN = os.environ.get("PRINTER", "Brother-DCP-L2550DW")
NUC = os.environ.get("TRUSTED_PEER", "100.64.0.10")
ALLOWED = {e.strip().lower() for e in os.environ.get(
    "ALLOWED", "user1@example.com,user3@example.com,user5@example.com").split(",") if e.strip()}
NAMES = {"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason"}
MAX = 40 * 1024 * 1024
STATIC = Path(__file__).with_name("static")
LOCK = threading.Lock()
KINDS = {b"%PDF": ("pdf", "application/pdf"), b"\xff\xd8\xff": ("jpg", "image/jpeg"),
         b"\x89PNG": ("png", "image/png")}

# IPP printer-state-reasons -> plain words for Mom. -report/-warning/-error suffixes are stripped first.
REASONS = {
    "media-empty": "Out of paper", "media-low": "Paper is low", "media-jam": "Paper jam",
    "toner-low": "Toner is low", "toner-empty": "Out of toner", "marker-supply-low": "Toner is low",
    "marker-supply-empty": "Out of toner", "cover-open": "A cover is open", "door-open": "A door is open",
    "input-tray-missing": "Paper tray is out", "offline": "Printer is off or unplugged",
    "paused": "Printing is paused", "connecting-to-device": "Can't reach the printer",
    "developer-low": "Drum is wearing out", "opc-near-eol": "Drum is wearing out",
    "opc-life-over": "Replace the drum", "output-area-full": "Output tray is full",
}


def load():
    """The queue list (newest first)."""
    try:
        return json.loads(QUEUE.read_text())
    except (OSError, ValueError):
        return []


def save(q):
    """Write the queue atomically (temp + rename: never a half file)."""
    tmp = QUEUE.with_suffix(".tmp")
    tmp.write_text(json.dumps(q, indent=1))
    os.replace(tmp, QUEUE)


def run(*cmd, timeout=15):
    """Run a CUPS tool; (exit code, stdout). Never raises."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


_printer = {"t": 0, "v": None}


def printer():
    """Printer state, alerts and toner %, cached 30 s (ipptool get-printer-attributes on CUPS)."""
    if _printer["v"] and time.time() - _printer["t"] < 30:
        return _printer["v"]
    code, out = run("ipptool", "-tv", f"ipp://localhost/printers/{PRN}", "get-printer-attributes.test")
    if code and not out:
        v = {"ok": False, "state": "missing", "alerts": ["The printer isn't set up on the Pi yet"], "toner": None}
    else:
        state = (re.search(r"printer-state \(enum\) = (\w+)", out) or [None, "unknown"])[1]
        raw = (re.search(r"printer-state-reasons \(.*?\) = (.+)", out) or [None, "none"])[1]
        alerts = []
        for r in raw.split(","):
            r = re.sub(r"-(report|warning|error)$", "", r.strip())
            if r in REASONS and REASONS[r] not in alerts:
                alerts.append(REASONS[r])
        lv = re.search(r"marker-levels \(.*?\) = ([\d,-]+)", out)
        toner = None
        if lv:
            nums = [int(x) for x in lv[1].split(",") if x.lstrip("-").isdigit() and int(x) >= 0]
            toner = nums[0] if nums else None
        v = {"ok": state in ("idle", "processing") and not alerts, "state": state, "alerts": alerts, "toner": toner}
    _printer.update(t=time.time(), v=v)
    return v


def refresh_jobs(q):
    """Mark 'printing' items done once CUPS no longer lists their job."""
    code, out = run("lpstat", "-h", "localhost", "-o", PRN)
    active = set(re.findall(rf"^{re.escape(PRN)}-(\d+)", out, re.M)) if code == 0 else None
    changed = False
    for it in q:
        if it["status"] == "printing" and active is not None and str(it.get("job")) not in active:
            it["status"], it["done"] = "printed", int(time.time())
            changed = True
    return changed


PAGES = re.compile(r"^\s*\d+(\s*-\s*\d+)?(\s*,\s*\d+(\s*-\s*\d+)?)*\s*$")


class H(BaseHTTPRequestHandler):
    """Routes: / and static files, /api/state, /api/upload (PUT), /api/print, /api/delete, /api/file/<id>."""
    server_version = "printdammit"

    def log_message(self, fmt, *a):
        """One line per request, no query strings (nothing secret is ever in them anyway)."""
        print(f"{self.address_string()} {self.command} {urlparse(self.path).path} {a[1] if len(a) > 1 else ''}",
              flush=True)

    def send(self, code, body, ctype="application/json"):
        """Send a complete response; dicts/lists become JSON."""
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(b)

    def who(self):
        """The signed-in allowed email, or None (403 already sent)."""
        if self.client_address[0] != NUC:
            self.send(403, {"error": "not through the front door"})
            return None
        email = (self.headers.get("X-Auth-Email") or "").strip().lower()
        if email not in ALLOWED:
            self.send(403, {"error": "This printer is only for Mom and Jason."})
            return None
        return email

    def writable(self):
        """CSRF: custom header + Origin (if sent) must be this host."""
        if self.headers.get("X-Requested-With") != "printdammit":
            return False
        origin = self.headers.get("Origin")
        return not origin or urlparse(origin).netloc == self.headers.get("Host", "")

    def do_GET(self):
        """Page, static files, state, one stored file."""
        if not self.who():
            return
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self.static("index.html")
        if path in ("/manifest.webmanifest", "/sw.js", "/icon-192.png", "/icon-512.png", "/favicon.svg",
                    "/apple-touch-icon.png"):
            return self.static(path[1:])
        if path == "/api/state":
            with LOCK:
                q = load()
                if refresh_jobs(q):
                    save(q)
            return self.send(200, {"printer": printer(), "queue": q[:60]})
        m = re.fullmatch(r"/api/file/([a-f0-9]{16})", path)
        if m:
            it = next((x for x in load() if x["id"] == m[1]), None)
            f = FILES / f"{m[1]}.{it['ext']}" if it else None
            if not f or not f.is_file():
                return self.send(404, {"error": "gone"})
            return self.send(200, f.read_bytes(), it["mime"])
        self.send(404, {"error": "not found"})

    def static(self, name):
        """Serve one file from static/ (fixed list above, so no path tricks)."""
        f = STATIC / name
        types = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".png": "image/png",
                 ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json"}
        if not f.is_file():
            return self.send(404, {"error": "missing"})
        self.send(200, f.read_bytes(), types.get(f.suffix, "application/octet-stream"))

    def do_PUT(self):
        """Upload: raw body, file name in X-Filename (display only)."""
        email = self.who()
        if not email:
            return
        if urlparse(self.path).path != "/api/upload" or not self.writable():
            return self.send(400, {"error": "bad request"})
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX:
            return self.send(413, {"error": "Files up to 40 MB."})
        body = self.rfile.read(n)
        kind = next((v for k, v in KINDS.items() if body.startswith(k)), None)
        if not kind:
            return self.send(415, {"error": "Only PDF, JPG and PNG for now."})
        fid = secrets.token_hex(8)
        FILES.mkdir(parents=True, exist_ok=True)
        (FILES / f"{fid}.{kind[0]}").write_bytes(body)
        pages = None
        if kind[0] == "pdf":
            counts = re.findall(rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)", body)
            pages = max(int(c) for c in counts) if counts else None
        name = re.sub(r"[^\w .()-]", "", (self.headers.get("X-Filename") or "document"))[:80] or "document"
        it = {"id": fid, "name": name, "ext": kind[0], "mime": kind[1], "pages": pages, "size": n,
              "by": NAMES.get(email, email), "added": int(time.time()), "status": "queued",
              "range": "", "copies": 1}
        with LOCK:
            q = load()
            q.insert(0, it)
            save(q)
        self.send(200, it)

    def do_POST(self):
        """Print or delete one queued item. JSON body {id, range?, copies?}."""
        email = self.who()
        if not email:
            return
        path = urlparse(self.path).path
        if path not in ("/api/print", "/api/delete") or not self.writable():
            return self.send(400, {"error": "bad request"})
        try:
            req = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 4096)) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad json"})
        with LOCK:
            q = load()
            it = next((x for x in q if x["id"] == str(req.get("id", ""))), None)
            if not it:
                return self.send(404, {"error": "not in the queue"})
            f = FILES / f"{it['id']}.{it['ext']}"
            if path == "/api/delete":
                q.remove(it)
                save(q)
                f.unlink(missing_ok=True)
                return self.send(200, {"ok": True})
            rng = str(req.get("range") or "").strip()
            if rng and not PAGES.match(rng):
                return self.send(400, {"error": "Pages look like 1-3, 5"})
            copies = max(1, min(20, int(req.get("copies") or 1)))
            cmd = ["lp", "-h", "localhost", "-d", PRN, "-n", str(copies), "-t", it["name"]]
            if rng:
                cmd += ["-o", f"page-ranges={rng.replace(' ', '')}"]
            code, out = run(*cmd, str(f), timeout=60)
            job = re.search(r"request id is \S+-(\d+)", out)
            if code or not job:
                it["status"] = "failed"
                save(q)
                return self.send(502, {"error": "The printer didn't take it. Check the alerts above."})
            it.update(status="printing", job=int(job[1]), range=rng, copies=copies,
                      printed_by=NAMES.get(email, email), sent=int(time.time()))
            save(q)
        _printer["t"] = 0
        self.send(200, it)


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    port = int(os.environ.get("PORT", "8790"))
    print(f"Print Dammit on :{port}, printer {PRN}, trusted peer {NUC}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
