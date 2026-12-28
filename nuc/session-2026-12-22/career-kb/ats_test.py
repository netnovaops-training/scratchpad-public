"""ats_test.py DIR... (12-22): reads each resume the way an applicant system does (plain text from the PDF and the Word file) and checks
that name, e-mail, phone, standard headings, every job with its dates, and reading order come out right and both files say the same."""
import json, re, subprocess, sys
from pathlib import Path
from docx import Document
HEAD = ["Summary", "Certifications", "Skills", "Work Experience", "Education"]; bad = 0
norm = lambda t: re.sub(r"\s+", " ", re.sub(r"(?<=\w)-\s+(?=[a-z])", "-", re.sub("[\u2022\uf0b7]", " ", t.replace("\u2013", "-")))).strip()  # noqa: E731  a word split at a hyphen is still one word
for d in map(Path, sys.argv[1:]):
    pdf = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(d / "resume.pdf"), "-"], capture_output=True).stdout.decode("utf-8")
    D = Document(str(d / "resume.docx")); doc = "\n".join(p.text for p in D.paragraphs); md = (d / "resume.md").read_text(encoding="utf-8")
    for kind, t in (("pdf", pdf), ("docx", doc)):
        n = norm(t); L = [x.strip() for x in t.splitlines() if x.strip()]; e = []
        if L[0] != "Site Owner": e.append("name not first")
        if "user3@example.com" not in n or "555-0127" not in n: e.append("contact")
        at = [next((i for i, x in enumerate(L) if x == h), -1) for h in HEAD]
        if -1 in at or at != sorted(at): e.append(f"headings {at}")
        for ti, org, dt in re.findall(r"^### (.+?), (.+?) \(([^;)]+)", md.split("## Projects")[0], re.M):
            if not re.search(re.escape(ti) + r", " + re.escape(org) + r"\s*" + re.escape(dt), n): e.append("job line: " + ti)
        miss = [b[:40] for b in re.findall(r"^- (.+?)(?: <!--.*)?$", md, re.M) if norm(re.sub(r"\*\*", "", b)) not in n]
        if miss: e.append(f"lost lines {miss}")
        if re.search(r"[ﬀ-ﬆ�]", t): e.append("odd characters")
        bad += bool(e); print("PASS" if not e else "FAIL", d.name, kind, len(n.split()), "words", e or "")
    if D.tables or any(s.header.paragraphs[0].text or s.footer.paragraphs[0].text for s in D.sections): bad += 1; print("FAIL tables or header text", d.name)
print("problems", bad)
