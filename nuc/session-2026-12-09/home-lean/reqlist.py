import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    c = b.new_context(storage_state=st); p = c.new_page(); rows = []
    p.on("requestfinished", lambda r: rows.append((r.url[:90], r.sizes()["responseBodySize"], (r.response().headers.get("content-encoding") or "-"), r.response().headers.get("cache-control"))))
    p.goto(sys.argv[1], wait_until="load"); p.wait_for_timeout(3000)
    for r in rows: print(r)
    print(p.evaluate("[...document.fonts].filter(f=>f.status==='loaded').map(f=>f.family+' '+f.weight).join(', ')"))
    b.close()
