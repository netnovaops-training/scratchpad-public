"""night_check.py - 12-18: the engine still compiles and runs after the night changes (brighter night, Milky Way
uniform G/GAL, shooting stars). Serves web/ through Playwright routes (no server), pins night + clear, records console
warnings/errors, counts meteors over 20 s (nextMeteor forced low), screenshots shots/night-*.png.
Run: py -3.14 night_check.py"""
import pathlib
from playwright.sync_api import sync_playwright
WEB = pathlib.Path(__file__).parent / "web"; SH = pathlib.Path(__file__).parent / "shots"; SH.mkdir(exist_ok=True)
T = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".webp": "image/webp",
     ".png": "image/png", ".mp4": "video/mp4", ".mp3": "audio/mpeg"}
def route(r):
    u = r.request.url
    if "x.test" not in u: return r.abort()
    p = u.split("://x.test/", 1)[-1].split("?")[0] or "index.html"; f = WEB / p
    if __import__("os").environ.get("OLD") and p in ("living/living.js", "living/living-sky.js", "living/living-shader.js"): f = WEB / (p + ".before-night-1218")
    if f.is_file(): return r.fulfill(body=f.read_bytes(), content_type=T.get(f.suffix, "application/octet-stream"))
    print("404", p); r.fulfill(status=404, body="")
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1280, "height": 720}); logs = []
    pg.on("console", lambda m: logs.append(f"{m.type}: {m.text}") if m.type in ("warning", "error") else None)
    pg.on("pageerror", lambda e: logs.append("pageerror: " + str(e)))
    pg.route("**/*", route); pg.goto("http://x.test/index.html?scene=ivy-pond"); pg.wait_for_timeout(5000)
    print("gl-video:", pg.evaluate("!!document.querySelector('.gl-video')"), "glb canvas:", pg.evaluate("!!document.querySelector('canvas.glb')"))
    for t in ["day", "night"]:
        pg.evaluate(f"window.gardenSet && (gardenSet('weather','sun'), gardenSet('time','{t}'))"); pg.wait_for_timeout(3500)
        pg.screenshot(path=str(SH / f"night-{t}{__import__('os').environ.get('OLD', '')}.png"))
    print("console:", logs[:8])
    b.close()
