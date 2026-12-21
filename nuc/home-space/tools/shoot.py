#!/usr/bin/env python3
"""Screenshots and 10 s recordings of the space-home prototype (needs tools/serve.py running).
  python tools/shoot.py [--quick]
Writes shots/<name>.png (deviceScaleFactor 2, viewport only) for 3 seeds at 390x844 and 1440x900 dark,
plus light, peek-open and reduced-motion views, and shots/rec-<w>x<h>-dark.webm (10 s, ?demo so two
notifications land). Prints console errors and CSP violations; exits 1 if there are any."""
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8798/"
OUT = Path(__file__).resolve().parent.parent / "shots"
SEEDS = {"own": "", "seed-b": "02c2511b7b3e75c20a31750e68affcdb", "seed-c": "485d9162bb85eaa408310502c0776a66"}
SIZES = [(390, 844), (1440, 900)]
QUICK = "--quick" in sys.argv
OUT.mkdir(exist_ok=True)
problems = []


def page(b, w, h, scheme="dark", scale=2, motion="no-preference", video=None):
    kw = dict(viewport={"width": w, "height": h}, device_scale_factor=scale, color_scheme=scheme, reduced_motion=motion)
    if video:
        kw.update(record_video_dir=str(video), record_video_size={"width": w, "height": h})
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    pg.on("console", lambda m: problems.append(f"{w}x{h} console {m.type}: {m.text}") if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: problems.append(f"{w}x{h} pageerror: {e}"))
    return ctx, pg


def url(seed="", extra=""):
    q = "&".join(x for x in (f"seed={seed}" if seed else "", extra) if x)
    return BASE + ("?" + q if q else "")


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for name, seed in SEEDS.items():
        for w, h in SIZES:
            ctx, pg = page(b, w, h)
            pg.goto(url(seed), wait_until="networkidle")
            pg.wait_for_timeout(1200)
            over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
            if over > 0:
                problems.append(f"{name} {w}x{h} horizontal overflow {over}px")
            pg.screenshot(path=str(OUT / f"{name}-{w}x{h}-dark@2x.png"))
            if w == 390 and name == "own":
                pg.screenshot(path=str(OUT / f"{name}-{w}x{h}-dark-full@2x.png"), full_page=True)
            print(name, w, h, "ok")
            ctx.close()
        if QUICK:
            break
    if not QUICK:
        for w, h in SIZES:
            ctx, pg = page(b, w, h, scheme="light")
            pg.goto(url(), wait_until="networkidle"); pg.wait_for_timeout(1200)
            pg.screenshot(path=str(OUT / f"own-{w}x{h}-light@2x.png"))
            ctx.close()
            # peek open on the shelf with a problem (Administrative), dark
            ctx, pg = page(b, w, h)
            pg.goto(url(), wait_until="networkidle"); pg.wait_for_timeout(800)
            pg.locator(".planet[data-id=shelf-administrative]").click()
            pg.wait_for_timeout(700)
            pg.screenshot(path=str(OUT / f"own-{w}x{h}-peek@2x.png"))
            ctx.close()
            ctx, pg = page(b, w, h, motion="reduce")
            pg.goto(url(), wait_until="networkidle"); pg.wait_for_timeout(800)
            pg.screenshot(path=str(OUT / f"own-{w}x{h}-reduced-motion@2x.png"))
            ctx.close()
        # 10 s recordings with two notifications landing
        for w, h in SIZES:
            vdir = OUT / f"_video_{w}"
            ctx, pg = page(b, w, h, scale=1, video=vdir)
            pg.goto(url(extra="demo"), wait_until="networkidle")
            pg.wait_for_timeout(10_000)
            vpath = Path(pg.video.path())
            ctx.close()
            dest = OUT / f"rec-{w}x{h}-dark.webm"
            shutil.move(str(vpath), dest)
            shutil.rmtree(vdir, ignore_errors=True)
            print("video", dest.name, dest.stat().st_size // 1024, "KB")
    b.close()
for x in problems:
    print("PROBLEM", x)
sys.exit(1 if problems else 0)
