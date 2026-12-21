"""12-17 story check (Jason: alligator sees the frog, frog jumps in, alligator smiles and sinks, waves after him;
"do it in the afternoon"). Day + calm, plays the story, a frame every second -> story-sheet.png (4 x 6 grid)."""
from playwright.sync_api import sync_playwright
from PIL import Image
import io
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1200, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8731/index.html?scene=ivy-pond"); pg.wait_for_timeout(3000)
    pg.click("button[data-k=weather][data-v=calm]"); pg.click("button[data-k=time][data-v=day]"); pg.wait_for_timeout(7000)
    pg.click("button[data-k=moment][data-v=gator]")
    b = pg.locator(".stage").bounding_box(); clip = {"x": b["x"] + b["width"] * .6, "y": b["y"] + b["height"] * .4, "width": b["width"] * .4, "height": b["height"] * .5}
    frames = []
    for n in range(24):
        pg.wait_for_timeout(1000); frames.append(Image.open(io.BytesIO(pg.screenshot(clip=clip))).convert("RGB"))
    w, h = frames[0].size; w2, h2 = w // 2, h // 2
    sheet = Image.new("RGB", (w2 * 4, h2 * 6))
    for i, f in enumerate(frames): sheet.paste(f.resize((w2, h2)), ((i % 4) * w2, (i // 4) * h2))
    sheet.save("story-sheet.png"); print("errors:", errs); br.close()
