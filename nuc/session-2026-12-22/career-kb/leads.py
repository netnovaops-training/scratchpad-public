"""leads.py DAYS (12-22): job alert mails -> one JSON lead per job (title, company, place, pay, link, date). Read-only IMAP; prints JSON only.
Senders: Indeed match + job alerts, ZipRecruiter, LinkedIn job alerts. Nothing is opened or clicked; links are passed on as they are."""
import datetime as dt, email, email.policy, json, os, re, sys
sys.path.insert(0, os.environ.get("APP", "/app"))
from reader import ReadOnlyIMAP
from html import unescape
from urllib.parse import urlparse
import email.utils
SENDERS = ("match.indeed.com", "jobalert.indeed.com", "alert@indeed.com", "jobalerts-noreply@linkedin.com", "alerts@ziprecruiter.com")
def auth_results(h):
    """Authentication-Results -> [(method, result, {property: value})]. Comments and quoted text go first, so words hidden in them can not count as a pass."""
    h = re.sub(r'"(?:\\.|[^"\\])*"', '""', h.replace("\r", " ").replace("\n", " ")); prev = None
    while prev != h: prev = h; h = re.sub(r"\((?:\\.|[^()\\])*\)", " ", h)
    if "(" in h or ")" in h: return "", []
    parts = [p.strip() for p in h.lower().split(";")]; out = []
    for p in parts[1:]:
        t = p.split(); m = re.fullmatch(r"([a-z0-9-]+)=([a-z]+)", t[0]) if t else None
        if m: out.append((m[1], m[2], dict(x.split("=", 1) for x in t[1:] if "=" in x)))
    return (parts[0].split() or [""])[0], out
def real_sender(m):
    """The From address is exactly one of the alert senders and the mail provider's own check passed for that same domain. Any other outcome drops the mail (12-22 reviews)."""
    if len(m.get_all("From") or []) != 1: return False
    a = email.utils.parseaddr(str(m["From"]))[1].lower(); dom = a.rpartition("@")[2]; org = ".".join(dom.split(".")[-2:]); under = lambda d: d == org or d.endswith("." + org)   # noqa: E731
    if not any(a == s if "@" in s else dom == s for s in SENDERS): return False
    who, R = auth_results(str((m.get_all("Authentication-Results") or [""])[0]))
    if who != "mx.google.com" and not re.fullmatch(r"(?:[\w-]+\.)*yahoo\.com", who): return False
    D = [(r, p.get("header.from", "")) for k, r, p in R if k == "dmarc"]
    if D: return all(r == "pass" and (not f or f == dom or under(f)) for r, f in D)
    return any(k == "dkim" and r == "pass" and under((p.get("header.d") or p.get("header.i", "").rpartition("@")[2]).strip("@")) for k, r, p in R)
def good_link(u):
    h = (urlparse(u).hostname or "").lower(); return u.startswith("https://") and any(h == d or h.endswith("." + d) for d in ("indeed.com", "linkedin.com", "ziprecruiter.com"))
def text_of(m):
    b = m.get_body(preferencelist=("plain",))
    if b and len(b.get_content().strip()) > 60: return b.get_content()
    b = m.get_body(preferencelist=("html",)); t = b.get_content() if b else ""
    t = re.sub(r"(?is)<(style|script|head)[^>]*>.*?</\1>", "", t); t = re.sub(r'(?is)<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', r"\2\n@LINK \1\n", t)
    return unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<(br|/p|/tr|/td|/div|/h\d|/li)[^>]*>", "\n", t)))
PAY = re.compile(r"\$ ?\d[\d,.]*(?: ?[-–] ?\$ ?\d[\d,.]*)?(?: an? (?:hour|year|day|week|month))?")
def match(t):
    t = t.replace("\r\n", "\n")
    """Indeed 'match' mail: blank line, title, company, place, optional Salary, View job."""
    m = re.search(r"\n\n([^\n]{3,120})\n([^\n]{2,80})\n([^\n]{2,60})\n(.*?)View job: (https://\S+)", t, re.S)
    return [{"title": m[1].strip(), "company": m[2].strip(), "place": m[3].strip(), "pay": (PAY.search(m[4]) or [""])[0], "link": m[5]}] if m and len(m[4]) < 900 else []
def listing(t):
    """Alert with several jobs: a link after (or before) title / company - place lines."""
    out = []; L = [re.sub(r"\s+", " ", x).strip() for x in t.splitlines()]; L = [x for x in L if x]
    for i, x in enumerate(L):
        u = re.search(r"https://\S*(?:indeed\.com/(?:rc|pagead|viewjob|v3)|cts\.indeed\.com|linkedin\.com/comm/jobs/view|ziprecruiter\.com/(?:ekm|k|jobs|c))\S*", x)
        if not u: continue
        prev = [p for p in L[max(0, i - 7):i] if not p.startswith(("http", "@LINK")) and len(p) < 120]
        k = next((n for n, p in enumerate(prev) if re.search(r" - .+, [A-Z]{2}\b| - Remote|, [A-Z]{2}(?: \d{5})?$|\bRemote\b", p)), None)
        if k is None or k == 0: continue
        pl = prev[k]; c, _, w = pl.rpartition(" - ")
        ti = prev[k - 1] if c else (prev[k - 2] if k > 1 else ""); co = c or prev[k - 1]
        if ti and co: out.append({"title": ti, "company": co, "place": w if c else pl, "pay": (PAY.search(" ".join(prev[k:])) or [""])[0], "link": u[0]})
    return out
if __name__ == "__main__":
    im = ReadOnlyIMAP(os.environ["MV_HOST"]); im.login(os.environ["MV_USER"], os.environ["MV_PASS"]); im.examine(os.environ.get("BOX", "INBOX"))
    since = (dt.date.today() - dt.timedelta(days=int(sys.argv[1]))).strftime("%d-%b-%Y"); seen, n, none, fake = {}, 0, 0, 0
    for s in SENDERS:
        typ, d = im.uid("SEARCH", None, f'SINCE {since} FROM "{s}"'); ids = (d[0] or b"").split()[-120:]
        for i in range(0, len(ids), 20):
            typ, rows = im.uid("FETCH", b",".join(ids[i:i + 20]).decode(), "(UID BODY.PEEK[]<0.400000>)")
            for r in rows or []:
                if not isinstance(r, tuple): continue
                n += 1
                try: m = email.message_from_bytes(r[1], policy=email.policy.default); t = text_of(m); day = m["Date"].datetime.date().isoformat()
                except Exception: none += 1; continue
                if not real_sender(m): fake += 1; continue
                got = match(t) if "match.indeed" in s else listing(t); none += not got
                if "--shape" in sys.argv and not got and none < 3: print("SHAPE", s, re.sub(r"https://\S+", "URL", t)[:1200], file=sys.stderr)
                for x in got:
                    x.update(mid=str(m["Message-ID"] or "").strip()[:300], subject=re.sub(r"\s+", " ", str(m["Subject"] or ""))[:200])
                    k = re.sub(r"\W", "", (x["title"] + x["company"]).lower())[:70]
                    if len(x["link"]) < 1500 and good_link(x["link"]): seen[k] = {**x, "date": day, "from": s.split("@")[-1].split(".")[-2]}
    im.logout(); print(json.dumps({"mails": n, "no_job_found": none, "sender_not_proven": fake, "leads": sorted(seen.values(), key=lambda x: x["date"], reverse=True)}))
