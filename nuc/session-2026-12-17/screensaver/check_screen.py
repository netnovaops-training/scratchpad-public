"""check_screen.py - signed-in browser check of gallery.example.com/screen (12-17): page loads, index loads,
a picture shows (video or art), Start makes the audio mixer run and a radio stream play; console errors listed.
Screenshots: check-screen.png (stage), check-panel.png (settings). Uses ticket_shot.sign_in (house sign-in)."""
import sys, asyncio
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    errs = []; pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:160]))
    pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:200]))
    pg.on("requestfailed", lambda r: errs.append("FAILED " + r.url[:90]))
    pg.on("response", lambda r: r.status >= 400 and errs.append(f"{r.status} " + r.url[:90]))
    sign_in(pg)
    pg.goto("https://gallery.example.com/screen/", wait_until="load"); pg.wait_for_timeout(6000)
    print("picture:", pg.evaluate("[...document.querySelectorAll('#stage .on')].map(e=>e.tagName+' '+(e.currentSrc||e.src).split('/').pop())"))
    print("corner:", pg.inner_text("#cond"))
    pg.screenshot(path="check-screen.png")
    pg.click("#start"); pg.wait_for_timeout(12000)
    print("radio:", pg.evaluate("({src: document.getElementById('radio').src.slice(0,50), paused: document.getElementById('radio').paused, t: document.getElementById('radio').currentTime})"))
    print("station text:", pg.inner_text("#station"))
    pg.click("#menuBtn"); pg.wait_for_timeout(800); pg.screenshot(path="check-panel.png")
    print("themes:", pg.evaluate("[...document.querySelectorAll('#themes button')].map(b=>b.textContent+(b.disabled?' (off)':'')+(b.getAttribute('aria-pressed')=='true'?' *':''))"))
    print("errors:", errs or "none")
    b.close()
