"""12-17 stress test (Jason: "overwhelm the background ... wrong size images, more images than supposed to").
Same scenes twice: normal and ?g-stress=1 (sizes x0.25..x6, shapes x0.4..x2.5, 40 wanted). Then, on the page, measures
every item: off the picture, above the picture top, taller than 42% of it, or covering more than a third of another
(not counting its own drift). Prints the guard report and the problems; saves screenshots in stress/."""
import os, json
from playwright.sync_api import sync_playwright
SCENES = ["east-summer-day", "rockies-autumn-morning", "south-spring-evening", "japan-spring-day", "north-winter-night",
          "west-summer-night", "alaska-summer-day", "british-spring-wet"]
CHECK = """() => {
  const sc = document.querySelector('.gscene').getBoundingClientRect(), bad = [];
  const ims = [...document.querySelectorAll('.gground img')].filter(i => !i.hidden && i.complete && i.naturalHeight);
  const R = ims.map(i => [i, i.getBoundingClientRect()]);
  for (const [i, r] of R) {
    const n = i.src.split('/').pop().split('?')[0];
    if (r.bottom > sc.bottom + 2 || r.right < sc.left || r.left > sc.right) bad.push('off ' + n);
    if (r.height > .42 * Math.max(sc.height, sc.width * 768 / 1344) + 2) bad.push('too tall ' + n);
  }
  for (let a = 0; a < R.length; a++) for (let b = a + 1; b < R.length; b++) {
    const [ia, ra] = R[a], [ib, rb] = R[b]; if (ia.dataset.x === ib.dataset.x && ia.dataset.y === ib.dataset.y) continue;
    const w = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left), h = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
    if (w > 0 && h > 0 && w * h > Math.min(ra.width * ra.height, rb.width * rb.height) / 3) bad.push('overlap ' + ia.src.split('/').pop().split('~')[0] + '/' + ib.src.split('/').pop().split('~')[0]);
  }
  return {report: window.gGround, shown: R.length, bad};
}"""
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []; total = {"runs": 0, "bad": 0}
    for name, vp, dsf in (("desk", {"width": 1440, "height": 900}, 1), ("phone", {"width": 390, "height": 844}, 1)):
        ctx = b.new_context(viewport=vp, device_scale_factor=dsf); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)[:140]))
        pg.goto("https://example.com/auth/?next=/home/", timeout=90000); pg.click("details.pw-fallback summary")
        pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
        pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden')")
        for sc in SCENES:
            for mode in ("", "&g-stress=1"):
                for seed in (0, 7):
                    pg.goto(f"https://example.com/home/?g-scene={sc}&g-date=2026-07-01T12:00&g-seed={seed}{mode}", wait_until="domcontentloaded", timeout=60000); pg.wait_for_timeout(5000)
                    pg.evaluate("document.querySelectorAll('main, .top .wrap, .gcritters').forEach(e => e.style.visibility = 'hidden')"); pg.wait_for_timeout(400)
                    r = pg.evaluate(CHECK); total["runs"] += 1; total["bad"] += len(r["bad"])
                    tag = f"{name}-{sc}-{'stress' if mode else 'normal'}-{seed}"
                    pg.screenshot(path=f"stress/{tag}.png")
                    print(tag, json.dumps(r["report"]), "shown", r["shown"], "BAD" if r["bad"] else "ok", r["bad"][:4])
        ctx.close()
    print("TOTAL", total, "errors:", errs[:5]); b.close()
