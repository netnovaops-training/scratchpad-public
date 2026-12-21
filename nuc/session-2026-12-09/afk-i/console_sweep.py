import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
PAGES = ["/home/", "/tickets/", "/tickets/new/", "/tickets/done", "/tickets/reports/", "/todo/", "/learning/", "/help/", "/tour/", "/apps/", "/notes.html", "/cv/", "/portfolio-completed/", "/library/", "/documents/", "/projects/"]
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    c = b.new_context(storage_state=st, viewport={"width": 390, "height": 860})
    for path in PAGES:
        p = c.new_page(); errs = []; bad = []
        p.on("console", lambda m: m.type == "error" and errs.append(m.text[:110]))
        p.on("pageerror", lambda e: errs.append("JS " + str(e)[:110]))
        p.on("response", lambda r: r.status >= 400 and bad.append(f"{r.status} {r.url.replace('https://example.com','')[:70]}"))
        try:
            r = p.goto("https://example.com" + path, wait_until="load", timeout=20000); p.wait_for_timeout(1500)
            ov = p.evaluate("document.documentElement.scrollWidth > innerWidth")
            print(f"{path} -> {r.status} {p.url.replace('https://example.com','')[:40]} sideways={ov} errs={len(errs)} bad={len(bad)}")
            for e in (errs + bad)[:5]: print("    ", e)
        except Exception as ex: print(path, "FAIL", str(ex)[:80])
        p.close()
    b.close()
