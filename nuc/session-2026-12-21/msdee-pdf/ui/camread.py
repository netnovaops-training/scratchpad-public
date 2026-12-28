"""Camera scan + review before print (CAM-12-21; Jason: "the data fills in the blanks on the go ... review it and edit
it first, then if I like it save and print").

A "job" is one review session, owned by the person who started it (random id, kept 1 day, in memory + DATA/cam/<id>):
  PUT  /api/cam/page?job=<id|new>   one flattened page photo (JPEG/PNG, <= 12 MB, <= 10 pages) -> tesseract OCR on
                                    this Pi (text + searchable PDF), in the background
  POST /api/cam/read {job, kind?}    the AI reads the OCR words + first photo, streamed, into job["raw"]
  POST /api/read {id, action, kind}  same review flow for a paper already in the list ("Make it nicer", Summary...)
  GET  /api/cam/<job>                poll: stage, OCR words, partial AI text, final fields
  GET  /api/cam/<job>/p<n>.jpg       the page photo
  POST /api/cam/preview {d, action}  her edited fields -> the page as HTML (every value escaped by skills.render)
  POST /api/cam/save {job, d, action, print, copies}
                                     -> new PDF in the print list + her papers; camera jobs also keep the scan as a
                                        searchable PDF; prints only when print is true.
Nothing is printed or added to the list before Save. PC off = the OCR words only, she can still edit and save.
"""
import json
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import skills

JOBS, LOCK = {}, threading.Lock()
MAX_IMG, MAX_PAGES, KEEP = 12 * 1024 * 1024, 10, 86400


def _app():
    return sys.modules["__main__"]


def _dir(jid):
    return _app().DATA / "cam" / jid


def _sweep():
    now = time.time()
    with LOCK:
        old = [j for j, v in JOBS.items() if now - v["t"] > KEEP]
        for j in old:
            JOBS.pop(j, None)
    for j in old:
        shutil.rmtree(_dir(j), ignore_errors=True)


def _job(jid, email):
    j = JOBS.get(jid or "")
    return j if j and j["email"] == email else None


def _ocr(job, page):
    """tesseract on one page photo: words + a searchable one-page PDF."""
    base = str(page["img"].with_suffix(""))
    try:
        # one thread: on the Pi 4, OpenMP threads fight (12-21: 132 s with 4 threads, 20 s with 1, same words)
        subprocess.run(["nice", "-n", "5", "tesseract", str(page["img"]), base, "-l", "eng", "--psm", "3",
                        "txt", "pdf"], capture_output=True, timeout=180,
                       env={"OMP_THREAD_LIMIT": "1", "PATH": "/usr/local/bin:/usr/bin:/bin"})
        t = Path(base + ".txt")
        page["text"] = t.read_text(errors="replace").strip() if t.is_file() else ""
        page["pdf"] = Path(base + ".pdf") if Path(base + ".pdf").is_file() else None
    except (OSError, subprocess.SubprocessError) as e:
        print("cam ocr failed", repr(e)[:150], flush=True)
        page["text"] = ""
    page["done"] = True


def _stream(kind, action, text, image, mime, on_part):
    """skills.ask with stream=true: on_part(text so far) as it arrives; returns the parsed dict."""
    if not skills.LLM_KEY:
        raise RuntimeError("no LLM key")
    if image is not None:
        model = "private-vision"
        content = [{"type": "text", "text": f"<document>\nWords read from the photo by OCR (may have mistakes):\n"
                                            f"{text[:12000]}\n</document>"},
                   {"type": "image_url", "image_url": {"url": f"data:{mime};base64,"
                                                              + __import__("base64").b64encode(image).decode()}}]
    else:
        model = "docs" if kind == "flyer" else ("private-long" if len(text) > 12000 else "private")
        content = f"<document>\n{text}\n</document>"
    guide = skills.SKILLS.get(kind) or ("Decide which fits best: " + " | ".join(f"{k}: {v}" for k, v in skills.SKILLS.items()))
    if skills.ACTIONS.get(action, ("", ""))[1]:
        guide += "\nWHAT SHE ASKED FOR (this wins over the guidance above): " + skills.ACTIONS[action][1]
    body = {"model": model, "temperature": 0.1, "max_tokens": 3000, "stream": True,
            "messages": [{"role": "system", "content": skills.SYSTEM + guide}, {"role": "user", "content": content}]}
    req = urllib.request.Request(skills.LLM_BASE + "/chat/completions", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {skills.LLM_KEY}", "Content-Type": "application/json"})
    acc, last = "", 0.0
    with urllib.request.urlopen(req, timeout=240) as r:
        for line in r:
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                break
            try:
                ch = json.loads(data)["choices"][0].get("delta", {}).get("content") or ""
            except (ValueError, KeyError, IndexError):
                continue
            acc += ch
            if time.time() - last > 0.3:
                on_part(acc)
                last = time.time()
    on_part(acc)
    out = re.sub(r"(?s)<think>.*?</think>", "", acc)
    m = re.search(r"(?s)\{.*\}", out)
    if not m:
        raise ValueError("model returned no JSON")
    d = json.loads(re.sub(r",\s*([}\]])", r"\1", m.group(0)))
    if not isinstance(d, dict):
        raise ValueError("model JSON is not an object")
    return d


def _plain(title, text):
    """Fields when the AI can't read it: the OCR words as one section, so she can still edit and save."""
    return {"kind": "other", "title": title, "subtitle": "", "facts": [], "sections": [["Words on the page", text]],
            "table": None, "total": "", "todo": [], "callout": "", "dropped": 0}


def _out(d):
    """Cleaned dict -> JSON-friendly fields for the review sheet."""
    t = d.get("table")
    return {"kind": d["kind"], "title": d["title"], "subtitle": d["subtitle"], "callout": d["callout"],
            "facts": [{"label": k, "value": v} for k, v in d["facts"]],
            "sections": [{"heading": h, "text": x} for h, x in d["sections"]],
            "table": {"columns": t[0], "rows": t[1]} if t else None,
            "total": d["total"], "todo": d["todo"], "dropped": d.get("dropped", 0)}


def _read(job):
    """Background: wait for OCR, then the streamed AI read; always ends in stage done (or error)."""
    t0 = time.time()
    while any(not p.get("done") for p in job["pages"]) and time.time() - t0 < 300:
        time.sleep(0.5)
    if job["pages"]:
        job["source"] = "\n\n".join(p.get("text") or "" for p in job["pages"]).strip()
    title = job.get("title") or ("Scan " + time.strftime("%b %d"))
    job["stage"] = "reading"
    image = job["pages"][0]["img"].read_bytes() if job["pages"] else job.get("image")
    if len(re.findall(r"[A-Za-z]{3,}", job["source"])) >= 40:
        image = None   # 12-21: the photo model made up a Dutch "STRENGERS" page from an English list; real OCR words win
    job["used"] = "words" if image is None else "photo"
    mime = ("image/png" if job["pages"][0]["img"].suffix == ".png" else "image/jpeg") if job["pages"] else job.get("mime", "image/jpeg")
    try:
        if not job["source"] and image is None:
            raise ValueError("nothing to read")
        raw = _stream(job["kind"], job["action"], job["source"], image, mime, lambda s: job.__setitem__("raw", s))
        d = skills.clean(raw, job["source"] if image is None or job["source"] else "", job["kind"])
        job["d"] = _out(d)
        if d.get("dropped"):
            job["msg"] = (f"{d['dropped']} line(s) were left out because their numbers didn't match the words on the "
                          f"page. Add them yourself if they matter.")
    except Exception as e:   # noqa: BLE001 -- PC off / model busy / bad JSON: she still gets the words to edit
        print("cam read failed", type(e).__name__, str(e)[:200], flush=True)
        job["d"] = _out(_plain(title, job["source"] or ""))
        job["msg"] = ("Jason's computer is off or busy, so only the words were read. You can still fix them and save."
                      if job["source"] else "That one couldn't be read right now. Try again later.")
    job["stage"] = "done"


def get(h, path, email):
    """GET routes; True if handled."""
    m = re.fullmatch(r"/api/cam/([a-f0-9]{16})(?:/p(\d{1,2})\.jpg)?", path)
    if not m:
        return False
    if not email:
        return True
    job = _job(m[1], email)
    if not job:
        h.send(404, {"error": "That scan is gone. Start a new one."})
        return True
    if m[2]:
        n = int(m[2])
        if not 1 <= n <= len(job["pages"]):
            h.send(404, {"error": "no page"})
        else:
            im = job["pages"][n - 1]["img"]
            h.send(200, im.read_bytes(), "image/png" if im.suffix == ".png" else "image/jpeg")
        return True
    h.send(200, {"stage": job["stage"], "pages": [{"n": i + 1, "done": bool(p.get("done"))} for i, p in enumerate(job["pages"])],
                 "text": "\n\n".join(p.get("text") or "" for p in job["pages"] if p.get("done")),
                 "raw": job.get("raw", "")[-6000:], "d": job.get("d"), "msg": job.get("msg", ""),
                 "action": job["action"], "camera": bool(job["pages"]), "saved": job.get("saved")})
    return True


def put(h, path, email):
    """PUT /api/cam/page?job=...; True if handled."""
    u = urlparse(h.path)
    if u.path != "/api/cam/page":
        return False
    if not email:
        return True
    if not h.writable():
        h.send(400, {"error": "bad request"})
        return True
    n = int(h.headers.get("Content-Length") or 0)
    if n <= 0 or n > MAX_IMG:
        h.send(413, {"error": "That photo is too big (12 MB max)."})
        return True
    body = h.rfile.read(n)
    if not (body.startswith(b"\xff\xd8\xff") or body.startswith(b"\x89PNG")):
        h.send(415, {"error": "Only camera photos (JPEG or PNG)."})
        return True
    _sweep()
    jid = (parse_qs(u.query).get("job") or [""])[0]
    with LOCK:
        job = _job(jid, email) if jid not in ("", "new") else None
        if jid not in ("", "new") and not job:
            h.send(404, {"error": "That scan is gone. Start a new one."})
            return True
        if not job:
            jid = secrets.token_hex(8)
            job = JOBS[jid] = {"id": jid, "email": email, "t": time.time(), "pages": [], "stage": "ocr",
                               "kind": "auto", "action": "nicer", "source": ""}
        if len(job["pages"]) >= MAX_PAGES:
            h.send(400, {"error": f"{MAX_PAGES} pages at most in one scan."})
            return True
        d = _dir(jid)
        d.mkdir(parents=True, exist_ok=True)
        page = {"img": d / f"p{len(job['pages']) + 1}.{'jpg' if body[:3] == b'\xff\xd8\xff' else 'png'}"}
        page["img"].write_bytes(body)
        job["pages"].append(page)
        job["t"] = time.time()
    threading.Thread(target=_ocr, args=(job, page), daemon=True).start()
    h.send(200, {"job": jid, "page": len(job["pages"])})
    return True


def _body(h, cap=262144):
    try:
        return json.loads(h.rfile.read(max(0, min(int(h.headers.get("Content-Length") or 0), cap))) or b"{}")
    except ValueError:
        return None


def _fields(d):
    """Her edited fields -> a skills.clean dict (no number check: she typed them herself)."""
    if not isinstance(d, dict):
        d = {}
    d = {k: d.get(k) for k in ("kind", "title", "subtitle", "facts", "sections", "table", "total", "todo", "callout")}
    return skills.clean(d, "", str(d.get("kind") or "other"))


def post(h, path, email):
    """POST routes; True if handled."""
    if path not in ("/api/cam/read", "/api/read", "/api/cam/preview", "/api/cam/save"):
        return False
    if not h.writable():
        h.send(400, {"error": "bad request"})
        return True
    req = _body(h)
    if req is None:
        h.send(400, {"error": "bad json"})
        return True
    app = _app()
    action = str(req.get("action") or "nicer")
    action = action if action in skills.ACTIONS else "nicer"
    kind = str(req.get("kind") or "auto")
    kind = kind if kind in skills.KINDS else "auto"
    if path == "/api/cam/preview":
        page = skills.render(_fields(req.get("d")), from_photo=bool(req.get("camera")), action=action)
        h.send(200, page, "text/html; charset=utf-8")
        return True
    if path == "/api/read":   # a paper already in the list: same review sheet instead of a new item at once
        it = next((x for x in app.load() if x["id"] == str(req.get("id", "")) and app.can_see(x, email)), None)
        if not it or it["status"] == "converting":
            h.send(404, {"error": "Not ready yet."})
            return True
        if action == "tailor":
            h.send(400, {"error": "Use Make it for this one."})
            return True
        f = app.FILES / f"{it['id']}.{it['ext']}"
        _sweep()
        jid = secrets.token_hex(8)
        job = {"id": jid, "email": email, "t": time.time(), "pages": [], "stage": "reading", "kind": kind,
               "action": action, "source": "", "title": it["name"], "from": it["id"]}
        page = None
        if it["ext"] in ("jpg", "png"):   # a photo: OCR it here first, like a camera scan (words + searchable PDF)
            if f.stat().st_size > MAX_IMG:
                h.send(413, {"error": "That photo is too big to read (12 MB max)."})
                return True
            d = _dir(jid)
            d.mkdir(parents=True, exist_ok=True)
            page = {"img": d / f"p1.{it['ext']}"}
            shutil.copyfile(f, page["img"])
            job["pages"] = [page]
        else:
            job["source"] = skills.doc_text(f, it["ext"])
            if len(job["source"]) < 20:
                h.send(422, {"error": "No readable words in this one (it may be a scan)."})
                return True
        with LOCK:
            JOBS[jid] = job
        if page:
            threading.Thread(target=_ocr, args=(job, page), daemon=True).start()
        threading.Thread(target=_read, args=(job,), daemon=True).start()
        h.send(200, {"job": jid})
        return True
    job = _job(str(req.get("job", "")), email)
    if not job:
        h.send(404, {"error": "That scan is gone. Start a new one."})
        return True
    if path == "/api/cam/read":
        if job["stage"] in ("ocr",) and job["pages"]:
            job.update(stage="waiting", kind=kind, action=action)
            threading.Thread(target=_read, args=(job,), daemon=True).start()
        h.send(200, {"job": job["id"]})
        return True
    # save
    if job.get("saved"):
        h.send(200, job["saved"])
        return True
    d = _fields(req.get("d"))
    page = skills.render(d, from_photo=bool(job["pages"]), action=action)
    try:
        pdf = app.gotenberg("/forms/chromium/convert/html", [("index.html", page)], app.LETTER)
    except Exception as e:   # noqa: BLE001
        print("cam save failed", repr(e)[:200], flush=True)
        h.send(502, {"error": "Couldn't make the page right now. Try Save again."})
        return True
    app.FILES.mkdir(parents=True, exist_ok=True)
    it = app.new_item(email, d["title"][:80] + ".pdf", "pdf", "application/pdf", len(pdf), pages=app.pdf_pages(pdf))
    it["skill"] = f"{d['kind']}, reviewed"
    (app.FILES / f"{it['id']}.pdf").write_bytes(pdf)
    app.add(it)
    app.to_outbox(it, made=True)
    out = {"id": it["id"]}
    if job["pages"]:   # keep the scan itself, searchable (OCR text layer)
        try:
            import pikepdf
            scan = pikepdf.new()
            for p in job["pages"]:
                if p.get("pdf"):
                    with pikepdf.open(p["pdf"]) as one:
                        scan.pages.extend(one.pages)
            if len(scan.pages):
                sp = _dir(job["id"]) / "scan.pdf"
                scan.save(sp)
                b = sp.read_bytes()
                si = app.new_item(email, f"Scan {time.strftime('%b %d %I.%M %p')} ({d['title'][:40]}).pdf", "pdf",
                                  "application/pdf", len(b), pages=len(scan.pages))
                (app.FILES / f"{si['id']}.pdf").write_bytes(b)
                app.add(si)
                app.to_outbox(si)
                out["scan_id"] = si["id"]
        except Exception as e:   # noqa: BLE001 -- the reviewed page is saved either way
            print("cam scan pdf failed", repr(e)[:200], flush=True)
    if req.get("print"):
        try:
            copies = max(1, min(20, int(req.get("copies") or 1)))
        except (TypeError, ValueError):
            copies = 1
        code, txt = app.run("lp", "-h", "localhost", "-d", app.PRN, "-n", str(copies), "-t", it["name"],
                            str(app.FILES / f"{it['id']}.pdf"), timeout=60)
        jobno = re.search(r"request id is \S+-(\d+)", txt)
        with app.LOCK:
            q = app.load()
            x = next((y for y in q if y["id"] == it["id"]), None)
            if x is not None:
                if code or not jobno:
                    x["status"] = "failed"
                else:
                    x.update(status="printing", job=int(jobno[1]), copies=copies, printed_by=app.NAMES.get(email, email),
                             sent=int(time.time()))
                app.save(q)
        out["printed"] = bool(jobno and not code)
    job["saved"] = out
    h.send(200, out)
    return True
