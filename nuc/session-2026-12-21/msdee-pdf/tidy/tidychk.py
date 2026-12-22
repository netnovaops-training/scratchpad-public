import subprocess, json
from playwright.sync_api import sync_playwright
link = subprocess.run(["ssh","pat","docker exec printdammit python3 /app/devices.py new 'tidy test (temp)' mom"],capture_output=True,text=True).stdout.strip()
try:
    with sync_playwright() as p:
        b=p.chromium.launch(); pg=b.new_page(viewport={"width":412,"height":900}); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(link, wait_until="load"); pg.wait_for_timeout(2500)
        q=pg.locator("#queue").inner_text()[:120]
        r=pg.evaluate("fetch('/api/find?q=santa',{headers:{'X-Requested-With':'printdammit'}}).then(r=>r.json())")
        hits=r if isinstance(r,list) else r.get("results", r.get("hits", []))
        print(json.dumps({"errors":errs,"queue_text":q,"santa_hits":len(hits) if isinstance(hits,list) else str(hits)[:80]}))
        b.close()
finally:
    subprocess.run(["ssh","pat","""docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('tidy test')]
devices._save(rows)" """])
