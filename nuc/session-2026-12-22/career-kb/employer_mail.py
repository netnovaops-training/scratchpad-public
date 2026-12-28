"""employer_mail.py (12-22): the person's own mail with past employers and F.R.E.S.H. Start -> JSON lines, as proof of jobs, dates and duties.
Read-only IMAP (EXAMINE + BODY.PEEK). Only the UIDs on stdin are opened; they were picked by sender domain from the header list, so mail with doctors, benefit offices, lawyers or family is never opened.
Attachments: names only, except Word, PDF and text files under 3 MB, which are passed on for reading in the sandbox."""
import base64, email, email.policy, json, os, re, sys
sys.path.insert(0, os.environ.get("APP", "/app"))
from reader import ReadOnlyIMAP
from leads import text_of
im = ReadOnlyIMAP(os.environ["MV_HOST"]); im.login(os.environ["MV_USER"], os.environ["MV_PASS"]); im.examine(os.environ.get("BOX", "INBOX"))
for uid in sys.stdin.read().split():
    if not uid.isdigit(): continue
    ok, d = im.uid("FETCH", uid, "(BODY.PEEK[])")
    raw = next((x[1] for x in d or [] if isinstance(x, tuple)), None)
    if ok != "OK" or not raw: print(json.dumps({"uid": uid, "error": "not read"})); continue
    m = email.message_from_bytes(raw, policy=email.policy.default); at = []
    for a in m.iter_attachments():
        n = str(a.get_filename() or "")[:120]; b = a.get_payload(decode=True) or b""
        at.append({"name": n, "bytes": len(b), "data": base64.b64encode(b).decode() if re.search(r"(?i)\.(docx?|pdf|txt|rtf|odt)$", n) and len(b) < 3_000_000 else ""})
    try: t = text_of(m)
    except (LookupError, UnicodeError, AttributeError, KeyError): t = ""
    print(json.dumps({"uid": uid, "date": str(m["Date"] or ""), "from": str(m["From"] or "")[:120], "to": str(m["To"] or "")[:160], "subject": str(m["Subject"] or "")[:160], "text": re.sub(r"\n{3,}", "\n\n", t)[:9000], "files": at}, ensure_ascii=False))
