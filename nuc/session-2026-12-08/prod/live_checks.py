"""live_checks.py OUT_DIR - part 7/8 browser checks + shot set on the REAL ticket app (2026-12-08).
Needs an ssh tunnel: ssh -L 18798:127.0.0.1:8798 server@100.64.0.10 (the app-mode copy, LIVE = "app") and the
owner header in env TICKETS_OWNER (read from the NUC into the environment, never printed). py -3.14 live_checks.py OUT
Checks: no console errors; list loads; title "Tickets"; badge numbers + Re-judge buttons; every button has a name;
targets >= 44 px; text contrast >= 4.5:1; visible keyboard focus; reduced motion stops the shimmer; nothing wider
than 360 px. With --rejudge: clicks Re-judge #1 on 1169 and waits (up to 3 min) for the new score and its arrow."""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:18798/"
HDR = {"X-Auth-Email": os.environ["TICKETS_OWNER"]}
REJUDGE = "--rejudge" in sys.argv
fails, notes = [], []


def check(ok, what, info=""):
    print("PASS" if ok else "FAIL", what, "" if ok else info)
    if not ok:
        fails.append(what)


CONTRAST = """() => { const lum = c => { const m = c.match(/[\\d.]+/g).map(Number); const f = v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
  return .2126 * f(m[0]) + .7152 * f(m[1]) + .0722 * f(m[2]); };
  // a gradient / picture background cannot be measured from computed styles: skip that text (checked on the shots)
  const bg = el => { for (let e = el; e; e = e.parentElement) { const st = getComputedStyle(e); if (st.backgroundImage !== "none") return null;
    const c = st.backgroundColor, a = c.match(/[\\d.]+/g);
    if (a && (a.length < 4 || +a[3] > .5)) return c; } return null; };
  const low = [];
  for (const el of document.querySelectorAll("body *")) { const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const s = getComputedStyle(el); if (s.visibility === "hidden" || +s.opacity < .5 || el.closest(".vh,.sr,[aria-hidden=true],[hidden]")) continue;
    const g = bg(el); if (!g) continue;
    const a = lum(s.color), b = lum(g), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    if (ratio < 4.5) low.push(`${el.tagName.toLowerCase()}.${el.className}`.slice(0, 50) + " " + ratio.toFixed(2)); }
  return [...new Set(low)].slice(0, 12); }"""
TARGETS = """() => [...document.querySelectorAll("button, a[href], summary, select, input:not([type=hidden]), textarea")]
  .filter(e => { const r = e.getBoundingClientRect(); return r.width && r.height && !e.closest("[hidden]"); })
  .filter(e => { const r = e.getBoundingClientRect(); return r.height < 44 && !(e.tagName === "A" && e.closest("p,li span,.why")); })
  .map(e => (e.tagName.toLowerCase() + "." + e.className + " " + (e.textContent || e.getAttribute("aria-label") || "").trim()).slice(0, 60) + " h" + Math.round(e.getBoundingClientRect().height)).slice(0, 12)"""
NAMES = """() => [...document.querySelectorAll("button")].filter(b => b.getBoundingClientRect().width && !(b.textContent.trim() || b.getAttribute("aria-label") || b.getAttribute("title")))
  .map(b => b.outerHTML.slice(0, 80))"""


def page_checks(pg, tag):
    low = pg.evaluate(CONTRAST)
    check(not low, f"{tag}: text contrast >= 4.5:1", low)
    small = pg.evaluate(TARGETS)
    check(not small, f"{tag}: tap targets >= 44 px", small)
    check(not pg.evaluate(NAMES), f"{tag}: every button has a name", pg.evaluate(NAMES))


with sync_playwright() as p:
    br = p.chromium.launch()
    for dev, vp in (("phone", {"width": 412, "height": 880}), ("desktop", {"width": 1366, "height": 900})):
        ctx = br.new_context(viewport=vp, device_scale_factor=2, extra_http_headers=HDR, bypass_csp=True)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: m.type == "error" and "fonts.g" not in m.text and "ERR_FAILED" not in m.text and errs.append(m.text))  # font CORS = the test's own extra header
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE, wait_until="networkidle")
        check(pg.title() == "Tickets", f"{dev}: title is Tickets", pg.title())
        pg.wait_for_function("document.querySelectorAll('#rows [data-id]').length > 20", timeout=20000)
        check(True, f"{dev}: list loads real rows")
        pg.screenshot(path=str(OUT / f"{dev}-1-list.jpg"), quality=80)
        page_checks(pg, f"{dev} list")
        pg.keyboard.press("Tab")
        foc = pg.evaluate("() => { const e = document.activeElement, s = getComputedStyle(e); return e !== document.body && (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0 || s.boxShadow !== 'none'); }")
        check(foc, f"{dev}: keyboard focus is visible on the first Tab stop")
        pg.goto(BASE + "#t/1169", wait_until="networkidle")
        pg.wait_for_selector("#tk:not([hidden]) .rsum", timeout=20000)
        pg.screenshot(path=str(OUT / f"{dev}-2-ticket.jpg"), quality=80)
        pg.click(".rmore")
        pg.wait_for_timeout(400)
        nb = pg.locator(".six .bn").count()
        check(nb >= 1 and pg.locator(".six .bn").first.inner_text() == "#1", f"{dev}: badges numbered #1..", nb)
        check(pg.locator("[data-rejudge]").count() >= 1, f"{dev}: Re-judge buttons on AI-judged badges")
        pg.locator("#s-six").scroll_into_view_if_needed()
        pg.screenshot(path=str(OUT / f"{dev}-3-trophies.jpg"), quality=80)
        page_checks(pg, f"{dev} ticket")
        pg.locator("#ask-q").scroll_into_view_if_needed()
        pg.screenshot(path=str(OUT / f"{dev}-4-ask.jpg"), quality=80)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(300)
        check(pg.locator("#tk").is_hidden(), f"{dev}: Escape closes the ticket")
        check(not errs, f"{dev}: no console errors", errs[:3])
        ctx.close()
    ctx = br.new_context(viewport={"width": 360, "height": 800}, extra_http_headers=HDR, reduced_motion="reduce", bypass_csp=True)
    pg = ctx.new_page()
    pg.goto(BASE, wait_until="networkidle")
    pg.wait_for_function("document.querySelectorAll('#rows [data-id]').length > 20", timeout=20000)
    check(pg.evaluate("document.documentElement.scrollWidth") <= 360, "360 px: list fits, no sideways scroll")
    pg.goto(BASE + "#t/1169", wait_until="networkidle")
    pg.wait_for_selector("#tk:not([hidden]) .rsum", timeout=20000)
    pg.click(".rmore")
    for s in pg.locator("#tk details:not([open]) > summary").all():
        s.click()
    pg.wait_for_timeout(300)
    check(pg.evaluate("document.documentElement.scrollWidth") <= 360, "360 px: ticket fits with everything open",
          pg.evaluate("document.documentElement.scrollWidth"))
    anim = pg.evaluate("() => [...document.querySelectorAll('.rsum, .cup')].map(e => getComputedStyle(e, '::after').animationName).filter(a => a && a !== 'none')")
    check(not anim, "reduced motion: no shimmer", anim)
    if REJUDGE:
        pg.set_viewport_size({"width": 412, "height": 880})
        b = pg.locator("[data-rejudge='1']")
        if b.count():
            b.click()
            pg.wait_for_function("(() => { const r = D.full?.[1169]?.results?.[0]; return r && r.score != null && r.prev != null; })()",
                                 timeout=200000)
            pg.locator(".six li").first.scroll_into_view_if_needed()
            arr = pg.locator(".six li").first.locator(".arr").inner_text()
            check(bool(arr), "Re-judge #1: new score shows an arrow against the old one", arr)
            pg.screenshot(path=str(OUT / "phone-5-rejudged.jpg"), quality=80)
        else:
            check(False, "Re-judge #1 button present on 1169")
    br.close()
print("ALL PASS" if not fails else f"{len(fails)} FAILED")
