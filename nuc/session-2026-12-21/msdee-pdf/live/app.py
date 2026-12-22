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
CONVERT (stage 2, 2026-12-03, Jason: "whatever it is like a text ... make it printable"): anything that is not a
PDF/JPG/PNG goes to Gotenberg on 127.0.0.1:3000 (LibreOffice for Word/Excel/etc., Chromium for shared text and
links) in a background thread; the item shows "converting" until the PDF is ready. Android Share sheet posts to
/share, which the service worker catches (static/sw.js) and hands to the page, which uploads with the normal API.
Shared links are fetched only if every address the name resolves to is public (no LAN/Tailscale; Gotenberg also has
a deny-list for private addresses).
Status: written 2026-12-03; tested on pat without the printer attached (queue only). Stdlib only.
"""
import html
import ipaddress
import hashlib
import json
import socket
import urllib.request
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import skills

try:   # phone notifications (push.py, 12-03); the app still works without them if the library is missing
    import push as _pushmod
except ImportError as _e:   # noqa: N816
    _pushmod = None
    print(f"push off: {_e}", flush=True)
PUSH = None
import career   # noqa: E402  Mom's skills bank (career helper step 1, 12-03)
import scan   # noqa: E402  Scan a paper over eSCL (12-21, ticket 1413)
import printer_admin   # noqa: E402  Jason's printer update card (12-21)
import editor   # noqa: E402  Fix the words (12-21, G4)
import devices   # noqa: E402  device links instead of SSO (12-21)
import shares   # noqa: E402  send between Mom and Jason, one copy (12-21)
import mailq   # noqa: E402  email a scan via the NUC (12-21, G3)
import visits   # noqa: E402  appointment follow-ups, stars (12-21)
import bridge   # noqa: E402  Ask about my papers + Hermes Agent pull bridge (12-21, ticket 1419)
import find   # noqa: E402  Find my papers: search, page pictures, viewer, print (12-21, ticket 1413)

DATA = Path(os.environ.get("DATA", "/data"))
FILES = DATA / "files"
QUEUE = DATA / "queue.json"
PRN = os.environ.get("PRINTER", "Brother-DCP-L2550DW")
NUC = os.environ.get("TRUSTED_PEER", "100.64.0.10")
ALLOWED = {e.strip().lower() for e in os.environ.get(
    "ALLOWED", "user1@example.com,user3@example.com,user5@example.com,zanetta@msdee.local").split(",") if e.strip()}
NAMES = {"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason", "zanetta@msdee.local": "Zanetta"}
MAX = 40 * 1024 * 1024
STATIC = Path(__file__).with_name("static")
LOCK = threading.Lock()
KINDS = {b"%PDF": ("pdf", "application/pdf"), b"\xff\xd8\xff": ("jpg", "image/jpeg"),
         b"\x89PNG": ("png", "image/png")}
GOT = os.environ.get("GOTENBERG", "http://127.0.0.1:3000")
# File types Gotenberg's LibreOffice route turns into PDF (checked by name; LibreOffice runs inside its container).
OFFICE = {"doc", "docx", "odt", "rtf", "txt", "xls", "xlsx", "ods", "csv", "ppt", "pptx", "odp", "html", "htm",
          "gif", "bmp", "tif", "tiff", "wpd", "xml", "epub"}
# US Letter, half-inch margins, keep shading/colour (her Brother prints them as greys).
LETTER = {"paperWidth": "8.5", "paperHeight": "11", "marginTop": "0.5", "marginBottom": "0.5",
          "marginLeft": "0.5", "marginRight": "0.5", "printBackground": "true"}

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
BANK = career.SkillBank(DATA, LOCK)


def printer():
    """Printer state, alerts and toner %, cached 30 s (ipptool get-printer-attributes on CUPS)."""
    if _printer["v"] and time.time() - _printer["t"] < 30:
        return _printer["v"]
    code, out = 1, ""
    try:   # the printer itself first (address from the host finder; the container can't resolve .local)
        ip = json.loads(Path("/papers/printer.json").read_text()).get("ip")
        if ip:
            code, out = run("ipptool", "-tv", f"ipp://{ip}/ipp/print", "get-printer-attributes.test")
    except (OSError, ValueError):
        pass
    if "printer-state (enum)" not in out:
        code, out = run("ipptool", "-tv", f"ipp://localhost/printers/{PRN}", "get-printer-attributes.test")
    if "printer-state (enum)" not in out:   # no printer queue yet (tested 12-03: Brother not plugged in)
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


def pdf_pages(b):
    """Page count from a PDF's /Pages /Count (largest one = the root), or None."""
    counts = re.findall(rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)", b)
    return max(int(c) for c in counts) if counts else None


def gotenberg(route, files=(), fields=None):
    """POST a multipart form to Gotenberg; returns the PDF bytes or raises."""
    bnd = "pd" + secrets.token_hex(12)
    parts = []
    for k, v in (fields or {}).items():
        parts.append(f'--{bnd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for fname, data in files:
        parts.append(f'--{bnd}\r\nContent-Disposition: form-data; name="files"; filename="{fname}"\r\n'
                     f'Content-Type: application/octet-stream\r\n\r\n'.encode() + data + b"\r\n")
    body = b"".join(parts) + f"--{bnd}--\r\n".encode()
    req = urllib.request.Request(GOT + route, data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={bnd}"})
    with urllib.request.urlopen(req, timeout=180) as r:
        out = r.read()
    if not out.startswith(b"%PDF"):
        raise ValueError("gotenberg returned no PDF")
    return out


def public_url(u):
    """True if u is http(s) and every address its host resolves to is public (no LAN, Tailscale, localhost)."""
    p = urlparse(u)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        addrs = {a[4][0] for a in socket.getaddrinfo(p.hostname, p.port or 443)}
    except OSError:
        return False
    return bool(addrs) and all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addrs)


def text_page(title, text):
    """Shared text as a clean bordered Letter page (stage 3 skills will pick nicer layouts per document type)."""
    paras = "".join(f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>"
                    for p in re.split(r"\n\s*\n", text.strip()) if p.strip())
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{font:13pt/1.5 'DejaVu Sans',Arial,sans-serif;color:#111;margin:0}}
.box{{border:2px solid #333;border-radius:8px;overflow:hidden}}
h1{{margin:0;padding:12px 18px;background:#e6e6e6;border-bottom:2px solid #333;font-size:18pt}}
.body{{padding:8px 18px}} .foot{{font-size:9pt;color:#666;margin-top:10px;text-align:right}}
</style></head><body><div class="box"><h1>{html.escape(title)}</h1><div class="body">{paras}</div></div>
<div class="foot">Printed {time.strftime('%b %d, %Y')}</div></body></html>""".encode()


def convert(fid, job):
    """Background: turn one item into PDF via Gotenberg, then mark it queued (or failed)."""
    extra = {}
    try:
        if job[0] == "office":
            src = FILES / f"{fid}.orig.{job[1]}"
            pdf = gotenberg("/forms/libreoffice/convert", [(f"document.{job[1]}", src.read_bytes())])
        elif job[0] == "url":
            pdf = gotenberg("/forms/chromium/convert/url", fields={**LETTER, "url": job[1]})
        elif job[0] == "skill":   # shared text: skill layout, or the plain page if the PC/model is unavailable
            page, used = skill_page(job[3], text=job[1])
            if page is None:
                page, used = text_page(job[2], job[1]), "plain (PC off or busy)"
            extra["skill"] = used
            pdf = gotenberg("/forms/chromium/convert/html", [("index.html", page)], LETTER)
        elif job[0] == "nicer":   # "Make it nicer" on an existing item: a new page, the original untouched
            page, used = skill_page(job[2], action=job[3], **job[1])
            if page is None:
                raise RuntimeError(used)
            extra["skill"] = used
            pdf = gotenberg("/forms/chromium/convert/html", [("index.html", page)], LETTER)
            if job[3] == "glance" and (pdf_pages(pdf) or 1) > 1:   # quick glance must be ONE page: shrink
                pdf = gotenberg("/forms/chromium/convert/html", [("index.html", page)], {**LETTER, "scale": "0.8"})
        else:
            pdf = gotenberg("/forms/chromium/convert/html", [("index.html", job[1])], LETTER)
        (FILES / f"{fid}.pdf").write_bytes(pdf)
        upd = {"status": "queued", "pages": pdf_pages(pdf), **extra}
    except Exception as e:  # noqa: BLE001 -- any failure must end as a visible "failed", never stuck converting
        print(f"convert {fid} failed: {type(e).__name__}: {e}", flush=True)
        if job[0] != "nicer":
            msg = "Couldn't turn this into a PDF."
        elif "unavailable" in str(e):
            msg = "Jason's computer is off or busy right now. Try again later; the original is still there."
        else:
            msg = "That one didn't come out right. Tap Make it again."
        upd = {"status": "failed", "error": msg}
    with LOCK:
        q = load()
        it = next((x for x in q if x["id"] == fid), None)
        if it:
            it.update(upd)
            save(q)
    if it and upd.get("status") == "queued":
        to_outbox(it, made=job[0] == "nicer")


def skill_page(kind, text=None, image=None, mime="image/jpeg", action="nicer"):
    """(html bytes, "skill used") from the skills model, or (None, reason) when it can't be done right now."""
    try:
        d = skills.clean(skills.ask(kind, text=text, image=image, mime=mime, action=action), text or "", kind)
    except Exception as e:  # noqa: BLE001 -- PC off, model busy, bad JSON: the caller falls back
        print(f"skill failed: {type(e).__name__}: {str(e)[:200]}", flush=True)
        import urllib.error
        return None, ("model unavailable" if isinstance(e, (urllib.error.URLError, TimeoutError, OSError))
                      else "bad answer")
    if d["kind"] == "receipt":   # receipts log (Jason: keep her receipts findable later)
        facts = dict(d["facts"])
        with open(DATA / "receipts.jsonl", "a") as f:
            f.write(json.dumps({"logged": int(time.time()), "store": facts.get("Store", d["title"]),
                                "date": facts.get("Date", ""), "total": d["total"]}) + "\n")
    remember_page(d)
    note = f"{d['kind']}" + (f", {skills.ACTIONS[action][0].lower()}" if action != "nicer" else "") + (f", {d['dropped']} unchecked line(s) left out" if d["dropped"] else "")
    return skills.render(d, from_photo=image is not None, action=action), note


def remember_page(d):
    """One memory line for Hermes from a finished skill page (checked facts only)."""
    lines = [d["subtitle"]] if d["subtitle"] else []
    lines += [d["callout"]] if d["callout"] else []
    lines += [f"{k}: {v}" for k, v in d["facts"]]
    lines += [f"To do: {t}" for t in d["todo"]]
    if d["total"]:
        lines.append(f"Total: {d['total']}")
    rec = {"at": int(time.time()), "kind": d["kind"], "summary": f"{d['kind'].upper()}: {d['title']}"[:90],
           "body": "\n".join(lines)[:2000]}
    with LOCK, open(DATA / "memories.jsonl", "a") as f:
        f.write(json.dumps(rec) + chr(10))


OUTBOX = DATA / "outbox"


def to_outbox(it, made=False):
    """Copy a ready item into the Paperless outbox (made = a page the skills made, not something she sent)."""
    f = FILES / f"{it['id']}.{it['ext']}"
    if not f.is_file():
        return
    OUTBOX.mkdir(parents=True, exist_ok=True)
    (OUTBOX / f.name).write_bytes(f.read_bytes())
    kind = (it.get("skill") or "").split(",")[0].strip()
    meta = {"id": it["id"], "ext": it["ext"], "name": it["name"], "by": it["by"], "added": it["added"],
            "made": made, "layout": it.get("skill", ""), "kind": kind if kind in skills.KINDS else ""}
    consume = Path("/consume")   # Mom's own Paperless (12-21): PDFs only; it OCRs, then Find indexes them
    if it["ext"] == "pdf" and consume.is_dir():
        safe = re.sub(r"[^\w .()-]", "", it["name"])[:80] or it["id"]
        (consume / f"{safe.removesuffix('.pdf')}-{it['id'][:6]}.pdf").write_bytes(f.read_bytes())
    j = OUTBOX / f"{it['id']}.json"
    j.write_text(json.dumps(meta))
    if not meta["kind"]:   # sent as-is (PDF/photo/Word): ask the PC model what it is, for the Paperless type tag
        def tag_it():
            if it["ext"] in ("jpg", "png"):
                k = skills.classify(image=f.read_bytes(), mime=it["mime"]) if f.stat().st_size < 8_000_000 else ""
            else:
                k = skills.classify(text=skills.doc_text(f, it["ext"]))
            if j.exists():
                j.write_text(json.dumps({**meta, "kind": k, "classifying": False}))
        meta["classifying"] = True
        j.write_text(json.dumps(meta))
        threading.Thread(target=tag_it, daemon=True).start()


def file_sha(it):
    """sha256 of an item's stored original (12-21 de-dupe); "" if the file is gone."""
    f = FILES / (it.get("orig") or f"{it['id']}.{it['ext']}")
    try:
        return hashlib.sha256(f.read_bytes()).hexdigest()
    except OSError:
        return ""


def new_item(email, name, ext, mime, size, status="queued", pages=None):
    """Queue entry dict (newest first in the list)."""
    return {"id": secrets.token_hex(8), "name": name, "ext": ext, "mime": mime, "pages": pages, "size": size,
            "by": NAMES.get(email, email), "added": int(time.time()), "status": status, "range": "", "copies": 1}


def add(it, job=None):
    """Put an item on the queue; start its conversion if it needs one."""
    it.setdefault("sha", file_sha(it))
    with LOCK:
        q = load()
        for old in q:   # 12-21: older items get their fingerprint once, so de-dupe covers them too
            if "sha" not in old:
                old["sha"] = file_sha(old)
        q.insert(0, it)
        save(q)
    if job:
        threading.Thread(target=convert, args=(it["id"], job), daemon=True).start()


PAGES = re.compile(r"^\s*\d+(\s*-\s*\d+)?(\s*,\s*\d+(\s*-\s*\d+)?)*\s*$")


class H(BaseHTTPRequestHandler):
    """Routes: / and static files, /api/state, /api/upload (PUT), /api/print, /api/delete, /api/file/<id>."""
    server_version = "printdammit"

    def log_message(self, fmt, *a):
        """One line per request, no query strings (nothing secret is ever in them anyway)."""
        print(f"{self.address_string()} {self.command} {urlparse(self.path).path} {a[1] if len(a) > 1 else ''}",
              flush=True)

    def send(self, code, body, ctype="application/json", cache="no-store"):
        """Send a complete response; dicts/lists become JSON."""
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in getattr(self, "xh", ()):   # extra headers for this one reply (devices.renew)
            self.send_header(k, v)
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
        if devices.front(self, urlparse(self.path).path, NUC):   # /d/<link>, /api/device/verify, per-device manifest
            return
        if not self.who():
            return
        path = urlparse(self.path).path
        if find.get(self, path, self.who()):   # /find, /api/find, /api/paper/..., folders per person (12-21)
            return
        if editor.get(self, path, self.who()):   # /api/paper/<id>/text (12-21)
            return
        if printer_admin.get(self, path, self.who()):   # /api/printer/fw, Jason only (12-21)
            return
        if bridge.get(self, path, self.who()):   # /api/ask/<id> (12-21)
            return
        if path == "/api/visits" and visits.get(self, path, self.who()):   # follow-ups (12-21)
            return
        if path == "/api/devices" and devices.api(self, path, self.who()):   # Devices card, Jason only (12-21)
            return
        if path == "/api/share/inbox" and shares.get(self, path, self.who(), sys.modules[__name__]):   # 12-21
            return
        if path == "/api/mailq" and mailq.get(self, path, self.who(), sys.modules[__name__]):   # NUC mailer (12-21)
            return
        if path in ("/", "/index.html"):
            devices.renew(self)   # keep this device's 400-day cookie fresh
            return self.static("index.html")
        if path in ("/manifest.webmanifest", "/sw.js", "/icon-192.png", "/icon-512.png", "/favicon.svg",
                    "/apple-touch-icon.png"):
            return self.static(path[1:])
        if path == "/api/state":
            with LOCK:
                q = load()
                if refresh_jobs(q):
                    save(q)
            me = NAMES.get(self.who(), "")   # 12-21 folders: Mom hers, Jason his + Mom's, Zanetta all
            see = {"Mom": {"Mom", "Zanetta"}, "Jason": {"Mom", "Jason", "Zanetta"}, "Zanetta": {"Mom", "Jason", "Zanetta"}}.get(me, {me})
            mine_ids = {r[0] for r in find.db().execute("select ref from shares where kind='item' and to_email=?",
                                                        (self.who(),))} if me else set()
            q = [it for it in q if it.get("by") in see or it["id"] in mine_ids]
            return self.send(200, {"printer": printer(), "queue": q[:60]})
        if path == "/api/skillbank":   # Mom's skills bank: suggested / confirmed / rejected
            return self.send(200, BANK.load())
        if path == "/api/push/key":   # phone notifications: the key the browser subscribes with
            return self.send(200, {"key": PUSH.public_key() if PUSH else ""})
        if path == "/api/outbox":   # Paperless archive (NUC): what is waiting
            rows = []
            for j in sorted(OUTBOX.glob("*.json")) if OUTBOX.is_dir() else []:
                try:
                    rows.append(json.loads(j.read_text()))
                except ValueError:
                    pass
            return self.send(200, rows)
        m = re.fullmatch(r"/api/outbox/([a-f0-9]{16})", path)
        if m:
            f = next(OUTBOX.glob(f"{m[1]}.*[!n]"), None) if OUTBOX.is_dir() else None
            if not f or f.suffix == ".json":
                return self.send(404, {"error": "gone"})
            return self.send(200, f.read_bytes(), "application/octet-stream")
        if path == "/api/memories":   # Hermes sync (PC via NUC): memories newer than ?since=<unix>
            since = int((re.search(r"since=(\d{1,12})", self.path) or [0, "0"])[1])
            rows = []
            try:
                for line in (DATA / "memories.jsonl").read_text().splitlines():
                    r = json.loads(line)
                    if r["at"] > since:
                        rows.append(r)
            except (OSError, ValueError):
                pass
            return self.send(200, rows[-500:])
        if path == "/api/feedback":   # tuning report (NUC cron, as Jason): entries from the last N days
            days = int((re.search(r"days=(\d{1,3})", self.path) or [0, "7"])[1])
            since, rows = time.time() - days * 86400, []
            try:
                for line in (DATA / "feedback.jsonl").read_text().splitlines():
                    r = json.loads(line)
                    if r["at"] >= since:
                        rows.append(r)
            except (OSError, ValueError):
                pass
            return self.send(200, rows)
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
                 ".css": "text/css",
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
        name = re.sub(r"[^\w .()-]", "", unquote(self.headers.get("X-Filename") or "document"))[:80] or "document"
        FILES.mkdir(parents=True, exist_ok=True)
        sha = hashlib.sha256(body).hexdigest()
        same = next((i for i in load() if i.get("sha") == sha), None)
        if same:   # 12-21: the same file again (or shared back) = keep the one copy, say so
            return self.send(200, {**same, "dup": True})
        kind = next((v for k, v in KINDS.items() if body.startswith(k)), None)
        if kind:
            it = new_item(email, name, kind[0], kind[1], n, pages=pdf_pages(body) if kind[0] == "pdf" else None)
            (FILES / f"{it['id']}.{kind[0]}").write_bytes(body)
            add(it)
            to_outbox(it)
            return self.send(200, it)
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in OFFICE:
            return self.send(415, {"error": "Can't print that kind of file yet. Tell Jason what it was."})
        it = new_item(email, name, "pdf", "application/pdf", n, status="converting")
        it["orig"] = f"{it['id']}.orig.{ext}"
        (FILES / it["orig"]).write_bytes(body)
        add(it, ("office", ext))
        self.send(200, it)

    def feedback(self, email):
        """POST /api/feedback {id, good, note?}: 👍 or "fix this" on a formatted page, saved for the tuning report
        (Jason 12-03: tune heavily the first few weeks, lightly after). Appends to DATA/feedback.jsonl."""
        try:
            req = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 8192))) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad json"})
        good = bool(req.get("good"))
        note = re.sub(r"\s+", " ", str(req.get("note") or "")).strip()[:500]
        if not good and not note:
            return self.send(400, {"error": "Say what to fix."})
        with LOCK:
            q = load()
            it = next((x for x in q if x["id"] == str(req.get("id", ""))), None)
            if not it:
                return self.send(404, {"error": "not in the list"})
            it["fb"] = "up" if good else "fix"
            save(q)
            with open(DATA / "feedback.jsonl", "a") as f:
                f.write(json.dumps({"at": int(time.time()), "by": NAMES.get(email, email), "name": it["name"],
                                    "layout": it.get("skill", ""), "good": good, "note": note}) + chr(10))
        self.send(200, {"ok": True})

    def nicer(self, email):
        """POST /api/nicer {id, kind?}: a skill-formatted copy of an item as a NEW item (original untouched)."""
        try:
            req = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 4096))) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad json"})
        it = next((x for x in load() if x["id"] == str(req.get("id", ""))), None)
        if not it or it["status"] == "converting":
            return self.send(404, {"error": "Not ready yet."})
        kind = str(req.get("kind") or "auto")
        kind = kind if kind in skills.KINDS else "auto"
        action = str(req.get("action") or "nicer")
        action = action if action in skills.ACTIONS else "nicer"
        f = FILES / f"{it['id']}.{it['ext']}"
        if action == "tailor":   # resume (this item) + job posting (another item), both must have readable words
            post = next((x for x in load() if x["id"] == str(req.get("with", ""))), None)
            if not post or post["id"] == it["id"]:
                return self.send(400, {"error": "Pick the job posting too."})
            resume = skills.doc_text(f, it["ext"])
            posting = skills.doc_text(FILES / f"{post['id']}.{post['ext']}", post["ext"])
            if len(resume) < 20 or len(posting) < 20:
                return self.send(422, {"error": "I can't read the words in one of them. Add them as PDF, Word or "
                                                "pasted text."})
            new = new_item(email, ("Resume for: " + post["name"])[:80], "pdf", "application/pdf", 0,
                           status="converting")
            mine = BANK.confirmed()   # skills she confirmed herself (career.py); never unconfirmed ones
            extra = ("\n\nHER CONFIRMED SKILLS (she said these herself):\n" + "\n".join("- " + k for k in mine)
                     if mine else "")
            add(new, ("nicer", {"text": f"RESUME:\n{resume}{extra}\n\nJOB POSTING:\n{posting}"}, "job", "tailor"))
            return self.send(200, new)
        if it["ext"] in ("jpg", "png"):
            if f.stat().st_size > 8 * 1024 * 1024:
                return self.send(413, {"error": "That photo is too big to read (8 MB max)."})
            src = {"image": f.read_bytes(), "mime": it["mime"]}
        else:
            text = skills.doc_text(f, it["ext"])
            if len(text) < 20:
                return self.send(422, {"error": "No readable words in this one (it may be a scan). Share it "
                                                "as a photo instead."})
            src = {"text": text}
        label = skills.ACTIONS[action][0]
        new = new_item(email, f"{label}: {it['name']}"[:80], "pdf", "application/pdf", 0, status="converting")
        add(new, ("nicer", src, kind, action))
        self.send(200, new)

    def text_or_link(self, email):
        """POST /api/text {title?, text?, url?}: shared text becomes a bordered page; a lone link is printed as
        the web page (public addresses only)."""
        try:
            req = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 200_000))) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad json"})
        title = str(req.get("title") or "").strip()[:120]
        text = str(req.get("text") or "").strip()[:150_000]
        url = str(req.get("url") or "").strip()
        if not url and re.fullmatch(r"https?://\S+", text):   # Android often puts the link in "text"
            url, text = text, ""
        if url and not text:
            if not public_url(url):
                return self.send(400, {"error": "That link can't be opened from the printer."})
            it = new_item(email, title or urlparse(url).hostname, "pdf", "application/pdf", 0, status="converting")
            add(it, ("url", url))
            return self.send(200, it)
        if url:
            text += "\n\n" + url
        if not text:
            return self.send(400, {"error": "Nothing to print."})
        title = title or text.splitlines()[0][:60]
        it = new_item(email, re.sub(r"[^\w .()-]", "", title)[:80] or "note", "pdf", "application/pdf",
                      len(text), status="converting")
        kind = str(req.get("kind") or "auto")
        add(it, ("skill", text, title, kind if kind in skills.KINDS else "auto"))
        self.send(200, it)

    def do_POST(self):
        """Print or delete one queued item. JSON body {id, range?, copies?}."""
        if bridge.handle_bridge(self, urlparse(self.path).path):   # PC bridge: own address+token check, no front door
            return
        email = self.who()
        if not email:
            return
        path = urlparse(self.path).path
        if path == "/share":   # share sheet before the service worker is active: nothing saved, back to the page
            self.send_response(303)
            self.send_header("Location", "/?share=missed")
            self.send_header("Connection", "close")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/api/printer/fw":   # printer update card (12-21): CSRF first, Jason only inside
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 500))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            printer_admin.post(self, path, body if isinstance(body, dict) else {}, email)
            return
        if path == "/api/devices":   # make / switch off a device link (12-21): CSRF first, Jason only inside
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 1000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            devices.api(self, path, email, body if isinstance(body, dict) else {})
            return
        if path in ("/api/share/send", "/api/share/seen", "/api/share/ask", "/api/share/askdone"):   # send to Mom/Jason (12-21): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            shares.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__])
            return
        if path == "/api/mailq/done":   # NUC mailer marks a scan email sent (12-21): CSRF first, Jason only inside
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            mailq.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__])
            return
        if path == "/api/visits":   # appointment follow-ups (12-21): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            visits.post(self, path, body if isinstance(body, dict) else {}, email)
            return
        if path == "/api/ask":   # Ask about my papers (12-21): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            bridge.post(self, path, body if isinstance(body, dict) else {}, email)
            return
        if path.startswith("/api/scan"):   # Scan a paper (12-21): CSRF checked first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            if mailq.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__]):
                return
            if scan.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__]):
                return
            return self.send(404, {"error": "not found"})
        if path.startswith("/api/paper/") and path.endswith("/edit"):   # Fix the words (12-21): CSRF, bigger body
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 400_000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            if editor.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__]):
                return
            return self.send(404, {"error": "not found"})
        if path.startswith(("/api/find/", "/api/paper/")):   # Find my papers writes (12-21): CSRF checked first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 8000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            if find.post(self, path, body if isinstance(body, dict) else {}, PRN, email):
                return
            return self.send(404, {"error": "not found"})
        if path == "/api/text" and self.writable():
            return self.text_or_link(email)
        if path in ("/api/skillbank/add", "/api/skillbank/mark") and self.writable():   # career helper, 12-03
            try:
                req = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 20000))))
            except ValueError:
                return self.send(400, {"error": "bad json"})
            if path == "/api/skillbank/mark":
                ok = BANK.mark(str(req.get("id", "")), str(req.get("status", "")))
                return self.send(200 if ok else 400, {"ok": ok})
            try:
                new = BANK.add_from(str(req.get("text", "")), str(req.get("source") or "Her own words"))
            except Exception as e:  # noqa: BLE001 -- PC off/busy: say so plainly
                print(f"skillbank failed: {type(e).__name__}: {str(e)[:150]}", flush=True)
                return self.send(503, {"error": "Jason's computer is off or busy right now. Try again later."})
            return self.send(200, {"new": new})
        if path in ("/api/push/subscribe", "/api/push/test") and self.writable():   # phone notifications
            if not PUSH:
                return self.send(503, {"error": "Notifications are not set up on the Pi."})
            if path == "/api/push/test":
                n = PUSH.send("Printer alerts are on. You will get a note here when paper or toner runs out.",
                              "/", only=email)
                return self.send(200, {"sent": n})
            try:
                sub = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 4096))))
            except ValueError:
                return self.send(400, {"error": "bad json"})
            ok = PUSH.subscribe(sub, email)
            return self.send(200 if ok else 400, {"ok": ok})
        if path == "/api/outbox/done" and self.writable():   # NUC filed it in Paperless: drop the copy
            try:
                oid = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 512))))["id"]
            except (ValueError, KeyError, TypeError):
                return self.send(400, {"error": "bad json"})
            if not re.fullmatch(r"[a-f0-9]{16}", str(oid)):
                return self.send(400, {"error": "bad id"})
            for f in OUTBOX.glob(f"{oid}.*"):
                f.unlink(missing_ok=True)
            return self.send(200, {"ok": True})
        if path == "/api/feedback" and self.writable():
            return self.feedback(email)
        if path == "/api/nicer" and self.writable():
            return self.nicer(email)
        if path not in ("/api/print", "/api/delete") or not self.writable():
            return self.send(400, {"error": "bad request"})
        try:
            req = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 4096))) or b"{}")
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
                if it.get("orig"):
                    (FILES / it["orig"]).unlink(missing_ok=True)
                return self.send(200, {"ok": True})
            if it["status"] == "converting":
                return self.send(409, {"error": "Still turning it into a PDF. Give it a few seconds."})
            rng = str(req.get("range") or "").strip()
            if rng and not PAGES.match(rng):
                return self.send(400, {"error": "Pages look like 1-3, 5"})
            try:
                copies = max(1, min(20, int(req.get("copies") or 1)))
            except (TypeError, ValueError):
                return self.send(400, {"error": "Copies must be a number"})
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
    if _pushmod:
        PUSH = _pushmod.Push(DATA, LOCK)
        PUSH.watch(printer)
    print(f"Print Dammit on :{port}, printer {PRN}, trusted peer {NUC}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
