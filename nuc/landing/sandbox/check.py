#!/usr/bin/env python3
"""Screenshots + checks for the new front page, in the installed Edge through Playwright.
  python check.py [--old] [--og]      (serve.py must be running on 127.0.0.1:8796)
1. shots/new-<w>x<h>-<scheme>.png, 390x844 and 1440x900, dark and light, device scale 2, full page.
   --old: the same four of the LIVE old page (https://example.org/) as shots/old-*.png.
   --og:  writes ../site/og.png (1200x630, dark, 1x) for the og:image tag.
2. No console errors or CSP violations, no horizontal scroll, page height <= 1 screen at 1440x900
   and <= 2 screens at 390x844.
3. axe-core 4.10.2 (WCAG 2.0-2.2 A/AA + best practice): 0 violations, injected over CDP so the
   strict CSP stays on.
4. Reduced motion: no running animation. Keyboard: Tab order starts at Sign in.
5. Nothing internal in the HTML: no LAN/Tailscale address, no email, no internal hostname."""
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "shots"
BASE = "http://127.0.0.1:8796/"
AXE = (HERE / "vendor" / "axe.min.js").read_text(encoding="utf-8")
SIZES = [(390, 844), (1440, 900)]
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        fails.append(msg)


def main():
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        if "--old" in sys.argv:
            for w, h in SIZES:
                for scheme in ("dark", "light"):
                    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, device_scale_factor=2)
                    pg = ctx.new_page()
                    pg.goto("https://example.org/", wait_until="networkidle")
                    pg.wait_for_timeout(800)
                    pg.screenshot(path=str(OUT / f"old-{w}x{h}-{scheme}.png"), full_page=True)
                    ctx.close()
            print("old shots written")
        for w, h in SIZES:
            for scheme in ("dark", "light"):
                ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, device_scale_factor=2)
                pg = ctx.new_page()
                errs = []
                pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(BASE, wait_until="networkidle")
                pg.wait_for_timeout(1500)
                name = f"new-{w}x{h}-{scheme}"
                pg.screenshot(path=str(OUT / f"{name}.png"), full_page=True)
                check(not errs, f"{name}: console/CSP clean {errs[:3]}")
                sw, cw, sh = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth, document.documentElement.scrollHeight]")
                check(sw <= cw, f"{name}: no horizontal scroll ({sw} <= {cw})")
                limit = h if w > 600 else 2 * h
                check(sh <= limit, f"{name}: height {sh} <= {limit}")
                pg.evaluate(AXE + "\n;true")
                res = pg.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
                    values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
                    return r.violations.map(v => v.id + ': ' + v.nodes.length); }""")
                check(not res, f"{name}: axe 0 violations {res}")
                ctx.close()
        # reduced motion + keyboard
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        pg = ctx.new_page()
        pg.goto(BASE, wait_until="networkidle")
        n = pg.evaluate("document.getAnimations().length")
        check(n == 0, f"reduced motion: {n} animations")
        pg.keyboard.press("Tab")
        first = pg.evaluate("document.activeElement.textContent.trim()")
        check(first == "Sign in", f"first Tab stop = {first!r}")
        html = pg.content()
        bad = re.findall(r"192\.168\.|100\.\d+\.\d+\.\d+|@[a-z0-9-]+\.[a-z]{2,}|127\.0\.0\.1|localhost|invite\.local", html)
        check(not bad, f"no internal addresses or emails {bad[:3]}")
        ctx.close()
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        n = ctx.new_page()
        n.goto(BASE, wait_until="networkidle")
        check(n.evaluate("document.getAnimations().length") == 1, "motion allowed: exactly 1 animation (the horizon)")
        ctx.close()
        if "--og" in sys.argv:
            ctx = b.new_context(viewport={"width": 1200, "height": 630}, color_scheme="dark", device_scale_factor=1, bypass_csp=True,
                                reduced_motion="reduce")
            pg = ctx.new_page()
            pg.goto(BASE, wait_until="networkidle")
            pg.add_style_tag(content=".lede,.act,h2,.open,.foot{display:none}.page{padding-top:300px}h1{font-size:64px}")
            pg.screenshot(path=str(HERE.parent / "site" / "og.png"))
            ctx.close()
            print("og.png written")
        b.close()
    print("FAILS:", len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
