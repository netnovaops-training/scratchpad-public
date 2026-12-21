"""12-19 list 404 URLs + inline-script CSP source on relax living.html (public)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    pg = p.chromium.launch().new_page(); bad = []
    pg.on("response", lambda r: r.status >= 400 and bad.append((r.status, r.url)))
    pg.goto("https://relax.example.com/living.html?time=evening&wx=clear", wait_until="networkidle"); pg.wait_for_timeout(8000)
    print(bad); print(pg.evaluate("[...document.scripts].filter(s=>!s.src).map(s=>s.textContent.slice(0,120))"))
