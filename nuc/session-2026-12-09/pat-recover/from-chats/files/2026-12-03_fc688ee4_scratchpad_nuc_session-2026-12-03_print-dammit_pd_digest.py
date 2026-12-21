#!/usr/bin/env python3
"""pd_digest.py (2026-12-03): weekly Print Dammit digest PDF, emailed to Mom and Jason. NUC cron, Mondays 09:00.

Jason 12-03 (step 5): one PDF a week: what Mom made this week, what she needs to do, and the key facts (deadlines,
phone numbers, amounts). Source: pat GET /api/memories?since=<7 days ago> (the NUC is the only address pat trusts);
each memory is one page the skills made, already number-checked against her document. Nothing new = nothing sent.
PDF: the NUC's own Gotenberg (docker network address read at run time; no new port), Chromium HTML -> Letter PDF.
Large type, to-dos first, all text HTML-escaped. Sent from Jason's Gmail; app password from Pass ("API keys" /
"Gmail app password (weekly email)") through ~/bin/pass at send time, never printed.
Usage: pd_digest.py [--dry-run] [--days N] [--to-jason-only]       Status: written 2026-12-03.
"""
import datetime as dt
import html
import json
import smtplib
import subprocess
import sys
import time
import urllib.request
import uuid
from email.message import EmailMessage
from pathlib import Path

PAT = "http://100.64.0.17:8790"
FROM = "user3@example.com"
TO_ALL = ["user5@example.com", "user3@example.com"]


def memories(days):
    """Pages made in the last `days` days, newest first."""
    since = int(time.time()) - days * 86400
    req = urllib.request.Request(f"{PAT}/api/memories?since={since}", headers={"X-Auth-Email": "user1@example.com"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return sorted(json.load(r), key=lambda m: -m["at"])


def page(rows, days):
    """The digest as one HTML page (everything escaped)."""
    e = html.escape
    todos, cards = [], []
    for m in rows:
        when = dt.datetime.fromtimestamp(m["at"]).strftime("%a %b %-d")
        lines = m["body"].splitlines()
        todos += [(t[len("To do: "):], m["summary"]) for t in lines if t.startswith("To do: ")]
        facts = [l for l in lines if not l.startswith("To do: ")][:8]
        cards.append(f"<div class=card><h3>{e(m['summary'].title() if m['summary'].isupper() else m['summary'])}"
                     f"<span>{when}</span></h3><ul>" + "".join(f"<li>{e(f)}</li>" for f in facts) + "</ul></div>")
    todo_html = ("".join(f"<li><b>{e(t)}</b><br><small>from: {e(s)}</small></li>" for t, s in todos)
                 or "<li>Nothing to do. Nice!</li>")
    start = (dt.date.today() - dt.timedelta(days=days)).strftime("%b %-d")
    return f"""<!DOCTYPE html><html><head><meta charset=utf-8><style>
@page {{ size: Letter; margin: 0.6in; }}
body {{ font-family: Arial, sans-serif; font-size: 16pt; color: #222; }}
h1 {{ background: #1d4e89; color: #fff; padding: 14px 18px; border-radius: 10px; font-size: 26pt; margin: 0 0 6px; }}
.sub {{ color: #555; margin-bottom: 18px; }}
h2 {{ color: #1d4e89; border-bottom: 3px solid #f2b705; padding-bottom: 4px; }}
.todo li {{ background: #fff6d6; border-left: 8px solid #f2b705; padding: 8px 12px; margin: 8px 0; list-style: none; }}
.todo {{ padding: 0; }} small {{ color: #666; font-size: 12pt; }}
.card {{ border: 2px solid #c9d6e8; border-radius: 10px; padding: 8px 16px; margin: 12px 0; break-inside: avoid; }}
.card h3 {{ margin: 6px 0; font-size: 17pt; }} .card h3 span {{ float: right; color: #777; font-size: 12pt; }}
.card li {{ font-size: 14pt; margin: 3px 0; }}
</style></head><body>
<h1>Your week with Print Dammit</h1>
<div class=sub>{e(start)} to {e(dt.date.today().strftime('%b %-d, %Y'))} &middot; {len(rows)} page(s) made</div>
<h2>What you need to do</h2><ul class=todo>{todo_html}</ul>
<h2>What you made this week</h2>{''.join(cards)}
</body></html>"""


def to_pdf(doc):
    """HTML -> PDF on the NUC's Gotenberg container (address from docker inspect)."""
    ip = subprocess.run(["docker", "inspect", "gotenberg", "--format",
                         "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}"],
                        capture_output=True, text=True, timeout=20).stdout.strip()
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="files"; filename="index.html"\r\n'
            f"Content-Type: text/html\r\n\r\n").encode() + doc.encode() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"http://{ip}:3000/forms/chromium/convert/html", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def app_password():
    """Gmail app password from Proton Pass (16 letters), never printed."""
    r = subprocess.run([str(Path.home() / "bin/pass"), "item", "view", "--vault-name", "API keys", "--item-title",
                        "Gmail app password (weekly email)", "--field", "password"],
                       capture_output=True, text=True, timeout=90)
    pw = "".join(c for c in r.stdout if c.isalnum())
    if r.returncode or len(pw) != 16:
        sys.exit("No usable Gmail app password in Pass; nothing sent.")
    return pw


def main():
    dry = "--dry-run" in sys.argv
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 7
    to = [FROM] if "--to-jason-only" in sys.argv else TO_ALL
    rows = memories(days)
    if not rows:
        return print(f"{dt.date.today()}: nothing made in {days} days, nothing sent")
    pdf = to_pdf(page(rows, days))
    if dry:
        out = Path.home() / "pd-digest-preview.pdf"
        out.write_bytes(pdf)
        return print(f"{len(rows)} pages; preview {out} ({len(pdf)} bytes); would send to {len(to)}")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "Your week with Print Dammit", FROM, ", ".join(to)
    msg.set_content("Hi! Here is your week from Print Dammit: what you need to do, and what you made.\n"
                    "The PDF is attached. You can print it from Print Dammit too.\n\nLove, Jason")
    msg.add_attachment(pdf, maintype="application", subtype="pdf",
                       filename=f"print-dammit-week-{dt.date.today()}.pdf")
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
        s.starttls()
        s.login(FROM, app_password())
        s.send_message(msg)
    print(f"{dt.date.today()}: sent {len(rows)} pages to {len(to)}")


if __name__ == "__main__":
    main()
