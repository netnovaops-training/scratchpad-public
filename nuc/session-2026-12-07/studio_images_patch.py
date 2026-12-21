"""Pi studio: screenshots into themed PDFs (2026-12-07, Jason: closed-ticket PDFs need screenshots and before/after).

Adds server.store_image(bytes) (NOT an MCP tool): checks the magic bytes (png / jpeg / webp only; SVG and anything
else refused, an image file can carry script only as SVG), caps size, and stores it where sanitize() already allows
images from: out/<day>/<id>.png (the bytes keep their own format; Chromium reads the content, not the name). The
Markdown then points at it as ![caption](gen:<id>), the same fence make_image output uses, so nothing in the
sanitizer is loosened. Also: table / figure / before-after classes in the "ticket" theme CSS.
And ~/studio-mcp/render_ticket.py: stdin JSON {markdown, title, images: {name: base64}} -> PDF bytes on stdout,
replacing att:<name> in the Markdown with gen:<id>. Used by the NUC's closed_pdf.py over ssh.
"""
import pathlib
import shutil

p = pathlib.Path.home() / "studio-mcp/server.py"
shutil.copy2(p, p.with_name("server.py.before-images-2026-12-07"))
s = p.read_text()

add = '''

IMG_MAX = 4_000_000


def store_image(data: bytes) -> str:
    """Store one screenshot for use as ![x](gen:<id>) in md_to_pdf; returns the id. 2026-12-07 (closed-ticket PDFs).
    Magic bytes decide: PNG, JPEG or WebP only. Same id for the same bytes (content hash), so re-renders reuse it."""
    if not data or len(data) > IMG_MAX:
        raise StudioError("bad_image", f"image empty or over {IMG_MAX} bytes")
    if not (data[:8] == b"\\x89PNG\\r\\n\\x1a\\n" or data[:3] == b"\\xff\\xd8\\xff" or
            (data[:4] == b"RIFF" and data[8:12] == b"WEBP")):
        raise StudioError("bad_image", "only PNG, JPEG or WebP")
    jid = job_id("upload", hashlib.sha256(data).hexdigest())
    if not find_output(jid, "png"):
        write_output(jid, "png", data)
    return jid
'''
anchor = "\n\n@mcp.tool()\ndef md_to_pdf("
assert s.count(anchor) == 1
s = s.replace(anchor, add + anchor)

css_end = "'font-size:8.5pt;color:#5d5674}.foot p{margin:0 0 6px}'),"
assert s.count(css_end) == 1
s = s.replace(css_end, css_end[:-2] + "\n"
    "    'table{width:100%;border-collapse:collapse;margin:4px 0 10px;font-size:9.5pt;break-inside:avoid}'\n"
    "    'th{background:#e6defa;color:#4a2fc0;text-align:left;padding:5px 9px}td{padding:5px 9px;'\n"
    "    'border-bottom:1px solid #e1d9f5}.up{color:#1d6b45;font-weight:700}.down{color:#a3123d;font-weight:700}'\n"
    "    '.ba{margin:14px 0 0}.ba h2{margin-bottom:2px}.sub{font-size:8.5pt;color:#5d5674}'\n"
    "    '.shots{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin:8px 0 0}'\n"
    "    'figure{margin:0;background:#f7f4fe;border:1px solid #e1d9f5;border-radius:10px;padding:8px;'\n"
    "    'text-align:center;break-inside:avoid}figure img{max-width:100%;max-height:560px;object-fit:cover;'\n"
    "    'object-position:top;border-radius:6px}figcaption{font-size:8.5pt;color:#5d5674;margin-top:4px}'),")
s = s.replace("import fcntl\n", "import fcntl\n", 1)
assert "import hashlib" in s
p.write_text(s)

r = pathlib.Path.home() / "studio-mcp/render_ticket.py"
r.write_text('''#!/usr/bin/env python3
"""render_ticket.py - stdin JSON {markdown, title, images: {name: base64}} -> themed PDF bytes on stdout (2026-12-07).
Called by the NUC's closed_pdf.py over ssh. Each image goes through server.store_image (PNG/JPEG/WebP only) and the
Markdown's att:<name> becomes gen:<id>, so md_to_pdf's sanitizer stays the only gate. Names: [A-Za-z0-9._-] only."""
import base64
import json
import re
import sys

import server

job = json.load(sys.stdin)
md = job["markdown"]
for name, b64 in (job.get("images") or {}).items():
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,60}", name):
        continue
    md = md.replace(f"(att:{name})", f"(gen:{server.store_image(base64.b64decode(b64))})")
r = server.md_to_pdf(md, job.get("title", "Document"), theme="ticket")
sys.stdout.buffer.write(open(r["path"], "rb").read())
''')
print("server.py: store_image + table/figure CSS; render_ticket.py written")
