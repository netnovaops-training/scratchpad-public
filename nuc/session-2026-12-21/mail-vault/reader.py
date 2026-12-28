"""mail-vault reader (2026-12-21, plan Part 5): read-only career/health mail -> short .md files.

One script, two machines: the NUC reads Gmail, the PC reads Mom's Yahoo. Both summarize through the NUC LLM gateway
(model "private" = home PC GPU, never cloud).
Read-only, no exceptions (Jason: "lock as read only no exceptions no write loading of her inbox"):
  - ReadOnlyIMAP refuses every command that can change a mailbox (STORE, COPY, MOVE, EXPUNGE, APPEND, DELETE, ...)
    and SELECT; folders are opened with EXAMINE only; bodies are fetched with BODY.PEEK only (never sets \\Seen).
Keeps: threads the owner sent or replied to; .gov / va.gov / state / .edu senders; people the owner wrote to.
Drops: mail failing DKIM and SPF/DMARC, money-scam wording, lookalike domains, one-offs nobody answered.
Attachments: written by sha256 name (no extension) to the quarantine folder for the virus scan step; never opened.
Env: MV_HOST, MV_USER, MV_PASS (from Pass via `pass run`), MV_OUT, MV_QUAR, MV_DB, LLM_URL, LLM_KEY, MV_MODEL.
"""
import argparse, socket, struct, subprocess, email, email.policy, hashlib, html, imaplib, json, os, re, sqlite3, sys, time, urllib.request
from email.header import decode_header, make_header
from email.utils import getaddresses, parsedate_to_datetime


def hdr(h, k):
    """Header as plain text (=?US-ASCII?Q?...?= decoded); broken headers never stop the run."""
    try:
        return str(make_header(decode_header(str(h.get(k, "") or ""))))
    except Exception:  # noqa: BLE001
        return str(h.get(k, "") or "")

WRITE_CMDS = {"STORE", "COPY", "MOVE", "EXPUNGE", "APPEND", "DELETE", "CREATE", "RENAME", "SELECT",
              "SUBSCRIBE", "UNSUBSCRIBE", "SETACL", "DELETEACL", "SETQUOTA", "SETMETADATA", "CLOSE"}


class ReadOnlyIMAP(imaplib.IMAP4_SSL):
    """IMAP4_SSL that can only look. Anything else raises before a byte is sent."""
    def _simple_command(self, name, *args):
        n = name.upper()
        if n in WRITE_CMDS:
            raise PermissionError(f"read-only: {n} refused")
        if n == "UID" and args and str(args[0]).upper() in WRITE_CMDS:
            raise PermissionError(f"read-only: UID {args[0]} refused")
        if n in ("FETCH", "UID"):
            spec = " ".join(str(a) for a in args).upper()
            if re.search(r"\b(RFC822|BODY\[)", spec) and "BODY.PEEK" not in spec and "RFC822.SIZE" not in spec \
                    and "RFC822.HEADER" not in spec:
                raise PermissionError("read-only: use BODY.PEEK (plain BODY[]/RFC822 marks mail as read)")
        return super()._simple_command(name, *args)

    def examine(self, box):
        """Open a folder read-only: imaplib's own select(readonly=True) sends EXAMINE and expects READ-ONLY."""
        return self.select('"' + box.replace('"', "") + '"', readonly=True)


TRUST = re.compile(r"(\.gov|\.mil|\.edu|\.us)$|(^|\.)(va\.gov|ssa\.gov|nv\.gov|detr\.nv\.gov|nvdetr\.org|"
                   r"accessvr|employnv\.gov|nshe\.nevada\.edu|csn\.edu|unlv\.edu)$", re.I)
SCAM = re.compile(r"(million|inheritance|beneficiary|wire transfer|western union|gift ?card|bitcoin|crypto wallet|"
                  r"lottery|you have won|claim your (prize|reward)|unclaimed funds|next of kin|processing fee|"
                  r"verify your account|suspended account|urgent payment)", re.I)
LOOK = re.compile(r"(va-gov|gov-|\.gov\.[a-z]{2,}$|g0v|vagov\.|irs-|ssa-gov|paypa1|amaz0n|rn(?=icrosoft))", re.I)
CAREER = re.compile(r"(job|career|resume|résumé|interview|offer|hiring|position|apply|application|employ|"
                    r"vocational|voc rehab|vr&e|access ?vr|detr|training|certificate|class|course|transcript|"
                    r"appointment|va |veteran|benefit|disabilit|health|medical|clinic|school|college|enroll)", re.I)
# 12-24: booking notices from one-off senders. Subject = candidate only; the body must confirm (APPT_BODY + WHEN, or an .ics).
APPT_SUBJ = re.compile(r"\b(appointments?|appts?|reminder|remind(s|ing)?|scheduled?|rescheduled?|upcoming|confirm(ed|ation)?|"
                       r"cancel(l?ed|lation)?|invitation|invite|rsvp|interview|orientation|hearing|mediation|intake|"
                       r"check-?in|visit|session|meeting|webinar|workshop|event|class|exam|consult(ation)?)\b", re.I)
APPT_BODY = re.compile(r"(you('re| are) (now )?(scheduled|booked|registered|confirmed)|"
                       r"(your|an?|the) (upcoming |next |scheduled )?(appointment|appt|visit|interview|intake|orientation|"
                       r"hearing|mediation|session|consultation|exam|event|class|workshop|meeting)\b.{0,80}"
                       r"\b(is|has been|was|on|at|for|with|scheduled|confirmed|booked|rescheduled|cancel)|"
                       r"(appointment|visit|interview|session|event|meeting)s? (is |has been )?(scheduled|confirmed|booked|rescheduled|reminder)|"
                       r"reminder.{0,60}\b(appointment|visit|interview|session|event|meeting|class)|"
                       r"you have an? (upcoming |scheduled )?(appointment|visit|interview|event|session|meeting)|"
                       r"(scheduled|set|booked) for (mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|may|robin|jul|aug|sep|oct|nov|dec|\d)|"
                       r"please (arrive|check in)|add (it |this )?to (your )?calendar|join (us|the meeting) (on|at))", re.I | re.S)
WHEN = re.compile(r"\b((jan|feb|mar|apr|may|robin|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.? \d{1,2}\b|\d{1,2}/\d{1,2}(/\d{2,4})?\b|"
                  r"(mon|tues?|wed(nes)?|thu(rs)?|fri|sat(ur)?|sun)(day)?\b.{0,20}\d|\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2} ?([ap]\.?m))", re.I | re.S)

ZW = re.compile("[\u200b\u200c\u200d\u2060\ufeff\u00ad]")


def recent(h, days=60):
    """True when the mail's Date header is within the last `days` days (so re-reading old skipped mail stays small)."""
    try: return time.time() - parsedate_to_datetime(str(h.get("Date", ""))).timestamp() < days * 86400
    except (TypeError, ValueError, OverflowError): return False


def booking(msg):
    """True when a message body is a booking notice: it has a calendar invite, or booking words plus a date or time."""
    if any(p.get_content_type() == "text/calendar" or (p.get_filename() or "").lower().endswith(".ics") for p in msg.walk()):
        return True
    t = re.sub(r"\s+", " ", ZW.sub("", text_of(msg)))[:20000]          # 12-24: zero-width spaces split dates
    return bool(APPT_BODY.search(t) and WHEN.search(t) and not SCAM.search(t[:5000]))


def dom(addr):
    return addr.rsplit("@", 1)[-1].lower().strip(">") if "@" in addr else ""


def auth_ok(msg):
    """DKIM pass and (SPF or DMARC pass), from the receiving server's Authentication-Results."""
    ar = " ".join(str(v) for v in (msg.get_all("Authentication-Results") or [])).lower()
    return "dkim=pass" in ar and ("spf=pass" in ar or "dmarc=pass" in ar)


def text_of(msg):
    """Plain text of a message (HTML stripped)."""
    parts = []
    for p in msg.walk():
        if p.get_content_maintype() == "multipart" or p.get_filename():
            continue
        if p.get_content_type() in ("text/plain", "text/html"):
            try:
                t = p.get_content()
            except Exception:  # noqa: BLE001 -- odd charsets
                t = (p.get_payload(decode=True) or b"").decode("utf-8", "replace")
            if p.get_content_type() == "text/html":
                t = html.unescape(re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", t, flags=re.S | re.I))
            parts.append(t)
    t = re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", "\n".join(parts)))
    return re.split(r"\n(On .{5,80} wrote:|-----Original Message-----|From: .{3,80}\nSent:)", t)[0].strip()


def db(path):
    c = sqlite3.connect(path)
    c.execute("create table if not exists seen(mid text primary key, box text, t real, kept int, why text)")
    c.execute("create table if not exists mine(addr text primary key)")      # people the owner wrote to
    c.execute("create table if not exists ref(mid text primary key)")        # message-ids the owner replied to
    return c


def headers(im, box, since):
    """(uid, header message) for every mail in box since date; EXAMINE + BODY.PEEK[HEADER] only."""
    im.examine(box)
    typ, d = im.uid("SEARCH", None, "SINCE", since)
    uids = d[0].split() if typ == "OK" and d and d[0] else []
    for i in range(0, len(uids), 200):
        chunk = b",".join(uids[i:i + 200]).decode()
        typ, rows = im.uid("FETCH", chunk, "(UID RFC822.SIZE BODY.PEEK[HEADER])")
        for r in rows or []:
            if isinstance(r, tuple):
                uid = re.search(rb"UID (\d+)", r[0]); size = re.search(rb"RFC822.SIZE (\d+)", r[0])
                yield uid[1].decode(), int(size[1]) if size else 0, email.message_from_bytes(r[1], policy=email.policy.compat32)   # 12-21: Yahoo junk has broken headers


def decide(h, c, owner):
    """Keep or drop one received mail from its headers. Returns (keep, why)."""
    frm = getaddresses([str(h.get("From", ""))]); addr = frm[0][1].lower() if frm else ""; d = dom(addr)
    subj = hdr(h, "Subject")
    refs = set(re.findall(r"<[^>]+>", str(h.get("In-Reply-To", "")) + " " + str(h.get("References", ""))))
    if not addr or addr == owner:
        return False, "no sender / own"
    if LOOK.search(d):
        return False, "lookalike domain"
    if SCAM.search(subj):
        return False, "scam words"
    if not auth_ok(h):
        return False, "failed DKIM/SPF/DMARC"
    if refs and any(c.execute("select 1 from ref where mid=?", (m,)).fetchone() for m in refs):
        return True, "reply in a thread she wrote in"
    if c.execute("select 1 from mine where addr=?", (addr,)).fetchone():
        return (True, "from someone she wrote to") if CAREER.search(subj) or TRUST.search(d) else (False, "personal")
    if TRUST.search(d):
        return True, "trusted sender (.gov/.edu/state/VA)"
    if APPT_SUBJ.search(subj):
        return True, "maybe appointment"                         # 12-24: run() reads the body and decides
    return False, "one-off nobody answered"


def summarize(meta, body):
    """Short .md via the LLM gateway (home GPU). Falls back to trimmed text when the gateway is off."""
    url, key, model = os.environ.get("LLM_URL"), os.environ.get("LLM_KEY"), os.environ.get("MV_MODEL", "private")
    head = f"# {meta['subject'] or '(no subject)'}\n\n- From: {meta['from']}\n- Date: {meta['date']}\n- Why kept: {meta['why']}\n"
    if url and key:
        prompt = ("Summarize this email for a career and health record. Use ONLY facts in the email; never invent. "
                  "Markdown, under 150 words: one line 'Type:' (job, interview, offer, school, VA, health, benefits, "
                  "Access VR, other), then 'Key facts:' bullets (dates, times, places, phone numbers, names, job "
                  "titles exactly as written), then 'To do:' bullets if any.\n\nSubject: " + meta["subject"] +
                  "\n\n" + body[:6000])
        try:
            req = urllib.request.Request(url, json.dumps({"model": model, "temperature": 0.1, "messages":
                                         [{"role": "user", "content": prompt}]}).encode(),
                                         headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return head + "\n" + json.load(r)["choices"][0]["message"]["content"].strip() + "\n"
        except Exception as e:  # noqa: BLE001
            print("summary fallback:", type(e).__name__, flush=True)
    return head + "\n" + body[:1500] + ("\n…" if len(body) > 1500 else "") + "\n"


def clam(data):
    """ClamAV INSTREAM over TCP (MV_CLAMD=host:port): the bytes stay in memory. Returns '' if clean, else the hit."""
    host, port = os.environ["MV_CLAMD"].rsplit(":", 1)
    with socket.create_connection((host, int(port)), timeout=120) as s:
        s.sendall(b"zINSTREAM\0")
        for i in range(0, len(data), 1 << 16):
            ch = data[i:i + (1 << 16)]
            s.sendall(struct.pack("!L", len(ch)) + ch)
        s.sendall(struct.pack("!L", 0))
        r = s.recv(4096).decode(errors="replace").strip("\0 \n")
    return "" if r.endswith("OK") else (r or "no answer")


PDF_BAD = re.compile(rb"/(JavaScript|JS|Launch|EmbeddedFile|RichMedia|AA|OpenAction|XFA|SubmitForm|ImportData)\b")


def attachment(p, log):
    """In-memory: scan, PDF code check, scan again, text out. Returns (note line, text) or (None, None) if deleted."""
    data = p.get_payload(decode=True) or b""
    sha = hashlib.sha256(data).hexdigest(); name = (p.get_filename() or "file")[:120]
    hit = clam(data)
    if hit:
        log.append({"sha256": sha, "name": name, "deleted": "virus scan 1: " + hit[:80]}); return None, None
    if not data.startswith(b"%PDF-"):
        return f"- {name} ({p.get_content_type()}, {len(data)} bytes, not opened) `{sha[:12]}`", ""
    tmp = f"/tmp/{sha}.pdf"   # /tmp is a RAM disk (tmpfs): qpdf can't read stdin, so it reads from memory here
    try:   # qpdf: uncompress every object so hidden code can't hide inside a compressed stream
        with open(tmp, "wb") as f:
            f.write(data)
        flat = subprocess.run(["qpdf", "--qdf", "--object-streams=disable", tmp, "-"], capture_output=True, timeout=60).stdout
    except Exception:  # noqa: BLE001
        flat = b""
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    if not flat:
        log.append({"sha256": sha, "name": name, "deleted": "broken PDF"}); return None, None
    if PDF_BAD.search(flat):
        log.append({"sha256": sha, "name": name, "deleted": "PDF holds code or actions"}); return None, None
    hit = clam(flat)
    if hit:
        log.append({"sha256": sha, "name": name, "deleted": "virus scan 2: " + hit[:80]}); return None, None
    txt = subprocess.run(["pdftotext", "-layout", "-l", "20", "-", "-"], input=flat, capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
    return f"- {name} (PDF, {len(data)} bytes, scanned twice, text below) `{sha[:12]}`", re.sub(r"[ \t]+", " ", txt).strip()[:4000]


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")[:60] or "mail"


def run(a):
    out, quar = a.out, a.quar
    os.makedirs(out, exist_ok=True); os.makedirs(quar, exist_ok=True)
    c = db(a.db); owner = os.environ["MV_USER"].lower()
    im = ReadOnlyIMAP(os.environ["MV_HOST"], 993)
    im.login(os.environ["MV_USER"], os.environ["MV_PASS"])
    stats = {"sent": 0, "seen": 0, "kept": 0, "drop": {}}
    for uid, size, h in headers(im, a.sent, a.since):           # 1) learn who she wrote to / replied to
        stats["sent"] += 1
        for _, ad in getaddresses([str(h.get(k, "")) for k in ("To", "Cc")]):
            if ad:
                c.execute("insert or ignore into mine values(?)", (ad.lower(),))
        for m in re.findall(r"<[^>]+>", str(h.get("In-Reply-To", "")) + " " + str(h.get("References", "")) + " " + str(h.get("Message-ID", ""))):
            c.execute("insert or ignore into ref values(?)", (m,))
    c.commit()
    for uid, size, h in headers(im, a.inbox, a.since):          # 2) decide every received mail from headers
        mid = str(h.get("Message-ID", "")) or f"{a.inbox}:{uid}"
        row = c.execute("select why from seen where mid=?", (mid,)).fetchone()
        if row and not (row[0] in ("one-off nobody answered", "not a booking") and APPT_SUBJ.search(hdr(h, "Subject")) and recent(h)):
            continue                                              # 12-24: skipped one-offs that may be bookings get one more look
        stats["seen"] += 1
        keep, why = decide(h, c, owner)
        if keep and size > a.max_mb * 1e6:
            keep, why = False, "too big"
        if keep and why == "maybe appointment" and a.dry_run:
            print(json.dumps({"maybe appointment": hdr(h, "Subject")[:80]}), flush=True)
        if not keep:
            stats["drop"][why] = stats["drop"].get(why, 0) + 1
        elif not a.dry_run:                                       # 3) kept: body + attachments, then .md
            typ, rows = im.uid("FETCH", uid, "(BODY.PEEK[])")
            raw = next((r[1] for r in rows or [] if isinstance(r, tuple)), b"")
            msg = email.message_from_bytes(raw, policy=email.policy.default)
            if why == "maybe appointment":                        # 12-24: keep only real booking notices
                if not booking(msg):
                    stats["drop"]["not a booking"] = stats["drop"].get("not a booking", 0) + 1
                    c.execute("insert or replace into seen values(?,?,?,?,?)", (mid, a.inbox, time.time(), 0, "not a booking")); continue
                why = "appointment notice"
            files = []
            if os.environ.get("MV_CLAMD"):   # 12-21 Mom's Yahoo: attachments only in memory, never written
                notes, texts, log = [], [], []
                for p in msg.walk():
                    if p.get_filename():
                        line, txt = attachment(p, log)
                        if line:
                            notes.append(line); texts.append(txt)
                for x in log:
                    stats.setdefault("deleted", []).append(x["deleted"]); print(json.dumps({"deleted": x["deleted"], "sha256": x["sha256"][:16]}), flush=True)
                if log and not notes and SCAM.search(text_of(msg)[:3000]):
                    stats["drop"]["bad attachment + scam words"] = stats["drop"].get("bad attachment + scam words", 0) + 1
                    c.execute("insert or replace into seen values(?,?,?,?,?)", (mid, a.inbox, time.time(), 0, "bad attachment")); continue
                body = text_of(msg) + "".join("\n\n[Attached PDF text]\n" + t for t in texts if t)
            for p in (msg.walk() if not os.environ.get("MV_CLAMD") else []):
                if p.get_filename():
                    data = p.get_payload(decode=True) or b""
                    sha = hashlib.sha256(data).hexdigest()
                    with open(os.path.join(quar, sha), "wb") as f:
                        f.write(data)
                    files.append({"sha256": sha, "name": p.get_filename()[:120], "type": p.get_content_type(), "bytes": len(data)})
            try:
                dt = parsedate_to_datetime(str(h.get("Date"))); day = dt.strftime("%Y-%m-%d")
            except Exception:  # noqa: BLE001
                day = time.strftime("%Y-%m-%d")
            meta = {"subject": hdr(h, "Subject"), "from": hdr(h, "From"), "date": day, "why": why}
            md = summarize(meta, body if os.environ.get("MV_CLAMD") else text_of(msg))
            if os.environ.get("MV_CLAMD") and notes:
                md += "\n## Attachments\n" + "\n".join(notes) + "\n"
            if files:
                md += "\n## Attachments (held for virus scan)\n" + "".join(f"- {x['name']} ({x['type']}, {x['bytes']} bytes) `{x['sha256'][:12]}`\n" for x in files)
                with open(os.path.join(quar, "manifest.jsonl"), "a") as f:
                    for x in files:
                        f.write(json.dumps({**x, "mid": mid, "md": f"{day}-{slug(meta['subject'])}.md"}) + "\n")
            with open(os.path.join(out, f"{day}-{slug(meta['subject'])}.md"), "w", encoding="utf-8") as f:
                f.write(md)
            stats["kept"] += 1
        else:
            stats["kept"] += 1
        c.execute("insert or replace into seen values(?,?,?,?,?)", (mid, a.inbox, time.time(), int(keep), why))
        if stats["seen"] % 50 == 0:
            c.commit(); print(json.dumps(stats), flush=True)
    c.commit(); im.logout()
    print(json.dumps(stats), flush=True)
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--inbox", default="INBOX"); ap.add_argument("--sent", default="[Gmail]/Sent Mail")
    ap.add_argument("--since", default="01-Jan-2023"); ap.add_argument("--max-mb", type=float, default=15)
    ap.add_argument("--out", default=os.environ.get("MV_OUT", "/out")); ap.add_argument("--quar", default=os.environ.get("MV_QUAR", "/quarantine"))
    ap.add_argument("--db", default=os.environ.get("MV_DB", "/state/mv.db")); ap.add_argument("--dry-run", action="store_true")
    sys.exit(0 if run(ap.parse_args()) else 1)
