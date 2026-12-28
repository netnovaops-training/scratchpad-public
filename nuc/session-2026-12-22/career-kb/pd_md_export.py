#!/usr/bin/env python3
"""pd_md_export.py (12-22, P2-OPS-career-kb-8): every paper in the Pi's index -> one small .md (title, date, folders,
page text, where the PDF is). Text the Pi already has; no OCR, no AI, no network. Read-only on papers.db. Only new or
changed papers are written; an .md whose paper is gone is moved to md/gone/. Papers stay private: folder is 0700."""
import hashlib, json, os, re, sqlite3
from pathlib import Path
OUT = Path("/mnt/pat-usb/papers/md"); OUT.mkdir(mode=0o700, exist_ok=True); (OUT / "gone").mkdir(exist_ok=True)
c = sqlite3.connect("file:/mnt/pat-usb/papers/papers.db?mode=ro", uri=True, timeout=30)
state = OUT / ".state.json"; old = json.loads(state.read_text()) if state.is_file() else {}
new, wrote, tb, pb = {}, 0, 0, 0
for fid, title, name, created, pages, size in c.execute("select id,title,name,created,pages,coalesce(bytes_opt,bytes_orig,0) from files").fetchall():
    fold = [r[0] for r in c.execute("select folder from folders where file_id=?", (fid,))] + [r[0] for r in c.execute("select tag from doc_tags where file_id=?", (fid,))]
    det = c.execute("select page,kind,value from details where file_id=? order by page limit 40", (fid,)).fetchall()
    txt = c.execute("select page,text from pages_fts where file_id=? order by page", (fid,)).fetchall()
    show = re.sub(r"\.(pdf|docx?|jpe?g|png)$", "", (title or name or "Paper").split("/")[-1], flags=re.I)
    body = [f"# {show}", "", f"- Date: {created}", f"- Pages: {pages}", f"- Folders: {', '.join(dict.fromkeys(fold)) or 'none'}", f"- PDF: files/{fid}/opt.pdf (paper {fid})"]
    if det: body += ["", "## Details found", ""] + [f"- {k}: {v} (page {p})" for p, k, v in det]
    for p, t in txt:
        t = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", t or "")).strip()
        if t: body += ["", f"## Page {p}", "", t]
    s = "\n".join(body) + "\n"; n = f"{fid:04d}-{re.sub(r'[^a-z0-9]+', '-', show.lower()).strip('-')[:60]}.md"
    h = hashlib.sha256(s.encode()).hexdigest()[:16]; new[n] = h; tb += len(s.encode()); pb += size
    if old.get(n) != h or not (OUT / n).is_file():
        tmp = OUT / (n + ".tmp"); tmp.write_text(s, encoding="utf-8"); os.chmod(tmp, 0o600); tmp.replace(OUT / n); wrote += 1
for p in OUT.glob("*.md"):
    if p.name not in new: p.replace(OUT / "gone" / p.name)
tmp = OUT / ".state.tmp"; tmp.write_text(json.dumps(new)); tmp.replace(state)
print(json.dumps({"papers": len(new), "written": wrote, "md_kb": tb // 1024, "pdf_kb": pb // 1024, "smaller": f"{pb / max(1, tb):.0f}x"}))
