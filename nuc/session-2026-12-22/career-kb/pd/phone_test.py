"""Live, phone width: the phone box, the bookmark read from the real button and run on a made-up job page, and the filled form that waits for a tap. Nothing is sent; temp link off after."""
import json, subprocess, urllib.parse
from playwright.sync_api import sync_playwright
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True).stdout.strip(); bad = 0
def ok(n, v):
    global bad
    bad += not v; print("ok  " if v else "FAIL", n)
UA = "Mozilla/5.0 (Linux; Android 16; Pixel 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36"; S = "https://msdee.example.com"
JOB = "<!doctype html><meta charset=utf-8><h1>Zztest Cook</h1><div data-testid=inlineHeader-companyName>Zztest Café & Co</div><div id=jobDescriptionText>" + "Cook food & keep the kitchen clean. 100% teamwork. " * 12 + "</div>"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    try:
        c = b.new_context(user_agent=UA, viewport={"width": 412, "height": 900}, device_scale_factor=2, is_mobile=True, has_touch=True, permissions=["clipboard-read", "clipboard-write"]); c.route("https://www.indeed.com/**", lambda r: r.fulfill(status=200, content_type="text/html", headers={"Content-Security-Policy": "script-src 'none'"}, body=JOB))
        asks = []; c.on("request", lambda r: "/api/jobs/ask" in r.url and asks.append(r.url)); g = c.new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e)))
        g.goto(pat("docker exec printdammit python3 /app/devices.py new 'phone test (temp)' jason")); g.goto(S + "/jason?view=jobs"); g.locator(".jbphone").wait_for(timeout=20000); ok("phone sees the phone way, not the install box", not g.locator(".jbget").is_visible())
        g.locator(".jbphone summary").click(); g.locator("[data-bm]").click(); g.wait_for_timeout(500); bm = g.evaluate("navigator.clipboard.readText()"); ok("bookmark copied", bm.startswith("javascript:(")); g.locator(".jbphone").screenshot(path="out/phone-way.png")
        j = c.new_page(); j.goto("https://www.indeed.com/viewjob?jk=abc123")
        with c.expect_page() as np: c.new_cdp_session(j).send("Runtime.evaluate", {"expression": urllib.parse.unquote(bm[11:]), "userGesture": True})
        n = np.value; n.wait_for_load_state(); n.locator(".jbform[open]").wait_for(timeout=20000); n.wait_for_timeout(1500); v = n.evaluate("Object.fromEntries(['link','title','company','text'].map(k=>[k,document.querySelector('.jbask').elements[k].value]))")
        ok("boxes are filled from the job page", v["title"] == "Zztest Cook" and v["company"] == "Zztest Café & Co" and len(v["text"]) > 400 and v["link"] == "https://www.indeed.com/viewjob?jk=abc123"); ok("job words leave the address bar", "#job" not in n.url); ok("nothing is sent until you tap", not asks); n.screenshot(path="out/phone-filled.png")
        n.goto(S + "/jason?view=jobs#job=%7Bbroken"); n.wait_for_timeout(1500); ok("a broken link does no harm", not er); g.wait_for_timeout(200)
    finally: print("links on", pat("""docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if '(temp)' in x['name']];devices._save(r);print(sum(1 for x in r if '(temp)' in x['name'] and not x.get('off')))" """)); print("failures", bad); b.close()
