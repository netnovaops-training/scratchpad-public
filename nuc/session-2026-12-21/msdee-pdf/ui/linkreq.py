"""Ask for a new device link (12-21 AFK). Jason: "All the link is doing is sending me a request; it's not actually making
new links ... The request goes to email through my container." So:
  /link (anyone)  -> an ASK emailed to Jason (kind "linkask", with an Approve button); nothing is made yet.
  /approve/<id>   (Jason only) -> "Send Mom her link" -> a {kind: "link"} entry; the link is made at send time and
                  emailed to the asker's own mailbox (below). Not approving = nothing happens.

  GET  /link                 (no sign-in; Caddy passes it through)  -> a big simple form: your email + Android or PC
  POST /link                 (form post, 4 KB max)                  -> ALWAYS the same answer ("if that's your email...")
                             If the address is one of ours, a request {kind: "link"} goes into mailq.json. The LINK
                             ITSELF IS NOT MADE OR STORED HERE.
  POST /api/mailq/link {id}  (Jason only = the NUC sender, CSRF)    -> makes the device link right then and returns it
                             once, so it only ever exists in the email (pd_mailq.py sends it, then /api/mailq/done).
Only a family mailbox can receive a link, so a stranger who types Mom's address only sends Mom an email (3 an hour
per person at most; extra asks are dropped quietly). Zanetta has no real address on file yet, so she can't use it.
"""
import re
import secrets
import time
from urllib.parse import parse_qs

import devices
import mailq

BY_MAIL = {"user5@example.com": ("mom", "Mom"), "user1@example.com": ("jason", "Jason"), "user3@example.com": ("jason", "Jason"),
           "user4@example.com": ("z", "Zanetta")}   # 12-21 her real mailbox (Jason)
PER_HOUR = 3
FORM = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Print Dammit: get my link</title>
<style>body{{font:20px/1.4 system-ui,sans-serif;background:#faf7fd;color:#2b2233;margin:0;padding:22px;max-width:520px}}
h1{{font-size:28px;margin:0 0 10px}}label{{display:block;font-weight:700;margin:16px 0 6px}}
input[type=email]{{width:100%;box-sizing:border-box;font-size:20px;padding:12px;border:2px solid #b9a3da;border-radius:12px}}
.pick{{display:flex;gap:12px;flex-wrap:wrap}}.pick label{{font-weight:600;display:flex;gap:8px;align-items:center;margin:0;
border:2px solid #b9a3da;border-radius:12px;padding:10px 16px;background:#fff}}.pick input{{width:24px;height:24px}}
button{{margin-top:20px;font-size:21px;font-weight:700;padding:14px 22px;border-radius:14px;border:2px solid #8f6cc4;
background:#e9ddf7;color:#2b2233}}.msg{{background:#fff;border-left:6px solid #7a4fb3;padding:14px;border-radius:10px}}</style>
<h1>&#128424; Print Dammit</h1>{body}</html>"""
ASK = """<p>Ask for a new link for your phone or computer. Jason gets your ask; when he says OK, the link comes to your email. Open it on that phone or computer and you
are in, no password.</p><form method="post" action="/link">
<label for="em">Your email</label><input id="em" name="email" type="email" required autocomplete="email" inputmode="email">
<label>This link is for my</label><div class="pick"><label><input type="radio" name="dev" value="android" checked> &#128241; Android phone</label>
<label><input type="radio" name="dev" value="pc"> &#128187; Computer</label></div>
<button type="submit">&#9993; Email me my link</button></form>"""
SENT = """<p class="msg">If that is your email, your ask went to Jason. When he says OK, your link comes to your
email (check Spam too). Open it on your {dev}.</p><p><a href="/link">Ask again</a></p>"""


def page(h, body, code=200):
    b = FORM.format(body=body).encode()
    h.send_response(code)
    h.send_header("Content-Type", "text/html; charset=utf-8")
    h.send_header("Content-Length", str(len(b)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("Referrer-Policy", "no-referrer")
    h.send_header("X-Frame-Options", "DENY")
    h.end_headers()
    h.wfile.write(b)


def front(h, path, nuc, app):
    """GET or POST /link, before who(). True if handled."""
    if path != "/link" or h.client_address[0] != nuc:
        return False
    if h.command == "GET":
        page(h, ASK)
        return True
    try:
        n = min(int(h.headers.get("Content-Length") or 0), 4096)
    except ValueError:
        n = 0
    f = parse_qs(h.rfile.read(max(0, n)).decode("utf-8", "replace"))
    addr = (f.get("email") or [""])[0].strip().lower()[:120]
    dev = "pc" if (f.get("dev") or [""])[0] == "pc" else "android"
    who = BY_MAIL.get(addr)
    if who:
        with app.LOCK:
            q = mailq._load(app)
            recent = [x for x in q if x.get("kind") == "linkask" and x.get("who") == who[0] and x["at"] > time.time() - 3600]
            if len(recent) < PER_HOUR:   # the ask goes to Jason; he approves (or not)
                q.append({"id": secrets.token_hex(8), "kind": "linkask", "who": who[0], "dev": dev, "asker": addr,
                          "to": "user3@example.com", "name": f"{who[1]} {'Android' if dev == 'android' else 'PC'}",
                          "from": who[1], "at": int(time.time()), "sent": 0})
                mailq._save(app, q)
    page(h, SENT.format(dev="Android phone" if dev == "android" else "computer"))
    return True


def mint(h, body, email, app):
    """POST /api/mailq/link {id}: the NUC sender asks for the link of one queued request (made now, returned once)."""
    if email not in mailq.JASON:
        h.send(403, {"error": "Jason only"})
        return True
    rid = str(body.get("id") or "")
    with app.LOCK:
        q = mailq._load(app)
        x = next((x for x in q if x.get("kind") == "link" and x["id"] == rid and not x["sent"]), None)
        if not x or x.get("minted", 0) >= 2:   # a failed send may retry once; never a pile of links
            h.send(404, {"error": "no such request"})
            return True
        x["minted"] = x.get("minted", 0) + 1
        mailq._save(app, q)
    name = f"{x['name']} (asked {time.strftime('%b %-d')})"
    h.send(200, {"link": devices.new(re.sub(r"[^\w .()'-]", "", name)[:40], x["who"]), "dev": x["dev"]})
    return True


APPROVE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Approve a link</title><body style="font:20px/1.4 system-ui;max-width:520px;margin:2em auto;padding:0 1em">
<h1>&#128424; Print Dammit</h1><p>{msg}</p>{btn}<p id="st" role="status"></p>
<script>const b = document.getElementById("ok"); if (b) b.onclick = async () => {{ b.disabled = true;
const r = await fetch("/api/link/approve", {{method: "POST", headers: {{"Content-Type": "application/json",
"X-Requested-With": "printdammit"}}, body: JSON.stringify({{id: b.dataset.id}})}});
document.getElementById("st").textContent = r.ok ? "Done. The link is on its way to their email." : "That didn't work.";}};</script>"""


def get(h, path, email, app):
    """GET /approve/<id> (Jason only): what was asked, and one button."""
    m = re.fullmatch(r"/approve/([0-9a-f]{16})", path)
    if not m:
        return False
    if email not in mailq.JASON:
        h.send(403, {"error": "Jason only"})
        return True
    x = next((x for x in mailq._load(app) if x.get("kind") == "linkask" and x["id"] == m[1]), None)
    if not x:
        msg, btn = "That ask is gone.", ""
    elif x.get("approved"):
        msg, btn = f"Already approved: {x['name']}.", ""
    else:
        msg = f"{x['from']} asks for a new link for {'an Android phone' if x['dev'] == 'android' else 'a computer'} ({time.strftime('%b %-d %-I:%M %p', time.localtime(x['at']))})."
        btn = f'<button id="ok" data-id="{x["id"]}" style="font-size:22px;padding:14px 22px;border-radius:14px">&#9989; Send {x["from"]} the link</button>'
    h.send(200, APPROVE.format(msg=msg, btn=btn), "text/html; charset=utf-8")
    return True


def approve(h, body, email, app):
    """POST /api/link/approve {id} (Jason only, CSRF by app.py): turn the ask into a link email to the asker."""
    if email not in mailq.JASON:
        h.send(403, {"error": "Jason only"})
        return True
    rid = str(body.get("id") or "")
    with app.LOCK:
        q = mailq._load(app)
        x = next((x for x in q if x.get("kind") == "linkask" and x["id"] == rid and not x.get("approved")), None)
        if not x:
            h.send(404, {"error": "no such ask"})
            return True
        x["approved"] = int(time.time())
        q.append({"id": secrets.token_hex(8), "kind": "link", "who": x["who"], "dev": x["dev"], "to": x["asker"],
                  "name": x["name"], "from": "", "at": int(time.time()), "sent": 0})
        mailq._save(app, q)
    h.send(200, {"ok": True})
    return True
