"""Signed-in phone-size picture of Mom's home page (12-21 AFK). Usage: home_shot.py OUT.png [url]"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
out = sys.argv[1]; url = sys.argv[2] if len(sys.argv) > 2 else "https://msdee.example.com/"
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    msgs = []
    pg.on("console", lambda m: msgs.append(m.type + ": " + m.text[:150]))
    pg.on("response", lambda r: msgs.append(f"{r.status} {r.url[-60:]}") if r.status >= 300 else None)
    assert sign_in(pg)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(4000)
    pg.screenshot(path=out, full_page=False)
    print("\n".join(msgs[:20]))
    print("icon ok:", pg.evaluate("(() => { const i = document.querySelector('header img'); return i && i.naturalWidth })()"))
    print("sbox:", pg.evaluate("getComputedStyle(document.querySelector('#find .sbox')).display + ' ' + document.querySelector('#findq').getBoundingClientRect().width"))
    b.close()
