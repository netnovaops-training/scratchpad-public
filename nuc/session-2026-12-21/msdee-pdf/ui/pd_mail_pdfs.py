#!/usr/bin/env python3
"""pd_mail_pdfs.py (12-21 AFK, ticket P2-API-mom-jason-email-pdfs-print-dammit): find PDF attachments in Mom's Yahoo
mail (or Jason's Gmail) for Print Dammit. READ-ONLY IMAP (mailbox opened readonly, nothing marked read or moved).

  python3 pd_mail_pdfs.py mom|jason [--days 31] [--save]
Default is a dry run: one line per PDF (date, sender's domain, subject, file name, size) for Jason to OK.
--save writes each NEW PDF (sha256 not seen before) to ~/sandbox/mail-pdfs/<who>/<sha12>.pdf + a sidecar .json
(title = subject, created = mail date, tags = folder:<who>, "from-email") for msdee pd_import_incoming.py; the
shrink (~/shrink/pdf_paperless.py) runs before that import.
Passwords from Pass, never printed: Jason = "Gmail app password (weekly email)" (API keys);
Mom = "Mom Yahoo app password" (NUC services) - NOT in Pass yet (Jason must make it: Yahoo Account > Security >
Generate app password). Skips PDFs over 25 MB and anything named like a bank/tax/pay paper.
Status 12-21: written; dry-run tested on Jason's Gmail (see README log). Mom's run waits for her app password.
"""
import email
import email.header
import email.utils
import hashlib
import imaplib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

WHO = sys.argv[1] if len(sys.argv) > 1 else ""
DAYS = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 31
SAVE = "--save" in sys.argv
ACCT = {"mom": ("imap.mail.yahoo.com", "user5@example.com", "NUC services", "Mom Yahoo app password", "folder:mom"),
        "jason": ("imap.gmail.com", "user3@example.com", "API keys", "Gmail app password (weekly email)", "folder:jason")}
PRIVATE = re.compile(r"(w-?2|1099|1095|tax|statement|bank|pay ?stub|payroll|invoice|receipt|account|password|medical|"
                     r"records? request|release.{0,3}of.{0,3}information|document request|request to ac|hipaa|lab result|diagnos)", re.I)
OURS = re.compile(r"^(Your scan:|Your week with Print Dammit|.* shared a paper with you:|msdee)", re.I)   # our own mail
OUT = Path.home() / "sandbox" / "mail-pdfs" / WHO


def secret(vault, item):
    r = subprocess.run([str(Path.home() / "bin/pass"), "item", "view", "--vault-name", vault, "--item-title", item,
                        "--field", "password"], capture_output=True, text=True, timeout=90)
    pw = "".join(c for c in r.stdout if c.isalnum())
    if r.returncode or len(pw) < 12:
        sys.exit(f"No usable app password in Pass ({vault} / {item}); nothing read.")
    return pw


def words(h):
    return "".join(t.decode(c or "utf-8", "replace") if isinstance(t, bytes) else t
                   for t, c in email.header.decode_header(h or "")).strip()


def main():
    if WHO not in ACCT:
        sys.exit("usage: pd_mail_pdfs.py mom|jason [--days N] [--save]")
    host, user, vault, item, tag = ACCT[WHO]
    seen = {p.stem for p in OUT.glob("*.pdf")}
    m = imaplib.IMAP4_SSL(host, 993, timeout=60)
    m.login(user, secret(vault, item))
    box = '"[Gmail]/All Mail"' if "gmail" in host else "INBOX"
    m.select(box, readonly=True)
    since = time.strftime("%d-%b-%Y", time.gmtime(time.time() - DAYS * 86400))
    q = f'(SINCE {since} X-GM-RAW "has:attachment filename:pdf")' if "gmail" in host else f"(SINCE {since})"
    typ, ids = m.search(None, q)
    ids = ids[0].split() if typ == "OK" else []
    found = skipped = 0
    for i in ids[-400:]:
        typ, bs = m.fetch(i, "(BODYSTRUCTURE)")
        if typ != "OK" or b"pdf" not in b"".join(x if isinstance(x, bytes) else b"".join(y for y in x if isinstance(y, bytes)) for x in bs).lower():
            continue
        typ, data = m.fetch(i, "(BODY.PEEK[])")   # PEEK: leaves it unread
        msg = email.message_from_bytes(data[0][1])
        subj, frm = words(msg["Subject"])[:90], email.utils.parseaddr(msg["From"])[1]
        dom = frm.split("@")[-1].lower()
        if OURS.match(subj):
            continue
        when = email.utils.parsedate_to_datetime(msg["Date"]).strftime("%Y-%m-%d") if msg["Date"] else "?"
        for part in msg.walk():
            name = words(part.get_filename() or "")
            if part.get_content_type() != "application/pdf" and not name.lower().endswith(".pdf"):
                continue
            body = part.get_payload(decode=True) or b""
            sha = hashlib.sha256(body).hexdigest()[:12]
            if sha in seen or len(body) > 25 * 2**20:
                continue
            seen.add(sha)
            if PRIVATE.search(f"{subj} {name}"):
                skipped += 1
                continue
            found += 1
            print(f"{when}  {dom:<28} {subj[:50]:<50}  {name[:40]}  {len(body)//1024} KB")
            if SAVE:
                OUT.mkdir(parents=True, exist_ok=True)
                (OUT / f"{sha}.pdf").write_bytes(body)
                (OUT / f"{sha}.json").write_text(json.dumps({"title": subj or name, "created": when,
                    "original_file_name": name, "tags": [tag, "from-email"], "from_domain": dom}, indent=1))
    m.logout()
    print(f"{WHO}: {len(ids)} mails in {DAYS} days, {found} PDFs {'saved' if SAVE else 'found'}, {skipped} skipped as private")


if __name__ == "__main__":
    main()
