"""12-18 find what draws the pale shapes at the back of the pond: screenshot the area with each stage layer hidden."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-gpu", "--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 1536, "height": 1300})
    pg.goto("https://relax.example.com/living.html?scene=ivy-pond&time=day&x=1"); pg.wait_for_timeout(9000)
    kids = pg.evaluate("[...document.querySelectorAll('#scene *')].filter(e=>e.tagName==='CANVAS'||e.tagName==='IMG'||e.tagName==='VIDEO').map((e,i)=>{e.dataset.pi=i;return i+':'+e.tagName+'.'+e.className+' '+(e.getAttribute('src')||'').slice(-28)})")
    print("\n".join(kids))
    box = pg.evaluate("(()=>{const r=document.querySelector('#scene').getBoundingClientRect();return [r.x,r.y,r.width,r.height]})()"); print(box)
    pg.screenshot(path="probe-all.png")
    b.close()
