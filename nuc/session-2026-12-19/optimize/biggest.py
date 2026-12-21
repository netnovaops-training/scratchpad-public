"""12-19: largest responses per surface (to pick what to shrink)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
PAGES = {"relax-scene": "https://relax.example.com/living.html?scene=ivy-pond",
         "home": "https://example.com/home/", "jellyfin-livetv": "https://media.example.com/web/#/livetv"}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=3)
    sign_in(pg); pg.goto("https://media.example.com/", wait_until="networkidle"); pg.wait_for_timeout(3000)
    for name, url in PAGES.items():
        got = []
        h = lambda r: got.append((int(r.headers.get("content-length") or 0) or (len(r.body()) if r.ok else 0), r.request.resource_type, r.url.split("?")[0][-70:], r.headers.get("cache-control", "")[:30]))
        pg.on("response", h); pg.goto("about:blank"); pg.goto(url, wait_until="networkidle"); pg.wait_for_timeout(5000); pg.remove_listener("response", h)
        print("==", name)
        for n, t, u, cc in sorted(got, reverse=True)[:12]: print(f"{n//1024:6} KB {t:10} {u}  [{cc}]")
    b.close()
