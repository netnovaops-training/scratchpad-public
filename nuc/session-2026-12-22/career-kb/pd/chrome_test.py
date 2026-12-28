"""Live: the phone app's Chrome buttons hold nothing private; a tap makes a code that signs a clean browser in once. Codes and links are never printed."""
import re, subprocess
from playwright.sync_api import sync_playwright
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True).stdout.strip(); bad = 0
CODE = "import devices\nr=devices._load()\n"; PY = lambda s: pat(f"docker exec printdammit python3 -c \"{s}\"")
def ok(n, v):
    global bad
    bad += not v; print("ok  " if v else "FAIL", n)
UA = "Mozilla/5.0 (Linux; Android 15; SM-S911U) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/28.0 Chrome/130.0.0.0 Mobile Safari/537.36"; S = "https://msdee.example.com"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    try:
        g = b.new_context(user_agent=UA, viewport={"width": 412, "height": 900}).new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e)))
        g.goto(pat("docker exec printdammit python3 /app/devices.py new 'chrome test (temp)' jason"), wait_until="load"); g.locator(".jbchrome").wait_for(timeout=20000)
        ok("no login anywhere in the page", not re.search(r"/d/[\w-]{20,}", g.content()))
        code = lambda: g.evaluate("fetch('/api/devices/chrome',{method:'POST',headers:{'X-Requested-With':'printdammit'}}).then(r=>r.json())")["path"]
        for k, end in ((".jbopen", "/jason?view=jobs"), (".jbchrome", "/jason")):
            with g.expect_request("**/api/devices/chrome") as rq: g.locator(k).click()
            ok(f"{k} asks for a code when tapped", rq.value.response().status == 200); g.wait_for_timeout(500)
            u = S + code() + ("?view=jobs" if "open" in k else ""); c = b.new_context(); n = c.new_page(); n.goto(u, wait_until="load"); n.wait_for_timeout(800)
            ok(f"clean browser signs in and lands on {end}", n.url == S + end and n.evaluate("fetch('/api/jobs').then(r=>r.status)") == 200)
            ok("the same code again is refused", b.new_context().new_page().goto(u).status == 403)
            n.goto(S + code()); ok("a browser already linked gets no second entry", PY(CODE + "print(sum(1 for x in r if x['name'].startswith('chrome test (temp), Chrome') and not x.get('off')))") == "1")
            kids = [*(kids if "open" not in k else []), n]
        st = lambda q: q.evaluate("fetch('/api/jobs').then(r=>r.status)")
        ok("a newly linked Chrome replaces the phone's older one", st(kids[0]) == 401 and st(kids[1]) == 200)
        ok("a linked Chrome can't link others", kids[1].evaluate("fetch('/api/devices/chrome',{method:'POST',headers:{'X-Requested-With':'printdammit'}}).then(r=>r.status)") == 403)
        ok("without the app's own link: no code", b.new_context().request.post(S + "/api/devices/chrome", headers={"X-Requested-With": "printdammit"}).status in (401, 403))
        ok("another site can't ask", g.context.request.post(S + "/api/devices/chrome").status == 403)
        x = code(); pid = PY(CODE + "print([y['id'] for y in r if y['name']=='chrome test (temp)' and not y.get('off')][0])"); off = g.evaluate("id=>fetch('/api/devices',{method:'POST',headers:{'X-Requested-With':'printdammit','Content-Type':'application/json'},body:JSON.stringify({action:'off',id})}).then(r=>r.status)", pid)
        ok("switching the phone off signs its Chrome out too", off == 200 and st(g) == 401 and st(kids[1]) == 401); ok("a code from a phone switched off is refused", b.new_context().new_page().goto(S + x).status == 403); ok("no page errors", not er)
    finally: print("test links on:", PY(CODE + "[x.update(off=1) for x in r if x['name'].startswith('chrome test')];devices._save(r);print(sum(1 for x in r if x['name'].startswith('chrome test') and not x.get('off')))")); print("failures", bad); b.close()
