"""Ticket 1204 (afk run j): signed in, music. must open Navidrome as user1@example.com with the 63 playlists, no login."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(viewport={"width": 1280, "height": 800})
    p0 = c.new_page(); sign_in(p0); p0.close()
    p = c.new_page(); codes = []
    p.on("response", lambda r: codes.append((r.status, r.url.split("?")[0][-40:])) if "/api/" in r.url else None)
    p.goto("https://music.example.com/app/", wait_until="load", timeout=40000); p.wait_for_timeout(6000)
    print("url:", p.url[8:70], "| pwform:", p.locator("input[type=password]").count())
    print("api statuses:", sorted({s for s, _ in codes}), "count", len(codes))
    p.screenshot(path="music-after.png")
    p.goto("https://music.example.com/app/#/playlist", wait_until="load"); p.wait_for_timeout(5000)
    body = p.evaluate("document.body.innerText")
    print("playlist page mentions 1-63 of 63:", "63" in body, "| user menu shows:", p.evaluate("(document.querySelector('[aria-label*=\"rofile\"],[title*=\"rofile\"]')||{}).title||''"))
    p.screenshot(path="music-playlists.png")
    b.close()
