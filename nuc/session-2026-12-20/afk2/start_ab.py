"""12-20 afk2: start card position, branch screen.css (route) vs live, on phones / tablet / desktop; reports overlap
between #start and #remote / the scene picture. Usage: start_ab.py"""
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk2/"
css = open(OUT + "screen-branch.css", encoding="utf-8").read()
JS = """() => { const r = e => { const b = document.querySelector(e).getBoundingClientRect(); return [Math.round(b.top), Math.round(b.bottom), Math.round(b.left), Math.round(b.right)]; };
  const s = r('#start'), m = r('#remote'); const over = !(s[1] <= m[0] || m[1] <= s[0] || s[3] <= m[2] || m[3] <= s[2]);
  const c = r('#corner'), g = r('#menuBtn'); const cg = !(c[1] <= g[0] || g[1] <= c[0] || c[3] <= g[2] || g[3] <= c[2]);
  return { start: s, remote: m, overlapRemote: over, cornerHitsSettings: cg, remoteInside: m[2] >= 0 && m[3] <= innerWidth, h: innerHeight }; }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, kw in (("pixel7", p.devices["Pixel 7"]), ("iphoneSE", p.devices["iPhone SE"]), ("ipad", p.devices["iPad Mini"]), ("desktop", {"viewport": {"width": 1600, "height": 900}}), ("phone-land", p.devices["Pixel 7 landscape"])):
        for v in ("live", "branch"):
            ctx = b.new_context(**kw); pg = ctx.new_page()
            if v == "branch": pg.route(lambda u: "/screen.css" in u, lambda r: r.fulfill(status=200, body=css, content_type="text/css"))
            pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(4000)
            print(name, v, pg.evaluate(JS)); pg.screenshot(path=f"{OUT}start-{name}-{v}.png"); ctx.close()
