"""tgc.py URL - real contrast of each .pl.tg tag: browser paints text colour and the pill background (composited over
the nearest opaque ancestor) into a canvas, reads sRGB back, WCAG ratio."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
JS = r"""() => { const cv = document.createElement('canvas'); cv.width = cv.height = 1; const x = cv.getContext('2d', {willReadFrequently:true});
 const px = (under, over) => { x.clearRect(0,0,1,1); x.fillStyle = under; x.fillRect(0,0,1,1); if (over) { x.fillStyle = over; x.fillRect(0,0,1,1); } return [...x.getImageData(0,0,1,1).data].slice(0,3); };
 const L = c => { const [r,g,b] = c.map(v => { v /= 255; return v <= .03928 ? v/12.92 : ((v+.055)/1.055)**2.4; }); return .2126*r + .7152*g + .0722*b; };
 return [...document.querySelectorAll('.pl.tg')].map(e => { let a = e.parentElement, base = 'rgb(0,0,0)';
   while (a) { const b = getComputedStyle(a).backgroundColor; if (b && !/rgba\(0, 0, 0, 0\)|transparent/.test(b)) { base = b; break; } a = a.parentElement; }
   if (!a) base = getComputedStyle(document.body).backgroundColor || getComputedStyle(document.documentElement).backgroundColor;
   const bg = px(base, getComputedStyle(e).backgroundColor), fg = px(bg.length ? `rgb(${bg})` : base, getComputedStyle(e).color);
   const r = (Math.max(L(fg), L(bg)) + .05) / (Math.min(L(fg), L(bg)) + .05); return e.textContent + ' ' + r.toFixed(2); }); }"""
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(); p = c.new_page(); sign_in(p); st = c.storage_state()
    for sch in ("dark", "light"):
        q = b.new_context(viewport={"width": 390, "height": 900}, color_scheme=sch, storage_state=st).new_page()
        q.goto(sys.argv[1]); q.wait_for_timeout(3000); q.locator("[data-id]").first.click(); q.wait_for_timeout(2500)
        print(sch, q.evaluate(JS))
        q.locator(".pl.tg").first.locator("xpath=..").screenshot(path=f"C:/tmp/tix/tg2-{sch}.png")
    b.close()
