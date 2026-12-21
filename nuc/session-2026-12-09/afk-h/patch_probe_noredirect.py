"""AFK h 2026-12-09: the /home status probe stops following redirects.

Evidence: Grafana at 127.0.0.1:3003 answers 301 -> https://example.com/grafana/, urllib followed it out
through Caddy to the public sign-in page: 60 hits / 30 min on /auth/?next=/grafana/ (UA home-v2-probe), and the
"Online, N ms" timing measured the sign-in page, not Grafana. A 3xx from the local port proves the app answers.

Run on the NUC:  python3 patch_probe_noredirect.py [path-to-home_v2.py]   (backup <file>.bak-noredirect-20261209)
"""
import shutil
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "learning-src/home_v2.py")
s = p.read_text()
old = """            req = urllib.request.Request(spec[1], method="GET", headers={"User-Agent": "home-v2-probe"})
            try:
                urllib.request.urlopen(req, timeout=3).close()
            except urllib.error.HTTPError as e:
                if e.code >= 500:"""
new = """            req = urllib.request.Request(spec[1], method="GET", headers={"User-Agent": "home-v2-probe"})
            try:
                # 12-09: a redirect is an answer. Following it sent the Grafana check out to the public
                # sign-in page (60 hits / 30 min in Caddy) and timed that page instead of the app.
                _NO_REDIRECT.open(req, timeout=3).close()
            except urllib.error.HTTPError as e:
                if e.code >= 500:"""
assert s.count(old) == 1, "probe block not found"
anchor = "def probe(spec, kuma):"
assert s.count(anchor) == 1
helper = '''class _KeepRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None  # urllib then raises HTTPError(3xx), which probe() counts as answering


_NO_REDIRECT = urllib.request.build_opener(_KeepRedirect)


'''
if "/learning-src/" in str(p):
    shutil.copy2(p, p.with_name(p.name + ".bak-noredirect-20261209"))
p.write_text(s.replace(old, new).replace(anchor, helper + anchor))
print("patched", p)
