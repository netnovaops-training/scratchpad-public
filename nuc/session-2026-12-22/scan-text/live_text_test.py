"""live_text_test.py: Scan to notes on the real site with a fake camera sweeping a page. Checks: 6 boxes, words read on the "phone", no picture sent or kept anywhere, camera off after Close, both PDFs. Test note deleted, temp link off."""
import json, os, re, subprocess, sys, time
from playwright.sync_api import sync_playwright
WD = "D:/scratchpad/nuc/session-2026-12-21/msdee-pdf/ui/wand"; sys.path.insert(0, WD); S = "https://msdee.example.com"; bad = 0; r = {}
import make_wandcam as M
from PIL import ImageDraw
said = []; old = ImageDraw.ImageDraw.text
def spy(self, xy, text, *a, **k): said.append((xy, text)); return old(self, xy, text, *a, **k)
ImageDraw.ImageDraw.text = spy; M.make_page(); ImageDraw.ImageDraw.text = old
near = lambda x, y, w: any(x - 45 < a < x + w + 45 and abs(b - y - 16) < 52 for a, b in M.landmarks())   # noqa: E731
clear = [t for (x, y), t in said if not near(x, y, len(t) * 16)]; words = [w for t in clear for w in t.split() if w != "-"]
pat = lambda c: subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()   # noqa: E731
def ok(n, v, more=""):
    global bad
    bad += not v; print("ok  " if v else "FAIL", n, "" if v else more, flush=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium", args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", f"--use-file-for-fake-video-capture={WD}/wandcam.mjpeg"]); nid = ""
    try:
        c = b.new_context(viewport={"width": 412, "height": 860}, device_scale_factor=2, is_mobile=True, has_touch=True, permissions=["camera"]); g = c.new_page(); er = []; sent = []
        g.on("pageerror", lambda e: er.append(str(e)[:200])); g.on("dialog", lambda d: d.accept()); g.on("request", lambda q: q.method in ("PUT", "POST") and sent.append((q.method, q.url.split(".com")[1].split("?")[0], len(q.post_data_buffer or b""))))
        g.add_init_script("(()=>{const m=navigator.mediaDevices,o=m.getUserMedia.bind(m);window.__s=[];m.getUserMedia=async a=>{const s=await o(a);window.__s.push(s);return s}})()"); live = lambda: g.evaluate("window.__s.flatMap(s=>s.getTracks()).filter(t=>t.readyState==='live').length")
        g.goto(pat("docker exec printdammit python3 /app/devices.py new 'text test (temp)' jason")); g.wait_for_load_state("load"); g.locator(".ntscan").wait_for(timeout=20000)
        g.locator(".ntscan").click(); g.locator("#wand[open]").wait_for(); g.wait_for_timeout(2500); ok("sweep opens, with a one-picture way out", g.locator("#wand .wone").is_visible()); g.locator("#wand .wshut").click(); g.wait_for_timeout(700); ok("camera is off after Close", live() == 0, live())
        g.locator(".ntscan").click(); t0 = time.time(); g.wait_for_timeout(8000); g.locator("#tscan[open]").wait_for(timeout=120000); r["sweep_s"] = round(time.time() - t0, 1); ok("camera is off while reading", live() == 0)
        g.wait_for_function("document.querySelector('#tsh').textContent!=='Reading your page'", timeout=120000); ok("reader worked", g.locator("#tsh").inner_text() == "Check the words", g.locator(".tss").inner_text()); st = g.evaluate("window.pdText.state"); r["read_ms"] = st["ms"]; ok("picture dropped from memory", st["pictures"] == 0)
        t = g.locator(".tst").inner_text(); got = set(re.findall(r"[\w-]+", t)); miss = [w for w in words if w not in got]; r["words"] = f"{len(words) - len(miss)}/{len(words)}"; r["missed"] = miss[:12]; ok("99 of 100 words or better", len(miss) <= .01 * len(words), miss[:12]); ok("account number exact", "48-2219-7" in t); g.screenshot(path="test/live-check.png")
        ok("no picture left the phone while reading", not [x for x in sent if x[1].startswith(("/api/cam", "/api/upload"))], sent); r["unclear"] = t.count("unclear"); g.locator(".tssave").click(); g.locator("#tscan[open]").wait_for(state="detached", timeout=1) if False else g.wait_for_function("!document.querySelector('#tscan').open", timeout=30000); g.wait_for_timeout(2500)
        N = g.evaluate("fetch('/api/notes',{headers:{'X-Requested-With':'printdammit'}}).then(r=>r.json())")["notes"]; nid = N[0]["id"]; ok("note is saved and open", N[0]["title"].startswith("Wand Scan") and g.locator(f'.nt[data-id="{nid}"] .ntbody').is_visible(), N[0]["title"])
        files = pat(f"ls ~/print-files/notes/jason/{nid}").split(); r["files"] = files; ok("only text files on the Pi (cut-outs of unclear lines aside)", not [f for f in files if f.endswith((".jpg", ".png")) and not f.startswith("u-")], files); r["sent"] = sorted({x[1] for x in sent})
        for look in ("", "?look=like"): q = g.evaluate("u=>fetch(u,{headers:{'X-Requested-With':'printdammit'}}).then(async r=>[r.status,(await r.arrayBuffer()).byteLength])", f"/api/notes/{nid}.pdf{look}"); ok(f"PDF {look or 'clean'}", q[0] == 200 and q[1] > 3000, q)
        if r["unclear"]:
            for _ in range(40):
                if not pat(f"ls ~/print-files/notes/jason/{nid}/u-*.jpg 2>/dev/null"): break
                time.sleep(6)
            ok("laptop read the cut-outs and they are gone", not pat(f"ls ~/print-files/notes/jason/{nid}/u-*.jpg 2>/dev/null")); f = g.evaluate("i=>fetch('/api/notes/'+i,{headers:{'X-Requested-With':'printdammit'}}).then(r=>r.json())", nid); r["unclear_after"] = f["doc"].count("[unclear]"); r["still"] = [l["t"][:70] + "  ||  " + l["o"][:70] for q in json.loads(pat(f"cat ~/print-files/notes/jason/{nid}/lines.json")) for l in q["lines"] if not l["ok"]]
        ok("no page errors", not er, er)
    finally:
        if nid: print("deleted", g.evaluate("i=>fetch('/api/notes/delete',{method:'POST',headers:{'X-Requested-With':'printdammit','Content-Type':'application/json'},body:JSON.stringify({id:i})}).then(r=>r.status)", nid))
        r["links_on"] = pat("""docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if '(temp)' in x['name']];devices._save(r);print(sum(1 for x in r if '(temp)' in x['name'] and not x.get('off')))" """); print(json.dumps(r, indent=1)); print("failures", bad); b.close()
