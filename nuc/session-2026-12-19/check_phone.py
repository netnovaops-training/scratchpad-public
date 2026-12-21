"""AFK #5: relax app on a phone in portrait (Pixel 7): where the scene, remote and Start card sit."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    ctx = b.new_context(**p.devices["Pixel 7"]); pg = ctx.new_page(); sign_in(pg)
    pg.goto("https://relax.example.com/", wait_until="networkidle"); pg.wait_for_timeout(5000)
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-19/phone-before-start.png")
    st = pg.locator("#start")
    if st.is_visible(): st.click(); pg.wait_for_timeout(5000)
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-19/phone-after-start.png")
    print(pg.evaluate("""() => ['#outside','#cabinet','#screen','#remote','.remote','#start','#osd','#panel'].map(s => { const e = document.querySelector(s);
      if (!e) return s + ' none'; const r = e.getBoundingClientRect(); return s + ' ' + [r.top, r.bottom, r.left, r.right].map(Math.round).join(',') + (e.hidden ? ' hidden' : ''); })"""))
    print(pg.evaluate("[innerWidth, innerHeight, document.body.dataset.tv]"))
