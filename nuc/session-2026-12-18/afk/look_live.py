"""AFK 12-18 deploy check: relax (public), relax /cast/ (receiver URL) and the /home wall engine files are the new ones;
relax page loads with no errors; a hurricane pin shows sideways rain."""
import urllib.request
from playwright.sync_api import sync_playwright
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "relax-check"}), timeout=20); return r.status, r.read().decode("utf-8", "replace")
for u in ("https://relax.example.com/?v=w22", "https://relax.example.com/cast/?v=w22"):
    st, body = get(u); print(u, st, "w22" in body)
st, js = get("https://relax.example.com/living/living-sky.js?v=20261218w22"); print("engine sky life:", st, "skyLife" in js, "drawSun" in js)
st, js = get("https://relax.example.com/living/living.js?v=20261218w22"); print("engine gale:", st, "gale" in js)
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("https://relax.example.com/living.html?scene=ivy-pond&season=summer&time=day&wx=hurricane&v=w22"); pg.wait_for_timeout(12000)
    print("live hurricane:", pg.evaluate("(() => { const k = window.gardenSky; return {gale: k.gale, wind: k.wind, rain: k.rain, life: !!k.life}; })()"))
    pg.screenshot(path="live-hurricane.png"); print("errors:", errs); b.close()
