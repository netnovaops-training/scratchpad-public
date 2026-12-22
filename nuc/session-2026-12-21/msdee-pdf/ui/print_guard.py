"""Print guard (GUARD-12-21). The ONLY place in Print Dammit that calls `lp`.

Why: 12-21 17:47 a 1.1 MB JPEG went to `lp` raw; the Brother (accepts only urf / pwg-raster / octet-stream) printed
hundreds of pages of garbage while nobody was home. Jason: "1 page will print one page", "no more autoprint",
"no more than 20 max at a time ... notice that 20 will be printed at a hard stop", ask above 5.

order(...) does, in this order:
  1. the file must be a real PDF (pikepdf opens it, page count known); a JPEG photo becomes a 1-page Letter PDF first;
     anything else is refused;
  2. builds the exact PDF to print: each page repeated by its own count, in place (page 1 x3 = 1,1,1,2); the
     whole-paper copies are collated sets;
  3. sheets = pages in that PDF x sets. Over 20: refused. Over 5: a 409 with a one-use token (2 min) the screen must
     send back after "Yes, print N pages";
  4. the same order again within 20 s = "Already sent" (no second job);
  5. reads the printer's own page counter, submits with lp, logs to /data/prints.jsonl;
  6. a watcher thread follows the job: pages seen > expected + 2, a CUPS filter failure, or still busy after 10 min
     -> cancel the job + alert Jason (push, and /data/guard-alerts.jsonl for the mail sender).
Page counter: the Brother's /general/information.html "Page Counter" (IPP reports no page counts: probed 12-21).
"""
import hashlib
import hmac
import json
import re
import secrets
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

ASK_ABOVE, MAX_SHEETS, MAX_COPIES = 5, 20, 20
SLACK, BUSY_MAX, SAME_WINDOW = 2, 600, 20
_lock = threading.Lock()
_recent = {}        # order_id -> (time, result)
_used = set()       # confirm tokens already spent
_last_alert = [0.0]


class Refused(Exception):
    """A print that must not happen; .code is the HTTP status, str() the words she sees."""
    def __init__(self, code, msg, **extra):
        super().__init__(msg)
        self.code, self.extra = code, extra


def _app():
    import sys
    return sys.modules["__main__"]


def _key():
    p = _app().DATA / ".guard_key"
    if not p.is_file():
        p.write_bytes(secrets.token_bytes(32))
        p.chmod(0o600)
    return p.read_bytes()


def _log(rec):
    with open(_app().DATA / "prints.jsonl", "a") as f:
        f.write(json.dumps({**rec, "t": int(time.time())}) + "\n")


def counter():
    """The printer's lifetime page counter, or None if it can't be read."""
    try:
        import printer_admin
        with urllib.request.urlopen(printer_admin.printer_base() + "/general/information.html", timeout=6) as r:
            t = re.sub(r"<[^>]*>", "|", r.read().decode("utf-8", "replace")).replace("&#32;", " ")
        m = re.search(r"Page Counter\|+\s*(\d+)", t)
        return int(m[1]) if m else None
    except Exception:   # noqa: BLE001 -- unreadable counter: the 10-min limit still guards
        return None


def _jpeg_size(b):
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        m, ln = b[i + 1], int.from_bytes(b[i + 2:i + 4], "big")
        if m in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big"), b[i + 9]
        i += 2 + ln
    return None


def photo_pdf(img, out):
    """A JPEG as one Letter page, fit inside 0.25 in margins, centred. Returns out."""
    import pikepdf
    b = Path(img).read_bytes()
    size = _jpeg_size(b)
    if not size:
        raise Refused(415, "That photo can't be read.")
    w, h, comps = size
    pdf = pikepdf.new()
    pdf.add_blank_page(page_size=(612, 792))
    page = pdf.pages[0]
    wide = w > h   # a wide photo is turned a quarter so it fills the page
    pw, ph = (792, 612) if wide else (612, 792)
    s = min((pw - 36) / w, (ph - 36) / h)
    dw, dh = w * s, h * s
    x, y = (pw - dw) / 2, (ph - dh) / 2
    im = pikepdf.Stream(pdf, b, Type=pikepdf.Name.XObject, Subtype=pikepdf.Name.Image, Width=w, Height=h,
                        ColorSpace=pikepdf.Name.DeviceGray if comps == 1 else pikepdf.Name.DeviceRGB,
                        BitsPerComponent=8, Filter=pikepdf.Name.DCTDecode)
    page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=im))
    turn = "0 1 -1 0 612 0 cm " if wide else ""   # (u,v) -> (612-v, u): a 792x612 frame on the 612x792 page
    page.Contents = pikepdf.Stream(pdf, f"q {turn}{dw:.2f} 0 0 {dh:.2f} {x:.2f} {y:.2f} cm /Im0 Do Q".encode())
    pdf.save(out)
    return Path(out)


def pdf_pages(path):
    import pikepdf
    try:
        with pikepdf.open(path) as p:
            return len(p.pages)
    except Exception:   # noqa: BLE001
        raise Refused(422, "That file is broken, so it can't print safely.")


def counts_of(n, rng="", per_page=None):
    """{page: copies} for pages 1..n from a per-page dict (wins) or a range string ("" = every page once)."""
    if per_page:
        out = {}
        for k, v in per_page.items():
            try:
                k, v = int(k), int(v)
            except (TypeError, ValueError):
                raise Refused(400, "Page counts must be numbers.")
            if not 1 <= k <= n:
                raise Refused(422, f"This paper has {n} page{'s' if n != 1 else ''}.")
            if not 0 <= v <= MAX_SHEETS:
                raise Refused(422, f"The most at one time is {MAX_SHEETS} sheets. Print in parts.")
            if v:
                out[k] = v
        return out
    rng = (rng or "").replace(" ", "")
    if not rng:
        return {k: 1 for k in range(1, n + 1)}
    if not re.fullmatch(r"\d+(-\d+)?(,\d+(-\d+)?)*", rng):
        raise Refused(400, "Pages look like 1-3, 5")
    out = {}
    for part in rng.split(","):
        a, _, b = part.partition("-")
        a, b = int(a), int(b or a)
        if a < 1 or b > n or a > b:
            raise Refused(422, f"This paper has {n} page{'s' if n != 1 else ''}.")
        for k in range(a, b + 1):
            out[k] = 1
    return out


def build(src, counts, out):
    """The exact PDF to print: page k repeated counts[k] times, pages in order. Returns its page count."""
    import pikepdf
    with pikepdf.open(src) as p:
        new = pikepdf.new()
        for k in sorted(counts):
            for _ in range(counts[k]):
                new.pages.append(p.pages[k - 1])
        new.save(out)
        return len(new.pages)


def _token(oid, sheets, exp):
    return f"{exp}.{hmac.new(_key(), f'{oid}|{sheets}|{exp}'.encode(), hashlib.sha256).hexdigest()[:32]}"


def _token_ok(tok, oid, sheets):
    try:
        exp = int(str(tok).split(".")[0])
    except ValueError:
        return False
    return exp >= time.time() and tok not in _used and hmac.compare_digest(str(tok), _token(oid, sheets, exp))


def order(who, src, name, rng="", per_page=None, copies=1, confirm="", ref=""):
    """Check, build and send one print. Returns a dict for the screen; raises Refused (code, words, extra)."""
    app = _app()
    src = Path(src)
    try:
        copies = int(copies or 1)
    except (TypeError, ValueError):
        raise Refused(400, "Copies must be a number.")
    if not 1 <= copies <= MAX_COPIES:
        raise Refused(422, f"The most at one time is {MAX_SHEETS} sheets. Print in parts.")
    work = app.DATA / "print-tmp"
    work.mkdir(parents=True, exist_ok=True)
    try:
        head = src.open("rb").read(8)
    except OSError:
        raise Refused(404, "That file is gone.")
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    if head.startswith(b"\xff\xd8\xff"):
        src = photo_pdf(src, work / f"photo-{sha[:16]}.pdf")
    elif not head.startswith(b"%PDF-"):
        raise Refused(415, "That kind of file can't go to the printer. Make it a page first (Make it nicer).")
    n = pdf_pages(src)
    counts = counts_of(n, rng, per_page)
    pages = sum(counts.values())
    if not pages:
        raise Refused(422, "Pick at least one page to print.")
    sheets = pages * copies
    if sheets > MAX_SHEETS:
        raise Refused(422, f"That would be {sheets} sheets. The most at one time is {MAX_SHEETS} sheets. Print in parts.",
                      sheets=sheets, limit=MAX_SHEETS)
    plan = json.dumps(sorted(counts.items()))
    oid = hashlib.sha256(f"{sha}|{plan}|{copies}|{who}".encode()).hexdigest()[:16]
    with _lock:
        hit = _recent.get(oid)
        if hit and time.time() - hit[0] < SAME_WINDOW:
            return {**hit[1], "already_sent": True}
        if sheets > ASK_ABOVE:
            if not confirm:
                raise Refused(409, f"This will print {sheets} pages. Print them?", need_confirm=True, sheets=sheets,
                              token=_token(oid, sheets, int(time.time()) + 120))
            if not _token_ok(confirm, oid, sheets):
                raise Refused(409, f"This will print {sheets} pages. Print them?", need_confirm=True, sheets=sheets,
                              token=_token(oid, sheets, int(time.time()) + 120))
            _used.add(confirm)
        out = work / f"print-{oid}.pdf"
        got = build(src, counts, out)
        if got != pages or not out.read_bytes().startswith(b"%PDF-"):
            raise Refused(500, "Something went wrong making the print. Nothing was printed.")
        base = counter()
        _log({"id": oid, "state": "submitting", "who": who, "ref": ref, "name": name[:80], "pages": pages,
              "copies": copies, "sheets": sheets, "base": base})
        cmd = ["lp", "-h", "localhost", "-d", app.PRN, "-n", str(copies), "-t", name[:80]]
        if copies > 1:
            cmd += ["-o", "collate=true"]
        code, txt = app.run(*cmd, str(out), timeout=60)
        job = re.search(r"request id is \S+-(\d+)", txt)
        if code or not job:
            _log({"id": oid, "state": "failed", "why": txt[-200:]})
            raise Refused(502, "The printer didn't take it. Check the alerts above.")
        res = {"ok": True, "job": int(job[1]), "sheets": sheets, "pages": pages, "copies": copies, "order": oid}
        _recent[oid] = (time.time(), res)
        _log({"id": oid, "state": "sent", "job": int(job[1])})
    threading.Thread(target=_watch, args=(oid, int(job[1]), sheets, base, name), daemon=True).start()
    return res


def _job_state(job):
    """(still_busy, bad_reason) from CUPS for one job."""
    try:
        r = subprocess.run(["ipptool", "-tv", f"ipp://localhost/jobs/{job}", "get-job-attributes.test"],
                           capture_output=True, text=True, timeout=15)
        st = re.search(r"job-state \(enum\) = (\S+)", r.stdout)
        why = re.search(r"job-state-reasons \(.*?\) = (.+)", r.stdout)
        st, why = (st[1] if st else ""), (why[1] if why else "")
        bad = "filter-failed" in why or st == "aborted" or st == "stopped"
        return st in ("pending", "pending-held", "processing"), (why if bad else "")
    except Exception:   # noqa: BLE001
        return True, ""


def cancel(job):
    _app().run("cancel", "-h", "localhost", f"{_app().PRN}-{job}", timeout=20)


def _alert(msg):
    with open(_app().DATA / "guard-alerts.jsonl", "a") as f:
        f.write(json.dumps({"t": int(time.time()), "msg": msg}) + "\n")
    if time.time() - _last_alert[0] > 600:
        _last_alert[0] = time.time()
        try:
            push = getattr(_app(), "PUSH", None)
            if push:
                for e in getattr(_app(), "mailq").JASON:   # subscriptions are kept per sign-in email
                    push.send(msg, "/jason", only=e)
        except Exception:   # noqa: BLE001
            pass


def _watch(oid, job, sheets, base, name, t0=None):
    """Follow one job; cancel a runaway. Ends with a done/cancelled/failed line in prints.jsonl."""
    t0, quiet, seen = t0 or time.time(), 0, None
    while True:
        time.sleep(3)
        busy, bad = _job_state(job)
        now = counter()
        if base is not None and now is not None:
            seen = now - base
        if seen is not None and seen > sheets + SLACK:
            cancel(job)
            _log({"id": oid, "state": "cancelled", "job": job, "expected": sheets, "seen": seen})
            _alert(f"Print Dammit stopped a runaway print: '{name[:50]}' passed {seen} pages (expected {sheets}).")
            return
        if bad:
            cancel(job)
            _log({"id": oid, "state": "failed", "job": job, "why": bad, "seen": seen})
            _alert(f"Print Dammit cancelled '{name[:50]}': the print server said {bad[:80]}.")
            return
        if time.time() - t0 > BUSY_MAX:
            cancel(job)
            _log({"id": oid, "state": "cancelled", "job": job, "why": "over 10 min", "seen": seen})
            _alert(f"Print Dammit cancelled '{name[:50]}': still printing after 10 minutes.")
            return
        if not busy:   # CUPS handed it all to the printer; keep counting while the printer finishes
            quiet += 1
            if quiet >= 10 or (seen is not None and seen >= sheets):
                _log({"id": oid, "state": "done", "job": job, "expected": sheets, "seen": seen})
                if seen is not None and seen > sheets + SLACK:
                    _alert(f"'{name[:50]}' printed {seen} pages (expected {sheets}).")
                return


def recent(n=10):
    """Last n orders (latest state each) for Jason's card."""
    p = _app().DATA / "prints.jsonl"
    if not p.is_file():
        return []
    rows = {}
    for line in p.read_text().splitlines()[-400:]:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        rows.setdefault(r["id"], {}).update(r)
    return sorted(rows.values(), key=lambda r: r.get("t", 0), reverse=True)[:n]


def resume():
    """At start-up: re-attach a watcher to every order still 'sent' (an app restart must not leave a job unwatched);
    an order stuck at 'submitting' (crashed between log and lp) is marked failed."""
    for r in recent(50):
        if r.get("state") == "sent" and r.get("job"):
            threading.Thread(target=_watch, args=(r["id"], r["job"], r.get("sheets", 1), r.get("base"), r.get("name", ""), r.get("t")),
                             daemon=True).start()
        elif r.get("state") == "submitting":
            _log({"id": r["id"], "state": "failed", "why": "app restarted before the printer took it"})
