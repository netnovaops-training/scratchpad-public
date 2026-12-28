"""Live: does My jobs know whether Job helper is installed and working? Six cases, his real page, nothing made or changed. The temp links are switched off after."""
import json, shutil, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True).stdout.strip(); bad = 0; tmp = Path(tempfile.mkdtemp())
OFF = """docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if x['name'].startswith('helper test')];devices._save(r);print(sum(1 for x in r if x['name'].startswith('helper test') and not x.get('off')))" """
PHONE = "Mozilla/5.0 (Linux; Android 16; Pixel 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36"
def ext(name):
    d = tmp / name; shutil.copytree("ext", d); m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if name == "old": m["version"] = "1.4"
    if name == "broken": f = d / "core.js"; f.write_text(f.read_text(encoding="utf-8").replace('APP = "https://msdee.example.com"', 'APP = "https://msdee.example.com:9"'), encoding="utf-8")
    (d / "manifest.json").write_text(json.dumps(m), encoding="utf-8"); return d
def ok(n, v, more=""):
    global bad
    bad += not v; print("ok  " if v else "FAIL", n, "" if v else more, flush=True)
try:
    L = {w: pat(f"docker exec printdammit python3 /app/devices.py new 'helper test {w} (temp)' {w}") for w in ("jason", "mom")}
    with sync_playwright() as p:
        for case, e, ua, who in (("working", "new", None, "jason"), ("missing", None, None, "jason"), ("old version", "old", None, "jason"), ("installed but can't connect", "broken", None, "jason"), ("phone", None, PHONE, "jason"), ("Mom's computer", None, None, "mom")):
            x = [] if not e else [f"--disable-extensions-except={ext(e)}", f"--load-extension={tmp/e}"]
            c = p.chromium.launch_persistent_context(str(tmp / ("prof" + case.replace(" ", "").replace("'", ""))), channel="chromium", headless=True, args=x, viewport={"width": 412 if ua else 900, "height": 900}, **({"user_agent": ua} if ua else {}))
            g = c.new_page(); er = []; g.on("pageerror", lambda z: er.append(str(z))); g.goto(L[who], wait_until="load"); g.goto("https://msdee.example.com/" + ("jason" if who == "jason" else "") + "?view=jobs", wait_until="load"); g.locator("#jobs").wait_for(timeout=20000); g.wait_for_timeout(5500)
            form, get, on = (g.locator(k).is_visible() for k in (".jbform", ".jbget", ".jbon")); want = {"working": (False, False, True), "missing": (True, True, False), "old version": (True, True, False), "installed but can't connect": (True, False, True)}.get(case, (True, False, False))
            ok(f"{case}: form {'shown' if want[0] else 'hidden'}, install box {'shown' if want[1] else 'hidden'}", (form, get, on) == want and not er, f"{(form, get, on)} {er}")
            if want[1]: g.locator(".jbget summary").click(); t = g.locator(".jbget").inner_text(); ok("  steps fit the case", ("Update" in t and "round arrow" in t and "Load unpacked" not in t) if e else ("Install" in t and "Load unpacked" in t and "round arrow" not in t), t)
            if case == "working":
                g.evaluate("document.querySelector('.jbform').hidden"); g.evaluate("window.pdJobText({title:'x',company:'',text:'y'})"); ok("  a shared job still opens the form", g.locator(".jbform").is_visible())
                h = next((q for q in c.pages if q.url.endswith("hello.html")), None); ok("  welcome page opens once after installing", h is not None)
                h.reload(); h.wait_for_timeout(2500); ok("  welcome page proves it works", "It works" in h.inner_text("#ok"), h.inner_text("#ok")); h.screenshot(path="hello.png", full_page=True)
            g.screenshot(path=f"page-{(e or case.split()[0]).lower()}.png"); c.close()
finally: print("links on", pat(OFF)); print("failures", bad)
