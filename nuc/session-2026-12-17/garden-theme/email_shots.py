"""Four season/weather pictures of the live Garden theme for Robin's email (12-17). Scene only: the right side of the
header is cropped so no names or status show. Signed in as Jason (crawl.refs via pass-cli run)."""
import os, sys, pathlib
from playwright.sync_api import sync_playwright
from PIL import Image
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
SHOTS = {"spring-morning": "g-region=east&g-date=2027-04-22T08:30&g-wx=sun",
         "summer-day": "g-region=east&g-date=2027-07-10T13:00&g-wx=cloud-sun",
         "autumn-evening": "g-region=north&g-date=2027-10-15T17:30&g-wx=sun",
         "winter-snow": "g-region=east&g-date=2027-01-20T11:00&g-wx=snow",
         "summer-rain-west": "g-region=west&g-date=2027-06-20T10:00&g-wx=rain"}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_context(viewport={"width": 1600, "height": 900}).new_page()
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter"); pg.wait_for_timeout(4000)
    pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden')")
    for name, q in SHOTS.items():
        pg.goto(f"https://example.com/home/?{q}", wait_until="networkidle"); pg.wait_for_timeout(3000)
        if "/auth" in pg.url: sys.exit("sign-in failed")
        pg.screenshot(path=str(out / f"{name}.png"))
        im = Image.open(out / f"{name}.png").convert("RGB").crop((760, 0, 1600, 640)); im.thumbnail((640, 640))
        im.save(out / f"{name}.jpg", quality=78); print(name, im.size)
    b.close()
