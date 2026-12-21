"""kids.py - cold signed-in sizes of /tickets child pages + /home image list (folder, in first screen or not)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for u in ("https://example.com/tickets/done", "https://example.com/tickets/progress",
              "https://example.com/tickets/new/", "https://example.com/t/1173"):
        c = b.new_context(viewport={"width": 390, "height": 900}, storage_state=st); p = c.new_page()
        cdp = c.new_cdp_session(p); cdp.send("Network.enable"); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
        n = {"r": 0, "b": 0, "big": []}
        cdp.on("Network.requestWillBeSent", lambda e: n.__setitem__("r", n["r"] + 1))
        cdp.on("Network.loadingFinished", lambda e: n.__setitem__("b", n["b"] + e["encodedDataLength"]))
        r = p.goto(u, wait_until="load"); p.wait_for_timeout(2500)
        print(f"{u[25:]:22} final {p.url[25:]:28} req {n['r']:3} {n['b']/1024:7.1f} KB dom {p.evaluate('document.getElementsByTagName(\"*\").length')}")
        c.close()
    c = b.new_context(viewport={"width": 390, "height": 900}, storage_state=st); p = c.new_page()
    p.goto("https://example.com/home/", wait_until="load"); p.wait_for_timeout(3000)
    rows = p.evaluate("""() => [...document.querySelectorAll('img')].map(i => { const r = i.getBoundingClientRect();
        return [i.currentSrc.split('/home/')[1] || i.currentSrc, r.top < innerHeight && r.bottom > 0, i.loading, i.complete] })""")
    from collections import Counter
    print("img tags", len(rows), "first screen", sum(1 for r in rows if r[1]), "lazy attr", sum(1 for r in rows if r[2] == "lazy"))
    print(Counter((r[0].split('/')[0], r[1]) for r in rows))
    print("css bg images:", p.evaluate("[...performance.getEntriesByType('resource')].filter(e=>e.initiatorType==='css' && /webp|png|svg/.test(e.name)).length"))
    b.close()
