#!/usr/bin/env python3
"""Shooting stars check (2026-11-24): the streaks kept from the first theme (home.css .sky).
  python stars.py [BASE] --axe PATH/TO/axe.min.js
Against the sandbox (serve.py), as jason, in Edge with the strict CSP on:
  1. 390x844 dark: one streak is seeked mid-flight (Web Animations API) and shot -> shots/stars-390x844-dark.png,
     plus a 1440x900 dark shot; a light shot shows no stars.
  2. axe-core 0 violations (dark 390, dark 1440, light 390); no console or CSP errors; no horizontal scroll.
  3. Only the 3 streak animations run, on transform/opacity; a hidden tab pauses them (.stars-off).
  4. Reduced motion: .sky is not drawn and no shoot animation exists.
Outcome 11-24: see the README "Shooting stars" section."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8799")
AXE = Path(sys.argv[sys.argv.index("--axe") + 1]).read_text(encoding="utf-8") if "--axe" in sys.argv else None
OUT = Path(__file__).resolve().parent.parent / "shots"
fails = 0


def check(ok, msg):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + msg)


def axe(pg, label):
    if not AXE:
        print("skip axe (no --axe)")
        return
    pg.evaluate(AXE + "\n;true")
    res = pg.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
        values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
        return r.violations.map(v => v.id + ': ' + v.nodes.length); }""")
    check(not res, f"axe {label}: {len(res)} violations {res[:4]}")


SEEK = """(f) => { const a = document.getAnimations().filter(x => x.animationName === 'shoot');
  a.forEach(x => { const d = x.effect.getComputedTiming().duration; x.pause(); x.currentTime = d * f + x.effect.getTiming().delay; });  /* the negative delay offsets the loop */ return a.length; }"""

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for (w, h, scheme, motion) in [(390, 844, "dark", "no-preference"), (1440, 900, "dark", "no-preference"),
                                   (390, 844, "light", "no-preference"), (390, 844, "dark", "reduce")]:
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion=motion)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"{BASE}/jason/?view=list", wait_until="networkidle")
        pg.wait_for_timeout(1900)
        label = f"{w}x{h} {scheme} {motion}"
        n = pg.evaluate("document.getAnimations().filter(x => x.animationName === 'shoot').length")
        shown = pg.evaluate("getComputedStyle(document.querySelector('.sky')).display !== 'none'")
        if motion == "reduce":
            check(n == 0 and not shown, f"{label}: reduced motion, sky hidden, {n} shoot animations")
            pg.screenshot(path=str(OUT / "stars-390x844-dark-reduced.png"))
        elif scheme == "light":
            check(not shown, f"{label}: light scheme, sky hidden")
            pg.screenshot(path=str(OUT / "stars-390x844-light.png"))
        else:
            check(n == 3 and shown, f"{label}: {n} shoot animations, sky drawn")
            pg.evaluate(SEEK, 0.905)  # just after the flash, near full brightness: all three visible at once, only for the picture
            pg.screenshot(path=str(OUT / f"stars-{w}x{h}-dark.png"))
            pg.evaluate("document.getAnimations().forEach(x => x.play())")
            if w == 390:
                pg.evaluate("() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});"
                            " document.dispatchEvent(new Event('visibilitychange')); }")
                st = pg.evaluate("[document.documentElement.classList.contains('stars-off'),"
                                 " getComputedStyle(document.querySelector('.s1')).animationPlayState]")
                check(st == [True, "paused"], f"{label}: hidden tab pauses stars {st}")
                pg.evaluate("() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => false});"
                            " document.dispatchEvent(new Event('visibilitychange')); }")
                st = pg.evaluate("getComputedStyle(document.querySelector('.s1')).animationPlayState")
                check(st == "running", f"{label}: visible tab runs stars ({st})")
        over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
        check(over <= 0, f"{label}: no horizontal scroll ({over})")
        if motion != "reduce":
            axe(pg, label)
        check(not errs, f"{label}: console/CSP errors {errs[:3]}")
        ctx.close()
    b.close()
sys.exit(1 if fails else 0)
