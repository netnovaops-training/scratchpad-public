"""serve_test.py - local test server for the Living /home: serves new/ at /home/ with the production CSP
(+ media-src 'self', the one change the scene needs). Loopback only. Usage: python -I serve_test.py PORT"""
import http.server, sys, os, functools
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; media-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'")
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, p):
        p = p.split("?")[0]
        if p.startswith("/home/"): p = p[5:]
        if p == "/me.json": return os.path.join(os.path.dirname(os.getcwd()), "test", "me.json")   # fixture, never published
        return super().translate_path(p)
    def end_headers(self):
        self.send_header("Content-Security-Policy", CSP); super().end_headers()
    def log_message(self, *a): pass
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "new"))
http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
