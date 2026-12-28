"""find_posting.py (12-22, P1-OPS-job-alert-packages): the employer's own page for a job seen in an alert mail. Search (Serper, job title + company only, nothing personal),
then read at most 4 pages politely. Job boards that refuse programs are never opened. A page counts only when it names the company and the job title."""
import html, json, re, subprocess, sys, urllib.request
from pathlib import Path
from urllib.parse import unquote, urlparse
sys.path.insert(0, str(Path(__file__).resolve().parent / "pdlib"))   # linkfetch.py + readable.py, copies of Print Dammit's (public addresses only, 20 MB cap)
import linkfetch, readable
BOARD = re.compile(r"(^|\.)(indeed|linkedin|glassdoor|ziprecruiter|simplyhired|monster|careerbuilder|talent|jooble|jobrapido|salary|snagajob|dice|lensa|learn4good|jobget|adzuna|google|facebook|reddit|builtin\w*|theladders|jobleads|bebee|whatjobs|job-?hunt|tiktok|instagram|youtube|himalayas|remoterocketship|jobilize|recruit\.net|zippia|teal\w*|jobright)\.", re.I)
STOP = {"the", "and", "of", "for", "a", "in", "at", "to", "inc", "llc", "llcs", "co", "corp", "corporation", "company", "incorporated", "group", "services", "solutions", "entertainment", "center", "part", "time", "full"}
w = lambda s: [x for x in re.findall(r"[a-z0-9]+", re.sub(r"\(.*?\)", " ", s.lower())) if x not in STOP and len(x) > 1]   # noqa: E731
def key():
    for f in ("password", "API Key", "api key", "key"):
        r = subprocess.run([str(Path.home() / "bin/pass"), "item", "view", "--vault-name", "API keys", "--item-title", "Serper.dev", "--field", f], capture_output=True, text=True, timeout=60); v = "".join(c for c in r.stdout if c.isalnum())
        if r.returncode == 0 and len(v) >= 20: return v
    return ""
def search(q, k):
    r = urllib.request.Request("https://google.serper.dev/search", data=json.dumps({"q": q, "num": 10}).encode(), headers={"X-API-KEY": k, "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=30) as x: return [h.get("link", "") for h in json.load(x).get("organic", [])]
def words(page):
    plain = lambda t: html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<(br|/p|/li|/h\d|/div)[^>]*>", "\n", html.unescape(str(t or ""))))).strip()   # noqa: E731
    for raw in re.findall(r"(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page):
        try: d = json.loads(raw)
        except ValueError: continue
        for x in d if isinstance(d, list) else d.get("@graph", [d]) if isinstance(d, dict) else []:
            if isinstance(x, dict) and x.get("@type") == "JobPosting": o = x.get("hiringOrganization"); return plain(x.get("title")), plain(o.get("name") if isinstance(o, dict) else o), plain(x.get("description")), True
    t, body, _ = readable.extract(page); return plain(t), "", plain(body), False
ATS = re.compile(r"(^|\.)(greenhouse\.io|lever\.co|myworkdayjobs\.com|applytojob\.com|governmentjobs\.com|icims\.com|smartrecruiters\.com|ashbyhq\.com|fa\.[\w-]+\.oraclecloud\.com|fa\.oraclecloud\.com|paylocity\.com|paycomonline\.net|ultipro\.com|ukg\.com|adp\.com|bamboohr\.com|breezy\.hr|jobvite\.com|usajobs\.gov|workable\.com|taleo\.net|successfactors\.com|rippling\.com|isolvedhire\.com|applicantpro\.com|paycor\.com|dayforcehcm\.com)$", re.I)
def clean_url(u):
    """The link rebuilt from its parts, or "" when browsers and programs could read it differently (backslash, spaces, user@host, odd port)."""
    if re.search(r"[\\\s\x00-\x20\x7f<>\"'`]", u or ""): return ""
    try: p = urlparse(u); port = p.port
    except ValueError: return ""
    h = (p.hostname or "").lower(); segs = [unquote(unquote(x)) for x in p.path.split("/")]
    if any(x in (".", "..") or "/" in x or "\\" in x for x in segs): return ""   # a browser would open a different page than the one checked
    if p.scheme != "https" or "@" in p.netloc or port not in (None, 443) or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", h): return ""
    return f"https://{h}{p.path or '/'}" + (f"?{p.query}" if p.query else "")
SUB = ("myworkdayjobs.com", "applytojob.com", "icims.com", "bamboohr.com", "breezy.hr", "taleo.net", "ultipro.com", "ukg.com", "isolvedhire.com", "applicantpro.com")   # account = the first part of the host
PATH = {"boards.greenhouse.io": 0, "job-boards.greenhouse.io": 0, "jobs.lever.co": 0, "jobs.ashbyhq.com": 0, "jobs.smartrecruiters.com": 0, "careers.smartrecruiters.com": 0, "apply.workable.com": 0, "ats.rippling.com": 0, "jobs.jobvite.com": 0, "www.governmentjobs.com": 1}   # account = this part of the path
def tenant_is(url, company):
    """On a shared hiring system anyone can open an account, so the account name, read from the one place that system keeps it, must be the company's own. A system not listed here is never trusted."""
    url = clean_url(url)
    if not url: return False
    p = urlparse(url); h = (p.hostname or "").lower(); parts = [x for x in p.path.split("/") if x]; n = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())   # noqa: E731
    if h in PATH: acct = parts[PATH[h]] if len(parts) > PATH[h] and (h != "www.governmentjobs.com" or parts[0] == "careers") else ""
    elif any(h.endswith("." + d) for d in SUB): acct = re.sub(r"^(?:careers|jobs|external)-", "", h.split(".")[0]) if h.endswith(".icims.com") else h.split(".")[0]   # only iCIMS puts a word in front
    else: acct = ""
    T = re.findall(r"[a-z0-9]+", re.sub(r"\(.*?\)|'", "", company.lower())); core = [x for x in T if x not in {"inc", "llc", "corp", "corporation", "co", "company", "incorporated", "ltd", "the"}]
    names = {"".join(T), "".join(core)} | ({"".join(core[2:])} if h == "www.governmentjobs.com" and core[:2] in (["city", "of"], ["county", "of"]) else set()); return len(n(acct)) > 2 and n(acct) in names
def employers_own(url, company):
    """True for a known hiring system, or a site whose own domain name IS the company name (12-22 review: "contains the name" let copycats like caesars-jobs.example through)."""
    url = clean_url(url)
    if not url: return False
    h = (urlparse(url).hostname or "").lower().rstrip("."); p = h.split("."); T = re.findall(r"[a-z0-9]+", re.sub(r"\(.*?\)|'", "", company.lower()))
    if ATS.search(h): return h.endswith(".gov") or tenant_is(url, company)   # another account on a hiring system is skipped, not just labelled
    own = p[-3] if len(p) > 2 and p[-2] in ("co", "com", "gov", "org", "net", "nv", "state") and len(p[-1]) == 2 else p[-2] if len(p) > 1 else ""
    legal = {"inc", "llc", "corp", "corporation", "co", "company", "incorporated", "ltd", "the"}; core = [x for x in T if x not in legal]
    if p[-1] not in ("com", "org", "gov", "edu", "us"): return False   # anyone can buy the name on another ending
    return len("".join(core)) > 3 and own.replace("-", "") in {"".join(T), "".join(core)}
def closed(text, today=None):
    """True when the page says it is closed or its closing date has passed (12-22: an August city posting was taken for the December one)."""
    import datetime as dt
    today = today or dt.date.today()
    if re.search(r"no longer (available|accepting)|position (?:has been|is) (filled|closed)|job (?:is |has )?expired|posting (?:is |has )?closed", text, re.I): return True
    for m in re.finditer(r"(?i)\b(?:clos(?:ing|es?)(?: date)?|deadline|apply by|posting end(?: date)?|valid through)\W{0,4}(?:(\d{1,2})/(\d{1,2})/(\d{2,4})|(\d{4})-(\d\d)-(\d\d)|([A-Z][a-z]{2})[a-z]*\.? (\d{1,2}),? (\d{4}))", text):
        try: d = dt.date(int(m[3]) + (2000 if int(m[3]) < 100 else 0), int(m[1]), int(m[2])) if m[1] else dt.date(int(m[4]), int(m[5]), int(m[6])) if m[4] else dt.datetime.strptime(f"{m[7]} {m[8]} {m[9]}", "%b %d %Y").date()
        except ValueError: continue
        if d < today: return True
    return False
def find(title, company, k, say=lambda *a: None):
    T, C = set(w(title)), w(company); q = f'{re.sub(r"[()]", " ", title)} {company} Las Vegas careers'
    try: links = [u for pair in zip(*[(x + [""] * 10)[:10] for x in (search(q, k), search(f'"{title}" {company} apply', k))]) for u in pair if u]
    except OSError: return None
    for u in [u for u in dict.fromkeys(links) if u.startswith("https://") and not BOARD.search((urlparse(u).hostname or "") + ".")][:6]:
        try: final, ct, b = linkfetch.fetch(u); page = b[:3_000_000].decode("utf-8", "replace")
        except (ValueError, OSError) as e: say(" no", urlparse(u).hostname, str(e)[:50]); continue
        if "html" not in ct: continue
        ti, co, text, data = words(page); hay = (ti + " " + co + " " + text + " " + final).lower(); head = set(w(ti + " " + text[:300]))
        good = employers_own(final, company) and len(text) > 600 and T and len(T & head) >= 0.8 * len(T) and C and all(c in hay for c in C[:2]) and re.search(r"requirement|qualif|responsib|duties|experience", text, re.I) and not closed(text)
        say(" " + ("YES" if good else "no"), urlparse(final).hostname, "| title words", f"{len(T & head)}/{len(T)}", "| letters", len(text))
        final = clean_url(final); good = good and bool(final) and len(final) <= 400
        host = urlparse(final).hostname or ""; sure = host.endswith(".gov") or tenant_is(final, company)   # otherwise it only "looks like" theirs and its addresses are not passed on
        if good: return {"link": final, "sure": sure, "text": text[:12000], "emails": [] if not sure else [m for m in dict.fromkeys(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text)) if not re.search(r"no-?reply|accommodat|privacy|example|ada@|eeo", m, re.I)][:2]}
    return None
if __name__ == "__main__":
    k = key(); print("key", len(k)); n = 0; tot = 0
    for who in ("jason", "mom"):
        for x in json.loads((Path(__file__).parent / f"leads-{who}.json").read_text())[: int(sys.argv[1])]: tot += 1; print(who, x["title"], "|", x["company"]); n += bool(find(x["title"], x["company"], k, print))
    print("found", n, "of", tot)
