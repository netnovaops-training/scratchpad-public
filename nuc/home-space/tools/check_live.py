#!/usr/bin/env python3
"""Checks for the LIVE space scene + list view (needs tools/serve_live.py on 127.0.0.1:8797), Edge via Playwright.
  python tools/check_live.py --axe PATH/TO/axe.min.js [--shots]
1. Routing: /jason/ (layout space) lands on scenes/space/; ?view=list stays on the list page and remembers it;
   "Space view" goes back and forgets it; /family/ (classic) stays; /noseed/ (no seed) ends on the list view once.
2. Every card of the file is reachable: every planet's peek opens, has a title and a "List view" link; the star too.
3. axe-core (WCAG 2.0-2.2 A/AA + best practice): scene home + an open peek, list page with the Space view link;
   dark + light, 1440 and 390 wide. Contrast of every visible text node (contrast.js).
4. Keyboard: Tab reaches every control with a name and a 2 px ring; Escape closes the peek, focus goes back.
5. Reduced motion: 0 frames after load, no running animations. Reflow at 320 px.
6. CPU: main-thread busy and fps over 10 s (cap 20); hidden tab = 0 frames.
7. No console errors, no CSP violations (the server sends the strict CSP), no email address in me.json.
--shots: shots/live-* (390x844 and 1440x900 dark @2x, light, peek, list view) and a 10 s recording of each size."""
import re
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = "http://127.0.0.1:8797/"
SCENE = ROOT + "jason/scenes/space/"
AXE = Path(sys.argv[sys.argv.index("--axe") + 1]).read_text(encoding="utf-8") if "--axe" in sys.argv else None
CONTRAST_JS = (Path(__file__).resolve().parent / "contrast.js").read_text(encoding="utf-8")
SHOTS = Path(__file__).resolve().parent.parent / "shots"
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def new(b, w=1440, h=900, scheme="dark", motion="no-preference", scale=1, video=None):
    kw = dict(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion=motion, device_scale_factor=scale)
    if video:
        kw.update(record_video_dir=str(video), record_video_size={"width": w, "height": h})
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg, errs


def axe(pg, label):
    if not AXE:
        return
    pg.evaluate(AXE)   # test-only injection through CDP evaluate (a <script> tag would be blocked by the CSP)
    res = pg.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
        values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
        return r.violations.map(v => `${v.impact} ${v.id}: ${v.nodes.length} node(s) ${v.nodes[0].target}`); }""")
    check(not res, f"axe {label}: {len(res)} violations {res[:4]}")


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")

    # 1. routing
    ctx, pg, errs = new(b)
    pg.goto(ROOT + "jason/", wait_until="networkidle"); pg.wait_for_timeout(800)
    check(pg.url.endswith("/jason/scenes/space/"), f"jason lands on the scene: {pg.url}")
    pg.locator("#list-view").click(); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(600)
    check(pg.url.endswith("/jason/?view=list") and pg.locator("#scene-view").is_visible(),
          f"List view stays on the list page with a Space view link: {pg.url}")
    pg.goto(ROOT + "jason/", wait_until="networkidle"); pg.wait_for_timeout(600)
    check(pg.url.endswith("/jason/"), f"list choice remembered: {pg.url}")
    check(pg.locator("#bento .card, #bento article, #bento > *").count() > 0, "list page shows the cards")
    pg.locator("#scene-view").click(); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(600)
    pg.goto(ROOT + "jason/", wait_until="networkidle"); pg.wait_for_timeout(800)
    check(pg.url.endswith("/jason/scenes/space/"), f"Space view remembered: {pg.url}")
    check(not errs, f"console/CSP routing: {errs[:3]}")
    ctx.close()
    ctx, pg, errs = new(b)
    pg.goto(ROOT + "family/", wait_until="networkidle"); pg.wait_for_timeout(800)
    check(pg.url.endswith("/family/") and pg.locator("#scene-view").is_hidden(), f"family stays classic: {pg.url}")
    axe(pg, "family list 1440 dark")
    pg.goto(ROOT + "family/scenes/space/", wait_until="networkidle"); pg.wait_for_timeout(800)
    check(pg.url.endswith("/family/"), f"family sent back from the scene: {pg.url}")
    pg.goto(ROOT + "noseed/", wait_until="commit"); pg.wait_for_timeout(3000)
    check(pg.url.endswith("/noseed/?view=classic"), f"no seed ends on the list view, no loop: {pg.url}")
    me = pg.evaluate("fetch('../jason/me.json').then(r => r.text())")
    check(not re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", me), "no email address in me.json")
    check(not errs, f"console/CSP family/noseed: {errs[:3]}")
    ctx.close()

    # 2. every card reachable
    ctx, pg, errs = new(b, motion="reduce")
    pg.goto(SCENE, wait_until="networkidle"); pg.wait_for_timeout(800)
    ids = pg.evaluate("[...document.querySelectorAll('#planets .planet')].map(e => e.dataset.id)")
    cards = pg.evaluate("fetch('../../me.json').then(r => r.json()).then(d => d.cards.map(c => [c.id, c.kind]))")
    covered = {i for i in ids}
    missing = [cid for cid, k in cards if k not in ("day", "machine", "app") and cid not in covered]
    check("machines" in ids and any(i.startswith("shelf-") for i in ids) and "city" in ids and not missing,
          f"{len(ids)} planets cover all {len(cards)} cards (missing {missing})")
    bad = []
    for i in ["day"] + ids:
        pg.evaluate("id => (id === 'day' ? document.querySelector('#star') : document.querySelector(`.planet[data-id='${id}']`)).click()", i)
        pg.wait_for_timeout(250)
        t = pg.evaluate("[document.querySelector('#peek').open, document.querySelector('#peek-title').textContent, document.querySelector('#peek-body').textContent.length, [...document.querySelectorAll('#peek-foot a')].map(a => a.textContent)]")
        if not (t[0] and t[1] and t[2]) or (i != "day" and not any("List view" in x for x in t[3])):
            bad.append((i, t))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
    check(not bad, f"every peek opens with content and a List view link: bad={bad[:3]}")
    check(not errs, f"console/CSP peeks: {errs[:3]}")
    ctx.close()

    # 3. axe + contrast + Escape
    for scheme in ("dark", "light"):
        for w, h in ((1440, 900), (390, 844)):
            ctx, pg, errs = new(b, w, h, scheme)
            pg.goto(SCENE, wait_until="networkidle"); pg.wait_for_timeout(800)
            pg.locator("#motion").click(); pg.wait_for_timeout(400)
            badc = pg.evaluate(CONTRAST_JS)
            check(not badc, f"contrast scene {scheme} {w}: {len(badc)} fails {badc[:3]}")
            axe(pg, f"scene {scheme} {w}")
            pg.locator(".planet[data-id=machines]").click(); pg.wait_for_timeout(700)
            badc = pg.evaluate(CONTRAST_JS)
            check(not badc, f"contrast peek {scheme} {w}: {len(badc)} fails {badc[:3]}")
            axe(pg, f"peek {scheme} {w}")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
            back = pg.evaluate("document.activeElement?.dataset?.id")
            check(back == "machines" and not pg.evaluate("document.querySelector('#peek').open"),
                  f"Escape closes the peek, focus back ({scheme} {w}): {back}")
            pg.goto(ROOT + "jason/?view=list", wait_until="networkidle"); pg.wait_for_timeout(800)
            axe(pg, f"jason list {scheme} {w}")
            check(not errs, f"console/CSP {scheme} {w}: {errs[:3]}")
            ctx.close()

    # 4. keyboard
    ctx, pg, errs = new(b)
    pg.goto(SCENE, wait_until="networkidle"); pg.wait_for_timeout(500)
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
    check(len(seen) >= n and not unnamed and not noring, f"keyboard: {len(seen)}/{n} reached, unnamed={len(unnamed)}, no-ring={noring}")
    ctx.close()

    # 5. reduced motion + reflow
    ctx, pg, errs = new(b, motion="reduce")
    pg.goto(SCENE, wait_until="networkidle"); pg.wait_for_timeout(500)
    f0 = pg.evaluate("__novaStats.frames"); pg.wait_for_timeout(3000); f1 = pg.evaluate("__novaStats.frames")
    anims = pg.evaluate("document.getAnimations().filter(a => a.playState === 'running').length")
    check(f1 == f0 and anims == 0, f"reduced motion: frames {f0}->{f1} in 3 s, running animations {anims}")
    pg.set_viewport_size({"width": 320, "height": 700}); pg.wait_for_timeout(300)
    over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
    check(over <= 0, f"reflow at 320 px: overflow {over}")
    ctx.close()

    # 6. CPU and fps
    for w, h in ((1440, 900), (390, 844)):
        ctx, pg, errs = new(b, w, h)
        pg.goto(SCENE, wait_until="networkidle"); pg.wait_for_timeout(1500)
        cdp = ctx.new_cdp_session(pg)
        cdp.send("Performance.enable")
        met = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}  # noqa: E731
        a = met(); f0 = pg.evaluate("__novaStats.frames")
        pg.wait_for_timeout(10_000)
        z = met(); f1 = pg.evaluate("__novaStats.frames")
        secs = z["Timestamp"] - a["Timestamp"]
        busy = (z["TaskDuration"] - a["TaskDuration"]) / secs * 100
        fps = (f1 - f0) / secs
        check(fps <= 20.5 and busy < 15, f"perf {w}x{h}: main thread {busy:.1f}% of a core, {fps:.1f} fps (cap 20)")
        pg.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
            Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'hidden'});
            document.dispatchEvent(new Event('visibilitychange')); }""")
        pg.wait_for_timeout(300)
        h0 = pg.evaluate("__novaStats.frames"); pg.wait_for_timeout(3000); h1 = pg.evaluate("__novaStats.frames")
        check(h1 == h0, f"hidden tab {w}x{h}: frames {h0}->{h1} in 3 s")
        ctx.close()

    # shots + recordings
    if "--shots" in sys.argv:
        SHOTS.mkdir(exist_ok=True)
        for w, h in ((390, 844), (1440, 900)):
            for scheme in ("dark", "light"):
                ctx, pg, errs = new(b, w, h, scheme, scale=2)
                pg.goto(SCENE, wait_until="networkidle"); pg.wait_for_timeout(1500)
                pg.screenshot(path=str(SHOTS / f"live-{w}x{h}-{scheme}@2x.png"))
                if scheme == "dark":
                    if w == 390:
                        pg.screenshot(path=str(SHOTS / f"live-{w}x{h}-dark-full@2x.png"), full_page=True)
                    pg.evaluate("document.querySelector(\".planet[data-id='city']\").click()"); pg.wait_for_timeout(900)
                    pg.screenshot(path=str(SHOTS / f"live-{w}x{h}-peek-city@2x.png"))
                    pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
                    pg.evaluate("document.querySelector(\".planet[data-id='fans']\").click()"); pg.wait_for_timeout(900)
                    pg.screenshot(path=str(SHOTS / f"live-{w}x{h}-peek-fans@2x.png"))
                    pg.goto(ROOT + "jason/?view=list", wait_until="networkidle"); pg.wait_for_timeout(1200)
                    pg.screenshot(path=str(SHOTS / f"live-{w}x{h}-listview@2x.png"))
                ctx.close()
            tmp = SHOTS / "_rec"
            ctx, pg, errs = new(b, w, h, video=tmp)
            pg.goto(SCENE + "?demo", wait_until="networkidle")
            pg.wait_for_timeout(10_000)
            vid = pg.video.path()
            ctx.close()
            shutil.move(vid, SHOTS / f"live-rec-{w}x{h}-dark.webm")
            shutil.rmtree(tmp, ignore_errors=True)
            check(not errs, f"console/CSP shots {w}: {errs[:3]}")
    b.close()
print(f"\n{len(fails)} failed")
sys.exit(1 if fails else 0)
