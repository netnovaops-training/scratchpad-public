"""dbg.py - one device, create an album, stop on the keyring page and dump its state (sandbox keyring2)."""
import subprocess, time
from playwright.sync_api import sync_playwright
AB, NS = "http://127.0.0.1:18341", "http://127.0.0.1:18342"
t = subprocess.Popen(["ssh", "-N", "-L", "18341:127.0.0.1:18341", "-L", "18342:127.0.0.1:18342", "server@100.64.0.10"])
time.sleep(3)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True)
        c = b.new_context(extra_http_headers={"X-Auth-Email": "pw@example.test"})
        p = c.new_page()
        log = []
        p.on("console", lambda m: log.append(m.type + ": " + m.text))
        p.on("pageerror", lambda e: log.append("pageerror: %s" % e))
        p.on("framenavigated", lambda f: log.append("NAV " + f.url[:120]) if f == p.main_frame else None)
        p.on("response", lambda r: log.append("RESP %s %s" % (r.status, r.url[:100])) if r.status >= 400 else None)
        p.goto(NS + "/devices"); p.wait_for_selector('body[data-ready="1"]', timeout=60000)
        p.fill("#label", "dbg"); p.click("#register"); p.wait_for_selector("#this-fp", timeout=60000)
        p.goto(AB + "/album/"); p.wait_for_selector("#homeMsg")
        p.click("#newBox summary"); p.fill("#newName", "dbg"); p.click("#create")
        p.wait_for_selector("#recover:not(.hidden)", timeout=30000)
        p.click("#recDone")
        for i in range(20):
            time.sleep(2)
            try:
                st = p.text_content("#support") if p.url.startswith(NS) else p.eval_on_selector_all(".msg", "els => els.map(e => e.id + ': ' + e.textContent).filter(t => !t.endsWith(': '))")
                vis = p.is_visible("#allow") if p.url.startswith(NS) else ""
            except Exception as e:
                st, vis = "ERR %s" % e, ""
            print(i, p.url[:60], st, vis)
        print("URL", p.url)
        if p.url.startswith(NS):
            print("support:", p.text_content("#support"), "| ask hidden:", p.evaluate("document.getElementById('ask').hidden"),
                  "| alerts:", p.text_content("#alerts"))
        else:
            print(p.eval_on_selector_all(".msg", "els => els.map(e => e.id + ': ' + e.textContent)"))
        for l in log:
            print("  ", l[:200])
finally:
    t.terminate()
