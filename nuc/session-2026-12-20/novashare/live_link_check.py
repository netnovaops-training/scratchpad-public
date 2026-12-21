"""Signed-in live check (12-20): sharing a plain page link to Novashare gives "not kept" + Open link, no PDF filed."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
import ticket_shot

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    ticket_shot.sign_in(pg)
    pg.goto("https://drop.example.com/", wait_until="networkidle")
    r = pg.request.post("https://drop.example.com/share", form={"url": "https://example.com/"},
                        headers={"Accept": "application/json"})
    rows = r.json()
    print("http", r.status, [(x.get("status"), x.get("open"), (x.get("why") or "")[:60]) for x in rows])
    b.close()
