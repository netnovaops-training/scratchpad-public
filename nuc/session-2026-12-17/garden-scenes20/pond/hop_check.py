"""12-17 hop check: frames every ~0.1 s around the frog jump -> hop-sheet.png."""
from playwright.sync_api import sync_playwright
from PIL import Image
import io
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1200, "height": 900})
    pg.goto("http://127.0.0.1:8731/index.html?scene=ivy-pond"); pg.wait_for_timeout(3000)
    pg.click("button[data-k=weather][data-v=calm]"); pg.click("button[data-k=time][data-v=day]"); pg.wait_for_timeout(5000)
    # play only the jump part of the story
    pg.evaluate("""() => { const L = living, m = L.scene.moments.find(x => x.id === 'gator');
      L.story({ story: [{ show: 'frogs', fade: .3 }, { wait: 1 }, m.story.find(s => s.hop), { wait: 2.5 }] }); }""")
    pg.wait_for_timeout(1250)
    b = pg.locator(".stage").bounding_box(); clip = {"x": b["x"] + b["width"] * .8, "y": b["y"] + b["height"] * .6, "width": b["width"] * .2, "height": b["height"] * .25}
    fr = []
    for n in range(16):
        fr.append(Image.open(io.BytesIO(pg.screenshot(clip=clip))).convert("RGB")); pg.wait_for_timeout(20)
    w, h = fr[0].size; s = Image.new("RGB", (w * 4, h * 4))
    for i, f in enumerate(fr): s.paste(f, ((i % 4) * w, (i // 4) * h))
    s.save("hop-sheet.png"); br.close()
