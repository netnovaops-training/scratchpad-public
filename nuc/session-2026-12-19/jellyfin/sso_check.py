"""12-19 P1-OPS-jellyfin-sso-sign-500-12-4: signed in to example.com, open media.example.com and follow the
household SSO hop; report every status on the way, the final URL, whether Jellyfin's home loaded, and errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 800}); hops = []; errs = []
    pg.on("response", lambda r: ("media.example.com" in r.url or "/auth/oidc" in r.url) and r.request.resource_type == "document" and hops.append((r.status, r.url.split("?")[0][:80])))
    pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
    sign_in(pg)
    pg.goto("https://media.example.com/", wait_until="networkidle"); pg.wait_for_timeout(6000)
    for h in hops: print("hop", *h)
    print("final", pg.url.split("?")[0][:90], "| title", pg.title())
    print("signed-in jellyfin:", pg.evaluate("!!localStorage.getItem('jellyfin_credentials') && JSON.parse(localStorage.getItem('jellyfin_credentials')).Servers.some(s => s.AccessToken)"))
    print("errors", errs[:4])
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-19/jellyfin/sso-1280.jpg", type="jpeg", quality=75)
    b.close()
