"""12-20: list failed requests (URL + error) on /home and relax, signed in. Usage: failed_requests.py"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1600, "height": 900}); bad = []
    pg.on("requestfailed", lambda r: bad.append((r.url.split("?")[0][:120], r.failure)))
    pg.on("response", lambda r: bad.append((r.url.split("?")[0][:120], r.status)) if r.status >= 400 else None)
    sign_in(pg)
    for u in ("https://example.com/home", "https://relax.example.com/living.html"):
        bad.clear(); pg.goto(u, wait_until="load"); pg.wait_for_timeout(10000); print(u, sorted(set(map(str, bad))))
