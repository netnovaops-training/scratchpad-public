"""Ticket 1214 (caveman pass), afk run j 2026-12-09: list the visible sentences on Jason's own pages.

Signed in; for each page prints every visible text block of 25+ characters (p, li, h1-h3, label, small, summary,
figcaption, td), de-duplicated, with its tag, and saves a phone-width "before" screenshot.
Run under pass-cli run with crawl.refs (sign_in needs CRAWL_EMAIL).
"""
import json
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in

OUT = "D:/scratchpad/nuc/session-2026-12-09/afk-j/copy/"
PAGES = {"home": "/home/", "library": "/library/", "reports": "/reports", "tickets": "/tickets/"}
JS = """() => {
  const seen = new Set(), out = [];
  for (const el of document.querySelectorAll('h1,h2,h3,p,li,label,small,summary,figcaption,td,dd')) {
    if (!el.checkVisibility || !el.checkVisibility()) continue;
    if (el.querySelector('p,li,h1,h2,h3')) continue;
    const t = el.innerText.replace(/\\s+/g, ' ').trim();
    if (t.length < 25 || seen.has(t)) continue;
    seen.add(t); out.push([el.tagName.toLowerCase(), t]);
  }
  return out;
}"""

import os
os.makedirs(OUT, exist_ok=True)
with sync_playwright() as pw:
    b = pw.chromium.launch()
    c = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
    p0 = c.new_page(); sign_in(p0); p0.close()
    res = {}
    for name, path in PAGES.items():
        p = c.new_page()
        p.goto("https://example.com" + path, wait_until="load", timeout=40000)
        p.wait_for_timeout(3000)
        res[name] = p.evaluate(JS)
        p.screenshot(path=f"{OUT}{name}-before.png")
        p.close()
    b.close()
json.dump(res, open(OUT + "copy.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k, v in res.items():
    print(k, len(v), "blocks,", sum(len(t) for _, t in v), "chars")
