#!/usr/bin/env python3
"""tickets_app.py (was beta_preview.py until 2026-12-08) - serve the ticket app preview at /tickets/beta/ (P2-UI-one-ticket-app-beta, parts 2-3/8, 2026-12-07).

Jason 2026-12-07 opened https://example.com/tickets/beta/ on his phone and got {"error":"not found"}: the preview
only existed as files on the PC. todo_api.py (behind the household sign-in AND its own Jason-only check) now hands
GET /beta/... here. Files come from ~/nuc-homelab/tickets-app/preview, and only these: the FILES list and
img/<digits or GPU name>.jpg (a fixed list, so no other file in that folder or above it can be read). The preview
holds real ticket rows, which is why it is not under web/public (that folder is served to anyone, checked 12-07).
CSP: the preview uses inline style attributes and Google Fonts, so styles allow 'unsafe-inline' and the two Google
font hosts; scripts are 'self' only (no inline script in the preview).

Round 4 (part 3/8, read-only data, 12-07):
  GET /beta/api/ticket/<No.>      case_page.case() + brief (ticket_brief: AI or rules summary + keywords) + speed
                                  (page_snap.snap_for: at open / at close, back-dated) + ai_text (the ticket file)
  GET /beta/api/ticket/<No.>/pdf  the ticket as a PDF (closed_pdf.markdown -> Pi studio), open or closed; cached in
                                  ~/ticket-stats/beta-pdf/<No.>-<hash>.pdf until the ticket file changes
Same owner-only gate as everything under /tickets (Caddy forward_auth + todo_api.allowed()). Unknown number = JSON 404;
a part that cannot be built (no brief, no page, Pi down) is null / a JSON 502, never a crash of the page.
"""
import hashlib
import json
import pathlib
import re
import sys
import threading

H = pathlib.Path.home()
sys.path.insert(0, str(H / "nuc-homelab/bin"))
ROOT = H / "nuc-homelab" / "tickets-app" / "preview"
PREVIEW = H / "afk-wt" / "tickets-app" / "preview"   # 12-09 temporary, see handle_get
FILES = {"index.html": "text/html", "app.js": "text/javascript", "app.css": "text/css", "data.js": "text/javascript",
         "ticket.js": "text/javascript", "graphs.js": "text/javascript"}   # round 3 (12-07): ticket page split out (skyline.png dropped same day)
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; base-uri 'self'; "   # 12-08 r7: was base-uri none, which blocked the /beta <base> (unstyled page)
       "form-action 'none'; frame-ancestors 'none'")
_IMG = re.compile(r"img/(\d{1,4}|g-(?:down|up|work|finish|sky)-\d{1,2})\.jpg")   # + GPU set per colour (12-07 round 1)
PDFDIR = H / "ticket-stats/beta-pdf"
SNAP = H / "ticket-stats/snap"
# Round 5: screenshots. Dir = a ticket number or _pages; file = page_snap's own names only.
_SHOT = re.compile(r"/beta/api/shot/(\d{1,6}|_pages)/((?:before|mid|after|now)-\d{8}-\d{4}|[a-z0-9-]{1,40}-\d{8}-\d{4})\.jpg")
_LOCKS, _LOCKS_GUARD = {}, threading.Lock()
NOT_FOUND = (404, '{"error":"no ticket with that number"}', "application/json")


def _closed_on(t):
    """'YYYY-MM-DD' of the Closed: history line, or None."""
    for h in reversed(t["history"]):
        if h.startswith("Closed:"):
            m = re.search(r"\d{4}-\d{2}-\d{2}", h)
            return m.group(0) if m else None
    return None


def _ticket(tid):
    """(case dict, parsed ticket) or (None, None)."""
    import case_page
    import tickets_lib as tl
    c = case_page.case(tid)
    return (c, tl.read(c["name"])) if c else (None, None)


def ticket_json(tid):
    """The round 4 ticket payload (see module doc)."""
    c, t = _ticket(tid)
    if not c:
        return NOT_FOUND
    out = {"case": c, "brief": None, "speed": None, "page": None, "closed_on": _closed_on(t), "ai_text": t["text"],
           "shots": [], "history": [], "findings": None}
    try:
        import ticket_brief
        out["brief"] = ticket_brief.get(str(tid), t)
        out["draft"] = ticket_brief.draft(t)   # round 6b: the 12-06 local-model ## Brief, shown in the Summary
        import tickets_lib
        out["results"] = tickets_lib.results(t)   # part 5/8: the six badges (real Result lines only)
        if t["closed"]:   # round 8: the Resolved note (fixed / not fixed / affects), None until made
            import ticket_resolved
            out["resolved"] = ticket_resolved.get(str(tid), t)
        out["asks"] = asks_of(tid, t)   # part 6/8: Ask Hermes Q&A
    except Exception as e:  # noqa: BLE001  the page shows the raw issue instead
        out["brief_error"] = type(e).__name__
    try:
        import page_snap
        key = page_snap.page_of(t)[0]
        out["page"] = key
        out["speed"] = page_snap.snap_for(str(tid), key, c.get("created") or None, out["closed_on"])
        out["history"] = page_snap.page_history(key)
        out["shots"] = _shots(tid, key, page_snap)
    except Exception as e:  # noqa: BLE001
        out["speed_error"] = type(e).__name__
    try:
        import sec_findings
        out["findings"] = sec_findings.for_ticket(t, out["brief"], out["page"], c.get("created"), out["closed_on"], case=c)
    except ImportError:
        pass   # collector not installed yet: the page says "no findings matched yet"
    except Exception as e:  # noqa: BLE001
        out["findings_error"] = type(e).__name__
    return 200, json.dumps(out, ensure_ascii=False), "application/json"


def _shots(tid, key, page_snap):
    """Round 5 screenshots: the ticket's own captures, then the page's last 14 daily shots; only files that exist."""
    out = []
    for stage, st, p in page_snap.captures(str(tid)):
        if p.with_suffix(".jpg").exists():
            r = json.loads(p.read_text())
            out.append({"src": f"api/shot/{tid}/{p.stem}.jpg", "date": f"{st[:4]}-{st[4:6]}-{st[6:8]}", "stage": stage,
                        "perf": r.get("perf"), "own": True})
    if key:
        for st, p in page_snap._page_hist(key)[-14:]:
            if p.with_suffix(".jpg").exists():
                out.append({"src": f"api/shot/_pages/{p.stem}.jpg", "date": f"{st[:4]}-{st[4:6]}-{st[6:8]}",
                            "stage": "daily", "perf": json.loads(p.read_text()).get("perf"), "own": False})
    return out


def shot(m):
    """One screenshot by allow-listed name; the resolved file must sit directly in SNAP/<dir>."""
    d, name = m.group(1), m.group(2)
    p = (SNAP / d / f"{name}.jpg")
    try:
        if p.resolve().parent != (SNAP / d).resolve() or not p.is_file():
            return (404, '{"error":"no such screenshot"}', "application/json")
        return (200, p.read_bytes(), "image/jpeg")
    except OSError:
        return (404, '{"error":"no such screenshot"}', "application/json")


def make_pdf(tid, c, t, share=False):
    """12-08: the app-look Letter PDF (print_pdf, Pi Chromium); if that fails, the old Markdown PDF (closed_pdf)."""
    try:
        import print_pdf
        return print_pdf.make(tid, share=share)
    except Exception as e:  # noqa: BLE001  Pi print down: fall back, the PDF still gets made
        sys.stderr.write(f"print_pdf failed for {tid} ({type(e).__name__}); using the Markdown PDF\n")
    import closed_pdf
    import ticket_brief
    b = ticket_brief.get(str(tid), t) or {}
    return closed_pdf.pdf_for(dict(c, _brief=b.get("summary", "")), share=share)


def ticket_pdf(tid):
    """PDF bytes for one ticket (open or closed), built once per ticket-file version; one build at a time per ticket."""
    c, t = _ticket(tid)
    if not c:
        return NOT_FOUND
    import closed_pdf
    import print_pdf
    h = closed_pdf.fingerprint(t) + print_pdf.version()[:6]   # 12-08: + print-maker assets, so a layout change rebuilds
    f = PDFDIR / f"{tid}-{h}.pdf"
    with _LOCKS_GUARD:
        lock = _LOCKS.setdefault(tid, threading.Lock())
    with lock:
        if not f.exists():
            try:
                pdf = make_pdf(tid, c, t)
            except Exception as e:  # noqa: BLE001  Pi down / render failed: say so, the page keeps working
                return 502, json.dumps({"error": "could not make the PDF", "why": type(e).__name__}), "application/json"
            PDFDIR.mkdir(parents=True, exist_ok=True)
            for old in PDFDIR.glob(f"{tid}-*.pdf"):
                old.unlink()
            f.write_bytes(pdf)
    return 200, f.read_bytes(), "application/pdf"


# ------------------------------------------------------------------ part 4/8 (12-08): real writes
_POST = re.compile(r"/beta/api/ticket/(\d{1,6})/(answer|note|ask|rejudge|restore|share|unshare)")   # 12-08: + trophy re-judge, share links
ANSWER_MAX, TITLE_MIN, TITLE_MAX = 1500, 3, 140


def _err(code, msg):
    """A plain-words JSON error (msg is ours, never user input)."""
    return code, json.dumps({"error": msg}), "application/json"


def _answer(tid, body):
    """Answer question q of ticket tid. The page sends the first chars of the question (stem); if the file's question
    q no longer starts with it (questions added/removed since the page loaded) nothing is written (409)."""
    import case_page
    import tickets_lib as tl
    name = case_page.name_for(tid)
    if not name:
        return _err(404, "no ticket with that number")
    q, text, stem = body.get("q"), str(body.get("text") or ""), str(body.get("stem") or "")
    if not isinstance(q, int) or isinstance(q, bool) or q < 0:
        return _err(400, "bad question number")
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return _err(400, "write an answer first")
    if len(text) > ANSWER_MAX:
        return _err(400, f"keep the answer under {ANSWER_MAX} characters")
    qs = tl.read(name)["questions"]
    norm = lambda s: re.sub(r"\s+", " ", str(s or "")).strip()
    if q >= len(qs) or not stem.strip() or not norm(qs[q].get("q")).startswith(norm(stem)[:60]):
        return _err(409, "the questions on this ticket changed; reload it and answer again")
    if not tl.answer(name, q, text):
        return _err(409, "the questions on this ticket changed; reload it and answer again")
    return 200, '{"ok":true}', "application/json"


def asks_of(tid, t):
    """The ticket's Ask Hermes Q&A for the page: [{date, q, answer, at, failed}], oldest first (part 6/8)."""
    import tickets_lib as tl
    try:
        import ticket_ask
        fail = lambda n: ticket_ask.failed(str(tid), n)   # noqa: E731
    except Exception:  # noqa: BLE001
        fail = lambda n: False   # noqa: E731
    return [dict(a, failed=not a["answer"] and fail(n)) for n, a in enumerate(tl.asks(t), 1)]


def _ask(tid, body):
    """Part 6/8 (12-08): Jason asks Hermes about this ticket. Writes the Ask line, then starts the answerer for this
    ticket in its own process (fixed argv, no shell; the number is digits only, from the route) and returns 202 at
    once: the page polls /asks. No rate limit (Jason 12-07: ask freely); one answerer per ticket (its lock)."""
    import subprocess
    import case_page
    import tickets_lib as tl
    name = case_page.name_for(tid)
    if not name:
        return _err(404, "no ticket with that number")
    text = re.sub(r"\s+", " ", str(body.get("text") or "")).strip()
    if not text:
        return _err(400, "write a question first")
    if len(text) > tl.ASK_MAX:
        return _err(400, f"keep the question under {tl.ASK_MAX} characters")
    n = tl.add_ask(name, text)
    home = pathlib.Path.home()
    env = {"HOME": str(home), "PATH": f"{home}/bin:{home}/.local/bin:/usr/bin:/bin", "PROTON_PASS_KEY_PROVIDER": "fs",
           "LANG": "C.UTF-8"}
    subprocess.Popen(["/usr/bin/python3", str(home / "nuc-homelab/bin/ticket_ask.py"), "--one", str(int(tid))],
                     cwd=str(home / "nuc-homelab/bin"), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    return 202, json.dumps({"n": n}), "application/json"


def _badge(tid, body):
    """(ticket name, badge n) from the route number and {"n": 1-6}; or an error tuple."""
    import case_page
    name = case_page.name_for(tid)
    if not name:
        return None, _err(404, "no ticket with that number")
    n = body.get("n")
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 6:
        return None, _err(400, "pick a badge number 1 to 6")
    return (name, n), None


def _rejudge(tid, body):
    """12-08 (Jason: "a # for each trophy so I can try to make the score higher"): keep badge n's AI score as a Prev
    line, clear it, and start the judge for that badge now (about a minute). Measured / typed scores: 409."""
    import subprocess
    import tickets_lib as tl
    got, err = _badge(tid, body)
    if err:
        return err
    try:
        kept = tl.rejudge(*got)
    except tl.TicketError:
        return _err(409, "only AI-judged badges can be re-judged")
    home = pathlib.Path.home()
    env = {"HOME": str(home), "PATH": f"{home}/bin:{home}/.local/bin:/usr/bin:/bin", "PROTON_PASS_KEY_PROVIDER": "fs",
           "LANG": "C.UTF-8"}
    subprocess.Popen(["/usr/bin/python3", str(home / "nuc-homelab/bin/ticket_judge.py"), "--one", str(int(tid)),
                      str(int(got[1]))], cwd=str(home / "nuc-homelab/bin"), env=env, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return 202, json.dumps({"n": got[1], "kept": kept}), "application/json"


def _restore(tid, body):
    """12-08: put badge n's previous AI score back (the replaced one becomes the previous: works both ways)."""
    import tickets_lib as tl
    got, err = _badge(tid, body)
    if err:
        return err
    try:
        return 200, json.dumps({"n": got[1], "score": tl.restore(*got)}), "application/json"
    except tl.TicketError:
        return _err(409, "there is no earlier score to restore")


def _share(tid, body):
    """Part 4/5 (12-08, Jason: "Expiring link"): a frozen 7-day public copy of the PDF without "Your notes" and
    "Asked Hermes" (closed_pdf share mode). The token is in the returned url only; the store keeps its hash."""
    c, t = _ticket(tid)
    if not c:
        return NOT_FOUND
    try:
        pdf = make_pdf(tid, c, t, share=True)
    except Exception as e:  # noqa: BLE001  Pi down / render failed
        return 502, json.dumps({"error": "could not make the PDF", "why": type(e).__name__}), "application/json"
    import share_links
    return 200, json.dumps(share_links.create(tid, pdf)), "application/json"


def _unshare(tid, body):
    """Stop one share link early ({"id": 12 hex chars from /shares}); its file goes to the trash."""
    import share_links
    if share_links.revoke(tid, str(body.get("id") or "")):
        return 200, json.dumps({"stopped": True}), "application/json"
    return _err(404, "no live link with that id on this ticket")


def _note(tid, body):
    """A Jason note (History line), same rules as the case page (case_page.add_note)."""
    import case_page
    code, out = case_page.add_note(tid, body.get("text"), body.get("kind"))
    return code, out, "application/json"


def _new(body):
    """A new open ticket from the page: title, priority P0-P3, category, optional issue text; returns its number."""
    import tickets_lib as tl
    title = re.sub(r"\s+", " ", str(body.get("title") or "")).strip()
    pri, cat = str(body.get("pri") or "P2").upper(), str(body.get("cat") or "OPS").upper()
    if not (TITLE_MIN <= len(title) <= TITLE_MAX):
        return _err(400, f"the title needs {TITLE_MIN} to {TITLE_MAX} characters")
    issue = re.sub(r"\s+", " ", str(body.get("issue") or "")).strip()
    if len(issue) > ANSWER_MAX:
        return _err(400, f"keep 'What is wrong' under {ANSWER_MAX} characters")
    if pri not in ("P0", "P1", "P2", "P3") or cat not in tl.CATS:
        return _err(400, "pick a priority and a category from the lists")
    try:
        name = tl.new(pri, cat, title, issue=issue, area="All / Inbox / Added from the page")
    except tl.TicketError:
        return _err(400, "the ticket could not be created")
    tid = tl.read(name)["fields"].get("ID", "")
    return 200, json.dumps({"id": tid, "name": name}), "application/json"


def handle_post(path, body):
    """JSON POSTs for the beta (todo_api.do_POST has already checked owner, same-origin and parsed body). None = not
    ours. OUTCOME 12-08: see D:/scratchpad/nuc/session-2026-12-08/round7/README.md."""
    if path == "/beta/api/new":
        return _new(body)
    m = _POST.fullmatch(path)
    if not m:
        return None
    return {"answer": _answer, "note": _note, "ask": _ask, "rejudge": _rejudge,
            "restore": _restore, "share": _share, "unshare": _unshare}[m.group(2)](int(m.group(1)), body)


def handle_get(path):
    """GET path as todo_api sees it (prefix /tickets already stripped). -> (code, body, ctype) or None (not ours)."""
    # 12-09 TEMPORARY preview (Jason: preview, then approve; no beta page kept): /preview/ serves the afk branch
    # worktree's files with the live data; /preview/api/* is rewritten to /beta/api/* by todo_api.live_route. Same
    # owner check as every /tickets path (todo_api.allowed). Removed after approval (restore *.bak-preview-20261209).
    if path == "/preview" or path.startswith("/preview/"):
        name = path[len("/preview/"):] if path.startswith("/preview/") else ""
        try:
            if name in ("", "index.html"):
                html = (PREVIEW / "index.html").read_bytes().replace(b"<head>", b'<head><base href="/tickets/preview/">', 1)
                return (200, html.replace(b"<title>", b"<title>PREVIEW: ", 1), "text/html")
            if name in FILES or _IMG.fullmatch(name):
                return (200, (PREVIEW / name).read_bytes(), FILES.get(name, "image/jpeg"))
        except OSError:
            pass
        return (404, '{"error":"not found"}', "application/json")
    s = _SHOT.fullmatch(path)
    if s:
        return shot(s)
    if path.startswith("/beta/api/shot/"):
        return (404, '{"error":"no such screenshot"}', "application/json")
    ma = re.fullmatch(r"/beta/api/ticket/(\d{1,6})/asks", path)
    if ma:   # part 6/8: light poll for Hermes' answers
        c, t = _ticket(int(ma.group(1)))
        return (200, json.dumps(asks_of(int(ma.group(1)), t), ensure_ascii=False), "application/json") if c else NOT_FOUND
    ms = re.fullmatch(r"/beta/api/ticket/(\d{1,6})/shares", path)
    if ms:   # part 4/5: live share links (no tokens: only hashes are stored)
        import share_links
        return 200, json.dumps(share_links.active(int(ms.group(1)))), "application/json"
    m = re.fullmatch(r"/beta/api/ticket/(\d{1,6})(/pdf)?", path)
    if m:
        return ticket_pdf(int(m.group(1))) if m.group(2) else ticket_json(int(m.group(1)))
    if path == "/beta":   # 12-08: Jason opened /tickets/beta (no slash) on his phone: app.css / app.js resolved to
        # /tickets/app.css and the page came up unstyled. A <base> points the relative links into /tickets/beta/.
        try:
            html = (ROOT / "index.html").read_bytes().replace(b"<head>", b'<head><base href="/tickets/beta/">', 1)
        except OSError:
            return (404, '{"error":"not found"}', "application/json")
        return (200, html, "text/html")
    if path == "/beta/":
        name = "index.html"
    elif path.startswith("/beta/"):
        name = path[len("/beta/"):]
    else:
        return None
    if name in FILES:
        p, ctype = ROOT / name, FILES[name]
    elif _IMG.fullmatch(name):
        p, ctype = ROOT / name, "image/jpeg"
    else:
        return (404, '{"error":"not found"}', "application/json")
    try:
        return (200, p.read_bytes(), ctype)
    except OSError:
        return (404, '{"error":"not found"}', "application/json")
