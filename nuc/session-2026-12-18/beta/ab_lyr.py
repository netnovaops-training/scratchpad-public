"""12-18: is the bottom-right tearing from the layer canvas? same frame with .lyr shown vs hidden."""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]); pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=day&wx=clear"); pg.wait_for_timeout(10000)
    clip = {"x": 1150, "y": 560, "width": 290, "height": 200}
    pg.screenshot(path="ab-on.png", clip=clip)
    pg.evaluate("document.querySelector('canvas.lyr').style.setProperty('display','none')"); pg.wait_for_timeout(500)
    pg.screenshot(path="ab-off.png", clip=clip); b.close()
