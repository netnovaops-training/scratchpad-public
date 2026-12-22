"""nsfw_review.py (2026-12-21): private review page for photos/videos the NSFW model flagged.

Ticket P2-API-jellyfin-music-photos-libraries-free-local part 2. Jason 12-21: review page first, then move to the
NAS private share Photos/<year>/ (nsfw_move.py, separate). Scores >= 0.5 shown; >= 0.8 pre-ticked.
Source: D:\\tools\\stag\\tags.db (Falconsai/nsfw_image_detection score per file, 2026-11-26).
Paths moved since then: the WebP/MP4 converters renamed some files, so each row resolves to the file that exists now
(same path, or .webp / .mp4 with the same stem).

Safety: listens on 127.0.0.1 and the PC's Tailscale address 100.64.0.13 only (Jason 12-21: "Tailscale only", so his
phone can review; never the LAN or internet; firewall rule limited to 100.64.0.0/10). Files are served by row number from the candidate list, never
by a path from the request. POST needs an Origin/Referer of this page (blocks other sites posting into it).
Thumbnails are cached on M:\\photo-convert\\nsfw-thumbs (local disk, never the NAS, never a share).
Choices: M:\\photo-convert\\nsfw-review.csv, one row per file, last save wins.
12-21 Jason "I want that per page" + "a way after to move the files between folders": two tabs.
  Review (Library -> Private): "Save + move ticked" saves the page, then runs nsfw_move.py --do --only <page's ticks>.
  In Private (Private -> Library): tick, "Move ticked back" runs nsfw_move.py --back <ticks> --do.
  One move job at a time (background process); its last lines show at the top of both tabs.
Run: M:\\tools\\stag-venv\\Scripts\\python.exe -I nsfw_review.py   then open http://127.0.0.1:8611/
"""
import csv, datetime, html, http.server, os, sqlite3, subprocess, sys, tempfile, threading, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder from sys.path
import nsfw_move, kids_remove
import gallery   # 12-22 photo gallery: /gallery, /gallery/sets, /gallery/bin (gallery.py)

DB = r"D:\tools\stag\tags.db"
WORK = r"M:\photo-convert"
THUMBS = os.path.join(WORK, "nsfw-thumbs")
CHOICES = os.path.join(WORK, "nsfw-review.csv")
PORT, PER_PAGE, LOW, HIGH = int(os.environ.get("REVIEW_PORT", "8611")), 120, 0.5, 0.8
# REVIEW_PORT / REVIEW_LOCAL_ONLY: test copy of the server on 127.0.0.1 only (12-22 gallery tests on scratch files)
HOSTS = ("127.0.0.1",) if os.environ.get("REVIEW_LOCAL_ONLY") else ("127.0.0.1", "100.64.0.13")
# 12-21 security review (DNS rebinding): every request must name one of these in Host, else 403. A rebound domain
# pointing at this PC would carry its own name in Host, so its pages can neither read nor post here.
ALLOWED_HOSTS = {f"{h}:{PORT}" for h in HOSTS + ("localhost", "supernova", "supernova.tail42aedd.ts.net")}
FIELDS = ["time", "sha256", "path", "score", "kind", "nsfw"]
LOCK = threading.Lock()


def resolve(path):
    if os.path.exists(path):
        return path
    stem = os.path.splitext(path)[0]
    for ext in (".webp", ".mp4"):
        if os.path.exists(stem + ext):
            return stem + ext
    return None


def candidates():
    c = sqlite3.connect(DB)
    rows = c.execute("""select t.sha256, max(t.score), f.kind, t.path from tags t join files f using(sha256)
                        where t.model like 'Falconsai%' and t.tag like '%nsfw%' and t.score >= ?
                        group by t.sha256 order by max(t.score) desc""", (LOW,)).fetchall()
    c.close()
    return [dict(sha256=s, score=round(sc, 3), kind=k, path=resolve(p) or p, found=resolve(p) is not None)
            for s, sc, k, p in rows]


def load_choices():
    if not os.path.exists(CHOICES):
        return {}
    with open(CHOICES, encoding="utf-8", newline="") as f:
        return {r["sha256"]: r["nsfw"] == "yes" for r in csv.DictReader(f)}


def save_choices(items, ticked):
    new = not os.path.exists(CHOICES)
    with LOCK, open(CHOICES, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        if new:
            w.writeheader()
        now = datetime.datetime.now().isoformat(timespec="seconds")
        for it in items:
            w.writerow(dict(time=now, sha256=it["sha256"], path=it["path"], score=it["score"], kind=it["kind"],
                            nsfw="yes" if it["sha256"] in ticked else "no"))


def thumb(it):
    os.makedirs(THUMBS, exist_ok=True)
    out = os.path.join(THUMBS, it["sha256"] + ".jpg")
    if os.path.exists(out):
        return out
    if not it["found"]:
        return None
    if it["kind"] == "video":
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", it["path"], "-frames:v", "1",
                        "-vf", "scale=320:-2", out], capture_output=True, timeout=120)
        return out if os.path.exists(out) else None
    try:
        from PIL import Image, ImageOps
        if it["kind"] == "raw":
            import rawpy
            with rawpy.imread(it["path"]) as r:
                im = Image.fromarray(r.postprocess(half_size=True))
        else:
            im = ImageOps.exif_transpose(Image.open(it["path"]))
        im.thumbnail((320, 320)); im.convert("RGB").save(out, "JPEG", quality=80)
        return out
    except Exception:
        return None


KIDS = kids_remove.candidates()     # 12-21: kids bath/potty/NSFW photos are wiped (tab /kids), never moved to Private
_kid = {k["sha256"] for k in KIDS}
ITEMS = candidates()   # kept whole so page/row numbers never shift under an open page; kids rows are labelled and
                       # nsfw_move.py skips them (they are wiped from the /kids tab instead)
for k in KIDS:
    k["found"] = kids_remove.resolve(k["path"]) is not None
    k["path"] = kids_remove.resolve(k["path"]) or k["path"]
JOB = {"proc": None, "log": os.path.join(WORK, "nsfw-move-job.log")}


def job_busy():
    return JOB["proc"] is not None and JOB["proc"].poll() is None


def start_job(args, shas, script="nsfw_move.py"):
    """Run nsfw_move.py with the given sha list in the background; one job at a time."""
    if job_busy() or not shas:
        return
    fd, lst = tempfile.mkstemp(suffix=".txt", dir=WORK)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(shas)))
    me = os.path.join(os.path.dirname(os.path.abspath(__file__)), script)
    log = open(JOB["log"], "w", encoding="utf-8")
    JOB["proc"] = subprocess.Popen([sys.executable, "-I", me] + [a.replace("{list}", lst) for a in args],
                                   stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)


def job_line():
    if not os.path.exists(JOB["log"]):
        return ""
    lines = [l.strip() for l in open(JOB["log"], encoding="utf-8", errors="replace") if l.strip()]
    state = "Moving now (refresh to update)" if job_busy() else "Last move"
    return f'<p class=job>{state}: {html.escape(" / ".join(lines[-2:]))}</p>' if lines else ""


def private_items():
    rows = sorted(nsfw_move.in_private().values(), key=lambda r: r["time"])
    return [dict(sha256=r["sha256"], path=r["dest"], kind="video" if r["dest"].lower().endswith((".mp4", ".mov"))
                 else "image", found=os.path.exists(r["dest"])) for r in rows]

CSS = """body{font:15px system-ui;background:#111;color:#eee;margin:0;padding:16px}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:10px}
label{display:block;background:#1d1d1d;border-radius:8px;padding:6px;cursor:pointer;border:2px solid transparent}
label:has(input:checked){border-color:#e05a7a}img{width:100%;height:170px;object-fit:cover;border-radius:4px;background:#333}
.m{font-size:13px;color:#aaa;display:flex;justify-content:space-between;align-items:center;min-height:44px}
input[type=checkbox]{width:24px;height:24px}button{font-size:16px;padding:12px 20px;border-radius:8px;border:0;
background:#e05a7a;color:#fff;cursor:pointer}nav a{color:#9cf;margin-right:12px}.bar{position:sticky;top:0;
background:#111;padding:8px 0;display:flex;gap:16px;align-items:center;flex-wrap:wrap;z-index:1}
.tabs a{display:inline-block;padding:10px 14px;border-radius:8px;background:#222;color:#eee;text-decoration:none;margin-right:8px}
.tabs a[aria-current]{background:#e05a7a}.job{background:#222;padding:8px;border-radius:6px}button.mv{background:#7a5ae0}
.inp{font-size:12px;color:#7a5ae0}"""


def tabs(cur):
    return (f'<nav class=tabs aria-label=Tabs><a href="/"{" aria-current=page" if cur == "r" else ""}>Review: Library &rarr; Private</a>'
            f'<a href="/private"{" aria-current=page" if cur == "p" else ""}>In Private &rarr; Library</a>'
            f'<a href="/kids"{" aria-current=page" if cur == "k" else ""}>Remove: kids bath/potty</a>'
            f'<a href="/blur"{" aria-current=page" if cur == "b" else ""}>Blurry</a>'
            f'<a href="/gallery"{" aria-current=page" if cur == "g" else ""}>Photo gallery</a></nav>')


BLUR = {"items": [], "at": 0}


def blur_items():
    """Blurry list, reloaded at most once a minute while blur_scan.py is still filling it."""
    import time
    if time.time() - BLUR["at"] > 60:
        gone = kids_remove.removed()
        BLUR["items"] = [b for b in kids_remove.blur_candidates() if b["sha256"] not in gone]
        for b in BLUR["items"]:
            b["found"] = os.path.exists(b["path"])
        BLUR["at"] = time.time()
    return BLUR["items"]


def blur_page(n):
    items = blur_items()
    pages = max(1, -(-len(items) // PER_PAGE))
    n = max(1, min(n, pages))
    cards = []
    for i, it in enumerate(items[(n - 1) * PER_PAGE: n * PER_PAGE], (n - 1) * PER_PAGE):
        name = html.escape(os.path.basename(it["path"]))
        cards.append(f'<label title="{name}"><img loading="lazy" src="/tb/{it["sha256"]}" alt="blurry {name}">'
                     f'<span class="m"><span>sharp {it["sharp"]:.0f}, {it["tags"]} tags</span>'
                     f'<input type="checkbox" name="s" value="{it["sha256"]}" aria-label="Delete: {name}"></span></label>')
    nav = " ".join(f'<a href="/blur?p={k}"{" aria-current=page" if k == n else ""}>{k}</a>' for k in range(1, pages + 1))
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Blurry {n}/{pages}</title><style>{CSS}</style>
<h1>Blurry</h1>{tabs("b")}{job_line()}<p>{len(items)} blurry so far (scan still running; blurriest first). Tick the ones
you can't make out, then delete: every copy goes (library, original, backups).</p>
<form method=post action="/blur"><input type=hidden name=page value="{n}">
<div class=bar><button>Delete ticked forever (this page)</button><nav aria-label=Pages>{nav}</nav></div>
<div class=g>{''.join(cards)}</div><p><button>Delete ticked forever (this page)</button></p></form></html>"""


def kids_page(n):
    gone = kids_remove.removed()
    items = [k for k in KIDS if k["sha256"] not in gone]
    pages = max(1, -(-len(items) // PER_PAGE))
    n = max(1, min(n, pages))
    cards = []
    for it in items[(n - 1) * PER_PAGE: n * PER_PAGE]:
        i = KIDS.index(it)
        name = html.escape(os.path.basename(it["path"]))
        cards.append(f'<label title="{name}"><img loading="lazy" src="/tk/{i}" alt="{it["kind"]} {name}">'
                     f'<span class="m"><span>{it["kind"]}{"" if it["found"] else " (missing)"}</span>'
                     f'<input type="checkbox" name="s" value="{it["sha256"]}" checked aria-label="Wipe: {name}"></span></label>')
    nav = " ".join(f'<a href="/kids?p={k}"{" aria-current=page" if k == n else ""}>{k}</a>' for k in range(1, pages + 1))
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Remove kids photos {n}/{pages}</title><style>{CSS}</style>
<h1>Remove: kids bath / potty</h1>{tabs("k")}{job_line()}<p>{len(items)} left ({len(gone)} wiped). Ticked = wiped
forever (library, original, backups, phone backups). Untick the ones to keep, e.g. the day they were born.</p>
<form method=post action="/kids"><input type=hidden name=page value="{n}">
<div class=bar><button>Delete ticked forever (this page)</button><nav aria-label=Pages>{nav}</nav></div>
<div class=g>{''.join(cards)}</div><p><button>Delete ticked forever (this page)</button></p></form></html>"""


def page(n):
    chosen = load_choices()
    pages = max(1, -(-len(ITEMS) // PER_PAGE))
    n = max(1, min(n, pages))
    part = ITEMS[(n - 1) * PER_PAGE: n * PER_PAGE]
    done = sum(1 for it in ITEMS if it["sha256"] in chosen)
    inpriv = set(nsfw_move.in_private())
    nude = kids_remove.nude()
    cards = []
    for i, it in enumerate(part, (n - 1) * PER_PAGE):
        # 12-21 v2: default tick = NudeNet found exposure (>= 0.45); the old whole-picture score only when not scored
        ns = nude.get(it["sha256"])
        on = chosen.get(it["sha256"], ns >= 0.45 if ns is not None else it["score"] >= HIGH)
        name = html.escape(os.path.basename(it["path"]))
        cards.append(f'<label title="{name}"><img loading="lazy" src="/t/{i}" alt="{it["kind"]} {name}">'
                     f'<span class="m"><span>{it["kind"]} {it["score"]:.2f}{"" if it["found"] else " (missing)"}'
                     f'{" <b class=inp>in Private</b>" if it["sha256"] in inpriv else ""}'
                     f'{" <b class=inp>kids: wipe tab</b>" if it["sha256"] in _kid else ""}</span>'
                     f'<input type="checkbox" name="s" value="{i}" {"checked" if on else ""} '
                     f'aria-label="NSFW: {name}"></span></label>')
    nav = " ".join(f'<a href="/?p={k}"{" aria-current=page" if k == n else ""}>{k}</a>' for k in range(1, pages + 1))
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>NSFW review {n}/{pages}</title><style>{CSS}</style>
<h1>NSFW review</h1>{tabs("r")}{job_line()}<p>Ticked = NSFW = moves to Private (NAS private/Photos/&lt;year&gt;).
Untick safe ones. Pink border = ticked. Reviewed {done} of {len(ITEMS)}.</p>
<form method=post action="/?p={n}"><input type=hidden name=page value="{n}">
<div class=bar><button>Save page {n} of {pages}</button><button class=mv name=act value=move>Save + move ticked to Private</button>
<nav aria-label=Pages>{nav}</nav></div>
<div class=g>{''.join(cards)}</div><p><button>Save page {n} of {pages}</button>
<button class=mv name=act value=move>Save + move ticked to Private</button></p></form></html>"""


def private_page(n):
    items = private_items()
    pages = max(1, -(-len(items) // PER_PAGE))
    n = max(1, min(n, pages))
    cards = []
    for i, it in enumerate(items[(n - 1) * PER_PAGE: n * PER_PAGE], (n - 1) * PER_PAGE):
        name = html.escape(os.path.basename(it["path"]))
        cards.append(f'<label title="{name}"><img loading="lazy" src="/tp/{i}" alt="{it["kind"]} {name}">'
                     f'<span class="m"><span>{it["kind"]}{"" if it["found"] else " (missing)"}</span>'
                     f'<input type="checkbox" name="s" value="{it["sha256"]}" aria-label="Move back: {name}"></span></label>')
    nav = " ".join(f'<a href="/private?p={k}"{" aria-current=page" if k == n else ""}>{k}</a>' for k in range(1, pages + 1))
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>In Private {n}/{pages}</title><style>{CSS}</style>
<h1>In Private</h1>{tabs("p")}{job_line()}<p>{len(items)} files in Private. Tick safe ones, then Move back: each goes back
to its old library folder.</p>
<form method=post action="/back"><input type=hidden name=page value="{n}">
<div class=bar><button class=mv>Move ticked back to Library</button><nav aria-label=Pages>{nav}</nav></div>
<div class=g>{''.join(cards)}</div><p><button class=mv>Move ticked back to Library</button></p></form></html>"""


class H(http.server.BaseHTTPRequestHandler):
    def send(self, code, body, ctype="text/html; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(body if isinstance(body, bytes) else body.encode())

    def host_ok(self):
        return (self.headers.get("Host") or "").lower() in ALLOWED_HOSTS

    def do_GET(self):
        if not self.host_ok():
            return self.send(403, "forbidden", "text/plain")
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/gallery"):
            r = gallery.handle_get(u.path, u.query, CSS, tabs("g"))
            if r is None:
                return self.send(404, "not found", "text/plain")
            code, body, ctype = r
            if ctype == "image/webp" and code == 200 and u.path.startswith("/gallery/t/"):
                # small thumbnails by sha: the phone may keep them a day (12-22 security review: full-size images
                # stay no-store, so a photo deleted for good does not linger in the browser cache at full size)
                self.send_response(200); self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "private, max-age=86400")
                self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Referrer-Policy", "same-origin")
                self.end_headers(); self.wfile.write(body); return
            return self.send(code, body, ctype)
        if u.path.startswith("/t/"):
            try:
                it = ITEMS[int(u.path[3:])]
            except (ValueError, IndexError):
                return self.send(404, "not found", "text/plain")
            p = thumb(it)
            if not p:
                return self.send(404, "no thumbnail", "text/plain")
            return self.send(200, open(p, "rb").read(), "image/jpeg")
        if u.path.startswith("/tp/"):
            try:
                it = private_items()[int(u.path[4:])]
            except (ValueError, IndexError):
                return self.send(404, "not found", "text/plain")
            p = thumb(it)
            if not p:
                return self.send(404, "no thumbnail", "text/plain")
            return self.send(200, open(p, "rb").read(), "image/jpeg")
        if u.path.startswith("/tk/"):
            try:
                it = KIDS[int(u.path[4:])]
            except (ValueError, IndexError):
                return self.send(404, "not found", "text/plain")
            p = thumb(it)
            if not p:
                return self.send(404, "no thumbnail", "text/plain")
            return self.send(200, open(p, "rb").read(), "image/jpeg")
        if u.path.startswith("/tb/"):
            try:
                # by sha256, not row number: the list reloads while the scan runs, so a number could point at
                # a different picture than the card's checkbox (and that picture would be the one deleted)
                it = {b["sha256"]: b for b in blur_items()}[u.path[4:]]
            except KeyError:
                return self.send(404, "not found", "text/plain")
            p = thumb(it)
            if not p:
                return self.send(404, "no thumbnail", "text/plain")
            return self.send(200, open(p, "rb").read(), "image/jpeg")
        if u.path == "/blur":
            q = urllib.parse.parse_qs(u.query)
            return self.send(200, blur_page(int((q.get("p") or ["1"])[0] or 1)))
        if u.path == "/kids":
            q = urllib.parse.parse_qs(u.query)
            return self.send(200, kids_page(int((q.get("p") or ["1"])[0] or 1)))
        if u.path == "/private":
            q = urllib.parse.parse_qs(u.query)
            return self.send(200, private_page(int((q.get("p") or ["1"])[0] or 1)))
        if u.path == "/":
            q = urllib.parse.parse_qs(u.query)
            return self.send(200, page(int((q.get("p") or ["1"])[0] or 1)))
        self.send(404, "not found", "text/plain")

    def do_POST(self):
        src = self.headers.get("Origin") or self.headers.get("Referer") or ""
        # 2026-12-21: phone Save got 403 when the page was opened by a tailnet name (not the raw IP).
        # Same-origin rule instead: the Origin/Referer must be this server's own Host header.
        host = self.headers.get("Host") or ""
        # 12-21 (2nd fix): Brave sent Origin "null" (page had Referrer-Policy no-referrer), still 403. Browsers also
        # send Sec-Fetch-Site, which a page cannot fake: "same-origin" is accepted; else Origin/Referer must match Host.
        same = self.headers.get("Sec-Fetch-Site") == "same-origin"
        if not self.host_ok() or (not same and not (src == f"http://{host}" or src.startswith(f"http://{host}/"))):
            return self.send(403, "forbidden", "text/plain")
        n = int(self.headers.get("Content-Length", "0"))
        if n > 200_000:
            return self.send(413, "too big", "text/plain")
        form = urllib.parse.parse_qs(self.rfile.read(n).decode())
        up = urllib.parse.urlparse(self.path).path
        if up.startswith("/gallery"):
            r = gallery.handle_post(up, form)
            if r is None:
                return self.send(404, "not found", "text/plain")
            if r[0] == "json":
                import json
                return self.send(200, json.dumps(r[1]), "application/json")
            self.send_response(303); self.send_header("Location", r[1]); self.end_headers()
            return
        pg = int((form.get("page") or ["1"])[0])
        if urllib.parse.urlparse(self.path).path == "/blur":
            ok = {b["sha256"] for b in blur_items()}
            start_job(["--delete", "{list}", "--do", "--source", "blur"], {h for h in form.get("s", []) if h in ok},
                      "kids_remove.py")
            BLUR["at"] = 0
            self.send_response(303); self.send_header("Location", f"/blur?p={pg}"); self.end_headers()
            return
        if urllib.parse.urlparse(self.path).path == "/kids":
            start_job(["--delete", "{list}", "--do"], {h for h in form.get("s", []) if h in _kid}, "kids_remove.py")
            self.send_response(303); self.send_header("Location", f"/kids?p={pg}"); self.end_headers()
            return
        if urllib.parse.urlparse(self.path).path == "/back":
            inpriv = nsfw_move.in_private()
            start_job(["--back", "{list}", "--do"], {h for h in form.get("s", []) if h in inpriv})
            self.send_response(303); self.send_header("Location", f"/private?p={pg}"); self.end_headers()
            return
        part = ITEMS[(pg - 1) * PER_PAGE: pg * PER_PAGE]
        ticked = {ITEMS[int(i)]["sha256"] for i in form.get("s", []) if i.isdigit() and int(i) < len(ITEMS)}
        save_choices(part, ticked)
        if (form.get("act") or [""])[0] == "move":
            start_job(["--do", "--only", "{list}"], ticked)
            self.send_response(303); self.send_header("Location", f"/?p={pg}"); self.end_headers()
            return
        nxt = pg + 1 if pg * PER_PAGE < len(ITEMS) else pg
        self.send_response(303); self.send_header("Location", f"/?p={nxt}"); self.end_headers()

    def log_message(self, format, *args):   # no file names in logs
        pass


if __name__ == "__main__":
    print(f"{len(ITEMS)} files, {sum(not i['found'] for i in ITEMS)} not found; " +
          " ".join(f"http://{h}:{PORT}/" for h in HOSTS), flush=True)
    servers = [http.server.ThreadingHTTPServer((h, PORT), H) for h in HOSTS]
    for s in servers[1:]:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    servers[0].serve_forever()
