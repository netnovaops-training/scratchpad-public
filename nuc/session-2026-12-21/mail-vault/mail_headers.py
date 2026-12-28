"""Header-only dataset of a mailbox, for training (12-22, Jason: "pull my headers ... a database and data set ready to
train with"). Read-only like reader.py (its ReadOnlyIMAP: EXAMINE + BODY.PEEK only, every write command refused).
Reads ONLY header lines, never bodies or attachments.

Per mail: date, from (name/address/domain), to/cc counts and domains, reply-to domain, subject, message-id, thread
(Gmail X-GM-THRID), Gmail labels, reply links (In-Reply-To / References count), list headers (List-Id,
List-Unsubscribe), precedence, DKIM/SPF/DMARC results, size, multipart/attachment hint, "sent by me".
Label columns from the mail reader's own decision (state db seen.kept / seen.why) where it saw the mail.

Output: --db sqlite (table headers, primary key box+uid; re-runs only fetch new uids) and --jsonl export.
Usage (NUC, in the python image like run-gmail-jason.sh):
  mail_headers.py --box "[Gmail]/All Mail" --owner user3@example.com --db /state/jason-headers.db \
                  --labels /state/jason.db --jsonl /dataset/jason-headers.jsonl
"""
import argparse
import email
import email.policy
import json
import os
import re
import sqlite3
import sys
import time
from email.utils import getaddresses, parsedate_to_datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reader import ReadOnlyIMAP, dom, hdr  # noqa: E402

FIELDS = ("FROM TO CC REPLY-TO SUBJECT DATE MESSAGE-ID IN-REPLY-TO REFERENCES LIST-ID LIST-UNSUBSCRIBE PRECEDENCE "
          "AUTHENTICATION-RESULTS CONTENT-TYPE AUTO-SUBMITTED X-MAILER")
COLS = ["box", "uid", "thread", "labels", "size", "date", "from_name", "from_addr", "from_domain", "to_n", "to_domains", "to_addrs", "cc_addrs",
        "cc_n", "reply_to_domain", "subject", "message_id", "in_reply_to", "refs_n", "list_id", "list_unsub",
        "precedence", "auto_submitted", "dkim", "spf", "dmarc", "multipart", "x_mailer", "sent_by_me", "kept", "why"]


def res(ar, k):
    m = re.search(rf"\b{k}=(\w+)", ar)
    return m[1] if m else "none"


def row(box, uid, size, labels, thread, h, owner, lab):
    fr = getaddresses([hdr(h, "From")])
    name, addr = (fr[0] if fr else ("", ""))
    to_names = {a.lower(): n for n, a in getaddresses([hdr(h, "To"), hdr(h, "Cc")]) if a and n}
    to = [a for _, a in getaddresses([hdr(h, "To")]) if a]
    cc = [a for _, a in getaddresses([hdr(h, "Cc")]) if a]
    rt = getaddresses([hdr(h, "Reply-To")])
    try:
        date = parsedate_to_datetime(hdr(h, "Date")).isoformat()
    except (TypeError, ValueError, IndexError):
        date = ""
    ar = " ".join(str(v) for v in (h.get_all("Authentication-Results") or [])).lower()
    mid = hdr(h, "Message-ID").strip()
    kept, why = lab.get(mid, (None, None))
    return {"box": box, "uid": int(uid), "thread": thread, "labels": labels, "size": size, "date": date,
            "from_name": name[:120], "from_addr": addr.lower(), "from_domain": dom(addr), "to_n": len(to),
            "to_domains": ",".join(sorted({dom(a) for a in to}))[:300],
            "to_addrs": ",".join(a.lower() for a in to)[:1000], "cc_addrs": ",".join(a.lower() for a in cc)[:1000], "cc_n": len(cc),
            "reply_to_domain": dom(rt[0][1]) if rt and rt[0][1] else "", "subject": hdr(h, "Subject")[:300],
            "message_id": mid[:300], "in_reply_to": hdr(h, "In-Reply-To").strip()[:300],
            "refs_n": len(re.findall(r"<[^>]+>", hdr(h, "References"))), "list_id": hdr(h, "List-Id")[:200],
            "list_unsub": int(bool(hdr(h, "List-Unsubscribe"))), "precedence": hdr(h, "Precedence").lower()[:20],
            "auto_submitted": hdr(h, "Auto-Submitted").lower()[:30], "dkim": res(ar, "dkim"), "spf": res(ar, "spf"),
            "dmarc": res(ar, "dmarc"), "multipart": hdr(h, "Content-Type").split(";")[0].strip().lower()[:40],
            "x_mailer": hdr(h, "X-Mailer")[:80], "sent_by_me": int(addr.lower() == owner), "kept": kept, "why": why}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--box", default="[Gmail]/All Mail")
    ap.add_argument("--owner", required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--labels", help="mail reader state db (seen.kept/why) to label rows")
    ap.add_argument("--jsonl")
    a = ap.parse_args()
    c = sqlite3.connect(a.db)
    c.execute(f"create table if not exists headers({', '.join(COLS)}, primary key(box, uid))")
    lab = {}
    if a.labels and os.path.exists(a.labels):
        lab = {m: (k, w) for m, k, w in sqlite3.connect(a.labels).execute("select mid, kept, why from seen")}
    last = c.execute("select coalesce(max(uid), 0) from headers where box=?", (a.box,)).fetchone()[0]
    im = ReadOnlyIMAP(os.environ.get("MV_HOST", "imap.gmail.com"))
    im.login(os.environ["MV_USER"], os.environ["MV_PASS"])
    im.examine(a.box)
    typ, d = im.uid("SEARCH", None, f"UID {last + 1}:*")
    uids = [u for u in (d[0].split() if typ == "OK" and d and d[0] else []) if int(u) > last]
    gm = "X-GM-LABELS X-GM-THRID " if "gmail" in os.environ.get("MV_HOST", "imap.gmail.com") else ""
    n = fetch(im, c, a, uids, gm, lab)
    # Yahoo answers a SEARCH with at most 10,000 UIDs (the newest), so page backwards below the oldest one held.
    while True:
        lo = c.execute("select coalesce(min(uid), 0) from headers where box=?", (a.box,)).fetchone()[0]
        if lo <= 1:
            break
        typ, d = im.uid("SEARCH", None, f"UID 1:{lo - 1}")
        older = [u for u in (d[0].split() if typ == "OK" and d and d[0] else []) if int(u) < lo]
        if not older:
            break
        n += fetch(im, c, a, older, gm, lab)
    im.logout()
    export(c, a, n)


def fetch(im, c, a, uids, gm, lab):
    """Fetch header fields for uids in chunks of 500 and upsert them; returns rows written."""
    n = 0
    for i in range(0, len(uids), 500):
        chunk = b",".join(uids[i:i + 500]).decode()
        typ, rows = im.uid("FETCH", chunk, f"(UID RFC822.SIZE {gm}BODY.PEEK[HEADER.FIELDS ({FIELDS})])")
        for r in rows or []:
            if not isinstance(r, tuple):
                continue
            meta = r[0].decode("utf-8", "replace")
            uid = re.search(r"UID (\d+)", meta)[1]
            size = int((re.search(r"RFC822.SIZE (\d+)", meta) or [0, 0])[1])
            labels = (re.search(r"X-GM-LABELS \((.*?)\)(?: |$)", meta) or [0, ""])[1]
            thread = (re.search(r"X-GM-THRID (\d+)", meta) or [0, ""])[1]
            h = email.message_from_bytes(r[1], policy=email.policy.compat32)
            x = row(a.box, uid, size, labels, thread, h, a.owner.lower(), lab)
            c.execute(f"insert or replace into headers values({','.join('?' * len(COLS))})", [x[k] for k in COLS])
            n += 1
        c.commit()
        print(json.dumps({"box": a.box, "done": min(i + 500, len(uids)), "of": len(uids)}), flush=True)
    return n


def export(c, a, n):
    """Write the jsonl dataset and print totals."""
    if a.jsonl:
        cur = c.execute(f"select {', '.join(COLS)} from headers order by date")
        with open(a.jsonl, "w", encoding="utf-8") as f:
            for r in cur:
                f.write(json.dumps(dict(zip(COLS, r)), ensure_ascii=False) + "\n")
    tot = c.execute("select count(*), sum(kept is not null), sum(sent_by_me) from headers").fetchone()
    print(json.dumps({"new": n, "rows": tot[0], "labelled": tot[1], "sent_by_me": tot[2]}))


if __name__ == "__main__":
    main()
