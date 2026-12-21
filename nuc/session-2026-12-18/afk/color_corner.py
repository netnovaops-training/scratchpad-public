# Measure #clock / #cond contrast over the rendered scene (relax), for several pinned times.
import sys, io
from playwright.sync_api import sync_playwright
from PIL import Image
def lum(c):
    def ch(v):
        v/=255; return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    r,g,b=c[:3]; return .2126*ch(r)+.7152*ch(g)+.0722*ch(b)
def cr(a,b):
    la,lb=sorted([lum(a),lum(b)],reverse=True); return (la+.05)/(lb+.05)
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1440,'height':900})
    for t in ['day','evening','night']:
        for s in ['winter','summer']:
            pg.goto(f'https://relax.example.com/?time={t}&season={s}&weather=clear'); pg.wait_for_timeout(6000)
            info=pg.evaluate("""()=>{const o={};for(const id of ['clock','cond']){const e=document.getElementById(id);if(!e)continue;const r=e.getBoundingClientRect();o[id]={x:r.x,y:r.y,w:r.width,h:r.height,col:getComputedStyle(e).color}};return o}""")
            pg.evaluate("document.getElementById('corner').style.visibility='hidden'")
            img=Image.open(io.BytesIO(pg.screenshot())).convert('RGB')
            pg.evaluate("document.getElementById('corner').style.visibility=''")
            for id,r in info.items():
                if r['w']<1: continue
                fg=tuple(int(float(v)) for v in r['col'][r['col'].index('(')+1:-1].split(',')[:3])
                box=img.crop((int(r['x']),int(r['y']),int(r['x']+r['w']),int(r['y']+r['h'])))
                px=list(box.getdata()); worst=min(cr(fg,c) for c in px); px.sort(key=lum); p95=px[int(len(px)*.95)]
                print(f"{t:8}{s:7}{id:6} fg{fg} worst {worst:.2f} p95bg{p95} ratio@p95 {cr(fg,p95):.2f}")
    b.close()
