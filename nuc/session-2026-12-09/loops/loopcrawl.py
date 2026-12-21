"""loopcrawl.py - part 2/7: find links that loop back to the page they are on (2026-12-09).

Jason 11-28: "fix the links that appear to loop on some pages" (P2-UI-links-loop-back-same-page-some); he did not
remember which pages, so this crawls every signed-in page.

Sign-in: CRAWL_EMAIL / CRAWL_PASSWORD come ONLY from the environment, put there by
    pass-cli run --env-file crawl.refs -- python loopcrawl.py
(crawl.refs holds pass:// references, no values). They are typed into the sign-in form and never printed or saved.
At the end the crawler signs out.

What it does:
  pages  = example.com pages 2 links deep from /start, plus each subdomain root (from HOSTS), each rendered in
           Chromium so JS-built links (the /home cards) count.
  links  = every same-site <a href> on those pages. Each is checked with the same cookies, following redirects BY HAND
           (max 10), so the whole chain is known. Read-only: GET only, and links that look like actions (logout, delete,
           revoke, close, unshare, /api/, ?action=) are never requested.
  report = loops.json + a printed summary:
    BACK    link on page P whose chain ends at P again (P -> link -> ... -> P), the "loop" Jason saw
    CYCLE   a redirect chain that visits the same URL twice
    BOUNCE  a chain that ends on the sign-in page although we are signed in
    SELF    a link whose href is the page itself (counted, usually harmless: nav highlighting, #anchors)
    SSO     a subdomain's first-visit sign-in handshake (page > /auth > /sso/bridge > page), counted, not a loop
  Query strings are dropped from the report (they can hold tokens).
"""
import json
import os
import re
import sys
import time
from urllib.parse import urljoin, urlsplit, urlunsplit

from playwright.sync_api import sync_playwright

BASE = "https://example.com"
HOSTS = ["peewee", "bloodline", "studio", "tandoor", "homebox", "llm", "dashboard", "cloud", "office", "music", "n8n",
         "watch", "push", "media", "go", "grab", "abyss", "git", "torrent", "drop", "collage", "tour", "help", "msdee"]
SKIP = re.compile(r"logout|log-out|signout|sign-out|/delete|/remove|revoke|/close|unshare|/api/|[?&]action=|/auth/oidc", re.I)
OUT = sys.argv[1] if len(sys.argv) > 1 else "loops.json"


def norm(u):
    """Scheme+host+path, no query/fragment, no trailing slash (except root)."""
    s = urlsplit(u)
    path = s.path.rstrip("/") or "/"
    return urlunsplit((s.scheme, s.netloc.lower(), path, "", ""))


def ours(u):
    h = urlsplit(u).hostname or ""
    return urlsplit(u).scheme in ("http", "https") and (h == "example.com" or h.endswith(".example.com"))


def is_signin(u):
    """The sign-in page itself, not the OIDC endpoints that sit under /auth/oidc/ (those are normal app logins)."""
    path = urlsplit(u).path
    return path.startswith("/auth") and not path.startswith("/auth/oidc")


def chain(req, url):
    """Follow redirects by hand; returns the list of normalized URLs visited and the last status."""
    seen, u = [], url
    for _ in range(10):
        seen.append(norm(u))
        try:
            r = req.get(u, max_redirects=0, timeout=15000)
        except Exception as e:   # noqa: BLE001 - a dead link is reported, not fatal
            return seen, f"error {type(e).__name__}"
        loc = r.headers.get("location")
        if r.status in (301, 302, 303, 307, 308) and loc:
            u = urljoin(u, loc)
            if not ours(u):
                seen.append(norm(u)); return seen, r.status
            continue
        return seen, r.status
    return seen, "too many redirects"


def main():
    email, pw = os.environ.get("CRAWL_EMAIL", ""), os.environ.get("CRAWL_PASSWORD", "")
    if not email or not pw:
        sys.exit("CRAWL_EMAIL / CRAWL_PASSWORD missing: run through pass-cli run --env-file crawl.refs")
    found, pages_done, checked = [], [], {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1366, "height": 900})
        pg = ctx.new_page()
        pg.goto(BASE + "/auth/?next=/start", wait_until="domcontentloaded")
        pg.click("details.pw-fallback summary")                    # password form sits in a closed <details>
        pg.fill("input[type=email]", email)
        pg.fill("input[type=password]", pw)
        pg.locator("input[type=password]").press("Enter")
        pg.wait_for_timeout(4000)
        email = pw = None                                          # drop them as soon as the form is sent
        if "/auth" in urlsplit(pg.url).path:
            print("sign-in did not complete (still on the sign-in page): stopping"); b.close(); return 2
        print("signed in; landed on", norm(pg.url))
        queue = [(BASE + "/start", 0), (BASE + "/", 0)] + [(f"https://{h}.example.com/", 1) for h in HOSTS]
        seen_pages = set()
        while queue and len(pages_done) < 250:
            url, depth = queue.pop(0)
            if norm(url) in seen_pages:
                continue
            seen_pages.add(norm(url))
            try:
                pg.goto(url, wait_until="domcontentloaded", timeout=20000); pg.wait_for_timeout(1200)
            except Exception as e:   # noqa: BLE001
                found.append({"kind": "DEAD", "page": norm(url), "why": type(e).__name__}); continue
            here = norm(pg.url)
            if is_signin(pg.url) and not is_signin(url):
                found.append({"kind": "BOUNCE", "page": norm(url), "chain": [norm(url), here]})
                continue
            pages_done.append(here)
            hrefs = pg.eval_on_selector_all("a[href]", "as => as.map(a => a.href)")
            for h in dict.fromkeys(hrefs):
                if not ours(h) or SKIP.search(h) or h.startswith(("mailto:", "javascript:")):
                    continue
                n = norm(h)
                if n == here:
                    found.append({"kind": "SELF", "page": here, "link": n}); continue
                if n not in checked:
                    checked[n] = chain(ctx.request, h)
                c, st = checked[n]
                if any("/sso/bridge" in x for x in c) and c[-1] == c[0] and isinstance(st, int) and st < 400:
                    found.append({"kind": "SSO", "page": here, "link": n}); continue   # one-time sign-in handshake, fine
                if len(set(c)) < len(c):
                    found.append({"kind": "CYCLE", "page": here, "link": n, "chain": c, "status": st})
                elif c[-1] == here and len(c) > 1:
                    found.append({"kind": "BACK", "page": here, "link": n, "chain": c, "status": st})
                elif any(is_signin(x) for x in c[1:]) and not is_signin(n):
                    found.append({"kind": "BOUNCE", "page": here, "link": n, "chain": c, "status": st})
                elif isinstance(st, int) and (st == 404 or st >= 500):   # afk 12-09: dead links (401/403 = gated, fine)
                    found.append({"kind": "DEAD", "page": here, "link": n, "chain": c, "status": st})
                if depth < 1 and urlsplit(n).hostname == "example.com":
                    queue.append((h, depth + 1))
        try:
            pg.goto(BASE + "/auth/logout", timeout=15000)               # sign out (the one logout we do request)
        except Exception:   # noqa: BLE001
            pass
        b.close()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"at": time.strftime("%Y-%m-%d %H:%M"), "pages": pages_done, "links_checked": len(checked),
                   "found": found}, f, indent=1)
    kinds = {}
    for x in found:
        kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
    print(f"pages {len(pages_done)}, links checked {len(checked)}, found {kinds}")
    for x in found:
        if x["kind"] in ("BACK", "CYCLE", "BOUNCE", "DEAD"):
            print(x["kind"], x["page"], "->", x.get("link", ""), "|", " > ".join(x.get("chain", [])), x.get("status", ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
