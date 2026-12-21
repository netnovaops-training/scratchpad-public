"""12-20 afk: relax on a phone (Pixel 7 portrait, like Jason's screenshot): screenshot + layout of the top-level boxes
(what fills the empty dark area under the scene, what the cut-off top text is). After tapping Start. Public page."""
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    ctx = b.new_context(**p.devices["Pixel 7"]); pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(12000)
    pg.click("#start"); pg.wait_for_timeout(8000); pg.screenshot(path=OUT + "phone-relax-started.png")
    print(pg.evaluate("""() => { const out = [];
      const walk = (el, d) => { if (d > 3) return; for (const c of el.children) { const r = c.getBoundingClientRect(), cs = getComputedStyle(c);
        if (r.width * r.height < 400 || cs.display === 'none') continue;
        out.push(' '.repeat(d * 2) + c.tagName.toLowerCase() + (c.id ? '#' + c.id : '') + (c.className && typeof c.className === 'string' ? '.' + c.className.split(' ').join('.') : '')
          + ` [${r.left|0},${r.top|0} ${r.width|0}x${r.height|0}] pos=${cs.position} txt=${(c.innerText || '').trim().slice(0, 40).replace(/\\n/g, ' | ')}`); walk(c, d + 1); } };
      walk(document.body, 0); return innerWidth + 'x' + innerHeight + '\\n' + out.join('\\n'); }"""))
    print("errors", errs)
