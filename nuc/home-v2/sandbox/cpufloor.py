#!/usr/bin/env python3
"""The floor on this PC: what does ANY 20 fps canvas (one moving square, the lens canvas's size) cost the whole browser
in a real Edge window? Compared with the home page (jason, demo), 3 rounds of 10 s each, median.
  python cpufloor.py [BASE]"""
import statistics
import sys
import time

import psutil
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8797")
FLOOR = """<body style="margin:0;background:#07050d"><canvas id=c width=576 height=330></canvas><script>
const x=document.getElementById('c').getContext('2d');let l=0;
function f(t){requestAnimationFrame(f);if(t-l<49)return;l=t;x.clearRect(0,0,576,330);x.fillStyle='#ff8a3d';
x.fillRect(288+100*Math.sin(t/900),165,6,6);}requestAnimationFrame(f);</script>"""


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
    res = {}
    for rnd in range(3):
        for name in ("static (reduced motion)", "floor: bare 20 fps canvas", "jason", "demo (DJ live)"):
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark",
                                reduced_motion="reduce" if name.startswith("static") else "no-preference")
            pg = ctx.new_page()
            if name.startswith("floor"):
                pg.set_content(FLOOR)
            else:
                pg.goto(f"{BASE}/{'demo' if name.startswith('demo') else 'jason'}/", wait_until="load")
            pg.wait_for_timeout(3000)
            a, t0 = times(root), time.monotonic()
            pg.wait_for_timeout(10000)
            z, t1 = times(root), time.monotonic()
            res.setdefault(name, []).append(100 * sum(z[k] - a[k] for k in z if k in a) / (t1 - t0))
            ctx.close()
    b.close()
for k, v in res.items():
    print(f"{k:28} median {statistics.median(v):5.1f}%  runs {', '.join(f'{x:.1f}' for x in v)}")
