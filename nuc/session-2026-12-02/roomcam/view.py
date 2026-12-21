"""roomcam view page (2026-12-02): live picture, Record button, recent clips. Tailscale only.

Listens on 127.0.0.1:8787 on the NUC (compose binds it to loopback); `tailscale serve` publishes it to Jason's
tailnet only (https://nuc.tail42aedd.ts.net/), so it is never on the internet and no router port is opened.
Undo: `tailscale serve reset`. Runs in its own container so the camera never depends on it.
Reads /live/live.jpg (tmpfs, written 4x/s by roomcam's ffmpeg) and /events (clips, read-only); the Record
button writes /data/record-request.json, which roomcam polls. Video only (no live sound in the browser).
"""
import html
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

LIVE, EVENTS, REQUEST = Path("/live/live.jpg"), Path("/events"), Path("/data/record-request.json")

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Room camera</title>
<style>body{{margin:0;font-family:system-ui,sans-serif;background:#111;color:#eee}}main{{max-width:960px;margin:auto;padding:12px}}
img{{width:100%;border-radius:10px;background:#000}}.bar{{display:flex;gap:8px;margin:10px 0;flex-wrap:wrap;align-items:center}}
button{{font-size:1rem;padding:10px 16px;border:0;border-radius:8px;background:#c62828;color:#fff;cursor:pointer}}
button.alt{{background:#333}}a{{color:#9cf}}li{{margin:4px 0}}#st{{color:#aaa}}</style></head><body><main>
<h1 style="font-size:1.3rem">Room camera</h1><img src="/stream" alt="Live view of the room">
<div class="bar"><button onclick="rec(1)">Record 1 min</button><button onclick="rec(5)">Record 5 min</button>
<button class="alt" onclick="rec(0)">Stop recording</button><span id="st">{status}</span></div>
<h2 style="font-size:1.1rem">Recent clips</h2><ul>{clips}</ul></main>
<script>async function rec(m){{const r=await fetch('/record?min='+m,{{method:'POST'}});
document.getElementById('st').textContent=await r.text();}}</script></body></html>"""


def status():
    """Text for the Record button area."""
    try:
        left = float(json.loads(REQUEST.read_text())["until"]) - time.time()
    except (OSError, ValueError, KeyError):
        left = 0
    return f"Recording on demand: {int(left)} s left" if left > 0 else "Motion and sound recording is on."


def clips():
    """Newest 40 full clips as <li> links."""
    files = sorted((p for p in EVENTS.glob("*/*.mp4") if "-first" not in p.name and "-email" not in p.name),
                   key=lambda p: p.name, reverse=True)[:40]
    return "".join(f'<li><a href="/clip/{p.parent.name}/{p.name}">{html.escape(p.stem.replace("_", " "))}</a></li>'
                   for p in files) or "<li>No clips yet.</li>"


class Handler(BaseHTTPRequestHandler):
    """Routes: / page, /stream MJPEG, /record POST, /clip/<day>/<file> with byte ranges."""

    def log_message(self, *a):
        """Quiet access log."""

    def send(self, code, body, ctype="text/plain; charset=utf-8"):
        """Send a small complete response."""
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        """Page, live stream or a clip."""
        path = urlparse(self.path).path
        if path == "/":
            return self.send(200, PAGE.format(status=html.escape(status()), clips=clips()), "text/html; charset=utf-8")
        if path == "/stream":
            return self.stream()
        if path.startswith("/clip/"):
            return self.clip(unquote(path[6:]))
        self.send(404, "not found")

    def do_POST(self):
        """Record button: min=1..10 starts, min=0 stops."""
        u = urlparse(self.path)
        if u.path != "/record":
            return self.send(404, "not found")
        try:
            m = max(0, min(10, int(parse_qs(u.query).get("min", ["1"])[0])))
        except ValueError:
            return self.send(400, "bad minutes")
        REQUEST.write_text(json.dumps({"until": time.time() + m * 60}))
        self.send(200, f"Recording for {m} min (clip is emailed when it ends)." if m else "Stopped.")

    def stream(self):
        """MJPEG: the latest live.jpg about 4 times a second until the browser leaves."""
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        last = None
        try:
            while True:
                try:
                    st = LIVE.stat().st_mtime_ns
                    if st != last:
                        last, jpg = st, LIVE.read_bytes()
                        self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                         + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n")
                except FileNotFoundError:
                    pass
                time.sleep(0.25)
        except (BrokenPipeError, ConnectionResetError):
            return

    def clip(self, rel):
        """Serve one mp4 from /events (no path escape), honouring Range so phones can seek."""
        p = (EVENTS / rel).resolve()
        if EVENTS.resolve() not in p.parents or p.suffix != ".mp4" or not p.is_file():
            return self.send(404, "not found")
        size = p.stat().st_size
        start, end = 0, size - 1
        rng = self.headers.get("Range", "")
        if rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a) if a else max(0, size - int(b))
            end = int(b) if a and b else end
            end = min(end, size - 1)
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with p.open("rb") as fh:
            fh.seek(start)
            left = end - start + 1
            try:
                while left > 0:
                    chunk = fh.read(min(1 << 16, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                return


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8787), Handler).serve_forever()
