"""notes.py (12-22, P1-UI-print-dammit-scan-to-notes): "Scan to notes". A photo becomes one private .md note with the
links, phone numbers, dates, amounts and addresses pulled out, plus every word on the page.

Kept apart from the print list on purpose: that list is shared (Jason sees Mom's items). A note is only ever looked up
under the signed-in person's own folder: DATA/notes/<who>/<id>/ = note.json, note.md, p1.jpg..., sum.json.
Words, links and QR codes need no AI. The "short version" is written later by the laptop (NUC notes_sum.py drops
sum.json here); it carries a hash of the words it was made from, so an old one never sits on edited text.

  GET  /api/notes[?q=words]              my notes, newest first
  GET  /api/notes/<id>[.md|.pdf|/p1.jpg] one note, its file, its page picture
  POST /api/notes/save {job}             a finished camera scan -> note
  POST /api/notes/edit {id,title,text}   fix the words; the details are found again
  POST /api/notes/again {id}             read the pictures again
  POST /api/notes/delete {id}
"""
import hashlib
import html
import json
import re
import secrets
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse
from zoneinfo import ZoneInfo

DIR = Path("/data/notes")
WHO = {"Mom": "mom", "Jason": "jason", "Zanetta": "casey"}
LOCK = threading.Lock()
MAX_NOTES, MAX_TEXT, STALE = 500, 60000, 900

MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DAY = r"(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s+)?"
CLOCK = r"\d{1,2}(?::\d{2})?\s*[ap]\.?m\b\.?"
PHONE = re.compile(r"(?<![\d-])(?:\+?1[\s.-]?)?\(?[2-9]\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?![\d-])")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
LINK = re.compile(r"\bhttps?://[^\s<>\"'()\[\]]+|\bwww\.[\w-]+(?:\.[\w-]+)+(?:/[^\s<>\"'()\[\]]*)?"
                  r"|(?<![@\w.-])(?:[a-z0-9-]+\.)+(?:gov|com|org|net|edu|us|info|health|io|co|app|dev)\b(?:/[^\s<>\"'()\[\]]*)?", re.I)
DATE = re.compile(rf"\b(?:{DAY}{MON}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?\s+\d{{4}})?|{DAY}\d{{1,2}}/\d{{1,2}}/\d{{2,4}})"
                  rf"(?:,?\s*(?:at|@|from)?\s*{CLOCK}(?:\s*(?:-|–|to)\s*{CLOCK})?)?", re.I)
MONEY = re.compile(r"\$\s?\d[\d,]*(?:\.\d{2})?(?:\s?(?:/|per|an?)\s?(?:hour|hr|month|mo|week|year|yr))?", re.I)
ADDRESS = re.compile(r"\b\d{1,6}\s+(?:[NSEW]\.?\s+)?[A-Z][A-Za-z0-9.' -]{1,40}\s(?:St|Street|Ave|Avenue|Rd|Road|Blvd|Boulevard"
                     r"|Dr|Drive|Ln|Lane|Ct|Court|Way|Pkwy|Parkway|Hwy|Highway|Pl|Place|Cir|Circle|Ter|Terrace)\b\.?"
                     r"(?:,?\s*(?:Suite|Ste|Apt|Unit|#)\s*[\w-]+)?(?:,?\s*[A-Z][a-zA-Z .]+,?\s+[A-Z]{2}\s+\d{5}(?:-\d{4})?)?")


def href(raw):
    """A web address safe to tap (http/https with a real-looking host), or None."""
    u = raw.strip().rstrip(".,;:!?*'\"")
    if not re.match(r"https?://", u, re.I):
        if re.match(r"[a-z][a-z0-9+.-]*:", u, re.I) and not re.match(r"[\w.-]+\.[a-z]{2,}(?::\d+)?(?:/|$)", u, re.I):
            return None   # javascript:, WIFI:, tel: ... are never made into web links
        u = "https://" + u
    try:
        p = urlparse(u)
        host = p.hostname or ""
    except ValueError:
        return None
    ok = re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", host, re.I) and not p.username and not re.search(r"[\s<>\"'\\\x00-\x1f]", u)
    return u[:600] if ok else None


def find_details(text, qr=()):
    """Everything worth tapping, in reading order, once each. qr = decoded QR texts."""
    out = {"links": [], "phones": [], "emails": [], "dates": [], "addresses": [], "money": [], "codes": []}
    have = set()

    def put(kind, key, row):
        if (kind, key) not in have and len(out[kind]) < 40:
            have.add((kind, key))
            out[kind].append(row)
    flat = lambda s: re.sub(r"\s+", " ", s).strip(" .,;")   # noqa: E731
    bare = lambda u: re.sub(r"^https?://(?:www\.)?", "", u, flags=re.I).rstrip("/").lower()   # noqa: E731
    for q in qr:
        u = href(q) if re.match(r"(?:https?://|www\.)", q, re.I) else None
        if u:
            put("links", bare(u), {"text": re.sub(r"^https?://", "", u), "href": u, "qr": True})
        else:
            put("codes", q, flat(q)[:500])
    for m in LINK.finditer(text):
        u = href(m[0])
        if u:
            put("links", bare(u), {"text": re.sub(r"^https?://", "", u, flags=re.I), "href": u, "qr": False})
    for m in PHONE.finditer(text):
        d = re.sub(r"\D", "", m[0])[-10:]
        put("phones", d, {"text": f"({d[:3]}) {d[3:6]}-{d[6:]}", "href": "tel:+1" + d})
    for m in EMAIL.finditer(text):
        e = m[0].strip(".")
        put("emails", e.lower(), {"text": e, "href": "mailto:" + quote(e, safe="@.+_-")})
    for m in DATE.finditer(text):
        put("dates", flat(m[0]).lower(), flat(m[0]))
    for m in ADDRESS.finditer(text):
        a = flat(m[0])
        put("addresses", a.lower(), {"text": a, "href": "https://www.google.com/maps/search/?api=1&query=" + quote(a)})
    for m in MONEY.finditer(text):
        put("money", flat(m[0]).lower(), flat(m[0]))
    return out


def when(at, fmt):
    """Las Vegas time (the container's own clock is UTC)."""
    return datetime.fromtimestamp(at, ZoneInfo("America/Los_Angeles")).strftime(fmt)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def guess_title(text, at):
    """The first line that reads like words, or the date."""
    for line in text.splitlines():
        s = re.sub(r"\s+", " ", line).strip(" .,:;-|_*~=")
        if 4 <= len(s) and len(re.findall(r"[A-Za-z]", s)) >= max(4, 0.6 * len(s.replace(" ", ""))) and not LINK.search(s):
            return s[:70]
    return "Scan " + when(at, "%b %d, %I:%M %p")


def _read(p, empty=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty


def _write(p, s):
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(s, encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(p)


def _short(d, n):
    """The laptop's short version, only if it was made from these exact words."""
    s = _read(d / "sum.json", {})
    if not isinstance(s, dict) or s.get("sha") != sha(n["text"]):
        return []
    return [str(x)[:300] for x in s.get("points") or [] if isinstance(x, str)][:6]


def to_md(n, det, short):
    """The note as a .md file."""
    lab = lambda s: re.sub(r"[\[\]()`<>]", "", s)   # noqa: E731
    out = [f"# {lab(n['title'])}", "", f"- Scanned: {when(n['at'], '%B %d, %Y %I:%M %p')}", f"- Pages: {n['pages']}"]
    if short:
        out += ["", "## Short version", "", "Written by the computer. Check it against the page.", ""] + ["- " + lab(s) for s in short]
    for key, head in (("links", "Links"), ("phones", "Phone numbers"), ("emails", "Email"), ("addresses", "Addresses")):
        if det[key]:
            out += ["", f"## {head}", ""] + [f"- [{lab(x['text'])}](<{x['href']}>)" + (" (from the QR code)" if x.get("qr") else "") for x in det[key]]
    for key, head in (("dates", "Dates and times"), ("money", "Amounts"), ("codes", "Other codes on the page")):
        if det[key]:
            out += ["", f"## {head}", ""] + ["- " + lab(x) for x in det[key]]
    return "\n".join(out + ["", "## Every word on the page", "", n["text"].strip() or "(no words were found)"]) + "\n"


def to_html(n, det, short):
    """The same note for the PDF. Every value is escaped."""
    e = html.escape
    out = [f"<h1>{e(n['title'])}</h1><p class=m>Scanned {e(when(n['at'], '%B %d, %Y'))}</p>"]
    if short:
        out.append("<h2>Short version</h2><p class=m>Written by the computer. Check it against the page.</p><ul>" + "".join(f"<li>{e(s)}</li>" for s in short) + "</ul>")
    for key, head in (("links", "Links"), ("phones", "Phone numbers"), ("emails", "Email"), ("addresses", "Addresses")):
        if det[key]:
            out.append(f"<h2>{head}</h2><ul>" + "".join(f'<li><a href="{e(x["href"])}">{e(x["text"])}</a></li>' for x in det[key]) + "</ul>")
    for key, head in (("dates", "Dates and times"), ("money", "Amounts"), ("codes", "Other codes on the page")):
        if det[key]:
            out.append(f"<h2>{head}</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in det[key]) + "</ul>")
    return ("<!doctype html><html lang=en><meta charset=utf-8><title>Note</title><style>body{font:12pt/1.45 'Liberation Serif',serif;color:#000}"
            "h1{font-size:20pt;margin:0}h2{font-size:13pt;margin:14px 0 4px;break-after:avoid}ul{margin:0;padding-left:20px}li{overflow-wrap:anywhere}"
            ".m{color:#444;margin:2px 0}pre{white-space:pre-wrap;font:11pt/1.4 'Liberation Serif',serif;overflow-wrap:anywhere}a{color:#000}</style><body>"
            + "".join(out) + f"<h2>Every word on the page</h2><pre>{e(n['text'])}</pre></body></html>")


def read_codes(img):
    """QR and bar codes in one picture. Missing library or a bad picture = none, never an error."""
    try:
        from PIL import Image
        from pyzbar import pyzbar
        im = Image.open(img)
        im.draft("L", (2400, 2400))
        im = im.convert("L")
        im.thumbnail((2400, 2400))
        return [c.data.decode("utf-8", "replace").strip()[:1000] for c in pyzbar.decode(im, symbols=[pyzbar.ZBarSymbol.QRCODE]) if c.data.strip()][:10]
    except Exception as x:   # noqa: BLE001
        print("notes codes failed", type(x).__name__, str(x)[:120], flush=True)
        return []


def save_note(d, n):
    _write(d / "note.json", json.dumps(n, ensure_ascii=False))
    _write(d / "note.md", to_md(n, find_details(n["text"], n["qr"]), _short(d, n)))


def _finish(d, pages, job=None):
    """Background: wait for the words, read the codes, write the note, then drop the camera job and its copies."""
    end = time.time() + 600
    while any(not p.get("done") for p in pages) and time.time() < end:
        time.sleep(0.5)
    text = "\n\n".join((p.get("text") or "").strip() for p in pages).strip()[:MAX_TEXT]
    text = re.sub(r"\n{3,}", "\n\n", text.replace("\x0c", ""))
    qr = list(dict.fromkeys(c for f in sorted(d.glob("p*.jpg")) + sorted(d.glob("p*.png")) for c in read_codes(f)))
    with LOCK:
        n = _read(d / "note.json")
        if not n:   # deleted while it was being read
            return
        n.update(text=text, qr=qr, state="done" if text or qr else "failed")
        n["title"] = n["title"] if n.get("named") else guess_title(text, n["at"])
        save_note(d, n)
    if job:
        import camread
        with camread.LOCK:
            camread.JOBS.pop(job["id"], None)
        shutil.rmtree(camread._dir(job["id"]), ignore_errors=True)


def _again(d):
    """Read the saved pictures again (after a restart in the middle, or a bad read)."""
    import camread
    pages = [{"img": f} for f in sorted(d.glob("p*.jpg")) + sorted(d.glob("p*.png"))]
    for p in pages:
        camread._ocr(None, p)
        for x in (".txt", ".pdf"):
            p["img"].with_suffix(x).unlink(missing_ok=True)
    _finish(d, pages)


def _me(h, email):
    return WHO.get(h_names().get(email or "", ""))


def h_names():
    import sys
    return sys.modules["__main__"].NAMES


def _one(me, nid):
    """One of MY notes: (folder, note) or (None, None). The only lookup there is."""
    d = DIR / me / nid
    n = _read(d / "note.json") if re.fullmatch(r"[0-9a-f]{16}", nid) else None
    return (d, n) if n else (None, None)


def _state(n):
    return "failed" if n["state"] == "reading" and time.time() - n.get("started", n["at"]) > STALE else n["state"]


def _full(d, n):
    return {"id": n["id"], "at": n["at"], "title": n["title"], "state": _state(n), "pages": n["pages"], "text": n["text"],
            "pics": sorted(f.name for f in d.glob("p*.*") if f.suffix in (".jpg", ".png")),
            "short": _short(d, n), **find_details(n["text"], n["qr"])}


def get(h, path, email):
    """GET routes; True if handled."""
    if path != "/api/notes" and not path.startswith("/api/notes/"):
        return False
    me = _me(h, email)
    if not me:
        h.send(403, {"error": "no"})
        return True
    if path == "/api/notes":
        q = (parse_qs(urlparse(h.path).query).get("q") or [""])[0].lower().split()[:8]
        rows = []
        for f in (DIR / me).glob("*/note.json") if (DIR / me).is_dir() else []:
            n = _read(f)
            if not n:
                continue
            hay = " ".join([n["title"], n["text"], *n["qr"]]).lower()
            if all(w in hay for w in q):
                det = find_details(n["text"], n["qr"])
                rows.append({"id": n["id"], "at": n["at"], "title": n["title"], "state": _state(n),
                             "has": {k: len(det[k]) for k in ("links", "phones", "dates")}})
        rows.sort(key=lambda r: -r["at"])
        h.send(200, {"notes": rows[:100], "total": len(rows)})
        return True
    m = re.fullmatch(r"/api/notes/([0-9a-f]{16})(\.md|\.pdf|/p\d{1,2}\.(?:jpg|png))?", path)
    d, n = _one(me, m[1]) if m else (None, None)
    if not n:
        h.send(404, {"error": "That note is gone."})
        return True
    kind = m[2] or ""
    if not kind:
        h.send(200, _full(d, n))
    elif kind.startswith("/p"):
        f = d / kind[1:]
        h.send(200, f.read_bytes(), "image/png" if f.suffix == ".png" else "image/jpeg") if f.is_file() else h.send(404, {"error": "no page"})
    else:
        det, short = find_details(n["text"], n["qr"]), _short(d, n)
        name = re.sub(r"[^A-Za-z0-9]+", "-", n["title"]).strip("-")[:50] or "note"
        if kind == ".md":
            s = to_md(n, det, short)
            _write(d / "note.md", s)   # picks up a short version that arrived later
            body, ct = s.encode(), "text/markdown; charset=utf-8"
        else:
            import sys
            app = sys.modules["__main__"]
            try:
                body, ct = app.gotenberg("/forms/chromium/convert/html", [("index.html", to_html(n, det, short).encode())], app.LETTER), "application/pdf"
            except Exception as x:   # noqa: BLE001
                print("notes pdf failed", repr(x)[:150], flush=True)
                h.send(502, {"error": "Couldn't make the PDF right now. Try again."})
                return True
        h.xh = [*getattr(h, "xh", ()), ("Content-Disposition", f'attachment; filename="{name}{kind}"')]
        h.send(200, body, ct)
    return True


def post(h, path, b, email):
    """POST routes (the caller already checked CSRF and parsed the body)."""
    me, act = _me(h, email), path.rsplit("/", 1)[-1]
    if not me:
        h.send(403, {"error": "no"})
        return
    if act == "save":
        import camread
        job = camread._job(str(b.get("job") or ""), email)
        if not job or not job["pages"]:
            h.send(404, {"error": "That scan is gone. Start a new one."})
            return
        with LOCK:
            if job.get("note"):   # tapped twice
                h.send(200, {"id": job["note"]})
                return
            if len(list((DIR / me).glob("*/note.json"))) >= MAX_NOTES:
                h.send(409, {"error": f"You have {MAX_NOTES} notes. Delete some old ones first."})
                return
            nid, now = secrets.token_hex(8), int(time.time())
            d = DIR / me / nid
            d.mkdir(parents=True, mode=0o700)
            for i, p in enumerate(job["pages"], 1):
                shutil.copyfile(p["img"], d / f"p{i:02d}{p['img'].suffix}")
            _write(d / "note.json", json.dumps({"id": nid, "at": now, "started": now, "title": "Reading your scan…", "named": False,
                                                "state": "reading", "pages": len(job["pages"]), "text": "", "qr": []}))
            job["note"] = nid
        threading.Thread(target=_finish, args=(d, job["pages"], job), daemon=True).start()
        h.send(200, {"id": nid})
        return
    d, n = _one(me, str(b.get("id") or ""))
    if not n:
        h.send(404, {"error": "That note is gone."})
        return
    if act == "delete":
        with LOCK:
            shutil.rmtree(d)
        h.send(200, {"ok": True})
    elif act == "again":
        if _state(n) == "reading":
            h.send(409, {"error": "Still reading it."})
            return
        with LOCK:
            n.update(state="reading", started=int(time.time()))
            _write(d / "note.json", json.dumps(n, ensure_ascii=False))
        threading.Thread(target=_again, args=(d,), daemon=True).start()
        h.send(200, {"ok": True})
    elif act == "edit":
        if _state(n) == "reading":
            h.send(409, {"error": "Still reading it."})
            return
        title, text = " ".join(str(b.get("title") or "").split())[:100], str(b.get("text") or "").replace("\r\n", "\n").strip()[:MAX_TEXT]
        with LOCK:
            n.update(text=text, state="done", title=title or guess_title(text, n["at"]), named=bool(title))
            save_note(d, n)
        h.send(200, _full(d, n))
    else:
        h.send(404, {"error": "not found"})
