"""Scan a paper on Mom's Brother from Print Dammit (12-21, ticket 1413, Part 6b).

How: eSCL, the plain-HTTP scan protocol the Brother speaks on her home network (Wi-Fi -> router -> printer). No
driver, no new port, stdlib only. Pages come back as JPEG and are joined into one PDF here (each JPEG embedded as-is,
DCTDecode, so no re-compression). The PDF then becomes a normal queue item, so Print / Share / Download and the
outbox to Paperless + Hermes all work the same as anything she sends.
Where the scanner is: /papers/printer.json, written by pd_printer_find.py on the host (mDNS doesn't work inside the
container). SCANNER env (e.g. http://192.168.1.7:80/eSCL) overrides.
Routes (writes, CSRF checked by app.py first):
  POST /api/scan       {source: glass|feeder, add_to?: id}  -> scan; add_to appends pages to an open scan
  POST /api/scan/done  {id}                                 -> finish: outbox (Paperless, Hermes, Find)
One scan at a time (lock). Checked 12-21: ScannerCapabilities = jpeg+pdf, Platen+Adf, 100-600 dpi, max 2550x4200.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

LOCK = threading.Lock()
DPI = 200
MAXPAGE = 15 * 1024 * 1024   # one 200-dpi colour page is ~1 MB; anything bigger is not her scanner
ASLEEP = "The printer isn't answering. Is it turned on? Press any button on it to wake it, then try again."
SETTINGS = """<?xml version="1.0" encoding="UTF-8"?>
<scan:ScanSettings xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03" xmlns:pwg="http://www.pwg.org/schemas/2010/12/sm">
<pwg:Version>2.63</pwg:Version><scan:Intent>Document</scan:Intent>
<pwg:ScanRegions><pwg:ScanRegion><pwg:ContentRegionUnits>escl:ThreeHundredthsOfInches</pwg:ContentRegionUnits>
<pwg:XOffset>0</pwg:XOffset><pwg:YOffset>0</pwg:YOffset><pwg:Width>2550</pwg:Width><pwg:Height>3300</pwg:Height>
</pwg:ScanRegion></pwg:ScanRegions>
<pwg:InputSource>{src}</pwg:InputSource><scan:ColorMode>RGB24</scan:ColorMode>
<scan:XResolution>{dpi}</scan:XResolution><scan:YResolution>{dpi}</scan:YResolution>
<pwg:DocumentFormat>image/jpeg</pwg:DocumentFormat><scan:DocumentFormatExt>image/jpeg</scan:DocumentFormatExt>
</scan:ScanSettings>"""


def base():
    """eSCL base URL from env or the host finder's printer.json; '' if unknown."""
    if os.environ.get("SCANNER"):
        return os.environ["SCANNER"].rstrip("/")
    try:
        return json.loads(Path("/papers/printer.json").read_text()).get("escl", "").rstrip("/")
    except (OSError, ValueError):
        return ""


def http(method, url, data=None, timeout=20):
    """(status, headers, body); network errors come back as status 0."""
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "text/xml"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers, r.read(MAXPAGE + 1)
    except urllib.error.HTTPError as e:
        return e.code, e.headers, b""
    except (OSError, ValueError):
        return 0, {}, b""


def scan_pages(src):
    """Run one eSCL job; returns (list of JPEG bytes, error text for Mom or '')."""
    b = base()
    if not b:
        return [], ASLEEP
    st, _, body = http("GET", b + "/ScannerStatus", timeout=8)
    if st == 0:
        return [], ASLEEP
    if src == "Feeder" and b"ScannerAdfEmpty" in body:
        return [], "The feeder on top is empty. Put the papers in face up, then tap Scan again."
    st, hd = 0, {}
    for _ in range(3):   # 503 = scanner busy waking up; give it a moment
        st, hd, _ = http("POST", b + "/ScanJobs", SETTINGS.format(src=src, dpi=DPI).encode())
        if st != 503:
            break
        time.sleep(3)
    loc = (hd.get("Location") or "") if st == 201 else ""
    if not loc:
        return [], ASLEEP if st == 0 else "The scanner said no. Check the paper is in, then try again."
    root = re.match(r"https?://[^/]+", b)
    if root and loc.startswith("/"):
        loc = root[0] + loc
    if not root or not loc.startswith(root[0] + "/"):   # review fix 12-21: never follow a job URL off the scanner
        return [], "The scanner gave a strange answer. Tell Jason."
    pages = []
    for _ in range(50 if src == "Feeder" else 1):
        st, _, img = http("GET", loc.rstrip("/") + "/NextDocument", timeout=120)
        if st != 200 or not img.startswith(b"\xff\xd8") or len(img) > MAXPAGE:
            break
        pages.append(img)
    if not pages:
        return [], "Nothing came through. Check the paper is in, then try again."
    return pages, ""


def jpeg_size(b):
    """(width, height, components) from a JPEG's SOF marker."""
    i = 2
    while i < len(b) - 9:
        if b[i] != 0xFF:
            i += 1
            continue
        m, ln = b[i + 1], int.from_bytes(b[i + 2:i + 4], "big")
        if m in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big"), b[i + 9]
        i += 2 + ln
    raise ValueError("not a JPEG")


def make_pdf(jpegs):
    """One PDF page per JPEG, page size from the scan's DPI, image bytes embedded unchanged."""
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    kids = []
    for j in jpegs:
        w, h, comps = jpeg_size(j)
        pw, ph = w * 72 / DPI, h * 72 / DPI
        n = len(objs) + 1   # page obj number; image = n+1, content = n+2
        kids.append(f"{n} 0 R")
        cs = "/DeviceGray" if comps == 1 else "/DeviceRGB"
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw:.2f} {ph:.2f}] "
                    f"/Resources << /XObject << /Im0 {n + 1} 0 R >> >> /Contents {n + 2} 0 R >>".encode())
        objs.append(f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace {cs} "
                    f"/BitsPerComponent 8 /Filter /DCTDecode /Length {len(j)} >>\nstream\n".encode() + j
                    + b"\nendstream")
        c = f"q {pw:.2f} 0 0 {ph:.2f} 0 0 cm /Im0 Do Q".encode()
        objs.append(b"<< /Length %d >>\nstream\n" % len(c) + c + b"\nendstream")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    out, offs = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
    for k, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % k + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return bytes(out)


def post(h, path, body, email, app):
    """Handle the scan routes; True if handled (response sent)."""
    if path not in ("/api/scan", "/api/scan/done"):
        return False
    sid = str(body.get("id") or body.get("add_to") or "")
    if sid and not re.fullmatch(r"[0-9a-f]{16}", sid):
        h.send(400, {"error": "bad id"})
        return True
    pages_dir = app.DATA / "scans"
    if path == "/api/scan/done":
        it = None
        with LOCK, app.LOCK:   # scan LOCK: never finish while a page is being added; app.LOCK: one winner
            q = app.load()
            for i in q:
                if i["id"] == sid and i.get("scan") == "open":
                    i["scan"] = "done"
                    it = dict(i)
            if it:
                app.save(q)
        if not it:
            h.send(404, {"error": "That scan is gone."})
            return True
        app.to_outbox(it)
        h.send(200, {"ok": True})
        return True
    src = "Feeder" if body.get("source") == "feeder" else "Platen"
    if not LOCK.acquire(timeout=1):
        h.send(409, {"error": "Another scan is going. Wait a minute, then try again."})
        return True
    try:
        new, err = scan_pages(src)
        if err:
            h.send(503, {"error": err})
            return True
        d = pages_dir / (sid or "new")
        old = sorted(d.glob("p*.jpg"), key=lambda p: int(p.stem[1:])) if sid else []
        if sid and not old:
            h.send(404, {"error": "That scan is gone. Start a new one."})
            return True
        allp = [p.read_bytes() for p in old] + new
        pdf = make_pdf(allp)
        if sid:
            it = next((i for i in app.load() if i["id"] == sid and i.get("scan") == "open"), None)
            if not it:
                h.send(404, {"error": "That scan is finished. Start a new one."})
                return True
        else:
            it = app.new_item(email, time.strftime("Scan %b %d %I.%M %p"), "pdf", "application/pdf", len(pdf))
            it["scan"] = "open"
            d = pages_dir / it["id"]
        d.mkdir(parents=True, exist_ok=True)
        for k, img in enumerate(new, len(old) + 1):
            (d / f"p{k}.jpg").write_bytes(img)
        app.FILES.mkdir(parents=True, exist_ok=True)
        tmp = app.FILES / f".{it['id']}.pdf.tmp"
        tmp.write_bytes(pdf)
        tmp.replace(app.FILES / f"{it['id']}.pdf")   # readers never see half a PDF
        it.update(pages=len(allp), size=len(pdf))
        if sid:
            with app.LOCK:
                q = app.load()
                for i in q:
                    if i["id"] == sid:
                        i.update(pages=len(allp), size=len(pdf))
                app.save(q)
        else:
            app.add(it)
        h.send(200, it)
        return True
    finally:
        LOCK.release()
