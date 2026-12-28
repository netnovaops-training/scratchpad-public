#!/usr/bin/env python3
"""lead_packs.py [--dry] [--max 3] (12-22, P1-OPS-job-alert-packages, NUC cron): the best new jobs from each person's alert mails -> one package each,
sent as a reply to that alert, to the person only (Mom's also to Jason). Holds: job, pay, place, links, who to contact, what they ask for, fit, resume, letter, overview PDF.
Never writes to a company. 3 a day per person. A job is marked done only after its mail went out."""
import argparse, datetime as dt, html, json, os, re, subprocess, sys
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlparse
import find_posting as F, jobs_lib as J
H = Path.home(); T = H / "career-kb-tools"; LED = T / "lead-packs.json"
def fld(t, k): return (re.search(rf"^- {k}: *(.*)$", t, re.M) or [0, ""])[1].strip()
def host_of(u):
    """The site a link really opens, for the reader to see."""
    c = F.clean_url(u); return urlparse(c).hostname if c else "unknown site"
def asks_for(text):
    """The posting's own lines that say what they want, word for word."""
    L = [re.sub(r"^[\s•*·\-–]+", "", x).strip() for x in text.splitlines()]; i = next((n for n, x in enumerate(L) if re.match(r"(?i)(minimum |basic |required |preferred )?(requirements|qualifications|what you.ll need|skills|who you are)", x) and len(x) < 70), None)
    pool = L[i + 1:] if i is not None else [x for x in L if re.search(r"(?i)\b(experience|certif|degree|license|ability to|knowledge of|must)\b", x)]
    return [re.sub(r'^(Required|Preferred)(?=[A-Z0-9])', r'\1: ', x)[:220] for x in pool if 28 < len(x) < 400][:8]
def one(who, x, k, dry):
    x = {**x, "link": F.clean_url(x["link"])}
    if not re.fullmatch(r"(?:[\w-]+\.)*(?:indeed|linkedin|ziprecruiter)\.com", urlparse(x["link"]).hostname or ""): return "link is not from a job site we know"
    kb = H / ("career-kb" if who == "jason" else "career-kb-mom"); post = F.find(x["title"], x["company"], k); full = bool(post)
    text = post["text"] if full else f"{x['title']} at {x['company']}, {x['place']}. {x['pay']}. The full posting was not read. Open the link for the details of this job."
    j = {"title": x["title"][:100], "company": x["company"][:60], "place": x["place"], "pay": x["pay"], "posted": x["date"], "source": "Job alert email", "apply": (post["link"] if full else x["link"]) if len(post["link"] if full else x["link"]) <= 400 else re.sub(r"&.*", "", x["link"])[:400], "text": text, "group": (J.group(x["title"]) or "helpdesk") if who == "jason" else "general"}
    if len(x["link"]) > 400 and not full: j["apply"] = ""   # a cut tracking link would not open; the mail carries the whole one
    if not J.safe_header(j): return "header refused"
    import packs as PK
    if json.loads((T / f"library-{who}.json").read_text(encoding="utf-8")).get("no_car") and PK.NEEDS_CAR.search(f"# {x['title']}\n{text}"): return "skipped: needs your own car"
    n = J.filename(j); f = kb / "jobs" / n; md = re.sub(r"^- Status: blocked$", "- Status: new", J.md(j), count=1, flags=re.M)
    if not full: md = md.replace("\n- Source:", "\n- Version: general\n- Source:", 1)
    f.write_text(md, encoding="utf-8"); r = subprocess.run([sys.executable, str(T / "packs.py"), "make", "--who", who, "--job", n], env={**os.environ, "KB_WHO": who}, capture_output=True, text=True, timeout=400)
    out = H / "career-packs" / who / f.stem
    if r.returncode or not (out / "resume.pdf").is_file(): f.unlink(missing_ok=True); return "no papers: " + (r.stderr or r.stdout)[-160:]
    t = f.read_text(encoding="utf-8"); m = fld(t, "Match"); fit = (re.search(r"\d+", m) or ["0"])[0]; miss = (re.search(r"missing: (.*?)\)", m) or [0, ""])[1]; stop = J.blocker(text) if full else ""; e = html.escape
    rows = [("Job", x["title"]), ("Company", x["company"]), ("Place", x["place"]), ("Pay", x["pay"] or "not listed"), ("Seen in your email", x["date"])]
    rows += [("Fit", f"{fit}%" + (f". Not proven yet: {miss}" if miss else "")), ("Watch out", stop)] if full else [("Fit", "not scored, because the full posting couldn't be read")]
    hours, perks = J.extras(text) if full else ("", "")
    rows += [("Hours", hours or ("The posting doesn't say." if full else "Not known yet. Look on the job page.")), ("Benefits", perks or ("The posting doesn't list any." if full else "Not known yet. Look on the job page."))]
    rows += [("Who to contact", ", ".join(post["emails"]) if full and post["emails"] else "The posting names no one. Apply through the link." if full else "Not known yet. Look on the job page.")]
    rows = [(a, b) for a, b in rows if b]; need = asks_for(text) if full else []; links = ([("Posting on a hiring site" if post["sure"] else "Looks like the company's own site. Check it", post["link"])] if full else []) + [("The link from your email", x["link"])]
    todo = ["Read the résumé and letter.", "Open the job and check it is still open."] + ([] if full else ["These papers are a general version. For papers made for this exact job, press Job helper in Chrome on the job page, or paste the description into My jobs on Print Dammit."]) + ["Attach both files and apply. Nothing has been sent to the company."]
    if who == "mom": todo.insert(1, "Check that each certificate you list is still current.")
    import company_check as K
    co = K.check(x["company"], key=k); say = K.line(co)
    if say: rows.append(("What workers say", say + (". Watch for: " + "; ".join(w["what"].lower() for w in co["watch"][:3]) if co["watch"] else "") + ". These are other people's opinions, found by company name. Make sure it is the same company."))
    if say and co["watch"]: todo.insert(0, "Ask them: " + " ".join(w["ask"] for w in co["watch"][:3]))
    if x.get("applied"): todo.insert(0, f"You applied to this company before ({x['applied']}).")
    ans = [[a, b.strip()] for a, b in re.findall(r"^- \*\*(.+?):?\*\* *(.*)$", (kb / "packs" / f.stem / "answers.md").read_text(encoding="utf-8"), re.M) if "[YOU]" not in b and "cover letter" not in b][:9]
    def thumb(k):
        r = subprocess.run(["docker", "exec", "-i", THUMB, "pdftoppm", "-jpeg", "-jpegopt", "quality=72", "-scale-to", "300", "-singlefile", "-"], input=(out / f"{k}.pdf").read_bytes(), capture_output=True, timeout=60); return r.stdout if r.stdout[:3] == b"\xff\xd8\xff" else b""
    pics = [(k, a, thumb(k)) for k, a in (("resume", "Résumé"), ("cover", "Letter"))]
    show = "".join(f"<td style='padding:0 14px 8px 0;font-size:13px'><img src='cid:{k}@job' width='116' alt='Small picture of the {a.lower()}' style='display:block;border:1px solid #bbb'>{a}, attached</td>" for k, a, b in pics if b)
    body = lambda big: ("<h1 style='margin:0 0 8px;font-size:22px'>" + e(f"{x['title']}, {x['company']}") + "</h1><table style='border-collapse:collapse'>" + "".join(f"<tr><td style='padding:4px 14px 4px 0;vertical-align:top;white-space:nowrap'><b>{e(a)}</b></td><td style='padding:4px 0'>{e(b)}</td></tr>" for a, b in rows) + "</table>"   # noqa: E731
        + (f"<table style='margin-top:14px'><tr>{show}</tr></table>" if show and not big else "") + "<h2 style='font-size:17px;margin:16px 0 4px'>Links</h2>" + "".join(f"<p style='margin:4px 0'><a href=\"{e(u)}\">{e(a)}</a> (opens {e(host_of(u))})" + (f"<br><span style='color:#444;font-size:12px'>{e(re.sub(r'[?].*', '', u)[:110])}</span>" if big else "") + "</p>" for a, u in links)
        + ("<h2 style='font-size:17px;margin:16px 0 4px'>What they ask for, in their words</h2><ul>" + "".join(f"<li>{e(a)}</li>" for a in need) + "</ul>" if need else "") + "<h2 style='font-size:17px;margin:16px 0 4px'>To apply</h2><ol>" + "".join(f"<li>{e(a)}</li>" for a in todo) + "</ol>"
        + "<h2 style='font-size:17px;margin:16px 0 4px'>Answers for the form</h2>" + "".join(f"<p style='margin:5px 0'><b>{e(a)}</b><br>{e(b)}</p>" for a, b in ans))
    os.environ["KB_WHO"] = who; import packs as P
    over = P.pdf("<!doctype html><html lang=en><meta charset=utf-8><title>Job overview</title><style>@page{size:Letter;margin:.7in}body{font:11.5pt/1.4 'Liberation Serif',serif;color:#000}li,p,tr{break-inside:avoid}h2{break-after:avoid}a{color:#16324f}</style><body>" + body(True) + "</body></html>")
    sys.path.insert(0, str(H / "learning-src")); import weekly_email as W
    M = EmailMessage(); M["From"] = f"Career helper <{W.GMAIL}>"; M["To"] = ", ".join([W.GMAIL] if who == "jason" else [MOM, W.GMAIL]); M["Subject"] = ("Re: " + re.sub(r"^(re: *)+", "", x["subject"], flags=re.I)) if x.get("mid") and x.get("subject") else f"Ready to apply: {x['title']}, {x['company']}"
    if re.fullmatch(r"<[^<>\s]+@[^<>\s]+>", x.get("mid") or ""): M["In-Reply-To"] = x["mid"]; M["References"] = x["mid"]
    M.set_content("\n".join([f"{x['title']}, {x['company']}", ""] + [f"{a}: {b}" for a, b in rows] + [""] + [f"{a}: {u}" for a, u in links] + ["", "To apply:"] + [f"{n}. {a}" for n, a in enumerate(todo, 1)])); M.add_alternative("<div style='font:16px/1.5 Arial,sans-serif;max-width:640px'>" + body(False) + "</div>", subtype="html")
    for k_, a_, b_ in pics:
        if b_: M.get_payload()[-1].add_related(b_, maintype="image", subtype="jpeg", cid=f"<{k_}@job>")
    nm = "Site Owner" if who == "jason" else "Davetta-Simmons"; co = re.sub(r"[^A-Za-z0-9]+", "-", x["company"]).strip("-")[:28]
    for a, b in ((f"{nm}-Resume-{co}.pdf", (out / "resume.pdf").read_bytes()), (f"{nm}-Cover-Letter-{co}.pdf", (out / "cover.pdf").read_bytes()), (f"Job-Overview-{co}.pdf", over)): M.add_attachment(b, maintype="application", subtype="pdf", filename=a)
    if dry: (T / "dry").mkdir(exist_ok=True); (T / "dry" / f"{f.stem}.eml").write_bytes(M.as_bytes()); f.unlink(); return "dry, " + ("full posting" if full else "general") + " " + f.stem
    W.smtp_send(M); f.write_text(re.sub(r"^- Status: packed$", "- Status: sent", t, count=1, flags=re.M), encoding="utf-8"); return "sent, " + ("full posting" if full else "general")
MOM = "user5@example.com"; THUMB = "paperless-ngx"
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dry", action="store_true"); ap.add_argument("--max", type=int, default=3); ap.add_argument("--who"); a = ap.parse_args()
    led = json.loads(LED.read_text()) if LED.is_file() else {}; today = dt.date.today().isoformat(); k = F.key()
    if not k: sys.exit("no search key; next run tries again")
    for who in (a.who,) if a.who else ("jason", "mom"):
        if json.loads((T / f"library-{who}.json").read_text(encoding="utf-8")).get("no_email"): continue   # Jason 12-22: no job mail; new jobs still list on My jobs
        f = T / f"leads-{who}.json"; left = a.max - sum(v.get("day") == today and v["who"] == who and v["ok"] for v in led.values())
        for x in json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []:
            if left <= 0: break
            if f"{who}/{x['id']}" in led or not re.search(r"\bNV\b|las vegas|henderson|remote", x["place"], re.I) or led.get(f"{who}/{x['id']}/tries", {}).get("n", 0) > 2: continue
            try: r = one(who, x, k, a.dry)
            except (OSError, ValueError, subprocess.SubprocessError) as z: r = "failed: " + type(z).__name__ + " " + str(z)[:100]
            print(json.dumps({"who": who, "job": x["id"], "result": r}), flush=True); ok = r.startswith(("sent", "dry")); left -= ok
            if not a.dry:
                if ok: led[f"{who}/{x['id']}"] = {"who": who, "day": today, "ok": True}
                else: led[f"{who}/{x['id']}/tries"] = {"who": who, "day": "", "ok": False, "n": led.get(f"{who}/{x['id']}/tries", {}).get("n", 0) + 1}
                tmp = LED.with_suffix(".tmp"); tmp.write_text(json.dumps(led)); tmp.replace(LED)
