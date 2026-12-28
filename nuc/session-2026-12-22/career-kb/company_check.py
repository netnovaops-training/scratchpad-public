#!/usr/bin/env python3
"""company_check.py "Company" [city] (12-22): what is publicly said about an employer, before applying. Reads ordinary search results only (company name, nothing personal);
Glassdoor and Indeed refuse programs, so their pages are never opened: the person taps the link. Ratings and quotes are other people's opinions and are labelled so. Kept 30 days."""
import json, re, sys, time, urllib.request
from pathlib import Path
from urllib.parse import urlparse
import find_posting as F
C = Path(__file__).resolve().parent / "company-cache.json"
SITES = {"glassdoor.com": "Glassdoor", "indeed.com": "Indeed", "bbb.org": "Better Business Bureau", "comparably.com": "Comparably", "reddit.com": "Reddit"}
WATCH = [("Pay may be commission only", r"commission[- ]only|only commission|100% commission|strictly commission|no (?:base|hourly)", "Is there a base hourly wage, or is it commission only?"), ("Selling door to door", r"door[- ]to[- ]door|\bd2d\b", "Is it in a store, at events, or door to door?"),
         ("Reviewers use words like scam or pyramid", r"\bscam|pyramid|\bmlm\b|multi-?level", "Can I see the pay plan in writing before I decide?"), ("Unpaid training or hours", r"unpaid (?:training|over ?time|hours|time)|not paid for|without pay", "Is all training and time paid?"),
         ("Independent contractor work", r"\b1099\b|independent contractor", "Am I a W-2 employee or a contractor?"), ("Long or hard hours", r"long (?:hours|days)|1[0-4][- ]hour|(?:6|six) days|understaff|burn ?out|standing for", "What does a normal week look like?"), ("People leave often", r"turnover|high turn", "How long do people usually stay?"),
         ("Pay complaints", r"(?:low|poor|terrible|bad|minimum) pay|underpaid|late pay|pay (?:is|was) (?:low|bad|poor)", "What do people in this job really take home?"), ("Mostly negative interviews", r"negative interview", "What are the steps from here to an offer?")]
GOOD = [("Good people to work with", r"good people|great (?:team|people|coworkers|co-workers)|friendly|supportive"), ("Good benefits", r"(?:good|great|excellent) benefits"), ("Room to grow", r"advancement|room to grow|growth|promot(?:e|ion)"), ("Good training", r"(?:good|great|paid) training"), ("Flexible hours", r"flexible")]
def num(x):
    try: return float(str(x).replace(",", ""))
    except ValueError: return None
def about(h, T):
    """A result counts only when its title names this company, not a similar one."""
    t = " " + " ".join(re.findall(r"[a-z0-9]+", h.get("title", "").lower().replace("'", ""))) + " "; return " " + " ".join(T) + " " in t
def check(company, city="Las Vegas", key=None):
    name = re.sub(r"\s+", " ", re.sub(r"[^\w .,&'-]", " ", company)).strip()[:80]; T = [x for x in re.findall(r"[a-z0-9]+", name.lower().replace("'", "")) if x not in ("inc", "llc", "corp", "corporation", "co", "ltd", "incorporated", "the")]
    if not T: return {}
    cid = " ".join(T); cache = json.loads(C.read_text(encoding="utf-8")) if C.is_file() else {}; old = cache.get(cid)
    if old and time.time() - old["at"] < 30 * 86400: return old
    k = key or F.key()
    if not k: return old or {}
    H = []
    for q in (f"{name} employee reviews glassdoor indeed", f"{name} {city} BBB complaints working there pay"):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://google.serper.dev/search", data=json.dumps({"q": q, "num": 10}).encode(), headers={"X-API-KEY": k, "Content-Type": "application/json"}), timeout=30) as r: H += json.load(r).get("organic", [])
        except (OSError, ValueError): pass
    if not H: return old or {}
    ok = [h for h in H if about(h, T)]; site = lambda h: next((n for d, n in SITES.items() if re.search(r"(^|\.)" + re.escape(d) + "$", urlparse(h.get("link", "")).hostname or "")), "")   # noqa: E731
    ok = [h for h in ok if site(h) and F.clean_url(re.sub(r"^http:", "https:", h.get("link", "")))]; R = {}
    for h in ok:
        s = site(h); m = re.search(r"([1-5]\.\d) out of 5(?: stars)?,? based on (?:over )?([\d,]+)", h.get("snippet", "")); r, n = (num(h.get("rating")), num(h.get("ratingCount"))) if h.get("rating") else (num(m[1]), num(m[2])) if m else (None, None)
        if s in ("Glassdoor", "Indeed", "Comparably") and r and r <= 5 and n and (s not in R or n > R[s]["count"]): R[s] = {"site": s, "rating": r, "count": int(n), "link": F.clean_url(re.sub(r"^http:", "https:", h["link"]))}
    rec = next((m[1] for h in ok for m in [re.search(r"(\d{1,3})% of [^.]{3,90}? (?:employees )?would recommend", h.get("snippet", ""))] if m), "")
    def hit(rx, good=False):
        """First result whose own words match. The quote is the part that matched; praise is only taken from text with no complaint in it."""
        for h in ok:
            ti, sn = re.sub(r"\s+", " ", h.get("title", "")), re.sub(r"\s+", " ", h.get("snippet", "")); src = next((x for x in (sn, ti) if re.search(rx, x, re.I)), "")
            if good: src = re.split(r"(?i)\bcons:", src)[0]
            if not src or not re.search(rx, src, re.I) or (good and re.search(r"(?i)\b(?:poor|poorly|mislead\w*|lack|no|not|never|bad|worst|terrible|less|don'?t|isn'?t|scam)\b", src)): continue
            return {"quote": src[:220], "site": site(h), "link": F.clean_url(re.sub(r"^http:", "https:", h["link"]))}
    out = {"at": int(time.time()), "company": name, "ratings": sorted(R.values(), key=lambda x: -x["count"]), "recommend": rec, "watch": [{"what": w, "ask": a, **x} for w, rx, a in WATCH for x in [hit(rx)] if x], "good": [{"what": w, **x} for w, rx in GOOD for x in [hit(rx, True)] if x],
           "read": [{"site": site(h), "title": re.sub(r"\s+", " ", h["title"])[:90], "link": F.clean_url(re.sub(r"^http:", "https:", h["link"]))} for h in ok][:4]}
    cache = json.loads(C.read_text(encoding="utf-8")) if C.is_file() else {}; cache[cid] = out; tmp = C.with_suffix(".tmp"); tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8"); tmp.replace(C); return out
def line(c):
    """One plain line for cards and mail."""
    if not c or not (c.get("ratings") or c.get("watch") or c.get("good")): return ""
    return "; ".join([f"{r['site']} {r['rating']} of 5 ({r['count']:,} reviews)" for r in c["ratings"][:2]] + ([f"{c['recommend']}% would recommend it"] if c["recommend"] else [])) or "No rating found"
def fill():
    """Look up every company that has papers ready, so the job cards can show it. Kept answers cost nothing."""
    H = Path.home(); seen = {}
    for kb in ("career-kb", "career-kb-mom"):
        for j in sorted((H / kb / "jobs").glob("*.md")):
            if (H / kb / "packs" / j.stem).is_dir():
                co = j.read_text(encoding="utf-8").splitlines()[0].rpartition(" - ")[2].strip()
                if co: seen[co] = 1
    for co in seen: print(f"{co[:45]:46}{line(check(co)) or '-'}")
if __name__ == "__main__":
    if sys.argv[1:] == ["--all"]: fill()
    else: print(json.dumps(check(sys.argv[1], *(sys.argv[2:3])), indent=1, ensure_ascii=False))
