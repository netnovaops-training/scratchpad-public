"""h8_jump.py LOCAL_DIR - phone: jump straight to the last app tile; how long until the tiles on screen show their picture."""
import sys, time
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    c = b.new_context(viewport={"width": 390, "height": 860}, storage_state=st)
    import os, mimetypes
    def router(route):
        u = route.request.url.split("?")[0]
        if "/home/" in u and u.endswith(".js"):
            return route.fulfill(path=os.path.join(sys.argv[1], "home.js"), content_type="text/javascript")
        route.continue_()
    c.route("**/*", router); p = c.new_page(); p.goto("https://example.com/home/", wait_until="load"); p.wait_for_timeout(2000)
    p.evaluate("[...document.querySelectorAll('.app')].pop().scrollIntoView({block:'center'})"); t = time.time()
    q = """[...document.querySelectorAll('.app')].filter(a=>{const r=a.getBoundingClientRect();return r.bottom>0&&r.top<innerHeight})
           .map(a=>a.querySelector('.glyph.art')?1:0)"""
    for i in range(30):
        v = p.evaluate(q)
        if v and all(v): print(f"{len(v)} tiles on screen, all pictures in {round((time.time()-t)*1000)} ms"); break
        p.wait_for_timeout(50)
    else: print("not all pictures after 1.5 s", v)
    p.screenshot(path="C:/tmp/h8/jump.png"); b.close()
