"""12-18 debug: does the storm cloud set reach the cloud canvas, and is it drawn in the sky piece?"""
import sys
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-gpu", "--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 1600, "height": 900})
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.goto("https://gallery.example.com/screen/living.html?scene=ivy-pond"); pg.wait_for_timeout(9000)
    pg.evaluate("window.gardenSet('season','summer');window.gardenSet('time','day');window.gardenSet('weather','rain')")
    for t in (2, 8, 16):
        pg.wait_for_timeout(t * 1000 if t == 2 else 6000)
        print(t, pg.evaluate("""(() => { const L = window.Living.ctx, cv = L.clouds.canvas, x = cv.getContext('2d').getImageData(0, 0, cv.width, Math.round(cv.height * .15)).data;
          let s = 0; for (let i = 3; i < x.length; i += 4) s += x[i]; return [cv.width, cv.height, Math.round(s / (x.length / 4)), L.clouds.storm.toFixed(2), document.body.dataset.weather, document.body.dataset.season]; })()"""))
    pg.screenshot(path="split/dbg-storm.png", clip={"x": 160, "y": 0, "width": 1280, "height": 360})
    b.close()
