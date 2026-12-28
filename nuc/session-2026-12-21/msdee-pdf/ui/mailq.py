"""Email a scan to the person who made it (12-21, plan G3: "scan notices ... by optional email").

The Gmail password stays on the NUC (never on Mom's Pi). This Pi only keeps a small queue; the NUC's pd_mailq.py
(cron, every 2 min) reads it as Jason, downloads the PDF, emails it, and marks it sent.
  POST /api/scan/email {id}       (CSRF checked by app.py)  -> queue it for the signed-in person's own address
  GET  /api/mailq                 (Jason only = the NUC)     -> waiting emails
  POST /api/mailq/done {id, to}   (Jason only, CSRF)         -> mark sent
The address is always the signed-in person's own (never typed in), so this cannot mail a paper to a stranger.
"""
import json
import re
import time

JASON = {"user1@example.com", "user3@example.com"}


def _file(app):
    return app.DATA / "mailq.json"


def _load(app):
    try:
        return json.loads(_file(app).read_text())
    except (OSError, ValueError):
        return []


def _save(app, q):
    tmp = _file(app).with_suffix(".tmp")
    sent = [x for x in q if x.get("sent")]   # 12-21: trim only sent ones; unsent always stay
    tmp.write_text(json.dumps(sent[-150:] + [x for x in q if not x.get("sent")]))
    tmp.replace(_file(app))


def post(h, path, body, email, app):
    sid = str(body.get("id") or "")
    if path == "/api/scan/email" and email.endswith(".local"):   # Zanetta: no mailbox on file yet
        h.send(409, {"error": "Jason needs your email address first. Use Save or Send instead."})
        return True
    if path == "/api/scan/email":
        if not re.fullmatch(r"[0-9a-f]{16}", sid):
            h.send(400, {"error": "bad id"})
            return True
        it = next((i for i in app.load() if i["id"] == sid and app.can_see(i, email)), None)
        if not it or not (app.FILES / f"{sid}.pdf").exists():
            h.send(404, {"error": "That scan is gone."})
            return True
        with app.LOCK:
            q = _load(app)
            if not any(x["id"] == sid and x["to"] == email and not x["sent"] for x in q):
                q.append({"id": sid, "to": email, "name": it.get("name", "Scan"), "at": int(time.time()), "sent": 0})
                _save(app, q)
        h.send(200, {"ok": True})
        return True
    if path == "/api/mailq/done":
        if email not in JASON:
            h.send(403, {"error": "Jason only"})
            return True
        with app.LOCK:
            q = _load(app)
            for x in q:
                if x["id"] == sid and x["to"] == str(body.get("to") or ""):
                    x["sent"] = int(time.time())
            _save(app, q)
        h.send(200, {"ok": True})
        return True
    return False


def get(h, path, email, app):
    if path != "/api/mailq":
        return False
    if email not in JASON:
        h.send(403, {"error": "Jason only"})
        return True
    h.send(200, [x for x in _load(app) if not x["sent"] and time.time() - x["at"] < 86400])
    return True


def queue(app, kind, ref, to, name, frm, reply=""):
    """12-21: "X shared a paper with you" email (NUC pd_mailq.py attaches the PDF). Real mailboxes only."""
    if not to or to.endswith(".local"):
        return
    name = "".join(ch for ch in str(name) if ch.isprintable())[:120]   # 12-21: subject-safe
    with app.LOCK:
        q = _load(app)
        if not any(x["id"] == ref and x["to"] == to and not x["sent"] for x in q):
            q.append({"id": ref, "kind": kind, "to": to, "name": name, "from": frm, "at": int(time.time()), "sent": 0,
                      **({"reply": reply} if reply else {})})   # outside sends: replies go to the sender
            _save(app, q)
