"""fake_paperless.py - loopback-only fake Paperless for the receipts.mjs sandbox (2026-12-10 autopilot).

Serves 3 documents (101, 102 receipts; 103 a letter) on 127.0.0.1:PORT; PATCH (tagging) is accepted and ignored.
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

DOCS = [
    {"id": 101, "title": "r1", "tags": [], "content": "WALMART\nMILK 12.34\nTOTAL 12.34\n12/08/2026\n"},
    {"id": 102, "title": "r2", "tags": [], "content": "WALMART\nBREAD 5.00\nTOTAL 5.00\n12/08/2026\n"},
    {"id": 103, "title": "letter", "tags": [], "content": "Dear Jason, hello."},
]


class H(BaseHTTPRequestHandler):
    """Answers the three Paperless calls receipts.mjs makes."""

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        """List or one document; tag filter returns none (no doc carries the receipt tag)."""
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path.rstrip("/").split("/")[-1].isdigit():
            i = int(u.path.rstrip("/").split("/")[-1])
            return self._send(next(d for d in DOCS if d["id"] == i))
        if "tags__id__all" in q:
            return self._send({"results": []})
        gt = int(q.get("id__gt", ["0"])[0])
        return self._send({"results": [d for d in DOCS if d["id"] > gt]})

    def do_PATCH(self):
        """Tagging: accepted, ignored."""
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self._send({})

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
