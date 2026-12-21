import sys, importlib.util
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
D = "D:/scratchpad/nuc/session-2026-12-18/afk/home-flower/"
def route(rt):
    u = rt.request.url.split("?")[0]
    if "/garden/plants/" in u: return rt.fulfill(body=open(D + "plants/" + u.split("/garden/plants/")[1], "rb").read(), content_type="application/json" if u.endswith(".json") else "image/webp")
    for name, ct in (("garden.css", "text/css"), ("garden.js", "text/javascript"), ("fraunces-600.woff2", "font/woff2")):
        if u.endswith("/" + name): return rt.fulfill(body=open(D + name, "rb").read(), content_type=ct)
    rt.continue_()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 900})
    sign_in(pg); pg.route("**/*", route)
    pg.goto("https://example.com/home/?g-pal=winter", wait_until="load", timeout=60000); pg.wait_for_timeout(6000)
    print(pg.evaluate("""()=>{const out=[];document.querySelectorAll('.hello *').forEach(e=>{if(!/winter/i.test(e.textContent)||e.children.length>1)return;const c=getComputedStyle(e);
      out.push({tag:e.tagName,cls:e.className,id:e.id,color:c.color,op:c.opacity,anim:c.animationName,filter:c.filter,mix:c.mixBlendMode,txt:e.textContent.trim().slice(0,40)})});return out}"""))
    b.close()
