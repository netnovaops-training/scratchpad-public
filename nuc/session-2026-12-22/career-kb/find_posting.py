"""find_posting.py (12-22, P1-OPS-job-alert-packages): the employer's own page for a job seen in an alert mail. Search (Serper, job title + company only, nothing personal),
then read at most 4 pages politely. Job boards that refuse programs are never opened. A page counts only when it names the company and the job title."""
import html, json, re, subprocess, sys, urllib.request
from pathlib import Path
from urllib.parse import urlparse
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
ATS = re.compile(r"(^|\.)(greenhouse\.io|lever\.co|myworkdayjobs\.com|applytojob\.com|governmentjobs\.com|icims\.com|smartrecruiters\.com|ashbyhq\.com|oraclecloud\.com|paylocity\.com|paycomonline\.net|ultipro\.com|ukg\.com|adp\.com|bamboohr\.com|breezy\.hr|jobvite\.com|usajobs\.gov|workable\.com|taleo\.net|successfactors\.com|rippling\.com|isolvedhire\.com|applicantpro\.com|paycor\.com|dayforcehcm\.com)$", re.I)
def employers_own(url, C):
    """The employer's site or its hiring system. Copycat job sites are not trusted with being the posting."""
    h = (urlparse(url).hostname or "").lower(); return bool(ATS.search(h)) or any(len(c) > 3 and c in h for c in C[:2])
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
        good = employers_own(final, w(company)) and len(text) > 600 and T and len(T & head) >= 0.8 * len(T) and C and C[0] in hay and re.search(r"requirement|qualif|responsib|duties|experience", text, re.I) and not closed(text)
        say(" " + ("YES" if good else "no"), urlparse(final).hostname, "| title words", f"{len(T & head)}/{len(T)}", "| letters", len(text))
        if good: return {"link": final[:400], "text": text[:12000], "emails": [m for m in dict.fromkeys(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text)) if not re.search(r"no-?reply|accommodat|privacy|example|ada@|eeo", m, re.I)][:2]}
    return None
if __name__ == "__main__":
    k = key(); print("key", len(k)); n = 0; tot = 0
    for who in ("jason", "mom"):
        for x in json.loads((Path(__file__).parent / f"leads-{who}.json").read_text())[: int(sys.argv[1])]: tot += 1; print(who, x["title"], "|", x["company"]); n += bool(find(x["title"], x["company"], k, print))
    print("found", n, "of", tot)
