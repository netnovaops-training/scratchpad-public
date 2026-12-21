"""Local test server for the ticket app copy in site/: api/* answers as JSON (like todo_api), 127.0.0.1 only."""
import functools, http.server
class H(http.server.SimpleHTTPRequestHandler):
    def guess_type(self, path):
        return "application/json" if "/api/" in path.replace("\\", "/") else super().guess_type(path)
    def do_POST(self):
        self.send_response(501); self.end_headers()
http.server.ThreadingHTTPServer(("127.0.0.1", 8770), functools.partial(H, directory="site")).serve_forever()
