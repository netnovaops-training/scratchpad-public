"""notes.py (12-22, P1-UI-print-dammit-scan-to-notes): "Scan to notes". A photo becomes one private .md note with the
links, phone numbers, dates, amounts and addresses pulled out, plus every word on the page.

Kept apart from the print list on purpose: that list is shared (Jason sees Mom's items). A note is only ever looked up
under the signed-in person's own folder: DATA/notes/<who>/<id>/ = note.json, note.md, p1.jpg..., sum.json.
Words, links and QR codes need no AI. The "short version" is written later by the laptop (NUC notes_sum.py drops
sum.json here); it carries a hash of the words it was made from, so an old one never sits on edited text.

  GET  /api/notes[?q=words]              my notes, newest first
  GET  /api/notes/<id>[.md|.pdf|/p1.jpg] one note, its file, its page picture
  PUT  /api/notes/file                   a PDF or a photo from the phone or computer (name in X-Filename) -> note
  POST /api/notes/save {job}             a finished camera scan -> note
  POST /api/notes/text {pages,qr}        a page the phone already read: words and where they sat, no picture (12-22) -> note
  PUT  /api/notes/cutout?id&page&line    a small picture of ONE unclear line, for the laptop; deleted once read, or after an hour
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
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse
from zoneinfo import ZoneInfo

DIR = Path("/data/notes")
WHO = {"Mom": "mom", "Jason": "jason", "Zanetta": "casey"}
LOCK = threading.Lock()
MAX_NOTES, MAX_TEXT, STALE = 500, 200000, 900
MAX_FILE, MAX_PDF_PAGES = 40 * 1024 * 1024, 60
ONE = threading.Semaphore(1)   # one PDF is read at a time: four small cores, and printing comes first

MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DAY = r"(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s+)?"
CLOCK = r"\d{1,2}(?::\d{2})?\s*[ap]\.?m\b\.?"
PHONE = re.compile(r"(?<![\d-])(?:\+?1[\s.-]?)?\(?[2-9]\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?![\d-])")
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,6}")
LINK = re.compile(r"\bhttps?://[^\s<>\"'()\[\]]{1,600}|\bwww\.[\w-]{1,63}(?:\.[\w-]{1,63}){1,6}(?:/[^\s<>\"'()\[\]]{0,600})?"
                  r"|(?<![@\w.-])(?:[a-z0-9-]{1,63}\.){1,6}(?:gov|com|org|net|edu|us|info|health|io|co|app|dev)\b(?:/[^\s<>\"'()\[\]]*)?", re.I)
DATE = re.compile(rf"\b(?:{DAY}{MON}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?\s+\d{{4}})?|{DAY}\d{{1,2}}/\d{{1,2}}/\d{{2,4}})"
                  rf"(?:,?\s{{0,3}}(?:(?:at|@|from)\s{{0,3}})?{CLOCK}(?:\s{{0,3}}(?:-|–|to)\s{{0,3}}{CLOCK})?)?", re.I)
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
    text = "\n".join(w for w in (re.sub(r"\S{700,}", " ", l)[:4000] for l in text[:120000].splitlines()))   # a normal page is far below this; a rigged one can not stall the server
    text = re.sub(r"\s*\n\s*", "\n", re.sub(r"[^\S\n]{2,}", " ", text))   # long runs of blanks were the other way to stall the patterns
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
    for line in re.sub(r"(?m)^--- Page \d+ ---$", "", text).splitlines():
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


def doc_md(d, n):
    """The document itself as Markdown: the person's own edit, else the laptop's structured reading of these same words, else the plain words."""
    if not n.get("md"):
        s = _read(d / "doc.json", {})
        if isinstance(s, dict) and s.get("sha") == sha(n["text"]) and isinstance(s.get("md"), str) and s["md"].strip():
            return s["md"][:MAX_TEXT], [str(x)[:40] for x in s.get("differ") or []][:12]
    return n["text"], []


def to_md(n, det, short, doc=None):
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
    return "\n".join(out + ["", "---", "", "## The document", "", re.sub(r"(?m)^(#{1,4}) ", r"\1# ", (doc if doc is not None else n["text"]).strip()) or "(no words were found)"]) + "\n"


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
    if not pixels_ok(img):
        return []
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
    det = find_details(n["text"], n["qr"])
    n["has"] = {k: len(det[k]) for k in ("links", "phones", "dates")}   # counted once, so the list never re-reads every note
    _write(d / "note.json", json.dumps(n, ensure_ascii=False))
    _write(d / "note.md", to_md(n, find_details(n["text"], n["qr"]), _short(d, n), doc_md(d, n)[0]))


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
        if n["state"] == "done":
            (d / "orig.pdf").unlink(missing_ok=True)   # the .md is the copy we keep (Jason 12-22); a PDF is rebuilt from it when asked
        for i, p in enumerate(pages, 1):   # where each line sat, for a PDF laid out like the original
            t = p["img"].with_suffix(".tsv") if p.get("img") else None
            if t and t.is_file() and t.parent != d:
                shutil.copyfile(t, d / f"p{i:02d}.tsv")
    if job:
        import camread
        with camread.LOCK:
            camread.JOBS.pop(job["id"], None)
        shutil.rmtree(camread._dir(job["id"]), ignore_errors=True)


def _run(*a, t=120):
    import resource   # a rigged file can use at most 900 MB and its own time limit, never the whole Pi
    lim = lambda: resource.setrlimit(resource.RLIMIT_AS, (900 << 20, 900 << 20))   # noqa: E731
    return subprocess.run(a, capture_output=True, timeout=t, preexec_fn=lim, env={"OMP_THREAD_LIMIT": "1", "PATH": "/usr/local/bin:/usr/bin:/bin"})


def _pdf(d):
    """Background: words of every page. Real text is taken as it is; a scanned page is turned into a picture and read (OCR). One small picture per page is kept, and the PDF itself."""
    import camread
    f, out = d / "orig.pdf", []
    with ONE:
        try:
            m = re.search(rb"Pages:\s+(\d+)", _run("pdfinfo", str(f)).stdout)
            total = int(m[1]) if m else 0
            for k in range(1, min(total, MAX_PDF_PAGES) + 1):
                with LOCK:   # still working: keeps a long PDF from looking stuck, and stops if the note was deleted
                    n = _read(d / "note.json")
                    if not n:
                        return
                    n.update(started=int(time.time()), done=k - 1, pages=total)
                    _write(d / "note.json", json.dumps(n, ensure_ascii=False))
                t = _run("nice", "-n", "5", "pdftotext", "-q", "-layout", "-f", str(k), "-l", str(k), str(f), "-").stdout.decode("utf-8", "replace").strip("\x0c \n")
                pic = d / f"p{k:02d}"
                scanned = len(re.findall(r"[A-Za-z]{3,}", t)) < 12
                _run("nice", "-n", "5", "pdftoppm", "-q", "-jpeg", "-singlefile", "-f", str(k), "-l", str(k), "-scale-to", "2200" if scanned else "1200", str(f), str(pic))
                pic = pic.with_suffix(".jpg")
                if scanned and pic.is_file():
                    page = {"img": pic}
                    camread._ocr(None, page)
                    t = max(t, page.get("text") or "", key=len)
                    for x in (".txt", ".pdf"):
                        pic.with_suffix(x).unlink(missing_ok=True)
                out.append(f"--- Page {k} ---\n{t}" if total > 1 else t)
        except (OSError, subprocess.SubprocessError) as x:
            print("notes pdf read failed", type(x).__name__, flush=True)
    text = "\n\n".join(out)[:MAX_TEXT]
    if total_words(text) and total > MAX_PDF_PAGES:
        text += f"\n\n(Only the first {MAX_PDF_PAGES} of {total} pages were read.)"
    _finish(d, [{"text": text if total_words(text) else "", "done": True}])


def pixels_ok(f):
    """Size from the picture's header only: nothing over 50 megapixels is ever opened."""
    try:
        from PIL import Image
        with Image.open(f) as im:
            return im.width * im.height <= 50_000_000
    except Exception:   # noqa: BLE001
        return False


def total_words(t):
    return len(re.findall(r"[A-Za-z]{3,}", re.sub(r"--- Page \d+ ---", "", t)))


def put(h, path, email):
    """PUT /api/notes/file; True if handled."""
    if path not in ("/api/notes/file", "/api/notes/cutout"):
        return False
    me = _me(h, email)
    if not me or not h.writable():
        h.send(403, {"error": "blocked"})
        return True
    if path == "/api/notes/cutout":
        _cutout(h, me)
        return True
    n = int(h.headers.get("Content-Length") or 0)
    if n <= 0 or n > MAX_FILE:
        h.send(413, {"error": "That file is too big (40 MB at most)."})
        return True
    body = h.rfile.read(n)
    ext = "pdf" if body[:1024].lstrip().startswith(b"%PDF-") else "jpg" if body.startswith(b"\xff\xd8\xff") else "png" if body.startswith(b"\x89PNG") else ""
    if not ext:
        h.send(415, {"error": "Pick a PDF or a photo (JPG or PNG)."})
        return True
    name = re.sub(r"\.(pdf|jpe?g|png)$", "", re.sub(r"[^\w .()&'-]", " ", unquote(h.headers.get("X-Filename") or "")), flags=re.I)
    name = re.sub(r"[\s_]+", " ", name).strip()[:90]
    with LOCK:
        if len(list((DIR / me).glob("*/note.json"))) >= MAX_NOTES:
            h.send(409, {"error": f"You have {MAX_NOTES} notes. Delete some old ones first."})
            return True
        if sum(_state(x) == "reading" for g in (DIR / me).glob("*/note.json") for x in [_read(g)] if x) >= 12:
            h.send(429, {"error": "12 files are still being read. Wait for a few to finish, then add more."})
            return True
        nid, now = secrets.token_hex(8), int(time.time())
        d = DIR / me / nid
        d.mkdir(parents=True, mode=0o700)
        f = d / ("orig.pdf" if ext == "pdf" else f"p01.{ext}")
        f.write_bytes(body)
        f.chmod(0o600)
        keep = bool(name) and ext == "pdf" and not re.fullmatch(r"(?i)(scan|document|img|image|file|doc|untitled)?[\s\d()-]*", name)
        _write(d / "note.json", json.dumps({"id": nid, "at": now, "started": now, "title": name if keep else "Reading your file…", "named": keep, "state": "reading", "pages": 1, "text": "", "qr": []}))
    threading.Thread(target=_pdf if ext == "pdf" else _again, args=(d,), daemon=True).start()
    h.send(200, {"id": nid})
    return True


def _again(d):
    """Read the saved pictures again (after a restart in the middle, or a bad read)."""
    import camread
    if (d / "orig.pdf").is_file():
        return _pdf(d)
    pages = [{"img": f} for f in sorted(d.glob("p*.jpg")) + sorted(d.glob("p*.png"))]
    with ONE:
        for p in pages:
            if pixels_ok(p["img"]):
                camread._ocr(None, p)
            for x in (".txt", ".pdf"):
                p["img"].with_suffix(x).unlink(missing_ok=True)
            p["done"] = True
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


def _pics(d):
    return sorted(f for f in d.glob("p*.*") if f.suffix in (".jpg", ".png"))


def _can_like(d, n):
    if n.get("phone"):   # text only: laid out from where each line sat, no picture behind it
        return not n.get("md") and any(d.glob("p*.tsv"))
    p = _pics(d)
    return bool(p) and not n.get("md") and all(f.with_suffix(".tsv").is_file() for f in p)


def _clean_pages(P):
    """What the phone sent -> safe page data. Anything odd is dropped; sizes are capped."""
    num = lambda v, hi: max(0, min(hi, int(v))) if isinstance(v, (int, float)) and v == v and abs(v) < 1e9 else 0   # noqa: E731
    word = lambda v, n: re.sub(r"[\x00-\x1f\x7f\u2028\u2029]+", " ", str(v if isinstance(v, str) else ""))[:n].strip()   # noqa: E731
    out = []
    for p in P[:20] if isinstance(P, list) else []:
        if not isinstance(p, dict):
            continue
        L = [{"t": word(q.get("t"), 400), "o": word(q.get("o"), 400), "x": num(q.get("x"), 9999), "y": num(q.get("y"), 9999), "w": num(q.get("w"), 9999), "h": num(q.get("h"), 2000), "ok": q.get("ok") is True}
             for q in (p.get("lines") if isinstance(p.get("lines"), list) else [])[:400] if isinstance(q, dict)]
        md = p.get("md") if isinstance(p.get("md"), str) else ""
        out.append({"w": num(p.get("w"), 9999) or 1, "h": num(p.get("h"), 9999) or 1, "lines": L, "md": re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", md)[:60000]})
    return [p for p in out if any(q["t"] for q in p["lines"])]


def _put_words(d, n, P):
    """Page data -> the note: plain words, the structured .md, and one .tsv a page (where each line sat, for the PDF)."""
    say = lambda q: q["t"] + ("" if q["ok"] else " [unclear]")   # noqa: E731
    n["text"] = "\n\n".join("\n".join(say(q) for q in p["lines"] if q["t"]) for p in P)[:MAX_TEXT]
    n["wait"] = len(list(d.glob("u-*.jpg")))
    head = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
    for i, p in enumerate(P, 1):
        rows = [f"1\t1\t0\t0\t0\t0\t0\t0\t{p['w']}\t{p['h']}\t-1\t"] + [f"5\t1\t{k}\t1\t1\t1\t{q['x']}\t{q['y']}\t{q['w']}\t{q['h']}\t95\t{q['t']}" for k, q in enumerate(p["lines"], 1) if q["t"]]
        _write(d / f"p{i:02d}.tsv", head + "\n".join(rows) + "\n")
    _write(d / "lines.json", json.dumps(P, ensure_ascii=False))
    _write(d / "doc.json", json.dumps({"sha": sha(n["text"]), "md": "\n\n".join(p["md"] for p in P), "differ": []}, ensure_ascii=False))
    if not n.get("named"):
        n["title"] = guess_title(n["text"].replace("[unclear]", ""), n["at"])
    save_note(d, n)


def _second_look(d, n):
    """The laptop's reading of the unclear lines (unclear.json, left by NUC notes_sum.py). Used only when it agrees with one of the phone's own two readings; otherwise the line stays marked. Cut-outs never outlive an hour."""
    if not n.get("wait"):
        return n
    got, left = _read(d / "unclear.json"), sorted(d.glob("u-*.jpg"))
    old = time.time() - n.get("cut", n["at"]) > 3600
    if not isinstance(got, dict) and not old:
        return n
    sq = lambda t: re.sub(r"\s+", "", t)   # noqa: E731
    with LOCK:
        n = _read(d / "note.json") or n
        P = _read(d / "lines.json", [])
        for name, t in (got or {}).items() if isinstance(got, dict) else []:
            m = re.fullmatch(r"u-(\d{1,2})-(\d{1,3})\.jpg", str(name))
            if not m or n.get("md") or int(m[1]) > len(P) or not int(m[1]) or int(m[2]) >= len(P[int(m[1]) - 1]["lines"]):
                continue
            p = P[int(m[1]) - 1]
            q = p["lines"][int(m[2])]
            t = " ".join(str(t).split())[:400]
            if t and not q["ok"] and sq(t) in (sq(q["t"]), sq(q["o"])):
                best = q["t"] if sq(t) == sq(q["t"]) else q["o"]
                p["md"] = p["md"].replace(q["t"].replace("|", "/") + " [unclear]", best.replace("|", "/"), 1).replace(q["t"] + " [unclear]", best, 1)
                q.update(t=best, ok=True)
        for f in left if old else [f for f in left if isinstance(got, dict) and f.name in got]:
            f.unlink(missing_ok=True)
        (d / "unclear.json").unlink(missing_ok=True)
        if n.get("md"):   # the person fixed the words meanwhile: theirs win
            n["wait"] = 0
            save_note(d, n)
        else:
            _put_words(d, n, P)
    return n


def _cutout(h, me):
    """PUT one unclear line's picture (JPEG, 300 KB at most, 12 a note)."""
    q = parse_qs(urlparse(h.path).query)
    get1 = lambda k: (q.get(k) or [""])[0]   # noqa: E731
    d, n = _one(me, get1("id"))
    size = int(h.headers.get("Content-Length") or 0)
    if not n or not n.get("phone") or not re.fullmatch(r"\d{1,2}", get1("page")) or not re.fullmatch(r"\d{1,3}", get1("line")) or not 0 < size <= 300_000:
        h.send(400, {"error": "bad request"})
        return
    b = h.rfile.read(size)
    with LOCK:
        if not b.startswith(b"\xff\xd8\xff") or len(list(d.glob("u-*.jpg"))) >= 12:
            h.send(400, {"error": "bad request"})
            return
        f = d / f"u-{int(get1('page'))}-{int(get1('line'))}.jpg"
        f.write_bytes(b)
        f.chmod(0o600)
        n = _read(d / "note.json")
        n["wait"], n["cut"] = len(list(d.glob("u-*.jpg"))), int(time.time())
        _write(d / "note.json", json.dumps(n, ensure_ascii=False))
    h.send(200, {"ok": True})


def _full(d, n):
    n = _second_look(d, n)
    return {"id": n["id"], "at": n["at"], "title": n["title"], "state": _state(n), "pages": n["pages"], "done": n.get("done", 0), "text": n["text"], "doc": doc_md(d, n)[0], "differ": doc_md(d, n)[1], "like": _can_like(d, n), "wait": n.get("wait", 0),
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
            if n.get("wait"):
                n = _second_look(f.parent, n)
            hay = " ".join([n["title"], n["text"], *n["qr"]]).lower()
            if all(w in hay for w in q):
                rows.append({"id": n["id"], "at": n["at"], "title": n["title"], "state": _state(n),
                             "has": n.get("has") or {"links": 0, "phones": 0, "dates": 0}})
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
            s = to_md(n, det, short, doc_md(d, n)[0])
            _write(d / "note.md", s)   # picks up a short version that arrived later
            body, ct = s.encode(), "text/markdown; charset=utf-8"
        else:
            import sys
            import rebuild
            app = sys.modules["__main__"]
            page = ""
            if (parse_qs(urlparse(h.path).query).get("look") or [""])[0] == "like" and _can_like(d, n):
                try:
                    page = rebuild.like([(None, f) for f in sorted(d.glob("p*.tsv"))] if n.get("phone") else [(f, f.with_suffix(".tsv")) for f in _pics(d)])
                except Exception as x:   # noqa: BLE001 -- an odd picture: the clean one still works
                    print("notes like failed", type(x).__name__, str(x)[:100], flush=True)
            page = page or rebuild.clean(n["title"], doc_md(d, n)[0] or "(no words were found)")
            try:
                body, ct = app.gotenberg("/forms/chromium/convert/html", [("index.html", page.encode())], {"preferCssPageSize": "true", "printBackground": "true", "marginTop": "0", "marginBottom": "0", "marginLeft": "0", "marginRight": "0"}), "application/pdf"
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
    if act == "text":
        P = _clean_pages(b.get("pages"))
        if not P:
            h.send(400, {"error": "No words were found. Scan the page again."})
            return
        with LOCK:
            if len(list((DIR / me).glob("*/note.json"))) >= MAX_NOTES:
                h.send(409, {"error": f"You have {MAX_NOTES} notes. Delete some old ones first."})
                return
            nid, now = secrets.token_hex(8), int(time.time())
            d = DIR / me / nid
            d.mkdir(parents=True, mode=0o700)
            qr = [str(x)[:1000] for x in b.get("qr") if isinstance(x, str)][:10] if isinstance(b.get("qr"), list) else []
            _put_words(d, {"id": nid, "at": now, "started": now, "title": "", "named": False, "state": "done", "pages": len(P), "text": "", "qr": qr, "phone": True}, P)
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
        if n.get("phone"):
            h.send(409, {"error": "This note has no picture. Scan the page again."})
            return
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
            n.update(text=text, md=True, state="done", title=title or guess_title(text, n["at"]), named=bool(title))
            save_note(d, n)
        h.send(200, _full(d, n))
    else:
        h.send(404, {"error": "not found"})
