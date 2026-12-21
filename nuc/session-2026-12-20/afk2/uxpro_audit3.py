"""ui-ux-pro-max audit of live relax: touch target size, text size, contrast, overflow, for Settings panel + remote."""
import os, json
from playwright.sync_api import sync_playwright
OUT = os.path.dirname(__file__)
JS = r"""() => {
 const lum = c => { const m = c.match(/[\d.]+/g); if(!m) return null; const [r,g,b,a=1] = m.map(Number);
   const f = v => { v/=255; return v<=.03928? v/12.92 : ((v+.055)/1.055)**2.4 }; return {L:.2126*f(r)+.7152*f(g)+.0722*f(b), a}; };
 const bgOf = el => { while(el){ const c=getComputedStyle(el).backgroundColor; const l=lum(c); if(l && l.a>0.5) return l.L; el=el.parentElement;} return 0; };
 const vis = el => { const r=el.getBoundingClientRect(); const s=getComputedStyle(el); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'; };
 const out = {small:[], tiny:[], lowc:[], overflowX: document.documentElement.scrollWidth > innerWidth};
 for (const el of document.querySelectorAll('#panel button, #panel input, #panel select, #panel a, #remote button, #menuBtn, #start')) {
   if(!vis(el)) continue; const r=el.getBoundingClientRect();
   if (r.width<44||r.height<44) out.small.push([(el.id||el.textContent.trim()).slice(0,20), Math.round(r.width), Math.round(r.height)]);
 }
 for (const el of document.querySelectorAll('#panel *, #remote *, #corner *')) {
   if(!vis(el) || ![...el.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())) continue;
   const s=getComputedStyle(el); const fs=parseFloat(s.fontSize);
   const t=el.textContent.trim().slice(0,24);
   if (fs<12) out.tiny.push([t,fs]);
   const fg=lum(s.color); if(!fg) continue; const op = parseFloat(s.opacity);
   const bg=bgOf(el); const fgL = fg.L*fg.a*op + bg*(1-fg.a*op);
   const cr=(Math.max(fgL,bg)+.05)/(Math.min(fgL,bg)+.05);
   if (cr<4.5) out.lowc.push([t, +cr.toFixed(2), fs]);
 }
 const p=document.querySelector('#panel'); out.panel = p? [Math.round(p.getBoundingClientRect().width), p.scrollHeight] : null;
 return out; }"""
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, a in [("desktop", dict(viewport={"width":1440,"height":900})), ("pixel7", pw.devices["Pixel 7"]), ("iphoneSE", pw.devices["iPhone SE"])]:
        c = b.new_context(**a); pg = c.new_page()
        pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(3000)
        pg.click("#start"); pg.wait_for_timeout(1500)
        remote = pg.evaluate(JS)
        pg.click("#menuBtn"); pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(OUT, f"ux_{name}_panel.png"))
        print("==", name, "remote", json.dumps(remote))
        n = pg.evaluate("document.querySelectorAll('#panel details').length"); print("sections", n)
        for i in range(n):
            pg.evaluate(f"(()=>{{const d=document.querySelectorAll('#panel details')[{i}]; d.open=true; d.scrollIntoView()}})()"); pg.wait_for_timeout(500)
            t = pg.evaluate(f"document.querySelectorAll('#panel details')[{i}].querySelector('summary').textContent.trim()")
            r = pg.evaluate(JS); r.pop("panel")
            print(" ", t, json.dumps(r, ensure_ascii=False)[:900])
            if name=="iphoneSE": pg.screenshot(path=os.path.join(OUT, f"ux_se_sec{i}.png"))
        c.close()
    b.close()
