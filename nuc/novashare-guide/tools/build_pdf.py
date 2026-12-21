"""build_pdf.py - rebuild the Novashare + Abyss guide PDF with a real, absolute demo-video link (T1055).

Why: the first PDF (11-24) had href="Novashare-demo.mp4", a bare file name. Inside the Abyss PDF viewer
(and every phone PDF app) that resolves to a page that does not exist, so the "Watch the 1-minute demo"
button opened a blank page (seen by an Apple user 11-26). A PDF can only point at an absolute URL, so the
demo video lives in Abyss as its own Shareable link and the button points there.

Usage (PC, from anywhere):
    python build_pdf.py            # real build: reads ../demo-link.txt, writes ../Novashare-and-Abyss-guide.v2.pdf
    python build_pdf.py --selftest # fake https link, writes into a temp folder, checks the same things

The link itself is never printed: it is a capability URL (whoever has it can watch). demo-link.txt and the
v2 PDF are git-ignored for that reason. The old PDF is never overwritten (copy-test-swap): Jason shares the
v2 file, then revokes the old share.
"""
import pathlib
import re
import sys
import tempfile

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent.parent          # nuc/novashare-guide
SRC = HERE / "guide.html"
LINK_FILE = HERE / "demo-link.txt"
OUT_REAL = HERE / "Novashare-and-Abyss-guide.v2.pdf"
# Only links on the Abyss host are accepted, so a stray paste (a Novashare inbox link, a search URL) fails loudly.
ALLOWED = re.compile(r"^https://abyss\.example\.duckdns\.org/\S+$")
OLD_BUTTON = '<a class="demo" href="Novashare-demo.mp4">&#9654; Watch the 1-minute demo (Novashare-demo.mp4)</a>'


def new_html(link: str) -> str:
    """Return guide.html with the demo button pointing at `link`; fails if the old button markup moved."""
    html = SRC.read_text(encoding="utf-8")
    if html.count(OLD_BUTTON) != 1:
        sys.exit("FAIL: demo button markup not found exactly once in guide.html (edited by hand?)")
    # The file name in brackets is dropped: on a phone it read like something to download, not a video to watch.
    return html.replace(OLD_BUTTON, f'<a class="demo" href="{link}">&#9654; Watch the 1-minute demo</a>')


def render(html: str, work: pathlib.Path, out: pathlib.Path) -> None:
    """Print `html` to a Letter PDF like the 11-24 build (Chromium page.pdf); `work` must sit beside img/."""
    tmp = work / "guide.build.html"
    tmp.write_text(html, encoding="utf-8")
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="chrome", headless=True)
            p = b.new_page()
            p.goto(tmp.as_uri(), wait_until="networkidle")
            # print_background keeps the orange button and the soft boxes, same look as the 11-24 PDF.
            p.pdf(path=str(out), format="Letter", print_background=True, prefer_css_page_size=True)
            b.close()
    finally:
        tmp.unlink(missing_ok=True)


def check(out: pathlib.Path, link: str) -> list[str]:
    """Return problems found in the built PDF (empty = good). Chromium writes link annotations uncompressed."""
    data = out.read_bytes()
    probs = []
    if not data.startswith(b"%PDF"):
        probs.append("not a PDF")
    if b"/URI (" + link.encode() + b")" not in data:
        probs.append("demo link annotation missing")
    if b"Novashare-demo.mp4" in data:
        probs.append("old bare file name still in the PDF")
    return probs


def main() -> None:
    selftest = "--selftest" in sys.argv
    if selftest:
        link = "https://abyss.home.example.net/s/selftest-not-real"
        tdir = pathlib.Path(tempfile.mkdtemp())
        out = tdir / "guide-selftest.pdf"
    else:
        if not LINK_FILE.exists() or not LINK_FILE.read_text(encoding="utf-8").strip():
            sys.exit(f"WAITING: {LINK_FILE.name} is missing or empty (Jason's step 1 on T1055)")
        link = LINK_FILE.read_text(encoding="utf-8").strip().splitlines()[0].strip()
        out = OUT_REAL
    if not ALLOWED.match(link):
        sys.exit("FAIL: demo-link.txt line 1 is not an https://abyss.home.example.net/... link")
    render(new_html(link), HERE, out)
    probs = check(out, link)
    pages = out.read_bytes().count(b"/Type /Page\n") or out.read_bytes().count(b"/Type /Page")
    print(("SELFTEST " if selftest else "") + ("PASS" if not probs else "FAIL: " + "; ".join(probs)),
          f"| {out} | {out.stat().st_size} bytes | ~{pages} page objects")
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
