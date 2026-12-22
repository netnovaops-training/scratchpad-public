"""Read-only: log in (pw on stdin), find the firmware Proxy settings page and print its form fields."""
import http.cookiejar, re, sys, urllib.parse, urllib.request, html as H
pw = sys.stdin.read().strip(); base = "http://169.254.116.228"
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
page = op.open(base + "/general/status.html", timeout=10).read().decode("utf-8", "replace")
form = {m[0]: m[1] for m in re.findall(r'<input type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', page)}
form[re.search(r'type="password"[^>]*name="([^"]+)"', page)[1]] = pw
op.open(base + "/general/status.html", urllib.parse.urlencode(form).encode(), timeout=10).read()
fw = op.open(base + "/admin/firmwareupdate.html", timeout=10).read().decode("utf-8", "replace")
links = [l for l in re.findall(r'href="([^"]+)"', fw) if "prox" in l.lower()]
print("proxy links", links)
for l in links[:1]:
    h = op.open(urllib.parse.urljoin(base + "/admin/firmwareupdate.html", l), timeout=10).read().decode("utf-8", "replace")
    print([re.sub(r'value="[^"]{25,}"', 'value=<long>', x) for x in re.findall(r"<(?:input|select|form)[^>]*>", h) if "CSRF" not in x])
    print(re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", h.split("Proxy", 1)[-1])))[:600])
