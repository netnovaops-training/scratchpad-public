# 12-18 better-interface evidence for /home garden hero (season palettes): rendered contrast of text that sits on the
# photo (pixels behind the text, text hidden), truncated text, console errors. Run like look_homepal.py:
# pass-cli run --env-file .../crawl.refs -- python audit_home.py <css: fix|prefix> [seasons]
import sys, io, json
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image
D = "D:/scratchpad/nuc/session-2026-12-18/afk/home-flower/"
CSS = "garden.css" if sys.argv[1] == "fix" else "garden.prefix.css"
def route(rt):
    u = rt.request.url.split("?")[0]
    if u.endswith("/living/living.css"): return rt.fulfill(body=open(D + "living.css", "rb").read(), content_type="text/css")
    if "/garden/plants/" in u: return rt.fulfill(body=open(D + "plants/" + u.split("/garden/plants/")[1], "rb").read(), content_type="application/json" if u.endswith(".json") else "image/webp")
    if u.endswith("/garden.css"): return rt.fulfill(body=open(D + CSS, "rb").read(), content_type="text/css")
    for name, ct in (("garden.js", "text/javascript"), ("fraunces-600.woff2", "font/woff2")):
        if u.endswith("/" + name): return rt.fulfill(body=open(D + name, "rb").read(), content_type=ct)
    rt.continue_()
SEL = ".season, .sec-h h2, .sec-h p, section.shelf > h3, .hello .sub, .card .card-h h3, .card p, .app .th b, .app .s > span:not(.mood):not(.dot), .app .num span"
def lum(c):
    f = lambda v: (v / 255) / 12.92 if v / 255 <= .03928 else (((v / 255) + .055) / 1.055) ** 2.4
    return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2])
def cr(a, b):
    x, y = lum(a), lum(b); return (max(x, y) + .05) / (min(x, y) + .05)
with sync_playwright() as p:
    b = p.chromium.launch()
    for s in sys.argv[2:] or ("spring", "summer", "autumn", "winter"):
        for vp, tag in (({"width": 1280, "height": 900}, "desk"), ({"width": 390, "height": 844}, "phone")):
            ctx = b.new_context(viewport=vp, device_scale_factor=1, reduced_motion="reduce"); pg = ctx.new_page()
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: m.type == "error" and errs.append(m.text)); pg.on("requestfailed", lambda r: errs.append("FAILED " + r.url[:90]))
            sign_in(pg)
            if sys.argv[1] != "live": pg.route("**/*", route)   # live = the deployed files, nothing routed
            pg.goto(f"https://example.com/home/?g-pal={s}", wait_until="load", timeout=60000); pg.wait_for_timeout(6000)
            els = pg.evaluate("""(sel)=>[...document.querySelectorAll(sel)].filter(e=>e.offsetParent&&e.textContent.trim()).map((e,i)=>{e.dataset.au=i;const r=e.getBoundingClientRect();
              const cs=getComputedStyle(e);return {i,t:e.textContent.trim().slice(0,40),cls:e.className||e.tagName,sel:e.matches('.app .s > span')?'status':'',
              x:r.x,y:r.y+scrollY,w:r.width,h:r.height,color:cs.color,fs:parseFloat(cs.fontSize),fw:+cs.fontWeight,trunc:e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+2,title:!!e.title,blend:cs.mixBlendMode!=='normal'||(cs.maskImage&&cs.maskImage!=='none')||+cs.opacity<.9}})""", SEL)
            pg.evaluate("document.querySelectorAll('[data-au]').forEach(e=>{e.style.setProperty('color','transparent','important');e.style.setProperty('text-shadow','none','important');e.style.setProperty('-webkit-text-fill-color','transparent','important')})")
            pg.wait_for_timeout(300)
            H = pg.evaluate("document.documentElement.scrollHeight")
            shot = Image.open(io.BytesIO(pg.screenshot(full_page=True))).convert("RGB")
            worst = []; trunc = []
            for e in els:
                if e["w"] < 2 or e["y"] + e["h"] > shot.height: continue
                c = tuple(int(float(v)) for v in e["color"][e["color"].index("(") + 1:-1].split(",")[:3])
                box = shot.crop((int(e["x"]), int(e["y"]), int(e["x"] + e["w"]), int(e["y"] + e["h"]))).resize((24, 8))
                px = list(box.getdata()); rs = sorted(cr(c, q) for q in px)
                r10 = rs[len(rs) // 10]   # 10th-percentile: the worst stretch behind the words
                need = 3 if (e["fs"] >= 24 or (e["fs"] >= 18.66 and e["fw"] >= 700)) else 4.5
                if r10 < need: worst.append((round(r10, 2), need, e["t"], str(e["cls"])[:30]))
                if e["trunc"] and not e["title"]: trunc.append(e["t"])
                if e["blend"]: worst.append((0, need, e["t"], "BLEND/MASK/OPACITY"))
            worst.sort()
            print(json.dumps({"season": s, "vp": tag, "css": CSS, "fail_contrast": len(worst), "worst": worst[:6], "truncated_no_way_back": len(trunc), "trunc": trunc[:5], "errors": errs[:3]}))
            ctx.close()
    b.close()
