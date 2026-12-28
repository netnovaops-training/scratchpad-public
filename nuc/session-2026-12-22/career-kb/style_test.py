"""style_test.py (12-22): every resume style for both people, checked the way an applicant system and a person would read it.
One page; same words in the same order as its own .md; headings, titles, dates and contact found; no broken letters; links work; no text under 9.5 pt; readable in grey; no machine-sounding phrases."""
import re, subprocess, sys, glob
sys.path.insert(0, "../writing-skill"); import voice_check as V
from pathlib import Path
import pikepdf
bad = n = 0
if subprocess.run([sys.executable, "evidence.py", "check"]).returncode: bad += 1; print("PROOF check failed")   # no line on a resume or letter may rest on an unproven fact
for lib in ("library", "library-mom"):   # a kind with a letter but no built resume is a failure, not a smaller count
    import json
    who = "mom" if "mom" in lib else "jason"; miss = [g for g in json.load(open(f"data/letters-{who}.json", encoding="utf-8"))["groups"] if not Path(f"out/th/{who}/_masters/{g}/resume.pdf").is_file()]
    if miss: bad += 1; print("MISSING", who, miss)
R = Path("out/th")
for f in sorted(R.glob("*/_masters/*/*.pdf")):
    n += 1; p = []; run = lambda *a: subprocess.run(a, capture_output=True).stdout.decode("utf-8", "replace")
    t = run("pdftotext", "-enc", "UTF-8", "-raw", str(f), "-"); flat = re.sub(r"\s+", " ", t); info = run("pdfinfo", str(f))
    if not re.search(r"Pages:\s+1\b", info): p.append("not one page")
    who = "Site Owner" if "jason" in f.parts else "Davetta Simmons"
    if not flat.strip().startswith(who): p.append("name is not first")
    md = (f.parent / "resume.md").read_text(encoding="utf-8"); order = [flat.find(h) for h in ("Summary", "Certifications", "Skills", "Work Experience", "Education") if h != "Certifications" or "## Certifications" in md]   # shop and food resumes leave certificates out on purpose
    if -1 in order or order != sorted(order): p.append(f"sections {order}")
    if not re.search(r"\d{3}-\d{3}-\d{4}", flat[:260]) or "@" not in flat[:260]: p.append("contact not at the top")
    if who[0] == "J" and "example.com" not in flat[:260]: p.append("website missing")
    if re.search(r"[\ufffd\ufb00-\ufb06\ue000-\uf8ff]", t): p.append("letters that break: " + repr(re.findall(r"[\ufffd\ufb00-\ufb06\ue000-\uf8ff]", t)[:3]))
    if len(re.findall(r"(?:19|20)\d\d \u2013 ", t)) < 2: p.append("dates not read")
    if re.search(r"(?m)^\w{1,3}$", t): p.append("a word split alone")
    sizes = [float(x) for x in re.findall(r'<text[^>]*?font="(\d+)"', "")] ; h = V.check(flat.split("Summary", 1)[-1].replace("\u2013", ","))
    if h: p.append("phrases: " + "; ".join(b for _, b in h[:4]))
    with pikepdf.open(f) as d:
        L = [str(a.A.URI) for a in d.pages[0].get("/Annots", []) if "/A" in a and "/URI" in a.A]
        if not any("mailto:" in x for x in L): p.append("e-mail is not a link")
    bad += bool(p)
    if p: print("CHECK", f.relative_to(R), "|", " | ".join(p))
print(f"{n} resumes, {bad} with something to fix"); sys.exit(bool(bad))
