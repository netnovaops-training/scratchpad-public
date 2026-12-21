#!/usr/bin/env python3
"""v2.2 checks (copied from check21.py, 2026-11-24) on the sandbox (serve.py running), in the installed Edge through Playwright.
  python check21.py [BASE] --axe PATH/TO/axe.min.js
v2.2 adds: who = jason, family, demo, aurora, ember (the two new palettes); section order weather -> apps -> For you
(notes, shelf, ..., photos last) -> metrics; Jason's weather card says "Weather where you are" (wx answered with a
visitor city), the family's says "Weather at home"; app context lines shown; the DB-IP credit in the footer.
1. Screenshots: shots/v22-<who>-<w>x<h>-<scheme>.png for jason (owner), family and demo (fan meteor + DJ live),
   390x844 and 1440x900, dark and light. Full page.
2. No console errors, no CSP violations (the server sends the strict CSP), no horizontal scroll.
3. axe-core (WCAG 2.0-2.2 A/AA + best practice): 0 violations on every page above, plus the calendar connected.
4. Layout: weather is the first card; the metrics section is the LAST section and only on Jason's page.
5. Calendar: a bad link is refused with words and focus stays on the field; a good link connects, is kept in
   this browser only, survives a reload, and Disconnect forgets it.
6. Motion: under reduced motion the canvas draws one frame and no CSS animation runs; with motion, at most
   30 fps (the page runs 20), nothing drawn while the tab is hidden, and the main thread stays under 8% of one core (CDP TaskDuration
   over 8 s) for jason and demo (DJ live: the city dances) at both sizes."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8797")
AXE = Path(sys.argv[sys.argv.index("--axe") + 1]).read_text(encoding="utf-8") if "--axe" in sys.argv else None
OUT = Path(__file__).resolve().parent.parent / "shots"
SIZES = [(390, 844), (1440, 900)]
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        fails.append(msg)


def new(b, w, h, scheme="dark", motion="no-preference"):
    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion=motion)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg, errs


def axe(pg, label):
    if not AXE:
        return
    pg.evaluate(AXE + "\n;true")   # through CDP, so the page's strict CSP stays on (a <script> tag would be refused)
    res = pg.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
        values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
        return r.violations.map(v => v.id + ': ' + v.nodes.length + ' ' + v.nodes.slice(0,2).map(n => n.target.join(' ')).join(' | ')); }""")
    check(not res, f"axe {label}: {len(res)} violations {res[:4]}")


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    # 1-4: shots, errors, axe, layout
    for who in ("jason", "family", "demo", "aurora", "ember"):
        for w, h in SIZES:
            for scheme in ("dark", "light"):
                ctx, pg, errs = new(b, w, h, scheme)
                pg.goto(f"{BASE}/{who}/", wait_until="networkidle")
                pg.wait_for_timeout(2600)
                over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
                name = f"v22-{who}-{w}x{h}-{scheme}.png"
                pg.screenshot(path=str(OUT / name), full_page=True)
                check(not errs and over <= 0, f"{name}: errors={errs[:2]} overflow={over}")
                lay = pg.evaluate("""() => ({first: document.querySelector('#bento .card')?.dataset.kind,
                    metricsShown: !document.getElementById('metrics-sec').hidden,
                    lastSection: [...document.querySelectorAll('main > section')].filter(s => !s.hidden).pop()?.id,
                    metricCards: document.querySelectorAll('#metrics .card').length,
                    topMetric: document.querySelectorAll('#bento .card[data-kind=machine], #bento .card[data-kind=fans]').length})""")
                if who in ("jason", "demo"):
                    check(lay["first"] == "day" and lay["metricsShown"] and lay["lastSection"] == "metrics-sec"
                          and lay["metricCards"] >= 4 and lay["topMetric"] == 0, f"{name}: layout {lay}")
                else:
                    check(lay["first"] == "day" and not lay["metricsShown"] and lay["metricCards"] == 0,
                          f"{name}: layout {lay}")
                v22 = pg.evaluate("""() => ({
                    sections: [...document.querySelectorAll('main > section')].filter(s => !s.hidden).map(s => s.id),
                    more: [...document.querySelectorAll('#more .card')].map(c => c.dataset.kind),
                    where: document.querySelector('#bento .card .where')?.textContent,
                    place: document.querySelector('#bento .card h3')?.textContent,
                    ctx: document.querySelectorAll('.app .ctx').length,
                    credit: /DB-IP/.test(document.querySelector('footer .credit')?.textContent || ''),
                    theme: document.documentElement.dataset.theme})""")
                more = v22["more"]
                order_ok = (v22["sections"][:3] == ["h-today" and v22["sections"][0], "apps-sec", "more-sec"]
                            and more[:2] in (["notes", "shelf"],) and more[-1] == "photos")
                away = who in ("jason", "demo")
                check(order_ok and v22["credit"] and v22["ctx"] >= 3
                      and v22["where"] == ("Weather where you are" if away else "Weather at home")
                      and (v22["place"] == "Montreal, CA") == away
                      and v22["theme"] == {"jason": "horizon", "demo": "horizon", "family": "grove"}.get(who, who),
                      f"{name}: v2.2 {v22}")
                if who == "demo":
                    check(pg.locator(".hw-r.crash .meteor").count() == 1, f"{name}: one meteor on the failing fan row")
                    check(pg.is_visible("#dj"), f"{name}: DJ live link shown")
                axe(pg, name)
                ctx.close()

    # 5: calendar
    ctx, pg, errs = new(b, 390, 844)
    pg.goto(f"{BASE}/family/", wait_until="networkidle")
    pg.fill("#cal-url", "https://evil.example/cal.ics")
    pg.click(".cal-form button[type=submit]")
    pg.wait_for_timeout(200)
    check(pg.is_visible("#cal-err") and "Proton, Google and Apple" in pg.inner_text("#cal-err")
          and pg.evaluate("document.activeElement.id") == "cal-url", "calendar: bad link refused in words, focus on field")
    pg.fill("#cal-url", "https://calendar.google.com/calendar/ical/x/private-y/basic.ics")
    pg.click(".cal-form button[type=submit]")
    pg.wait_for_selector(".cal-ev li", timeout=5000)
    stored = pg.evaluate("Object.keys(localStorage).filter(k => k.startsWith('home.cal.'))")
    check(len(stored) == 1 and pg.locator(".cal-ev li").count() == 3, f"calendar: connected, 3 events, kept as {stored}")
    pg.screenshot(path=str(OUT / "v22-family-390x844-dark-calendar.png"), full_page=True)
    axe(pg, "family calendar connected")
    pg.reload(wait_until="networkidle")
    pg.wait_for_selector(".cal-ev li", timeout=5000)
    check(True, "calendar: still connected after a reload")
    pg.click(".cal-foot .linkish")
    check(pg.is_visible("#cal-url") and not pg.evaluate("Object.keys(localStorage).filter(k => k.startsWith('home.cal.')).length"),
          "calendar: Disconnect forgets the link")
    check(not errs, f"calendar: no console errors {errs[:2]}")
    ctx.close()

    # 6: motion
    for who in ("jason", "demo"):
        ctx, pg, errs = new(b, 1440, 900, motion="reduce")
        pg.goto(f"{BASE}/{who}/", wait_until="networkidle")
        pg.wait_for_timeout(800)
        f0 = pg.evaluate("document.getElementById('lens')._frames")
        pg.wait_for_timeout(2000)
        f1 = pg.evaluate("document.getElementById('lens')._frames")
        anims = pg.evaluate("document.getAnimations().filter(a => a.playState === 'running').length")
        check(f1 == f0 and f0 >= 1 and anims == 0, f"reduced motion {who}: still frame drawn ({f0}), +{f1 - f0} frames, {anims} animations")
        ctx.close()
        for w, h in SIZES:
            ctx, pg, errs = new(b, w, h)
            pg.goto(f"{BASE}/{who}/", wait_until="networkidle")
            pg.wait_for_timeout(3000)
            cdp = ctx.new_cdp_session(pg)
            cdp.send("Performance.enable")
            m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}  # noqa: E731
            a, f0 = m(), pg.evaluate("document.getElementById('lens')._frames")
            pg.wait_for_timeout(8000)
            z, f1 = m(), pg.evaluate("document.getElementById('lens')._frames")
            secs = z["Timestamp"] - a["Timestamp"]
            busy = (z["TaskDuration"] - a["TaskDuration"]) / secs * 100
            fps = (f1 - f0) / secs
            check(busy < 8 and 15 <= fps <= 31, f"perf {who} {w}x{h}: main thread {busy:.1f}% of one core, canvas {fps:.1f} fps")
            cdp.send("Emulation.setFocusEmulationEnabled", {"enabled": False})
            pg.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                                   document.dispatchEvent(new Event('visibilitychange')); }""")
            pg.wait_for_timeout(300)
            h0 = pg.evaluate("document.getElementById('lens')._frames")
            pg.wait_for_timeout(2000)
            h1 = pg.evaluate("document.getElementById('lens')._frames")
            check(h1 == h0, f"hidden tab {who} {w}x{h}: {h1 - h0} frames in 2 s")
            ctx.close()
    b.close()
print("FAILED:", len(fails)) if fails else print("ALL OK")
sys.exit(1 if fails else 0)
