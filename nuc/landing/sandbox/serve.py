#!/usr/bin/env python3
"""Sandbox server for the new front page: 127.0.0.1 only, never a public port.
  python serve.py [--port 8796]
/            -> ../site/index.html   (what Caddy's `handle /` will serve after the swap)
/landing/*   -> ../site/*            (served live by the catch-all file_server from web/public/landing)
/favicon.svg, /apple-touch-icon.png -> root/ (copies of the live files)
Every answer carries the CSP the swap puts on / in Caddy, so a CSP break shows here first.
Outcome 2026-11-24: used for every screenshot and check in ../shots and check.py."""
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent / "site"
ROOT = HERE / "root"
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8796
CSP = ("default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; base-uri 'none'; "
       "form-action 'none'; frame-ancestors 'self'; object-src 'none'")
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".woff2": "font/woff2",
         ".png": "image/png", ".svg": "image/svg+xml"}


class H(SimpleHTTPRequestHandler):
    def do_GET(self):
        p = self.path.split("?", 1)[0]
        if p == "/":
            f = SITE / "index.html"
        elif p.startswith("/landing/"):
            f = (SITE / p[len("/landing/"):]).resolve()
            if SITE.resolve() not in f.parents:
                f = None
        elif p in ("/favicon.svg", "/apple-touch-icon.png"):
            f = ROOT / p[1:]
        else:
            f = None
        if not f or not f.is_file():
            self.send_error(404)
            return
        body = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", TYPES.get(f.suffix, "application/octet-stream"))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
