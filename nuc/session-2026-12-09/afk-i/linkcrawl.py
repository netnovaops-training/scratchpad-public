"""Signed-in crawl of same-site links from the main pages, depth 2, max 500 URLs; prints links that answer 4xx/5xx
with the page that links them. GET via the browser context (cookies), no downloads followed."""
import sys, collections
from urllib.parse import urljoin, urldefrag, urlparse
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
START = ["/", "/home/", "/apps/", "/documents/", "/library/", "/notes.html", "/learning/", "/portfolio/", "/code/", "/game/", "/tickets/done", "/tickets/reports/", "/join"]
SITE = "https://example.com"
SKIP = ("/auth/", "/logout", "/signout", "/tickets/api/", ".pdf", ".apk", ".zip", ".mp3", ".m4b", ".epub", "/cv/")
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    c = b.new_context(storage_state=st); p = c.new_page()
    seen, bad, refs = set(), [], collections.defaultdict(set)
    q = [(SITE + s, 0) for s in START]
    while q and len(seen) < 500:
        u, d = q.pop(0)
        if u in seen: continue
        seen.add(u)
        try:
            r = c.request.get(u, max_redirects=5, timeout=15000)
        except Exception as ex:
            bad.append((u, "ERR")); continue
        if r.status >= 400: bad.append((u, r.status)); continue
        if d >= 2 or "text/html" not in r.headers.get("content-type", ""): continue
        try:
            p.set_content(r.text(), wait_until="domcontentloaded")
            hrefs = p.eval_on_selector_all("a[href]", "as => as.map(a => a.getAttribute('href'))")
        except Exception: continue
        for h in hrefs:
            v = urldefrag(urljoin(r.url, h))[0]
            if urlparse(v).netloc != "example.com" or any(s in v for s in SKIP) or v.startswith("mailto"): continue
            refs[v].add(urlparse(u).path)
            if v not in seen: q.append((v, d + 1))
    print("checked", len(seen))
    for u, s in bad: print(s, u.replace(SITE, ""), "<-", sorted(refs[u])[:3])
    b.close()
