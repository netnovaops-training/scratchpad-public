"""publish_report.py SRC.html NAME - put a report and its PDF on example.com/reports (= /tickets/reports/).

Jason 2026-12-09: reports readable away from the PC ("What about on the Nas or something"); then a PDF too ("my cloud
container ... add them in"); then "I want to add screenshots that are already saved in chat".
One run:
  1. Each <img src="file.png"> that names a file next to SRC becomes NAME-<n>.webp (max 1000 px wide, quality 78).
     Outside pictures (http:, data:, paths with /) and <script>/<iframe>/<video> are removed.
  2. NAME.html + the .webp files go to the NUC folder ~/nuc-homelab/reports/ (not web/public: that is open to anyone).
     The page's CSP allows images from the site only and no script (reports_page.py).
  3. NAME.pdf: the same HTML, with JPEG copies of the images (smaller PDF), printed by the Pi's Gotenberg (127.0.0.1:3005 on the Pi, reached through an
     ssh tunnel; the studio MCP md_to_pdf cannot carry screenshots, only gen: images). Checked to start with %PDF.
NAME: lowercase letters, digits, dashes. No -I: Pillow sits in user site-packages.
Usage: py -3.14 D:/scratchpad/tools/publish_report.py D:/scratchpad/.../report.html home-lean-2026-12-09
"""
import io
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

from PIL import Image

NUC = "server@100.64.0.10"
PI = ["-p", "1143", "jason@100.64.0.11"]
FIT = ("<style>table{display:block;overflow-x:auto;max-width:100%}pre,code{white-space:pre-wrap;overflow-wrap:anywhere}"
       "img{max-width:100%;height:auto}figure{margin:1rem 0 2rem}figure,tr{break-inside:avoid}</style>")


def build(src: Path, name: str):
    """Return (html, {webp name: bytes}, {jpg name: bytes for the PDF}). Local screenshots kept as WebP; everything else that loads is removed."""
    html = src.read_text(encoding="utf-8")
    for tag in ("picture", "video", "script", "iframe"):
        html = re.sub(rf"<{tag}\b.*?</{tag}>", "", html, flags=re.S | re.I)
    imgs, jpgs = {}, {}

    def img(m):
        tag = m.group(0)
        s = re.search(r'src="([^"]+)"', tag)
        f = src.parent / s.group(1) if s and re.fullmatch(r"[\w.-]+\.(png|jpe?g|webp)", s.group(1), re.I) else None
        if not f or not f.is_file():
            return ""
        out = f"{name}-{len(imgs) + 1}.webp"
        im = Image.open(f).convert("RGB")
        if im.width > 1000:
            im = im.resize((1000, round(im.height * 1000 / im.width)), Image.LANCZOS)
        b = io.BytesIO()
        im.save(b, "WEBP", quality=78, method=6)
        imgs[out] = b.getvalue()
        # PDF copy as JPEG: Chromium stores a WebP decoded (flate), 4-6x bigger; a JPEG goes in as-is (found 12-09)
        j = io.BytesIO()
        im.save(j, "JPEG", quality=72, optimize=True, progressive=True)
        jpgs[out[:-5] + ".jpg"] = j.getvalue()
        return tag.replace(s.group(0), f'src="{out}" width="{im.width}" height="{im.height}" loading="lazy"')

    html = re.sub(r"<img\b[^>]*>", img, html, flags=re.I)
    html = re.sub(r"<figure>\s*(<figcaption>.*?</figcaption>)?\s*</figure>", "", html, flags=re.S | re.I)
    html = html.replace("</head>", FIT + "</head>", 1) if "</head>" in html else FIT + html
    return html, imgs, jpgs


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def pdf(html: str, imgs: dict) -> bytes:
    """Print through the Pi's Gotenberg: POST /forms/chromium/convert/html with index.html + the images."""
    port = free_port()
    tun = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", f"{port}:127.0.0.1:3005", *PI])
    try:
        for _ in range(40):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.25)
        bnd = uuid.uuid4().hex
        parts = []
        files = {"index.html": html.encode()} | imgs
        for fn, data in files.items():
            parts.append(f'--{bnd}\r\nContent-Disposition: form-data; name="files"; filename="{fn}"\r\n\r\n'.encode() + data + b"\r\n")
        for k, v in {"printBackground": "true", "marginTop": "0.5", "marginBottom": "0.5",
                     "marginLeft": "0.5", "marginRight": "0.5"}.items():
            parts.append(f'--{bnd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        body = b"".join(parts) + f"--{bnd}--\r\n".encode()
        req = urllib.request.Request(f"http://127.0.0.1:{port}/forms/chromium/convert/html", body,
                                     {"Content-Type": f"multipart/form-data; boundary={bnd}"})
        out = urllib.request.urlopen(req, timeout=120).read()
    finally:
        tun.terminate()
    if not out.startswith(b"%PDF"):
        raise SystemExit("Gotenberg did not return a PDF")
    return out


def main() -> int:
    if len(sys.argv) != 3 or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,80}", sys.argv[2]):
        print(__doc__)
        return 2
    src, name = Path(sys.argv[1]), sys.argv[2]
    html, imgs, jpgs = build(src, name)
    doc = pdf(re.sub(r'src="(' + re.escape(name) + r'-\d+)\.webp"', r'src="\1.jpg"', html), jpgs)
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        (d / f"{name}.html").write_text(html, encoding="utf-8", newline="\n")
        (d / f"{name}.pdf").write_bytes(doc)
        for fn, data in imgs.items():
            (d / fn).write_bytes(data)
        subprocess.run(["ssh", NUC, "mkdir -p ~/nuc-homelab/reports"], check=True)
        subprocess.run(["scp", "-q", *[str(p) for p in sorted(d.iterdir())], f"{NUC}:nuc-homelab/reports/"], check=True)
    kb = sum(map(len, imgs.values())) // 1024
    print(f"https://example.com/tickets/reports/{name}.html  ({len(imgs)} screenshots, {kb} KB)")
    print(f"https://example.com/tickets/reports/{name}.pdf  ({len(doc) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
