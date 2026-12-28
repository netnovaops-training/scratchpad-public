"""How-to video + guide on each person's own page (12-21, Jason: "Video on her own page": no Google, no sign-in;
the device link that opens Print Dammit also opens the video).

Files live in DATA/howto/: <key>.mp4 (slowed copy), <key>.pdf, <key>-transcript.txt, <key>-parts.json, where key is
mom / casey / jason, picked from the signed-in email (never from the URL, so nobody can open another person's video).
  GET /howto                 page: video player, "jump to part" buttons, guide + transcript links
  GET /howto/video           the MP4, with Range support (phones need it to seek and start playing)
  GET /howto/guide.pdf       the step-by-step guide
  GET /howto/transcript.txt  every word of the video, with times
"""
import html
import json
import re
from pathlib import Path

KEY = {"Mom": "mom", "Zanetta": "casey", "Jason": "jason"}
COL = {"mom": "#6a3fb0", "casey": "#b03a73", "jason": "#c62f28"}
BACK = {"mom": "/", "casey": "/casey", "jason": "/jason"}


def get(h, path, email, app):
    """Serve the /howto routes for the signed-in person; returns False for any other path."""
    if path != "/howto" and not path.startswith("/howto/"):
        return False
    name = app.NAMES.get(email, "")
    key = KEY.get(name)
    d = app.DATA / "howto"
    if not key:
        h.send(404, "No how-to for this account.", "text/plain; charset=utf-8")
        return True
    if path == "/howto":
        h.send(200, page(key, name, d), "text/html; charset=utf-8")
        return True
    f = {"/howto/video": (f"{key}.mp4", "video/mp4"), "/howto/guide.pdf": (f"{key}.pdf", "application/pdf"),
         "/howto/transcript.txt": (f"{key}-transcript.txt", "text/plain; charset=utf-8")}.get(path)
    if not f or not (d / f[0]).is_file():
        h.send(404, "Not ready yet.", "text/plain; charset=utf-8")
        return True
    stream(h, d / f[0], f[1])
    return True


def stream(h, p: Path, ctype):
    """Whole file, or the byte range asked for (bytes=a-b / a- / -n), 64 KB at a time."""
    size = p.stat().st_size
    a, b, code = 0, size - 1, 200
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (h.headers.get("Range") or "").strip())
    if m and (m[1] or m[2]):
        if m[1]:
            a = int(m[1]); b = min(int(m[2]), size - 1) if m[2] else size - 1
        else:
            a = max(0, size - int(m[2]))
        if a > b or a >= size:
            h.send_response(416); h.send_header("Content-Range", f"bytes */{size}"); h.send_header("Content-Length", "0")
            h.end_headers()
            return
        code = 206
    h.send_response(code)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(b - a + 1))
    h.send_header("Accept-Ranges", "bytes")
    h.send_header("Cache-Control", "private, max-age=3600")
    h.send_header("X-Content-Type-Options", "nosniff")
    if code == 206:
        h.send_header("Content-Range", f"bytes {a}-{b}/{size}")
    h.end_headers()
    with p.open("rb") as fh:
        fh.seek(a)
        left = b - a + 1
        while left > 0:
            chunk = fh.read(min(65536, left))
            if not chunk:
                break
            h.wfile.write(chunk); left -= len(chunk)


def page(key, name, d: Path):
    """Big, plain page: the video, then one button per part (tap = jump there), then the guide and transcript."""
    try:
        parts = json.loads((d / f"{key}-parts.json").read_text())
    except (OSError, ValueError):
        parts = []
    def secs(t):
        mm, ss = t.split(":")
        return int(mm) * 60 + int(ss)
    walk = []   # 12-21 Jason: "include a copy of the walkthrough on the page too"
    try:
        lines = (d / f"{key}-transcript.txt").read_text(encoding="utf-8").splitlines()[1:]
    except OSError:
        lines = []
    for ln in lines:
        m = re.match(r"(\d+:\d\d)\s+(.*)", ln.strip())
        if not m:
            continue
        t, words = m[1], m[2]
        if words.startswith("PART "):
            walk.append(f'<h2>{html.escape(words.split(": ", 1)[-1].capitalize())}</h2>')
        else:
            walk.append(f'<p class="w"><button data-t="{secs(t)}">{t}</button> {html.escape(words)}</p>')
    btns = "".join(f'<button data-t="{secs(t)}"><span>{html.escape(t)}</span> {html.escape(n)}</button>' for t, n in parts)
    c = COL[key]
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>How Print Dammit works</title><meta name="robots" content="noindex">
<style>
body{{font:20px/1.45 system-ui,sans-serif;margin:0 auto;max-width:44em;padding:14px;background:#fff;color:#1e1a24}}
h1{{color:{c};font-size:28px;margin:6px 0 4px}} p{{margin:6px 0 12px}}
video{{width:100%;max-height:78vh;background:#000;border-radius:14px}}
.parts{{display:grid;grid-template-columns:repeat(auto-fill,minmax(15em,1fr));gap:10px;margin:14px 0}}
.parts button{{font:inherit;text-align:left;padding:14px 16px;border:2px solid {c};border-radius:14px;background:#fff;color:#1e1a24;min-height:56px}}
.parts button span{{display:inline-block;background:{c};color:#fff;border-radius:8px;padding:0 8px;margin-right:6px;font-weight:700}}
a.big{{display:inline-block;margin:6px 10px 6px 0;padding:14px 18px;border-radius:14px;background:{c};color:#fff;font-weight:700;text-decoration:none}}
a.home{{color:{c};font-weight:700}}
.walk h2{{color:#fff;background:{c};font-size:21px;padding:6px 12px;border-radius:10px;margin:18px 0 8px}}
.w{{margin:0 0 10px}} .w button{{font:700 17px system-ui;border:2px solid {c};color:{c};background:#fff;border-radius:8px;padding:3px 8px;margin-right:6px;min-height:40px}}
</style>
<p><a class="home" href="{BACK[key]}">&larr; Back to my Print Dammit</a></p>
<h1>How it works, {html.escape(name)}</h1>
<p>A slow video with your own papers. Tap a part below to jump straight to it. Pause any time.</p>
<video id="v" src="/howto/video" controls playsinline preload="metadata"></video>
<div class="parts">{btns}</div>
<p><a class="big" href="/howto/guide.pdf">&#128196; Step-by-step guide (PDF)</a>
<a class="big" href="/howto/transcript.txt">&#128221; Every word (transcript)</a></p>
<h1>The walkthrough, step by step</h1>
<p>Everything the video says, in order. Tap a time to see that step in the video.</p>
<div class="walk">{''.join(walk)}</div>
<script>
document.querySelectorAll('.parts button, .w button').forEach(b => b.onclick = () => {{
  const v = document.getElementById('v'); v.currentTime = +b.dataset.t; v.play(); v.scrollIntoView({{behavior: 'smooth'}});
}});
</script></html>"""
