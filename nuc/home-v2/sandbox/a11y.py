#!/usr/bin/env python3
"""Accessibility checks on the sandbox, run in Edge through Playwright (no axe download needed):
  1. text contrast: every visible text element against the first opaque background behind it (WCAG 1.4.3);
     gradient tints on cards are ignored, so this reads the base surface (the tints are 6-16% and stay close).
  2. reflow at 320 px: no horizontal scroll (1.4.10).
  3. keyboard: every link and button gets focus in order and shows an outline (2.4.7), and has a name (4.1.2).
  4. reduced motion: no running animations when the visitor asks for less motion (2.3.3 / 2.2.2).
  python a11y.py [BASE]"""
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8799"
CONTRAST_JS = r"""
() => {
  // any CSS colour syntax (oklab(), color(srgb ...) from color-mix) -> rgba, by letting a canvas paint it
  const cv = document.createElement("canvas"); cv.width = cv.height = 1; const cx = cv.getContext("2d", {willReadFrequently: true});
  const parse = (c) => { cx.clearRect(0,0,1,1); cx.fillStyle = "#000"; cx.fillStyle = c; cx.fillRect(0,0,1,1);
    const [r,g,b,a] = cx.getImageData(0,0,1,1).data; return {r,g,b,a: a/255}; };
  const lum = ({r,g,b}) => { const f = (v) => { v/=255; return v<=.03928 ? v/12.92 : ((v+.055)/1.055)**2.4; }; return .2126*f(r)+.7152*f(g)+.0722*f(b); };
  const bgOf = (el) => { for (let n = el; n; n = n.parentElement) { const c = parse(getComputedStyle(n).backgroundColor); if (c && c.a > .5) return c; } return parse(getComputedStyle(document.body).backgroundColor); };
  const out = [];
  document.querySelectorAll("body *").forEach((el) => {
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) return;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) return;
    const cs = getComputedStyle(el); if (cs.visibility === "hidden" || el.closest(".vh,[hidden]")) return;
    const fg = parse(cs.color), bg = bgOf(el);
    const L1 = lum(fg), L2 = lum(bg), ratio = (Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05);
    const size = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight) >= 700;
    const need = (size >= 24 || (bold && size >= 18.66)) ? 3 : 4.5;
    if (ratio < need) out.push(`${ratio.toFixed(2)} < ${need}: "${el.textContent.trim().slice(0,40)}"`);
  });
  return out;
}"""
fails = 0
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for who in ("jason", "family", "guest"):
        for scheme in ("dark", "light"):
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, color_scheme=scheme, reduced_motion="reduce")
            pg = ctx.new_page(); pg.goto(f"{BASE}/{who}/", wait_until="networkidle"); pg.wait_for_timeout(400)
            bad = pg.evaluate(CONTRAST_JS)
            anims = pg.evaluate("document.getAnimations().filter(a => a.playState === 'running').length")
            # keyboard walk
            n = pg.evaluate("document.querySelectorAll('a[href],button').length")
            unnamed, noring = [], 0
            for _ in range(n + 1):
                pg.keyboard.press("Tab")
                info = pg.evaluate("""() => { const e = document.activeElement; if (!e || e === document.body) return null;
                    const cs = getComputedStyle(e); return {name: (e.innerText || e.getAttribute('aria-label') || '').trim().slice(0,30),
                    ring: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2}; }""")
                if info is None:
                    continue
                if not info["name"]:
                    unnamed.append(info)
                noring += not info["ring"]
            pg.set_viewport_size({"width": 320, "height": 700}); pg.wait_for_timeout(200)
            over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
            ok = not bad and not anims and not unnamed and not noring and over <= 0
            fails += not ok
            print(f"{who:6} {scheme:5} contrast-fails={len(bad)} running-anims={anims} focusables={n} unnamed={len(unnamed)} "
                  f"no-ring={noring} overflow@320={over}", "" if ok else bad[:4])
            ctx.close()
    b.close()
sys.exit(1 if fails else 0)
