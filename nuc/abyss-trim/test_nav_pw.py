#!/usr/bin/env python3
"""Abyss page nav check (2026-11-24): New, Albums, Shares on /new, /album/ and /shares.
  python test_nav_pw.py BASE --axe PATH/TO/axe.min.js [--shots DIR]
Against a sandbox only (Caddy adds the proxy secret; this admin context sends X-Auth-Email), in Edge:
  on each page: the nav is there with 3 links in order, exactly one aria-current="page" and it is this page;
  each link is >= 44 px tall; Tab reaches the three links in order with a visible outline; clicking each link
  lands on that page; no horizontal scroll at 390 px; axe-core 0 violations; no console or CSP errors.
Shots: nav-<page>-390x844.png. Outcome 11-24: see README "Page nav"."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
AXE = Path(sys.argv[sys.argv.index("--axe") + 1]).read_text(encoding="utf-8") if "--axe" in sys.argv else None
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
PAGES = [("/new", "New"), ("/album/", "Albums"), ("/shares", "Shares")]
fails = 0


def check(ok, msg):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + msg)


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    ctx = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark",
                        extra_http_headers={"X-Auth-Email": "pw@example.test"})
    pg = ctx.new_page()
    errs = []
    # the sandbox has no library mounted, so /new's /api/library calls answer 404 (also before the nav): those are
    # counted apart; any other failed load or console error fails the check
    pg.on("response", lambda r: errs.append(f"{r.status} {r.url}")
          if r.status >= 400 and "/api/library" not in r.url and not r.url.endswith("/album/sw.js") else None)
    pg.on("console", lambda m: errs.append(m.text)
          if m.type == "error" and not m.text.startswith("Failed to load resource")
          and "fetching the script" not in m.text else None)
    # the same for /album/sw.js: the browser fetches a service worker script without Playwright's extra X-Auth-Email
    # header, so the sandbox answers 403 (live, the sign-in cookie covers it); checked 11-24, not caused by the nav
    pg.on("pageerror", lambda e: errs.append(str(e)))
    for path, name in PAGES:
        pg.goto(BASE + path, wait_until="load"); pg.wait_for_timeout(800)
        nav = pg.evaluate("""() => { const n = document.querySelector('nav.anav'); if (!n) return null;
            return {label: n.getAttribute('aria-label'), links: [...n.querySelectorAll('a')].map(a => ({t: a.textContent,
            h: a.getAttribute('href'), cur: a.getAttribute('aria-current'), ht: a.getBoundingClientRect().height}))}; }""")
        check(nav is not None, f"{path}: nav present")
        if not nav:
            continue
        check([l["t"] for l in nav["links"]] == ["New", "Albums", "Shares"], f"{path}: links New, Albums, Shares")
        cur = [l["t"] for l in nav["links"] if l["cur"] == "page"]
        check(cur == [name], f"{path}: current page marked {cur}")
        check(all(l["ht"] >= 44 for l in nav["links"]), f"{path}: targets >= 44 px {[round(l['ht']) for l in nav['links']]}")
        pg.evaluate("document.activeElement && document.activeElement.blur()")
        seen = []
        for _ in range(4):
            pg.keyboard.press("Tab")
            seen.append(pg.evaluate("""() => { const a = document.activeElement; return [a.textContent.trim(),
                getComputedStyle(a).outlineStyle !== 'none' && parseFloat(getComputedStyle(a).outlineWidth) > 0]; }"""))
        names = [s[0] for s in seen]
        start = names.index("New") if "New" in names else -1
        check(start >= 0 and names[start:start + 3] == ["New", "Albums", "Shares"]
              and all(s[1] for s in seen[start:start + 3]), f"{path}: Tab order + outline {seen}")
        over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
        check(over <= 0, f"{path}: no horizontal scroll ({over})")
        if SHOTS:
            pg.screenshot(path=str(SHOTS / f"nav-{name.lower()}-390x844.png"))
        if AXE:
            pg.evaluate(AXE + "\n;true")
            res = pg.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
                values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
                return r.violations.map(v => v.id + ': ' + v.nodes.length + ' ' + v.nodes.slice(0,2).map(n => n.target.join(' ')).join(' | ')); }""")
            check(not res, f"{path}: axe {len(res)} violations {res[:3]}")
    for path, name in PAGES:  # every link lands where it says
        pg.goto(BASE + "/new", wait_until="load"); pg.wait_for_timeout(800)
        pg.click(f"nav.anav >> text={name}")
        pg.wait_for_load_state("load")
        check(pg.url.endswith(path), f"click {name} lands on {path} ({pg.url})")
    check(not errs, f"no console or page errors {errs[:3]}")
    b.close()
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
