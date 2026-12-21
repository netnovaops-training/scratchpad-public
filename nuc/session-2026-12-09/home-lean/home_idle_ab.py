"""home_idle_ab.py URL - idle 10 s main-thread busy % (4x CPU, phone) under variants: as is / CSS animations off /
canvas edge() width cached (monkeypatch impossible, so: canvas hidden) / both. Finds where the idle cost lives."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
N = "{animation:none!important}"
V = {"as-is": "", "lens-hidden-only": "#lens{visibility:hidden!important}",
     "shoot": ".shoot" + N, "pw-fill": ".track .fill" + N, "meteor": ".meteor *" + N,
     "apps": ".apps > li,.app .glyph::before" + N, "belt": ".belt,.belt *" + N,
     "raf-stop": "RAF"}
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for name, css in V.items():
        c = b.new_context(viewport={"width": 390, "height": 900}, storage_state=st, bypass_csp=True); p = c.new_page()
        cdp = c.new_cdp_session(p); cdp.send("Performance.enable"); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
        p.goto(sys.argv[1]); p.wait_for_load_state("load"); p.wait_for_timeout(3000)
        if css == 'RAF': p.evaluate('window.requestAnimationFrame = () => 0'); p.wait_for_timeout(500)
        elif css: p.add_style_tag(content=css); p.wait_for_timeout(500)
        m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        a = m(); p.wait_for_timeout(10000); z = m()
        print(f"{name:13} busy {100*(z['TaskDuration']-a['TaskDuration'])/10:5.1f}%  recalcs {int(z['RecalcStyleCount']-a['RecalcStyleCount']):4}"
              f"  layouts {int(z['LayoutCount']-a['LayoutCount']):4}  script {1000*(z['ScriptDuration']-a['ScriptDuration']):6.0f} ms")
        c.close()
    b.close()
