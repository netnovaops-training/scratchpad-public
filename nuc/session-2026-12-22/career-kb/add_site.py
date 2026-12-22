"""add_site.py (12-22, once): put example.com on the contact line of Jason's packs already made, and re-render them. Text is otherwise untouched; every resume must stay one page or the old file stays."""
import json, re, packs as P
L = P.lib("jason"); kb = P.H / "career-kb"; n = bad = 0; old = "linkedin.com/in/example518"; new = old + " | example.com"
one = lambda b: len(re.findall(rb"/Type\s*/Page[^s]", b)) == 1
for d in sorted((kb / "packs").iterdir()):
    out = P.PDFS / "jason" / d.name
    if not (d / "resume.md").is_file() or not out.is_dir(): continue
    for k in ("resume", "cover"):
        f = d / f"{k}.md"; md = f.read_text(encoding="utf-8")
        if "example.com" in md.split("\n## ")[0][:400] or old not in md: continue
        md = md.replace(old, new, 1)
        b = next((b for z in ("11.5pt", "11pt", "10.5pt") for b in [P.pdf(P.to_html(md, "letter" if k == "cover" else "", z))] if one(b)), None)
        if not b: bad += 1; print("kept old", d.name, k); continue
        P.docx(md, out / f"{k}.docx"); (out / f"{k}.pdf").write_bytes(b); f.write_text(md, encoding="utf-8"); n += 1
print(json.dumps({"updated": n, "kept_old": bad}))
