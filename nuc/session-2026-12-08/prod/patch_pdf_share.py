"""12-08 PDF share link: closed_pdf gets a share mode. pdf_for(c, share=True) leaves out "Your notes" (Jason's own
notes) and "Asked Hermes" (Jason 12-08 picked the recommended option: both stay private). Default output unchanged.
Run on the NUC: python3 patch_pdf_share.py"""
from pathlib import Path

P = Path.home() / "learning-src/closed_pdf.py"
s = P.read_text(encoding="utf-8")


def sub(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new, 1)


sub("def trophy_md(t):", "def trophy_md(t, share=False):")
sub("    qa = [a for a in tl.asks(t) if a.get(\"answer\")][-3:]",
    "    qa = [] if share else [a for a in tl.asks(t) if a.get(\"answer\")][-3:]   # share link: Q&A stays private")
sub("def markdown(c):", "def markdown(c, share=False):")
sub("        out += trophy_md(tl.read(c[\"name\"]))", "        out += trophy_md(tl.read(c[\"name\"]), share)")
sub("    if c[\"jason\"]:", "    if c[\"jason\"] and not share:   # 12-08: a shared copy never carries Jason's own notes")
sub("def pdf_for(c):", "def pdf_for(c, share=False):")
sub("    md, images = markdown(c)", "    md, images = markdown(c, share)")
P.write_text(s, encoding="utf-8")
print("patched")
