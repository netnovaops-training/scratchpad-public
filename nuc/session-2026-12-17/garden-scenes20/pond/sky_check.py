"""12-17 check sky.js: WebGL layers draw, wind sway moves plants, wet ground + sun glint, night moon reflection.
Shots: sky-*.png (stage only). Prints console errors and a pixel difference per state."""
from playwright.sync_api import sync_playwright
import io
from PIL import Image, ImageChops, ImageStat
def shot(pg, name):
    b = pg.locator(".stage").screenshot(path=f"sky-{name}.png"); return Image.open(io.BytesIO(b)).convert("RGB")
with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_page(viewport={"width": 900, "height": 700})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: m.type in ("error", "warning") and errs.append(m.text))
    pg.goto("http://127.0.0.1:8731/index.html"); pg.wait_for_timeout(2500)
    print("canvases:", pg.locator("canvas.glb").count(), pg.locator("canvas.gll").count())
    pg.click("button[data-k=time][data-v=day]"); pg.click("button[data-k=weather][data-v=wind]")
    pg.evaluate("Object.assign(gardenSky,{wind:.95,tw:.95,cloud:.1,tc:.1,wet:0})"); pg.wait_for_timeout(800)
    a = shot(pg, "windy"); pg.wait_for_timeout(400); b = pg.locator(".stage").screenshot(); b = Image.open(io.BytesIO(b)).convert("RGB")
    print("windy frame-to-frame change:", round(sum(ImageStat.Stat(ImageChops.difference(a, b)).mean), 2))
    pg.click("button[data-k=weather][data-v=sun]"); pg.click("button[data-k=time][data-v=morning]")
    pg.evaluate("Object.assign(gardenSky,{wind:.2,tw:.2,cloud:0,tc:0,rain:0,tr:0,wet:1})"); pg.wait_for_timeout(800)
    shot(pg, "wet-sun")
    pg.click("button[data-k=time][data-v=night]"); pg.evaluate("Object.assign(gardenSky,{wet:.6,cloud:0,tc:0})"); pg.wait_for_timeout(800)
    shot(pg, "night-moon"); print("sky line:", pg.text_content("#sky"))
    pg.click("button[data-sky=ff]"); pg.wait_for_timeout(15000); print("ff:", pg.text_content("#sky"), pg.evaluate("document.body.dataset.weather"))
    shot(pg, "ff-rain")
    print("errors:", errs[:5]); br.close()
