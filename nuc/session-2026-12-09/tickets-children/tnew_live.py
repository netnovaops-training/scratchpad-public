import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
from PIL import Image, ImageChops
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for w in (390, 1366):
        c = b.new_context(viewport={"width": w, "height": 900}, storage_state=st); p = c.new_page(); bad, rows = [], []
        p.on("console", lambda m: bad.append(m.text[:150]) if m.type in ("error", "warning") else None)
        p.on("pageerror", lambda e: bad.append("PAGEERROR " + str(e)[:150]))
        p.on("requestfinished", lambda r: rows.append((r.url.split("?")[0][-48:], r.sizes()["responseBodySize"], r.response().status, r.response().headers.get("cache-control"))))
        resp = p.goto("https://example.com/tickets/new/", wait_until="load"); p.wait_for_timeout(2500)
        print(w, "CSP:", (resp.headers.get("content-security-policy") or "NONE")[:60], "| fonts:", p.evaluate("[...document.fonts].filter(f=>f.status==='loaded').map(f=>f.family+' '+f.weight).sort().join(', ')"))
        for r in rows: print("  ", r)
        print("   console:", bad)
        p.screenshot(path=f"C:/tmp/tix/tnew-after-{w}.png", full_page=True); c.close()
        a, z = Image.open(f"C:/tmp/tix/tnew-live-{w}.png").convert("RGB"), Image.open(f"C:/tmp/tix/tnew-after-{w}.png").convert("RGB")
        if a.size == z.size:
            d = ImageChops.difference(a, z).convert("L").point(lambda v: 255 if v > 24 else 0); print("   vs before:", f"{100*d.histogram()[255]/(a.size[0]*a.size[1]):.2f}% px differ")
    b.close()
