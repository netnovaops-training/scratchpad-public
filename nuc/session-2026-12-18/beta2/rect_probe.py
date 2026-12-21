"""12-19 probe: where the scene picture sits inside .stage (for far-canopy items)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900}); sign_in(pg)
    pg.goto("https://example.com/home/ivy-beta/app/beta.html?time=day&wx=clear&add=", wait_until="networkidle"); pg.wait_for_timeout(3000)
    print(pg.evaluate("""(() => [...document.querySelectorAll('.stage canvas')].map(c => { let g; try { g = c.getContext('2d'); } catch (e) {} if (!g) return c.className + ' webgl';
      const d = g.getImageData(0, 0, c.width, c.height).data; let a = 0, gr = 0; for (let i = 3; i < d.length; i += 16) { if (d[i] > 200) { a++; if (d[i-2] > d[i-3] && d[i-2] > d[i-1]) gr++; } }
      return c.className + ' ' + c.width + 'x' + c.height + ' opaque=' + a + ' green=' + gr; }).join('\\n'))()"""))
    print(pg.evaluate("""(() => { const s = document.querySelector('.stage'), r = s.getBoundingClientRect();
      return [...s.querySelectorAll(':scope > *, :scope > .pic > *')].slice(0, 30).map(e => { const q = e.getBoundingClientRect(), cs = getComputedStyle(e);
        return e.tagName + '.' + e.className + ' ' + [q.left - r.left, q.top - r.top, q.width, q.height].map(Math.round) + ' fit=' + cs.objectFit + ' pos=' + cs.objectPosition; }).join('\\n') + '\\nstage ' + [r.width, r.height]; })()"""))
    b.close()
