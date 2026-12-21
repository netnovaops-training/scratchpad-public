"""12-17 swim check: turtle at day and night; frames every 2 s (swim-<time>-<n>.png crops round the turtle)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1000, "height": 760})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8731/index.html?scene=ivy-pond"); pg.wait_for_timeout(3000)
    pg.click("button[data-k=weather][data-v=calm]")
    for tm in ("day", "night"):
        pg.click(f"button[data-k=time][data-v={tm}]"); pg.wait_for_timeout(6000)
        pg.click("button[data-k=moment][data-v=turtle]")
        for n in range(9):
            pg.wait_for_timeout(2000)
            b = pg.locator(".stage").bounding_box()
            pg.screenshot(path=f"swim-{tm}-{n}.png", clip={"x": b["x"] + b["width"] * .55, "y": b["y"] + b["height"] * .45, "width": b["width"] * .3, "height": b["height"] * .3})
            print(tm, n, pg.evaluate("(() => { const e = [...document.querySelectorAll('img.moment')].find(i => i.src.includes('turtle')); return getComputedStyle(e).opacity.slice(0,4) + ' ' + e.style.transform.slice(0, 60); })()"))
    print("errors:", errs); br.close()
