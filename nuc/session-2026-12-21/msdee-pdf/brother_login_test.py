"""One login test to Mom's Brother web admin (12-21). Password on stdin, never printed. Prints OK/FAIL only."""
import http.cookiejar, re, sys, urllib.parse, urllib.request
pw = sys.stdin.read().strip()
base = sys.argv[1] if len(sys.argv) > 1 else "http://169.254.116.228"
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
page = op.open(base + "/general/status.html", timeout=10).read().decode("utf-8", "replace")
name = re.search(r'type="password"[^>]*name="([^"]+)"', page)
form = {m[0]: m[1] for m in re.findall(r'<input type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', page)}
if not name:
    sys.exit("no login box")
form[name[1]] = pw
r = op.open(base + "/general/status.html", urllib.parse.urlencode(form).encode(), timeout=10).read().decode("utf-8", "replace")
ok = "logout" in r.lower() and 'type="password"' not in r
print("LOGIN OK" if ok else "LOGIN FAIL", "| pw len", len(pw))
