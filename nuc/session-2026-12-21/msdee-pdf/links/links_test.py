"""12-22 live check of shared links (Part 4). Signed in with a temp Jason device link; never prints.
picture link -> photo card (jpg/png, 1 page); article -> readable PDF; PDF link -> PDF as is; private -> refused.
Then every test item is removed everywhere (print list via the app, Paperless + Find via pd_test_clean.py)."""
import json
import subprocess
import time

from playwright.sync_api import sync_playwright

LINKS = {
    "picture": "https://upload.wikimedia.org/wikipedia/commons/4/47/PNG_transparency_demonstration_1.png",
    "article": "https://docs.python.org/3/tutorial/introduction.html",
    "blocked-site": "https://apnews.com/",
    "pdf": "https://www.w3.org/WAI/WCAG21/working-examples/pdf-table/table.pdf",
    "private": "http://192.168.1.1/",
}


def pat(cmd):
    return subprocess.run(["ssh", "pat", cmd], capture_output=True, text=True).stdout.strip()


link = pat("docker exec printdammit python3 /app/devices.py new 'links test (temp)' jason")
res, ids = {}, []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto(link, wait_until="load")
        post = "(u) => fetch('/api/text', {method:'POST', headers:{'X-Requested-With':'printdammit','Content-Type':'application/json'}, body: JSON.stringify({url:u, title:'links test'})}).then(async r => ({code:r.status, body: await r.json()}))"
        for k, u in LINKS.items():
            r = pg.evaluate(post, u)
            res[k] = {"code": r["code"], "error": r["body"].get("error")}
            if r["body"].get("id"):
                ids.append((k, r["body"]["id"]))
        deadline = time.time() + 120
        while time.time() < deadline:
            q = pg.evaluate("fetch('/api/state',{headers:{'X-Requested-With':'printdammit'}}).then(r=>r.json())")
            q = q if isinstance(q, list) else next((v for v in q.values() if isinstance(v, list) and v and isinstance(v[0], dict) and "id" in v[0]), [])
            mine = {i["id"]: i for i in q}
            if all(mine.get(i, {}).get("status") not in (None, "converting") for _, i in ids):
                break
            time.sleep(4)
        for k, i in ids:
            it = mine.get(i, {})
            res[k].update({kk: it.get(kk) for kk in ("status", "ext", "pages", "skill", "error")})
        mine = mine if 'mine' in dir() else {}
        for _, i in ids:   # remove the cards through the app itself
            pg.evaluate("(id) => fetch('/api/delete',{method:'POST',headers:{'X-Requested-With':'printdammit','Content-Type':'application/json'},body:JSON.stringify({id})}).then(r=>r.status)", i)
        b.close()
finally:
    pat("""docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('links test')]
devices._save(rows)" """)
print(json.dumps(res, indent=1))
print("ids:", " ".join(i for _, i in ids))
