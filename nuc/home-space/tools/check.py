#!/usr/bin/env python3
"""Checks for the space-home prototype (needs tools/serve.py running), in Edge through Playwright.
  python tools/check.py --axe PATH/TO/axe.min.js
1. axe-core (WCAG 2.0-2.2 A/AA rules + best practice) on home and an open peek, dark + light, 1440 and 390 wide.
2. Text contrast of every visible text node against the first opaque background behind it (1.4.3).
3. Keyboard: Tab reaches every button/link with a 2 px ring and a name; Escape closes the peek and
   focus goes back to the planet.
4. Reduced motion: no frames drawn after load, no running CSS animations.
5. No horizontal scroll at 320 px (1.4.10).
6. Performance: main-thread busy time (CDP TaskDuration) over 10 s of idle orbit animation, frames per
   second (must be <= 30), and zero frames while the tab reports hidden.
7. Determinism: the same seed draws identical pixels twice; a different seed does not.
8. No console errors and no CSP violations (the server sends the strict CSP)."""
import hashlib
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8798/"
AXE = Path(sys.argv[sys.argv.index("--axe") + 1]).read_text(encoding="utf-8") if "--axe" in sys.argv else None
CONTRAST_JS = (Path(__file__).resolve().parent / "contrast.js").read_text(encoding="utf-8")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def new(b, w=1440, h=900, scheme="dark", motion="no-preference"):
    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion=motion)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg, errs


def axe(pg, label):
    if not AXE:
        return
    # Test-only injection through CDP evaluate (not a <script> tag, which the strict CSP would block).
    pg.evaluate(AXE)
    res = pg.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
        values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
        return r.violations.map(v => `${v.impact} ${v.id}: ${v.nodes.length} node(s) ${v.nodes[0].target}`); }""")
    check(not res, f"axe {label}: {len(res)} violations {res[:4]}")


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for scheme in ("dark", "light"):
        for w, h in ((1440, 900), (390, 844)):
            ctx, pg, errs = new(b, w, h, scheme)
            pg.goto(BASE, wait_until="networkidle")
            pg.wait_for_timeout(800)
            pg.locator("#motion").click()  # still frame, so moving labels do not race the scans
            pg.wait_for_timeout(400)
            bad = pg.evaluate(CONTRAST_JS)
            check(not bad, f"contrast {scheme} {w}: {len(bad)} fails {bad[:3]}")
            axe(pg, f"home {scheme} {w}")
            pg.locator(".planet[data-id=machines]").click()
            pg.wait_for_timeout(700)
            bad = pg.evaluate(CONTRAST_JS)
            check(not bad, f"contrast peek {scheme} {w}: {len(bad)} fails {bad[:3]}")
            axe(pg, f"peek {scheme} {w}")
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(400)
            back = pg.evaluate("document.activeElement?.dataset?.id")
            closed = not pg.evaluate("document.querySelector('#peek').open")
            check(back == "machines" and closed, f"Escape closes peek, focus back on planet ({scheme} {w}): {back}")
            check(not errs, f"console/CSP {scheme} {w}: {errs[:3]}")
            ctx.close()

    ctx, pg, errs = new(b)
    pg.goto(BASE, wait_until="networkidle")
    pg.wait_for_timeout(500)
    n = pg.evaluate("[...document.querySelectorAll('a[href],button')].filter(e => !e.closest('dialog') && e.offsetParent).length")
    unnamed, noring, seen = [], 0, set()
    for _ in range(n + 3):
        pg.keyboard.press("Tab")
        info = pg.evaluate("""() => { const e = document.activeElement; if (!e || e === document.body) return null;
            const cs = getComputedStyle(e); return {id: e.id || e.dataset.id || e.textContent.trim().slice(0,20),
            name: (e.innerText || e.getAttribute('aria-label') || '').trim(),
            ring: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2}; }""")
        if not info:
            continue
        seen.add(info["id"])
        if not info["name"]:
            unnamed.append(info)
        noring += not info["ring"]
    check(len(seen) >= n and not unnamed and not noring,
          f"keyboard: {len(seen)}/{n} reached, unnamed={len(unnamed)}, no-ring={noring}")
    ctx.close()

    ctx, pg, errs = new(b, motion="reduce")
    pg.goto(BASE, wait_until="networkidle")
    pg.wait_for_timeout(500)
    f0 = pg.evaluate("__novaStats.frames")
    pg.wait_for_timeout(3000)
    f1 = pg.evaluate("__novaStats.frames")
    anims = pg.evaluate("document.getAnimations().filter(a => a.playState === 'running').length")
    check(f1 == f0 and anims == 0 and pg.locator("#motion").is_hidden(),
          f"reduced motion: frames {f0}->{f1} in 3 s, running CSS animations {anims}, motion button hidden")
    pg.set_viewport_size({"width": 320, "height": 700})
    pg.wait_for_timeout(300)
    over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
    check(over <= 0, f"reflow at 320 px: overflow {over}")
    ctx.close()

    for w, h in ((1440, 900), (390, 844)):
        ctx, pg, errs = new(b, w, h)
        pg.goto(BASE, wait_until="networkidle")
        pg.wait_for_timeout(1500)
        cdp = ctx.new_cdp_session(pg)
        cdp.send("Performance.enable")

        def metrics():
            return {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        a = metrics()
        f0 = pg.evaluate("__novaStats.frames")
        pg.wait_for_timeout(10_000)
        z = metrics()
        f1 = pg.evaluate("__novaStats.frames")
        secs = z["Timestamp"] - a["Timestamp"]
        busy = (z["TaskDuration"] - a["TaskDuration"]) / secs * 100
        fps = (f1 - f0) / secs
        check(fps <= 31 and busy < 15, f"perf {w}x{h}: main thread busy {busy:.1f}% of one core, {fps:.1f} fps (cap 30)")
        pg.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
            Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'hidden'});
            document.dispatchEvent(new Event('visibilitychange')); }""")
        pg.wait_for_timeout(300)
        h0 = pg.evaluate("__novaStats.frames")
        pg.wait_for_timeout(3000)
        h1 = pg.evaluate("__novaStats.frames")
        check(h1 == h0, f"hidden tab {w}x{h}: frames {h0}->{h1} in 3 s (expect none)")
        ctx.close()

    def snap(seed):
        ctx, pg, _ = new(b, motion="reduce")
        pg.goto(BASE + f"?seed={seed}", wait_until="networkidle")
        pg.wait_for_timeout(600)
        d = pg.evaluate("[document.querySelector('#bg').toDataURL(), document.querySelector('#fx').toDataURL()].join()")
        ctx.close()
        return hashlib.sha256(d.encode()).hexdigest()[:12]
    s1 = snap("02c2511b7b3e75c20a31750e68affcdb")
    s2 = snap("02c2511b7b3e75c20a31750e68affcdb")
    s3 = snap("485d9162bb85eaa408310502c0776a66")
    check(s1 == s2 and s1 != s3, f"same seed twice: {s1} == {s2}; other seed differs: {s3}")
    b.close()
print(f"\n{len(fails)} failed")
sys.exit(1 if fails else 0)
