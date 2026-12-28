"""jobs_lib.py (12-22): one posting -> one small jobs/*.md. Shared by the Indeed import (PC, Claude session) and the
daily feed pull (NUC cron). The posting's own words are data: nothing in them is ever run or obeyed."""
import hashlib, html, re

GROUPS = [("cyber", r"\b(soc|cyber|security (analyst|engineer|operations)|threat|infosec|vulnerability|incident response|grc|noc|network (tech|admin|engineer|analyst|support))"),
          ("sysadmin", r"\b(sys(tems?)? ?admin|systems? (administrator|engineer)|devops|linux|platform engineer|site reliability|sre|cloud (engineer|admin|support)|infrastructure|automation|ai ops|configuration management)"),
          ("av", r"\b(audio|audiovisual|a/?v|event tech)"),
          ("helpdesk", r"\b(help ?desk|service desk|desktop support|it support|technical support|tech support|support (specialist|technician|engineer|analyst)|information technology)")]
SENIOR = re.compile(r"\b(senior|sr\.?|principal|staff|lead (engineer|architect)|architect|director|head of|manager|vp|iii|iv)\b", re.I)


def group(title):
    for g, p in GROUPS:
        if re.search(p, title, re.I):
            return g
    return ""


NOT = re.compile(r"full.?stack|developer|software engineer|front.?end|back.?end|\bqa\b|bilingual|sales|customer (support|success)|machine learning", re.I)


def blocker(text):
    """A hard requirement Jason does not have (tested on ManTech + Indigo IT 12-22): say so instead of making a pack."""
    if re.search(r"(must have|requires?|current|possess|hold)[^.\n]{0,40}\b(ts/sci|top secret)|current/active ts|active (dod )?(secret|top secret|ts)\b[^.\n]{0,20}clearance", text, re.I):
        return "needs an active security clearance"
    if re.search(r"\b(?:[5-9]|1\d)\+? ?(?:\+|or more)? ?years", text) and not re.search(r"\b[0-3]\s?(?:-|–|\+|to)", text):
        return "asks for 5+ years"
    return ""


def plain(t):
    t = re.sub(r"(?i)<(br|/p|/li|/h\d|/div)[^>]*>", "\n", t or "")
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", t)).strip()


def slug(s, n=40):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:n].strip("-")


def job_id(company, title, place):
    return hashlib.sha256(f"{company}|{title}|{place}".lower().encode()).hexdigest()[:8]


def safe_header(j):
    """False when a feed's own header fields would trip kb_check (one such file would stop every later publish)."""
    h = " | ".join(str(j.get(k) or "") for k in ("title", "company", "place", "pay"))
    return len(h) < 500 and len(str(j.get("apply") or "")) <= 400 and not re.search(r"@\w|\d(?:[ -]?\d){8,}|pass://|(?i:password|token|api.?key)\s*[:=]", h) and not re.search(r"[\s<>\"]|\d{9,}", str(j.get("apply") or ""))


HOURS = re.compile(r"(?i)\b(full[- ]?time|part[- ]?time|per diem|on[- ]call|(?:day|evening|night|overnight|weekend|rotating|swing|graveyard|1st|2nd|3rd|first|second|third) shifts?|\d{1,2} ?(?:-|–|to) ?\d{1,2} hours|\d{1,2}\+? ?(?:hours|hrs) (?:a|per|/) ?week|mon(?:day)?\s?(?:-|–|to|through)\s?(?:fri|sat|sun)(?:day)?|\d{1,2}(?::\d\d)? ?[ap]\.?m\.? ?(?:-|–|to) ?\d{1,2}(?::\d\d)? ?[ap]\.?m\b|24/7)")
PERKS = [("Health insurance", r"\b(health|medical) (?:insurance|coverage|benefits|plan)|medical, dental"), ("Dental", r"\bdental\b"), ("Vision", r"\bvision (?:insurance|coverage|plan|care)|dental,? (?:and |& )?vision"), ("Retirement (401k)", r"\b401\s?\(?k|\b403\s?\(?b|\bpension\b|retirement (?:plan|savings|benefit)|\bPERS\b"), ("Paid time off", r"paid time off|\bPTO\b|paid (?:vacation|holidays|sick)|vacation (?:time|days|pay)"),
         ("Tuition help", r"tuition|education(?:al)? (?:assistance|reimburse)"), ("Life insurance", r"life insurance"), ("Paid training", r"paid training|training (?:is )?provided"), ("Bonus", r"\b(?:sign[- ]on|annual|performance|referral|retention) bonus"), ("Mileage or gas pay", r"mileage|gas (?:card|reimburse)|fuel (?:card|reimburse)"), ("Remote work", r"\bwork from home\b|fully remote|100% remote|remote (?:work|position|role)"), ("Free meals", r"(?:free|employee) meals?"), ("Company vehicle", r"company (?:vehicle|car|van)|vehicle provided")]
def extras(text):
    """(hours, benefits) a posting states in its own words. Nothing found = empty; never a guess."""
    h = []
    for m in HOURS.finditer(text):
        x = re.sub(r"\s+", " ", m[0]).strip(); x = x[0].upper() + x[1:]
        if x.lower().replace("-", " ") not in [y.lower().replace("-", " ") for y in h]: h.append(x)
    no = re.search(r"(?i)no benefits|benefits (?:are )?not (?:offered|provided|included)|1099|independent contractor", text)
    return ", ".join(h[:5]), ", ".join(n for n, p in PERKS if re.search(p, text, re.I)) or ("None listed; this is contractor work" if no else "")


def md(j):
    """Posting as .md. Phones and e-mails are cut (the apply link is the way in); text capped so the file stays small."""
    text = re.sub(r"(?<!\d)\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)", "[phone]", re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", plain(j["text"])))
    b = blocker(text); hours, perks = extras(text)
    j = {k: re.sub(r"\s+", " ", str(v or "")).strip() if k != "text" else v for k, v in j.items()}   # one line each: a feed title with a line break could forge "- Status:"
    return (f"# {j['title']} - {j['company']}\n\n- Status: {'blocked' if b else 'new'}\n- Match: ?\n- Group: {j['group']}\n- Place: {j['place']}\n"
            f"- Pay: {j.get('pay') or 'not listed'}\n- Posted: {j['posted']}\n- Source: {j['source']}\n- Apply: {j['apply']}\n"
            + (f"- Hours: {hours}\n" if hours else "") + (f"- Benefits: {perks}\n" if perks else "") + (f"- Blocker: {b}\n" if b else "") + f"\n## Posting\n\n{text[:5500]}\n")


def filename(j):
    return f"{slug(j['company'], 24)}-{slug(j['title'])}-{job_id(j['company'], j['title'], j['place'])}.md"
