"""props_check.py - 12-18: meadow swing (day) + treehouse glow (night) on the test /home. Night first (real clock),
then forces day through the engine's set(); reports which props are showing, running animations, and errors."""
import sys
from playwright.sync_api import sync_playwright
base = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:200]))
    pg.goto(base + "/home/?scene=meadow"); pg.wait_for_timeout(12000)
    q = """() => ({time: document.getElementById('scene').dataset.time,
      actors: [...document.querySelectorAll('.actor')].map(a => [a.querySelector('img').src.split('/').pop(), getComputedStyle(a).opacity.slice(0,4), a.style.mixBlendMode]),
      anims: document.getAnimations().length})"""
    print("night", pg.evaluate(q)); pg.screenshot(path="shots/check-night.png", clip={"x": 380, "y": 0, "width": 800, "height": 320})
    pg.evaluate("() => { living.set('time', 'day'); }"); pg.wait_for_timeout(9000)
    print("day", pg.evaluate(q)); pg.screenshot(path="shots/check-day.png", clip={"x": 380, "y": 0, "width": 800, "height": 320})
    print("errors", [e for e in errs if "404" not in e and "Failed to load" not in e])
    b.close()
