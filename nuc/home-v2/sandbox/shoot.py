#!/usr/bin/env python3
"""Playwright screenshots of the sandbox (through an ssh tunnel to the NUC's 127.0.0.1:8799).
  python shoot.py [BASE] [--only jason] [--x2] [--real] [--as NAME]   (--as: file prefix instead of the person)
Writes shots/<who>-<w>x<h>-<scheme>[@2x].png full-page, and prints console errors and CSP violations
(there must be none) plus a horizontal-overflow check per page."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8799")
OUT = Path(__file__).resolve().parent.parent / "shots"
WHO = ["jason", "family", "guest"]
if "--only" in sys.argv:
    WHO = [sys.argv[sys.argv.index("--only") + 1]]
if "--real" in sys.argv:
    WHO = ["real"]
SIZES = [(390, 844), (1440, 900)]
SCALE = 2 if "--x2" in sys.argv else 1
AS = sys.argv[sys.argv.index("--as") + 1] if "--as" in sys.argv else None

OUT.mkdir(exist_ok=True)
problems = 0
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")  # the installed Edge; no browser download needed
    for who in WHO:
        for w, h in SIZES:
            for scheme in ("dark", "light"):
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=SCALE, color_scheme=scheme)
                pg = ctx.new_page()
                errs = []
                pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(f"{BASE}/{who}/", wait_until="networkidle")
                pg.wait_for_timeout(1900)  # let the one load animation finish
                over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
                name = f"{AS or who}-{w}x{h}-{scheme}{'@2x' if SCALE == 2 else ''}.png"
                pg.screenshot(path=str(OUT / name), full_page=True)
                if "--fold" in sys.argv:  # first screen only, for close looks
                    pg.screenshot(path=str(OUT / name.replace(".png", "-fold.png")))
                flag = "" if not errs and over <= 0 else f"  overflow={over} errors={errs[:3]}"
                problems += bool(flag)
                print(name, flag or "ok")
                ctx.close()
    b.close()
sys.exit(1 if problems else 0)
