"""pdf_share.py - the PUBLIC side of ticket share links (part 4/5, 2026-12-08). Loopback 127.0.0.1:8789 only;
Caddy sends https://example.com/ticket-pdf/* here with NO sign-in (that is the point of a share link).
One route: GET/HEAD /ticket-pdf/<token>  (12-08: /s/ was already the recipe share app on :8087).
  200 the frozen PDF (inline) | 404 unknown or malformed token | 410 link ended (7 days up, or stopped) | 429 rate.
Headers on every answer: noindex, nosniff, no-store, no referrer, a CSP that runs nothing.
Rate limit: 30 requests / minute per client (Caddy's X-Forwarded-For first hop; loopback-only so it can't be forged
past Caddy). Logs: one line per request with the status and the hash prefix only, never the token.
Read-only: it never writes the store (share_links.find). Run: python3 pdf_share.py [PORT]
OUTCOME 2026-12-08: see D:\\scratchpad\\nuc\\session-2026-12-08\\prod\\README.md."""
import collections
import hashlib
import http.server
import socketserver
import sys
import threading
import time

import share_links

P = "/ticket-pdf/"
LIMIT, WINDOW = 30, 60.0
_hits = collections.defaultdict(collections.deque)
_lock = threading.Lock()
HEAD = {"X-Robots-Tag": "noindex, nofollow", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer", "Content-Security-Policy": "default-src 'none'; sandbox"}
MSG = {404: b"This link is not valid.\n", 410: b"This link has ended. Ask Jason for a new one.\n",
       429: b"Too many tries. Wait a minute.\n", 405: b"Not allowed.\n"}


def _limited(ip):
    now = time.monotonic()
    with _lock:
        q = _hits[ip]
        while q and now - q[0] > WINDOW:
            q.popleft()
        if len(q) >= LIMIT:
            return True
        q.append(now)
        if len(_hits) > 5000:   # keep memory bounded
            for k in [k for k, v in _hits.items() if not v]:
                del _hits[k]
        return False


class H(http.server.BaseHTTPRequestHandler):
    server_version = "share"
    sys_version = ""

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8", extra=None):
        self.send_response(code)
        for k, v in {**HEAD, **(extra or {})}.items():
            self.send_header(k, v)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _go(self):
        ip = (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()
        if _limited(ip):
            return self._send(429, MSG[429], extra={"Retry-After": "60"}), "-"
        path = self.path.split("?", 1)[0]
        if not path.startswith(P):
            return self._send(404, MSG[404]), "-"
        token = path[len(P):]
        tag = hashlib.sha256(token.encode()).hexdigest()[:8]
        state, f, tid = share_links.find(token)
        if state == "none":
            return self._send(404, MSG[404]), tag
        if state == "gone":
            return self._send(410, MSG[410]), tag
        try:
            data = f.read_bytes()
        except OSError:
            return self._send(410, MSG[410]), tag
        self._send(200, data, "application/pdf",
                   {"Content-Disposition": f'inline; filename="ticket-{int(tid)}.pdf"'})
        return None, tag

    def do_GET(self):
        self._go()

    def do_HEAD(self):
        self._go()

    def _no(self):
        self._send(405, MSG[405], extra={"Allow": "GET, HEAD"})

    do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _no

    def log_message(self, fmt, *a):   # never log the path: it holds the token
        sys.stderr.write(f"{time.strftime('%F %T')} {self.command} {a[1] if len(a) > 1 else '-'}\n")


class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8789
    S(("127.0.0.1", port), H).serve_forever()
