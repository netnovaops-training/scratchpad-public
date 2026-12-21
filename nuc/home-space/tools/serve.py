#!/usr/bin/env python3
"""Serve the space-home prototype on 127.0.0.1 with the strict CSP the live /home/ would use.
  python tools/serve.py [--port 8798]
data/<who>.json is served with "at" and every non-null "updated" moved to now, the way the
generator rewrites me.json once a minute, so the page shows fresh times."""
import json
import sys
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8798
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/data/") and path.endswith(".json"):
            f = ROOT / "data" / Path(path).name
            if not f.is_file():
                self.send_error(404)
                return
            d = json.loads(f.read_text(encoding="utf-8"))
            now = int(time.time())
            d["at"] = now
            for c in d.get("cards", []):
                if c.get("updated") is not None:
                    c["updated"] = now - 40
            body = json.dumps(d).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), partial(Handler, directory=str(ROOT))).serve_forever()
