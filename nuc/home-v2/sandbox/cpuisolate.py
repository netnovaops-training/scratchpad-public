#!/usr/bin/env python3
"""Which part costs the whole-browser CPU? Real (headed) Edge, 10 s per case, the same sum as cpuprobe.py.
  python cpuisolate.py [BASE] [who]"""
import sys
import time

import psutil
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8797")
WHO = next((a for a in sys.argv[1:] if not a.startswith("http")), "demo")
CASES = {
    "as is": "",
    "canvas removed": "document.getElementById('lens').remove()",
    "css animations cancelled": "setInterval(() => document.getAnimations().forEach(a => a.cancel()), 200)",
    "city removed": "document.getElementById('city').remove()",
    "net polling off (pause)": "document.getElementById('pause').click()",
}


def times(root):
    out = {}
    for p in [root] + root.children(recursive=True):
        try:
            c = p.cpu_times()
            out[p.pid] = c.user + c.system
        except psutil.Error:
            pass
    return out


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=False)
    root = next(c for c in psutil.Process().children(recursive=True) if c.name().lower().startswith("msedge")
                and not (c.parent() and c.parent().name().lower().startswith("msedge")))
    for name, js in CASES.items():
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        pg = ctx.new_page()
        pg.goto(f"{BASE}/{WHO}/", wait_until="load")
        pg.wait_for_timeout(3000)
        if js:
            pg.evaluate("() => {" + js + "}")
        pg.wait_for_timeout(1000)
        a, t0 = times(root), time.monotonic()
        pg.wait_for_timeout(10000)
        z, t1 = times(root), time.monotonic()
        print(f"{name:26}: {100 * sum(z[k] - a[k] for k in z if k in a) / (t1 - t0):5.1f}% of one core", flush=True)
        ctx.close()
    b.close()
