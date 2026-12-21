"""shoot_cards.py - A/B screenshots + behaviour checks for the sliding-cards test (mag4 demo), 2026-12-07.

Usage: py -3.14 shoot_cards.py BUILD_DIR OUT_DIR    (BUILD_DIR = theme-builds/mag4)
Per device (phone 412x880 @2, desktop 1366x900) and mode (Pure, Nova): 1 spread, 2 cards, 3 cards swiped to card 3,
4 a card opened. Writes OUT_DIR/<device>-<mode>-N.jpg and compare-<device>.jpg (rows = modes, columns = the 4 shots).
Checks (PASS/FAIL): no console errors; Next arrow moves the dots; ArrowRight moves focus to the next card; a tag chip
slides its card into view; Layout seg switches back to the spread; reduced motion still opens a card.
Ticket P3-UI-garden-report-category-pages-sliding-cards. OUTCOME 2026-12-07: see the run log in the session README.
"""
import io
import pathlib
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

B = pathlib.Path(sys.argv[1]).resolve() / "index.html"
OUT = pathlib.Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
SIZES = {"phone": dict(viewport={"width": 412, "height": 880}, device_scale_factor=2, is_mobile=True, has_touch=True),
         "desktop": dict(viewport={"width": 1366, "height": 900})}
fails = 0


def check(label, ok):
    """Print PASS/FAIL for one behaviour check and count failures."""
    global fails
    print(("PASS " if ok else "FAIL ") + label)
    fails += 0 if ok else 1


def snap(pg, name):
    """Viewport screenshot -> JPEG; returns the PIL image (for the compare sheet)."""
    im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    im.save(OUT / f"{name}.jpg", quality=85)
    return im


def to_hint(pg):
    """Scroll so the hint line above the pages sits near the top (same framing for spread and cards)."""
    pg.evaluate("window.scrollTo(0, document.querySelector('.hint').getBoundingClientRect().top + scrollY - 24)")
    pg.wait_for_timeout(400)


with sync_playwright() as p:
    br = p.chromium.launch()
    for dev, opts in SIZES.items():
        rows = []
        for mode, q in (("pure", ""), ("nova", "nova=1")):
            ctx = br.new_context(**opts)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.goto(B.as_uri() + ("?" + q if q else ""))
            pg.wait_for_timeout(1800)
            to_hint(pg)
            row = [snap(pg, f"{dev}-{mode}-1-spread")]
            pg.goto(B.as_uri() + "?" + "&".join(x for x in (q, "cards=1") if x))
            pg.wait_for_timeout(1200)
            to_hint(pg)
            row.append(snap(pg, f"{dev}-{mode}-2-cards"))
            pg.click("#dknext")
            pg.wait_for_timeout(700)
            check(f"{dev}/{mode}: Next arrow moves the dots to card 2",
                  pg.get_attribute(".dk-dot:nth-child(2)", "aria-current") == "true")
            pg.click(".dk-dot:nth-child(3)")
            pg.wait_for_timeout(800)
            check(f"{dev}/{mode}: dot 3 lights dot 3 (not the last visible card)",
                  pg.get_attribute(".dk-dot:nth-child(3)", "aria-current") == "true")
            row.append(snap(pg, f"{dev}-{mode}-3-swiped"))
            pg.focus(".rail li:nth-child(1) .dk-card")
            pg.keyboard.press("ArrowRight")
            pg.wait_for_timeout(600)
            check(f"{dev}/{mode}: ArrowRight moves focus to card 2",
                  pg.evaluate("[...document.querySelectorAll('.dk-card')].indexOf(document.activeElement)") == 1)
            pg.click("#tags [data-k=speed]")
            pg.wait_for_timeout(800)
            check(f"{dev}/{mode}: #speed chip slides the Speed card into view and dims the rest",
                  pg.evaluate("(()=>{const r=document.getElementById('rail'),c=document.querySelectorAll('.dk-card')[3].getBoundingClientRect(),"
                              "rr=r.getBoundingClientRect();return c.left>=rr.left-2&&c.right<=rr.right+2})()")
                  and pg.locator(".dk-card.dim").count() == 4)
            pg.click("#tags [data-k=all]")
            pg.wait_for_timeout(300)
            pg.click(".rail li:nth-child(3) .dk-card", force=True)
            pg.wait_for_timeout(2600)
            row.append(snap(pg, f"{dev}-{mode}-4-opened"))
            check(f"{dev}/{mode}: card opens the full page", pg.evaluate("document.querySelector('dialog').open"))
            check(f"{dev}/{mode}: no console errors", not errs or print("   ", errs[:3]))
            rows.append(row)
            ctx.close()
        # layout switch + reduced motion, once per device
        ctx = br.new_context(**opts, reduced_motion="reduce")
        pg = ctx.new_page()
        pg.goto(B.as_uri() + "?cards=1")
        pg.wait_for_timeout(800)
        check(f"{dev}: the Spread / Cards switch is on the page (not hidden in View options)", pg.is_visible("#layout"))
        pg.click("#layout [data-v=spread]")
        check(f"{dev}: Spread shows the spread again",
              pg.is_visible("#spread") and not pg.is_visible("#deck"))
        pg.click("#layout [data-v=cards]")
        pg.goto(B.as_uri())
        pg.wait_for_timeout(800)
        check(f"{dev}: the last pick (cards) is remembered after a reload", pg.is_visible("#deck"))
        pg.goto(B.as_uri() + "?cards=0")
        pg.wait_for_timeout(500)
        check(f"{dev}: ?cards=0 wins over the remembered pick", pg.is_visible("#spread"))
        pg.goto(B.as_uri() + "?cards=1")
        pg.wait_for_timeout(500)
        check(f"{dev}: photo cards are the default (picture fills the card)",
              pg.evaluate("(()=>{const c=document.querySelector('.dk-card').getBoundingClientRect(),"
                          "p=document.querySelector('.dk-pic').getBoundingClientRect();return p.height>=c.height-2})()"))
        pg.click("details.opts summary")
        pg.click("#cardstyle [data-v=paper]")
        check(f"{dev}: Card style > Paper puts the picture back on top only",
              pg.evaluate("document.querySelector('.dk-pic').getBoundingClientRect().height < "
                          "document.querySelector('.dk-card').getBoundingClientRect().height/2"))
        pg.click("#cardstyle [data-v=photo]")
        pg.click("details.opts summary")
        pg.click(".rail li:nth-child(2) .dk-card")
        pg.wait_for_timeout(500)
        check(f"{dev}: reduced motion opens a card at once", pg.evaluate("document.querySelector('dialog').open"))
        ctx.close()
        w, h = rows[0][0].size
        sc = 360 / w if dev == "phone" else 640 / w
        tw, th = int(w * sc), int(h * sc)
        sheet = Image.new("RGB", (tw * 4 + 50, th * 2 + 30), "#222")
        for r, row in enumerate(rows):
            for c, im in enumerate(row):
                sheet.paste(im.resize((tw, th)), (10 + c * (tw + 10), 10 + r * (th + 10)))
        sheet.save(OUT / f"compare-{dev}.jpg", quality=86)
    br.close()
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
