import subprocess,sys,time,json
from playwright.sync_api import sync_playwright
srv=subprocess.Popen([sys.executable,"-m","http.server","8799","--bind","127.0.0.1","-d","h"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(1)
try:
  with sync_playwright() as p:
    for eng in ("chromium","webkit"):
      b=getattr(p,eng).launch()
      for w,h in ((390,844),(1280,900)):
        pg=b.new_page(viewport={"width":w,"height":h})
        errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.goto("http://127.0.0.1:8799/todo/progress.html");pg.wait_for_selector("#tb tr:not(.gap)")
        r=pg.evaluate("""()=>({sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth,
          wrapOver:(()=>{const w=document.querySelector('.wrap');return w.scrollWidth-w.clientWidth})(),
          rowH:document.querySelector('#tb tr:not(.gap)').getBoundingClientRect().height,
          dom:document.querySelector('.dom').title,font:getComputedStyle(document.querySelector('.t1')).fontSize,
          msort:getComputedStyle(document.getElementById('msort')).display})""")
        pg.select_option("#msort","area") if w<760 else None
        q=pg.fill("#q","@3");time.sleep(.4);n=pg.text_content("#shown")
        pg.fill("#q","");time.sleep(.3)
        pg.screenshot(path=f"shot-{eng}-{w}.png")
        print(eng,w,r,"@3:",n,"errors:",errs)
        pg.close()
      b.close()
finally: srv.terminate()
