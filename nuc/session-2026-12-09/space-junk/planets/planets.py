# Close-up sheet of the belt pieces: render each drifter's SVG large, side by side (preview only)
import subprocess, sys, time
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8943", "--bind", "127.0.0.1", "-d", "C:/tmp/junk/site"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1100, "height": 420}, color_scheme="dark", device_scale_factor=2)
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.goto("http://127.0.0.1:8943/index.html"); pg.wait_for_timeout(3000)
        pg.evaluate("""() => { const s = document.createElement('div'); s.id = 'sheet';
          s.style.cssText = ''; document.body.prepend(s);
          s.style.setProperty('position','fixed'); s.style.setProperty('inset','0'); s.style.setProperty('z-index','99');
          s.style.setProperty('background','var(--bg)'); s.style.setProperty('display','flex'); s.style.setProperty('gap','24px');
          s.style.setProperty('align-items','center'); s.style.setProperty('padding','20px'); s.style.setProperty('flex-wrap','wrap');
          for (const d of document.querySelectorAll('.belt .world, .belt .sat, .belt .drift:not(.world):not(.sat)')) {
            const c = d.querySelector('svg').cloneNode(true); c.style.setProperty('width', d.classList.contains('world') ? '160px' : '90px'); s.append(c); } }""")
        pg.wait_for_timeout(500); pg.screenshot(path="C:/tmp/junk/shots/planets-sheet.png"); print("errors", errs)
        b.close()
finally:
    srv.terminate()
