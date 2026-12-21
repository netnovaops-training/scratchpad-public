"""check.py - T1036 render check (2026-11-27 autopilot): load the patched send page from disk in a phone-sized
Chromium, add a tiny photo, and report the size text, the play-time label, and the remove button's box and hit test.
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

page_path = Path(sys.argv[1]).resolve()
png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 375, "height": 812}, has_touch=True, is_mobile=True)
    pg.goto(page_path.as_uri())
    pg.set_input_files("#file", files=[{"name": "tiny.png", "mimeType": "image/png", "buffer": png}])
    pg.wait_for_timeout(400)
    print("drop:", pg.inner_text("#dropText").replace("\n", " | "))
    print("label:", pg.inner_text("#viewLabel"))
    info = pg.evaluate("""() => { const x = document.querySelector('.thumbx'); if (!x) return null;
      const r = x.getBoundingClientRect(); const cs = getComputedStyle(x, '::before');
      return {w: r.width, h: r.height, aria: x.getAttribute('aria-label'), dot: cs.backgroundColor, inset: cs.top,
              corner: document.elementFromPoint(r.left + 3, r.bottom - 3) === x,
              mid: document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === x}; }""")
    print("thumbx:", info)
    pg.locator(".thumb").first.screenshot(path=str(page_path.parent.parent / "thumb.png"))
    pg.click(".thumbx")
    pg.wait_for_timeout(200)
    print("after remove, thumbs:", pg.locator(".thumb").count())
    b.close()
