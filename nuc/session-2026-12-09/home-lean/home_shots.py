"""home_shots.py URL LABEL - signed-in screenshots per theme (phone 390 + desktop 1366, animations frozen)
into C:/tmp/tix/home-LABEL/, plus the top long tasks' JS functions (CDP Profiler, 4x CPU, phone)."""
import sys, os, json
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
URL, LABEL = sys.argv[1], sys.argv[2]
OUT = f"C:/tmp/tix/home-{LABEL}"; os.makedirs(OUT, exist_ok=True)
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for theme in ("deep-space", "horizon", "aurora", "grove"):
        for w, h in ((390, 900), (1366, 900)):
            c = b.new_context(viewport={"width": w, "height": h}, storage_state=st, reduced_motion="reduce")
            c.add_init_script(f"try{{localStorage.setItem('home-theme','{theme}')}}catch(e){{}}")
            p = c.new_page(); p.goto(URL); p.wait_for_load_state("load"); p.wait_for_timeout(2500)
            p.screenshot(path=f"{OUT}/{theme}-{w}.png", full_page=True, animations="disabled")
            c.close()
    c = b.new_context(viewport={"width": 390, "height": 900}, storage_state=st); p = c.new_page()
    cdp = c.new_cdp_session(p); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    cdp.send("Profiler.enable"); cdp.send("Profiler.setSamplingInterval", {"interval": 200}); cdp.send("Profiler.start")
    p.goto(URL); p.wait_for_load_state("load"); p.wait_for_timeout(3000)
    prof = cdp.send("Profiler.stop")["profile"]
    dt = prof["timeDeltas"]; per = {}
    by_id = {n["id"]: n for n in prof["nodes"]}
    for sid, d in zip(prof["samples"], dt):
        f = by_id[sid]["callFrame"]; key = f"{f['functionName'] or '(anon)'} {f['url'].rsplit('/',1)[-1].split('?')[0]}:{f['lineNumber']+1}"
        per[key] = per.get(key, 0) + d / 1000
    print("self time top 12 (ms, 4x CPU):")
    for k, v in sorted(per.items(), key=lambda x: -x[1])[:12]: print(f"{v:8.1f} {k}")
    print("dom:", p.evaluate("document.querySelectorAll('*').length"),
          "| animated now:", p.evaluate("document.getAnimations().length"))
    b.close()
