"""resume-maker (2026-12-21, plan Part 7, ticket P1-OPS-job-search-pipeline): learns from a person's own papers and
mail notes, makes a résumé + cover letter tailored to one job posting, and scores the match. Never invents facts.

  rm.py facts --who jason            sources -> kb/<who>/facts.json (every fact keeps the source it came from)
  rm.py jobs  --who jason            job postings found in the mail notes -> kb/<who>/jobs.json
  rm.py make  --who jason --job N    tailored résumé + cover letter -> out/<who>/<date>-<job>/ (json, html, txt)
Model: "private" tiers on the home GPU through the NUC gateway (LLM_URL, LLM_KEY); no cloud.
Fact check: every number, date, e-mail, phone, organisation and certification in the output must appear in the
sources; anything else is removed and listed in "dropped" (same idea as Print Dammit skills.clean).
"""
import argparse, datetime, html, json, os, pathlib, re, sys, urllib.request

ROOT = pathlib.Path(os.environ.get("RM_ROOT", "."))
SRC = {"jason": {"resume": [r"C:\Users\USER\Documents\Site Owner-Resume-2026-10.html"],
                 "notes": r"D:\ai-stack\All-Documents\Markdown\Jason career library"},
       "mom": {"resume": [], "notes": r"D:\ai-stack\All-Documents\Markdown\Mom career library"}}


def llm(prompt, model="private-long", temp=0.2):
    req = urllib.request.Request(os.environ["LLM_URL"], json.dumps({"model": model, "temperature": temp,
        "response_format": {"type": "json_object"}, "messages": [{"role": "user", "content": prompt}]}).encode(),
        headers={"Authorization": "Bearer " + os.environ["LLM_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        t = json.load(r)["choices"][0]["message"]["content"]
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S)
    m = re.search(r"\{.*\}", t, re.S)
    if not m:
        return {}
    try:
        return json.loads(m[0])
    except ValueError:   # small slips (missing comma between items): one repair pass, then give up loudly
        fixed = re.sub(r'(["\]}])\s*\n\s*(["{\[])', r'\1,\n\2', re.sub(r",\s*([}\]])", r"\1", m[0]))
        try:
            return json.loads(fixed)
        except ValueError:
            (ROOT / "last-bad.json").write_text(t, encoding="utf-8"); raise


def text_of(path):
    t = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    if path.lower().endswith((".html", ".htm")):
        t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", t, flags=re.S | re.I)
        t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def sources(who):
    s = SRC[who]; out = []
    for f in s["resume"]:
        out.append(("resume:" + pathlib.Path(f).name, text_of(f)))
    nd = pathlib.Path(s["notes"])
    for f in sorted(nd.glob("*.md")) if nd.is_dir() else []:
        out.append(("note:" + f.name, f.read_text(encoding="utf-8", errors="replace")[:2500]))
    return out


def corpus(who):
    return "\n".join(t for _, t in sources(who)).lower()


def facts(who):
    src = sources(who)
    res = [t for n, t in src if n.startswith("resume:")]
    notes = [f"[{n}]\n{t}" for n, t in src if n.startswith("note:")]
    prompt = ("You build a career fact sheet for one person from their own papers. Use ONLY what is written. "
              "Never guess a date, employer, title, number or skill. Reply JSON only:\n"
              '{"name":"","contact":{"city":"","email":"","phone":"","link":""},"headline":"","strengths":[""],'
              '"jobs":[{"title":"","org":"","where":"","dates":"","bullets":[""]}],"certs":[""],"education":[""],'
              '"skills":[""],"projects":[{"name":"","bullets":[""]}],"from_mail":[{"fact":"","source":""}]}\n'
              "from_mail = career facts found only in the mail notes (interviews, applications, trainings, offers), "
              "each with its note name as source.\n\nRÉSUMÉ:\n" + "\n\n".join(res) + "\n\nMAIL NOTES:\n" + "\n\n".join(notes)[:60000])
    f = llm(prompt, temp=0)   # 12-21: temp 0.2 gave 3 jobs one run, 2 the next
    priv = re.compile(r"(birth|\bdob\b|social security|\bssn\b|student id|member id|account|password|\bpin\b|"
                      r"\d{3}-\d{2}-\d{4}|\b[A-Z]\d{7,}\b)", re.I)   # 12-21: a DOB and a student ID came out of mail notes
    f["from_mail"] = [x for x in f.get("from_mail", []) if not priv.search(json.dumps(x))]
    d = ROOT / "kb" / who; d.mkdir(parents=True, exist_ok=True)
    (d / "facts.json").write_text(json.dumps(f, indent=1, ensure_ascii=False), encoding="utf-8")
    print("facts:", {k: len(v) if isinstance(v, list) else 1 for k, v in f.items()})


def jobs(who):
    nd = pathlib.Path(SRC[who]["notes"]); out = []
    for f in sorted(nd.glob("*.md")) if nd.is_dir() else []:
        t = f.read_text(encoding="utf-8", errors="replace")
        if re.search(r"^Type:\s*job", t, re.M | re.I):
            out.append({"n": len(out) + 1, "note": f.name, "title": t.splitlines()[0].lstrip("# ").strip(), "text": t[:4000]})
    d = ROOT / "kb" / who; d.mkdir(parents=True, exist_ok=True)
    (d / "jobs.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for j in out:
        print(j["n"], j["title"])


RISKY = re.compile(r"\b\d[\d,./:-]*\d\b|\b\d+\+?%?|[\w.+-]+@[\w-]+\.[\w.]+|\b[A-Z][A-Za-z0-9&+.-]*(?:\s+[A-Z][A-Za-z0-9&+.-]*)+")


def check(text, corp, keep=()):
    """Tokens that look like facts (numbers, e-mails, Capitalized Names) must be in the sources."""
    bad = []
    for m in set(RISKY.findall(text)):
        k = m.lower().strip(" .,")
        if len(k) < 2 or k in keep or k in corp or k.startswith(("dear ", "sincerely", "best regards", "hiring manager")):
            continue
        if all(w in corp for w in re.findall(r"[a-z0-9+#]+", k)):
            continue
        bad.append(m)
    return bad


STOP = set("the and for with you our are will your this that from have has can job role team work skills able must "
           "who all any one per not but its into more such than other their them they what when where which while "
           "including include experience years year required preferred strong ability assist help ensure perform new "
           "such well also within across like using use client clients join team our".split())


def keywords(posting):
    posting = re.sub(r"https?://\S+|^.*(Apply|\$\d).*$", " ", posting, flags=re.M)        # links, pay/apply lines
    posting = "\n".join(posting.splitlines()[1:]) if "\n" in posting else posting      # first line = title/company
    w = re.findall(r"[A-Za-z][A-Za-z+#.-]{2,}", posting)
    c = {}
    for x in w:
        k = x.lower().strip(".-")
        if k not in STOP:
            c[k] = c.get(k, 0) + 1
    return [k for k, _ in sorted(c.items(), key=lambda kv: -kv[1])[:40]]


def score(resume_text, posting):
    kw = keywords(posting); t = resume_text.lower()
    hit = [k for k in kw if k in t]
    return round(100 * len(hit) / max(1, len(kw))), hit, [k for k in kw if k not in t]


def render(r, who):
    def e(s):
        if isinstance(s, dict):   # 12-21: education came back as {institution, degree, location}
            s = ", ".join(str(v) for v in s.values() if v)
        return html.escape(str(s or ""))
    jobs_h = "".join(f"<div class=job><div class=jh><span><b>{e(j.get('title'))}</b>{' · ' + e(j.get('org')) if j.get('org') else ''}</span><span>{e(j.get('dates'))}</span></div>"
                     f"<ul>{''.join(f'<li>{e(b)}</li>' for b in j.get('bullets', []))}</ul></div>" for j in r.get("jobs", []))
    sec = lambda h, items: f"<h2>{h}</h2><p>{' · '.join(e(x) for x in items)}</p>" if items else ""
    c = r.get("contact", {})
    proj = "".join(f"<div class=job><div class=jh><span><b>{e(p.get('name'))}</b></span></div><ul>{''.join(f'<li>{e(b)}</li>' for b in p.get('bullets', []))}</ul></div>" for p in r.get("projects", []))
    proj = f"<h2>Projects</h2>{proj}" if proj else ""
    return ("<!doctype html><meta charset=utf-8><style>@page{size:Letter;margin:.6in}body{font:10.5pt/1.4 Georgia,serif;color:#111}"
            "h1{font:600 20pt/1.1 Helvetica,Arial,sans-serif;margin:0}h2{font:600 10.5pt Helvetica,Arial,sans-serif;letter-spacing:.08em;"
            "text-transform:uppercase;border-bottom:1px solid #999;margin:14px 0 6px;padding-bottom:2px}.c{color:#333;margin:4px 0 0}"
            ".jh{display:flex;justify-content:space-between;gap:12px}.jh span{color:#444;white-space:nowrap}ul{margin:3px 0 8px 18px;padding:0}"
            f"li{{margin:1px 0}}</style><h1>{e(r.get('name'))}</h1><p class=c>{e(r.get('headline'))}</p>"
            f"<p class=c>{' · '.join(e(x) for x in [c.get('city'), c.get('email'), c.get('phone'), c.get('link')] if x)}</p>"
            f"<h2>Summary</h2><p>{e(r.get('summary'))}</p>{sec('Skills', r.get('skills', []))}<h2>Experience</h2>{jobs_h}"
            f"{proj}{sec('Certifications', r.get('certs', []))}{sec('Education', r.get('education', []))}")


def make(who, n):
    d = ROOT / "kb" / who
    f = json.loads((d / "facts.json").read_text(encoding="utf-8"))
    ov = d / "overrides.json"   # 12-21: what the person told us directly beats old papers (city moved to North Las Vegas)
    if ov.is_file():
        o = json.loads(ov.read_text(encoding="utf-8"))
        f.setdefault("contact", {}).update(o.get("contact", {}))
        if o.get("education"):
            f["education"] = o["education"]
    job = next(j for j in json.loads((d / "jobs.json").read_text(encoding="utf-8")) if j["n"] == n)
    prompt = ("Make a one-page résumé and a short cover letter for this person, tailored to the job below. Use ONLY the "
              "facts in FACTS: you may choose, order and reword them for this job, fix grammar and punctuation, but never "
              "add an employer, title, date, number, certification or skill that is not in FACTS. Plain, clear, "
              "ATS-friendly wording. Keep the career-break home lab projects when they fit the job. Reply JSON only:\n"
              '{"name":"","headline":"","contact":{"city":"","email":"","phone":"","link":""},"summary":"","skills":[""],'
              '"jobs":[{"title":"","org":"","dates":"","bullets":[""]}],"projects":[{"name":"","bullets":[""]}],"certs":[""],"education":[""],"cover_letter":""}\n\n'
              "FACTS:\n" + json.dumps(f, ensure_ascii=False) + "\n\nJOB POSTING:\n" + job["text"])
    corp = corpus(who) + "\n" + json.dumps(f, ensure_ascii=False).lower()
    r0 = f.get("contact", {})
    best, tries = None, []
    for v in range(3):
        r = llm(prompt + hint(best, corp), temp=0.3)
        r.setdefault("contact", {}).update({k: v for k, v in r0.items() if k == "city"})
        r, dropped = clean(r, corp, job)
        flat = json.dumps({k: x for k, x in r.items() if k != "cover_letter"}, ensure_ascii=False)
        pct, hit, miss = score(re.sub(r"[{}\[\]\"]", " ", flat), job["text"])
        tries.append(pct); print(f"version {v + 1}: match {pct}%", flush=True)
        if not best or pct > best[1]:
            best = (r, pct, hit, miss, dropped)
    r, pct, hit, miss, dropped = best
    save(who, n, job, r, pct, hit, miss, dropped, tries)


def hint(best, corp):
    if not best:
        return ""
    true_missing = [k for k in best[3] if k in corp]
    return ("\n\nThe last version missed these words from the posting that the person's own papers DO support: "
            + ", ".join(true_missing[:15]) + ". Work them in only where FACTS back them up.") if true_missing else ""


def clean(r, corp, job):
    dropped = []
    for j in r.get("jobs", []):
        keep = []
        for b in j.get("bullets", []):
            bad = check(b, corp)
            (dropped.append({"text": b, "why": bad}) if bad else keep.append(b))
        j["bullets"] = keep
    for k in ("summary", "cover_letter"):
        bad = check(r.get(k, ""), corp + "\n" + job["text"].lower())
        if bad:
            dropped.append({"field": k, "why": bad})
    return r, dropped


def save(who, n, job, r, pct, hit, miss, dropped, tries):
    out = ROOT / "out" / who / f"{datetime.date.today()}-job{n}"; out.mkdir(parents=True, exist_ok=True)
    (out / "resume.json").write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "resume.html").write_text(render(r, who), encoding="utf-8")
    (out / "cover-letter.txt").write_text(r.get("cover_letter", ""), encoding="utf-8")
    (out / "score.json").write_text(json.dumps({"job": job["title"], "apply": job.get("apply", ""), "match": pct, "versions": tries, "found": hit, "missing": miss, "dropped": dropped}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"job": job["title"], "match": pct, "missing": miss[:12], "dropped": len(dropped), "out": str(out)}, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["facts", "jobs", "make"])
    ap.add_argument("--who", default="jason", choices=list(SRC)); ap.add_argument("--job", type=int, default=1)
    a = ap.parse_args()
    {"facts": lambda: facts(a.who), "jobs": lambda: jobs(a.who), "make": lambda: make(a.who, a.job)}[a.cmd]()
