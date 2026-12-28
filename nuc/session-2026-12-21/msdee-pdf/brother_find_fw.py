"""Log in (password on stdin, never printed) and list admin links/pages mentioning firmware. Read-only (GET only)."""
import http.cookiejar, re, sys, urllib.parse, urllib.request
pw = sys.stdin.read().strip(); base = "http://169.254.116.228"
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
page = op.open(base + "/general/status.html", timeout=10).read().decode("utf-8", "replace")
form = {m[0]: m[1] for m in re.findall(r'<input type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', page)}
form[re.search(r'type="password"[^>]*name="([^"]+)"', page)[1]] = pw
op.open(base + "/general/status.html", urllib.parse.urlencode(form).encode(), timeout=10).read()
h = op.open(base + "/admin/firmwareupdate.html", timeout=10).read().decode("utf-8","replace"); import html as H; print(re.sub(r"\s+"," ",H.unescape(re.sub(r"<[^>]+>"," ",h.split("Firmware&#32;Update",2)[-1])))[:1500]); print([x for x in re.findall(r"<(?:input|button|form)[^>]*>",h) if "CSRF" not in x][:12]); sys.exit()
while todo and len(seen) < 60:
    p = todo.pop(0)
    if p in seen: continue
    seen.add(p)
    try: h = op.open(base + p, timeout=10).read().decode("utf-8", "replace")
    except Exception: continue
    for l in re.findall(r'href="(/[a-z]+/[^"#?]+\.html)"', h):
        if l not in seen and "logout" not in l: todo.append(l)
    t = re.sub(r"<[^>]+>", " ", h)
    if re.search(r"firmware|update", t, re.I):
        hits.append((p, re.findall(r"[^.]{0,50}(?:[Ff]irmware|[Uu]pdate)[^.]{0,60}", t)[:3], "type=\"file\"" in h))
print("pages", len(seen))
for p, s, f in hits: print(p, "| file-upload" if f else "", "|", [x.strip() for x in s])
