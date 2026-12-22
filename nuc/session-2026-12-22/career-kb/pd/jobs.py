"""jobs.py (12-22, P1-OPS-career-kb-5): "My jobs" card on Print Dammit. Each person sees only their own packs.
The NUC writes /data/jobs/<who>.json and the PDFs; this page only marks a job Applied / Interview / Skip, kept in
/data/jobs/status.json, which the NUC reads back. Nothing here can apply to a job."""
import json
import re
import threading
import time
from pathlib import Path

DIR = Path("/data/jobs")
STATUS = DIR / "status.json"
LOCK = threading.Lock()
EMAIL = {"user5@example.com": "mom", "user1@example.com": "jason", "user3@example.com": "jason"}
MARKS = ("applied", "interview", "skipped", "")


def _load(p, empty):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty


def _jobs(who):
    return [j for j in _load(DIR / f"{who}.json", []) if re.fullmatch(r"[0-9a-f]{8}", str(j.get("id", "")))]


def _name(me, jid, kind):
    """Download name an employer can read: Site Owner-Resume-Company."""
    co = next((j.get("company", "") for j in _jobs(me) if j["id"] == jid), "")
    who = {"jason": "Site Owner", "mom": "Davetta-Simmons"}[me]
    return "-".join(x for x in (who, {"resume": "Resume", "cover": "Cover-Letter"}[kind], re.sub(r"[^A-Za-z0-9]+", "-", co).strip("-")[:30]) if x)


def get(h, path, email):
    """True if handled. Anyone but Mom and Jason gets 403; a person never sees the other's jobs."""
    if path != "/api/jobs" and not path.startswith("/api/jobs/"):
        return False
    me = EMAIL.get(email or "")
    if not me:
        h.send(403, {"error": "no"})
        return True
    path, _, qs = path.partition("?")
    save = "save=1" in (qs or getattr(h, "path", "").partition("?")[2])
    m = re.fullmatch(r"/api/jobs/([0-9a-f]{8})/(resume|cover)\.(pdf|docx)", path)
    if m and any(j["id"] == m[1] for j in _jobs(me)):
        f = DIR / me / f"{m[1]}-{m[2]}.{m[3]}"
        if f.is_file():
            b = f.read_bytes()
            h.send_response(200)
            h.send_header("Content-Type", "application/pdf" if m[3] == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            h.send_header("Content-Disposition", f'{"inline" if m[3] == "pdf" and not save else "attachment"}; filename="{_name(me, m[1], m[2])}.{m[3]}"')
            h.send_header("Content-Length", str(len(b)))
            h.send_header("Cache-Control", "no-store")
            h.end_headers()
            h.wfile.write(b)
            return True
    if path != "/api/jobs":
        h.send(404, {"error": "not found"})
        return True
    marks = _load(STATUS, {}).get(me, {})
    leads = [x for x in _load(DIR / f"{me}-leads.json", []) if isinstance(x, dict) and str(x.get("link", "")).startswith("https://")][:15]
    h.send(200, {"me": me, "leads": leads, "jobs": [{**j, "mark": marks.get(j["id"], {}).get("mark", "")} for j in _jobs(me)]})
    return True


def read_link(link):
    """Job page -> (title, company, text). Uses the page's own JobPosting data when it has it, else its readable text.
    Sites that refuse programs (Indeed) are not worked around: the person is asked to paste the description instead."""
    import html
    import linkfetch
    import readable
    url, ctype, body = linkfetch.fetch(link)
    page = body[:3_000_000].decode("utf-8", "replace")
    plain = lambda t: html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<(br|/p|/li|/h\d|/div)[^>]*>", "\n", html.unescape(str(t or ""))))).strip()  # noqa: E731
    for raw in re.findall(r"(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page):
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        for x in (d if isinstance(d, list) else d.get("@graph", [d]) if isinstance(d, dict) else []):
            if isinstance(x, dict) and x.get("@type") == "JobPosting":
                o = x.get("hiringOrganization")
                return plain(x.get("title")), plain(o.get("name") if isinstance(o, dict) else o), plain(x.get("description"))
    title, text, _ = readable.extract(page)
    title = re.sub(r"(?i)^(job application for|apply for|careers?:?) ", "", plain(title))
    m = re.search(r"(.+?) (?:at|@|\|) (.+)", plain(title))
    return (m[1], m[2], plain(text)) if m else (plain(title), "", plain(text))


def ask(h, b, email):
    """A job the person pasted. Kept as a small file; the NUC picks it up within 2 minutes and makes the pack."""
    me = EMAIL.get(email or "")
    clean = lambda k, n: " ".join(str(b.get(k) or "").split())[:n]
    text, link = str(b.get("text") or "").strip()[:12000], clean("link", 400)
    title, company = clean("title", 100), clean("company", 60)
    if me and link.startswith("https://") and len(text) < 80:
        try:
            t, c, text = read_link(link)
        except (ValueError, KeyError, TypeError):
            t = c = text = ""
        title, company, text = title or " ".join(t.split())[:100], company or " ".join(c.split())[:60], text[:12000]
        if len(text) < 300:
            h.send(422, {"error": "This site won't let me read the job. Open it, copy the job description, and paste it in the box.", "need": "text", "title": title, "company": company})
            return
        if not title or not company:
            h.send(422, {"error": "I read the job. Just fill in the job title and company, then tap the button again.", "need": "names", "title": title, "company": company, "text": text})
            return
    if not me or not title or not company or len(text) < 80:
        h.send(400, {"error": "Fill in the job title and company, and paste the whole job description."})
        return
    if link and not re.fullmatch(r"https://[^\\s<>\"]+", link):
        link = ""
    with LOCK:
        d = DIR / "asks"
        d.mkdir(parents=True, exist_ok=True)
        if len(list(d.glob("*.json"))) >= 10:
            h.send(429, {"error": "10 jobs are already waiting. Try again in a few minutes."})
            return
        n = f"{int(time.time() * 1000)}-{me}"
        tmp = d / (n + ".tmp")
        tmp.write_text(json.dumps({"who": me, "title": title, "company": company, "link": link, "text": text}), encoding="utf-8")
        tmp.replace(d / (n + ".json"))
    h.send(200, {"ok": True, "title": title, "company": company})


def post(h, b, email):
    me, jid, mark = EMAIL.get(email or ""), str(b.get("id") or ""), b.get("mark")
    if not me or mark not in MARKS or not any(j["id"] == jid for j in _jobs(me)):
        h.send(400, {"error": "bad request"})
        return
    with LOCK:
        d = _load(STATUS, {})
        d.setdefault(me, {})[jid] = {"mark": mark, "at": int(time.time())}
        tmp = STATUS.with_suffix(".tmp")
        tmp.write_text(json.dumps(d))
        tmp.replace(STATUS)
    h.send(200, {"ok": True})
