"""12-19 gentle sway check (relax scene, phone): far fruit gone, items only under branches, treeline motion per 0.5 s
(mean abs pixel change in the strip band; lower = calmer), 0 errors. Saves 3 frames as a side-by-side strip."""
import sys, io
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops, ImageStat
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    ctx = b.new_context(**p.devices["Pixel 7"]); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
    sign_in(pg)
    pg.goto("https://relax.example.com/living.html?scene=ivy-pond&xmas=0", wait_until="networkidle"); pg.wait_for_timeout(9000)
    print("versions:", pg.evaluate("[...document.scripts].map(s=>s.src.split('/').pop()).filter(s=>/sky|shader|hang/.test(s)).join(' ')"))
    print("far fruit:", pg.evaluate("document.querySelectorAll('.hang-far .hang-item').length"),
          "branch items:", pg.evaluate("document.querySelectorAll('.hang-branch .hang-item').length"),
          "wind tw:", pg.evaluate("window.gardenSky && gardenSky.wind"))
    st = pg.locator(".stage").bounding_box()
    band = {"x": st["x"], "y": st["y"], "width": st["width"], "height": st["height"] * .45}
    fr = []
    for i in range(7):
        fr.append(Image.open(io.BytesIO(pg.screenshot(clip=band))).convert("L")); pg.wait_for_timeout(500)
    d = [ImageStat.Stat(ImageChops.difference(fr[i], fr[i + 1])).mean[0] for i in range(6)]
    print("treeline change per 0.5 s:", [round(x, 2) for x in d])
    w, h = fr[0].size; s = Image.new("L", (w * 3 + 20, h), 0)
    for i, k in enumerate((0, 3, 6)): s.paste(fr[k], (i * (w + 10), 0))
    s.save("D:/scratchpad/nuc/session-2026-12-19/sway-frames.png")
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-19/sway-phone.png")
    print("errors", errs)
