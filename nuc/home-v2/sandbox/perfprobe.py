#!/usr/bin/env python3
"""Where does the demo page's main-thread time go? Measures 6 s of CDP TaskDuration with parts switched off.
  python perfprobe.py [BASE]"""
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8797"
WHO = sys.argv[2] if len(sys.argv) > 2 else "demo"
CASES = {
    "all": "",
    "no city dance": "document.getElementById('city').dataset.live='0'",
    "no meteors": "document.querySelectorAll('.meteor').forEach(m=>m.remove())",
    "no bar breathing": "document.querySelectorAll('.track.pw .fill').forEach(f=>f.classList.add('x'));"
                        "const s=new CSSStyleSheet();s.replaceSync('.track.pw .fill::after{animation:none!important}');"
                        "document.adoptedStyleSheets=[s]",
    "no canvas": "document.getElementById('lens').style.display='none'",
}
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for name, js in CASES.items():
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        pg = ctx.new_page()
        pg.goto(f"{BASE}/{WHO}/", wait_until="networkidle")
        pg.wait_for_timeout(2600)
        if js:
            pg.evaluate("() => {" + js + "}")
        cdp = ctx.new_cdp_session(pg)
        cdp.send("Performance.enable")
        m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}  # noqa: E731
        a = m(); pg.wait_for_timeout(6000); z = m()
        secs = z["Timestamp"] - a["Timestamp"]
        print(f"{name:18} main {100 * (z['TaskDuration'] - a['TaskDuration']) / secs:5.1f}%  "
              f"style {1000 * (z['RecalcStyleDuration'] - a['RecalcStyleDuration']) / secs:5.0f} ms/s  "
              f"layout {1000 * (z['LayoutDuration'] - a['LayoutDuration']) / secs:5.0f} ms/s", flush=True)
        ctx.close()
    b.close()
