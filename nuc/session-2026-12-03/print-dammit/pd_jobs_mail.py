#!/usr/bin/env python3
"""pd_jobs_mail.py (2026-12-03): job postings emailed to user19@example.com land in Mom's Print Dammit list.

Ticket P2-API-career-helper-job-postings-email-user (Jason 12-03: "yes: share + email"). Share already works
(Android share sheet -> pat /share -> /api/text). This adds the email door:

  Gmail (IMAP, opened READ-ONLY with EXAMINE, so nothing in Gmail changes: no read flags, no labels, no deletes)
  -> messages sent TO user19@example.com in the last 14 days
  -> only FROM an allowed sender (Jason or Mom; anyone else is skipped, so a stranger cannot fill her printer list)
  -> not seen before (Message-ID kept in ~/.pd-jobs-mail.json; the state file is the only thing this writes)
  -> POST pat /api/text {title: subject, text: body, kind: "job"} as Mom. The NUC is the only address pat
     trusts (app.py who()); pat formats the posting with the "job" skill and it shows in her list like a share.
     Mom then uses "Fit my resume to a job" on it (app.py action "tailor").

Gmail app password: Pass "API keys" / "Gmail app password (weekly email)" through ~/bin/pass at run time
(same helper as pd_digest.py), never printed. Output: counts and subjects only, never bodies.

Usage:
  python3 pd_jobs_mail.py                 live: read Gmail, post new postings to pat, remember them
  python3 pd_jobs_mail.py --dry-run       read Gmail, print what WOULD be posted; posts nothing, state untouched
  python3 pd_jobs_mail.py --fixtures DIR  parse DIR/*.eml instead of Gmail (tests; implies --dry-run unless --post)
Status: written 2026-12-03 by the autopilot (build step 1). Fixture tests pass (see test_pd_jobs_mail.py);
NOT yet run against live Gmail or pat: that is step 2 (dry-run on the NUC), then step 3 (cron */30).
"""
import argparse
import datetime as dt
import email
import email.policy
import hashlib
import html
import imaplib
import json
import re
import subprocess
import sys
import urllib.request
from email.utils import parseaddr
from pathlib import Path

TO_ADDR = "user19@example.com"
# Allowed senders (recommended default, autopilot 12-03): Jason and Mom only. A plus-address is public once
# shared; without this, any spammer could print to Mom's queue.
ALLOWED_FROM = {"user3@example.com", "user5@example.com"}
POST_AS = "user5@example.com"          # the list it lands in is Mom's
PAT = "http://100.64.0.16:8790/api/text"
HEADERS = {"X-Auth-Email": POST_AS, "X-Requested-With": "printdammit", "Content-Type": "application/json"}
STATE = Path.home() / ".pd-jobs-mail.json"
DAYS = 14
MAX_TEXT = 20_000                       # pat accepts 150k; a posting is never this long, a forwarded thread can be


def app_password():
    """Gmail app password from Proton Pass (16 letters), never printed. Copied from pd_digest.py (works there)."""
    r = subprocess.run([str(Path.home() / "bin/pass"), "item", "view", "--vault-name", "API keys", "--item-title",
                        "Gmail app password (weekly email)", "--field", "password"],
                       capture_output=True, text=True, timeout=90, check=False)
    pw = "".join(c for c in r.stdout if c.isalnum())
    if r.returncode or len(pw) != 16:
        sys.exit("No usable Gmail app password in Pass; nothing read.")
    return pw


def body_text(msg):
    """Plain text of a message: the text/plain part if any, else the HTML part with tags stripped."""
    part = msg.get_body(preferencelist=("plain",))
    if part is not None:
        return part.get_content().strip()
    part = msg.get_body(preferencelist=("html",))
    if part is None:
        return ""
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", part.get_content())
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", s)).strip()


def to_job(raw: bytes):
    """One raw message -> (message_id, sender, payload for pat) or (message_id, sender, None) when skipped.

    Skipped: not addressed to TO_ADDR, sender not allowed, or no words. The To/Cc/Delivered-To check repeats the
    IMAP search on purpose: Gmail's TO search also matches the bare address in some threads.
    """
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    mid = (msg.get("Message-ID") or "").strip() or "nomid:" + hashlib.sha256(raw).hexdigest()[:16]   # hash() is salted per run
    sender = parseaddr(str(msg.get("From") or ""))[1].lower()
    rcpt = " ".join(str(msg.get(h) or "") for h in ("To", "Cc", "Delivered-To")).lower()
    if TO_ADDR not in rcpt or sender not in ALLOWED_FROM:
        return mid, sender, None
    text = body_text(msg)[:MAX_TEXT]
    subject = re.sub(r"^\s*((fwd?|fw|re)\s*:\s*)+", "", str(msg.get("Subject") or ""), flags=re.IGNORECASE).strip()
    if len(text) < 20:   # pat's tailor action also refuses postings under 20 characters
        return mid, sender, None
    return mid, sender, {"title": (subject or "Job posting")[:120], "text": text, "kind": "job"}


def from_gmail():
    """Raw messages sent to TO_ADDR in the last DAYS days. EXAMINE = read-only mailbox: Gmail is not changed."""
    since = (dt.date.today() - dt.timedelta(days=DAYS)).strftime("%d-%b-%Y")
    with imaplib.IMAP4_SSL("imap.gmail.com") as im:
        im.login("user3@example.com", app_password())
        im.select('"[Gmail]/All Mail"', readonly=True)
        _, data = im.search(None, "TO", f'"{TO_ADDR}"', "SINCE", since)
        for num in (data[0] or b"").split():
            _, parts = im.fetch(num, "(BODY.PEEK[])")   # PEEK: does not set \Seen
            yield parts[0][1]


def post(payload):
    """POST one posting to pat as Mom; returns pat's new item id."""
    req = urllib.request.Request(PAT, data=json.dumps(payload).encode(), headers=HEADERS, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("id", "?")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fixtures")
    ap.add_argument("--post", action="store_true", help="with --fixtures: really post (sandbox only)")
    a = ap.parse_args()
    dry = a.dry_run or (a.fixtures and not a.post)
    seen = set(json.loads(STATE.read_text())["seen"]) if STATE.exists() else set()
    raws = ([p.read_bytes() for p in sorted(Path(a.fixtures).glob("*.eml"))] if a.fixtures else from_gmail())
    counts = {"found": 0, "old": 0, "skipped": 0, "posted": 0, "failed": 0}
    for raw in raws:
        counts["found"] += 1
        mid, sender, job = to_job(raw)
        if mid in seen:
            counts["old"] += 1
            continue
        if job is None:
            counts["skipped"] += 1
            print(f"skip: from {sender or '?'} (not allowed, not to {TO_ADDR}, or empty)")
            if not dry:
                seen.add(mid)   # decided once; a skipped mail is never re-judged
            continue
        if dry:
            print(f"would post: {job['title'][:70]} ({len(job['text'])} chars, from {sender})")
            counts["posted"] += 1
            continue
        try:
            print(f"posted: {job['title'][:70]} -> item {post(job)}")
            counts["posted"] += 1
            seen.add(mid)
        except Exception as e:  # noqa: BLE001 -- pat off: try again next run (not added to seen)
            counts["failed"] += 1
            print(f"failed: {job['title'][:70]}: {type(e).__name__}: {str(e)[:120]}")
    if not dry:
        STATE.write_text(json.dumps({"seen": sorted(seen)[-2000:]}))
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M} {'DRY ' if dry else ''}" + " ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
