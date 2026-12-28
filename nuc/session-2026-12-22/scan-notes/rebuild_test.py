"""Live: a made-up photo page -> .md with structure -> both PDF looks. Own note removed, link off."""
import json, subprocess, time, base64
from playwright.sync_api import sync_playwright
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True).stdout.strip(); res = {}
OFF = """docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if x['name'].startswith('rb test')];devices._save(r)" """
with sync_playwright() as p:
    b = p.chromium.launch(); nid = None
    try:
        g = b.new_context(viewport={"width": 412, "height": 900}).new_page(); g.goto(pat("docker exec printdammit python3 /app/devices.py new 'rb test (temp)' jason"), wait_until="load"); g.locator("#notes .ntadd").wait_for(timeout=20000)
        nid = g.evaluate("""async s => { const u = Uint8Array.from(atob(s), c => c.charCodeAt(0)); return (await (await fetch('/api/notes/file', {method:'PUT', headers:{'X-Requested-With':'printdammit','X-Filename':'photo.jpg'}, body:u})).json()).id }""", base64.b64encode(open("t.jpg", "rb").read()).decode())
        get = lambda: g.evaluate(f"fetch('/api/notes/{nid}').then(r=>r.json())"); t = time.time()
        while get()["state"] == "reading": time.sleep(1)
        res["read_secs"] = round(time.time() - t); 
        while "|" not in get()["doc"] and time.time() - t < 85: time.sleep(3)
        n = get(); res.update(structured_secs=round(time.time() - t), like=n["like"], differ=n["differ"], doc=n["doc"][:330])
        for k in ("", "?look=like"): d = g.evaluate(f"""fetch('/api/notes/{nid}.pdf{k}').then(async r => {{ const b = new Uint8Array(await r.arrayBuffer()); let s = ''; for (const c of b) s += String.fromCharCode(c); return [r.status, btoa(s)] }})"""); open(f"live{'-like' if k else '-clean'}.pdf", "wb").write(base64.b64decode(d[1])); res["pdf" + k] = [d[0], len(d[1])]
    finally:
        if nid: g.evaluate("i=>fetch('/api/notes/delete',{method:'POST',headers:{'X-Requested-With':'printdammit','Content-Type':'application/json'},body:JSON.stringify({id:i})})", nid)
        pat(OFF); print(json.dumps(res, indent=1)); b.close()
