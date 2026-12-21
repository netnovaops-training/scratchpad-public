#!/usr/bin/env python3
"""Whole-browser CPU while the page idles: every Edge process Playwright started (browser, renderer, GPU, utility),
summed per process (only processes alive at both ends, so one exiting mid-window cannot push the sum below 0),
as % of ONE core over 10 s. Reduced motion = the same page with nothing moving: the difference is the animations.
  python cpuprobe.py [BASE] [--headed]   (--headed: a real window with the GPU, as a person sees it)"""
import sys
import time

import psutil
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8797")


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
    b = p.chromium.launch(channel="msedge", headless="--headed" not in sys.argv)
    me = psutil.Process()
    root = next(c for c in me.children(recursive=True) if c.name().lower().startswith("msedge")
                and not (c.parent() and c.parent().name().lower().startswith("msedge")))
    for who, w, h, motion in (("jason", 1440, 900, "reduce"), ("jason", 1440, 900, "no-preference"),
                              ("jason", 390, 844, "reduce"), ("jason", 390, 844, "no-preference"),
                              ("demo", 1440, 900, "reduce"), ("demo", 1440, 900, "no-preference"),
                              ("demo", 390, 844, "no-preference")):
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme="dark", reduced_motion=motion)
        pg = ctx.new_page()
        pg.goto(f"{BASE}/{who}/", wait_until="load")
        pg.wait_for_timeout(4000)
        a, t0 = times(root), time.monotonic()
        pg.wait_for_timeout(10000)
        z, t1 = times(root), time.monotonic()
        used = sum(z[k] - a[k] for k in z if k in a)
        print(f"{who:6} {w}x{h} {motion:13}: whole browser {100 * used / (t1 - t0):5.1f}% of one core", flush=True)
        ctx.close()
    b.close()
