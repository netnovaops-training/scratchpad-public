# 12-18 preview of the /home hero layout with 3 palettes (moss, lake, dusk): screenshots + measured contrast.
# Run: pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- python look_homepal.py
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
D = "D:/scratchpad/nuc/session-2026-12-18/afk/home-flower/"
def route(rt):
    u = rt.request.url.split("?")[0]
    if u.endswith("/living/living.css"): return rt.fulfill(body=open(D + "living.css", "rb").read(), content_type="text/css")
    if "/garden/plants/" in u: return rt.fulfill(body=open(D + "plants/" + u.split("/garden/plants/")[1], "rb").read(), content_type="application/json" if u.endswith(".json") else "image/webp")
    if "/garden/flower-tone/" in u: return rt.fulfill(body=open(D + "flower-tone/" + u.split("/garden/flower-tone/")[1], "rb").read(), content_type="image/webp")
    for name, ct in (("garden.js", "text/javascript"), ("garden.css", "text/css"), ("flower-light.json", "application/json"), ("fraunces-600.woff2", "font/woff2")):
        if u.endswith("/" + name): return rt.fulfill(body=open(D + name, "rb").read(), content_type=ct)
    rt.continue_()
MEASURE = """()=>{
 const lum=c=>{const m=c.match(/[\\d.]+/g).map(Number);const f=v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)};return .2126*f(m[0])+.7152*f(m[1])+.0722*f(m[2])};
 const cr=(a,b)=>{const x=lum(a),y=lum(b);return +((Math.max(x,y)+.05)/(Math.min(x,y)+.05)).toFixed(2)};
 const surf=getComputedStyle(document.documentElement).getPropertyValue('--surface').trim();
 const toRgb=h=>{const d=document.createElement('i');d.style.color=h;document.body.appendChild(d);const c=getComputedStyle(d).color;d.remove();return c};
 const S=toRgb(surf), out={cls:document.documentElement.className, pal:document.documentElement.dataset.gpal};
 let worst=99, wsel='';
 document.querySelectorAll('.card, .app').forEach(el=>{el.querySelectorAll('*').forEach(t=>{if(!t.childNodes.length||![...t.childNodes].some(n=>n.nodeType==3&&n.textContent.trim()))return;
   const c=getComputedStyle(t).color; if(!/rgb/.test(c))return; const r=cr(c,S); if(r<worst){worst=r;wsel=t.className||t.tagName}})});
 out.worstCardText=worst; out.worstEl=wsel;
 const h=document.querySelector('.sec-h h2'); if(h) out.h2=getComputedStyle(h).color;
 return out}"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for pal in sys.argv[1:] or ("moss", "lake", "dusk"):
        for vp, tag in (({"width": 1280, "height": 900}, "desk"), ({"width": 390, "height": 844}, "phone")):
            ctx = b.new_context(viewport=vp, device_scale_factor=1); pg = ctx.new_page()
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            sign_in(pg); pg.route("**/*", route)
            pg.goto(f"https://example.com/home/?g-pal={pal}", wait_until="load", timeout=60000); pg.wait_for_timeout(6000)
            if tag == "desk": print(pal, pg.evaluate(MEASURE), "errors:", errs[:2])
            for y in (0, 800):
                pg.evaluate(f"scrollTo(0,{y})"); pg.wait_for_timeout(600)
                pg.screenshot(path=f"{D}pal-{pal}-{tag}-{y}.png")
            ctx.close()
    b.close()
