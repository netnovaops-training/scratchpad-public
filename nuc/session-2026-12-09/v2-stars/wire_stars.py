r"""wire_stars.py - /home part 1/7: cards as stars + the eclipse transition (2026-12-09).

Jason "go" on the 11-04 plan (P3-UI-home-redesign-tiles-stars-eclipse-transition), full stars plan (asteroids dropped):
  1. Tiles become stars: the picture is a round star core with a halo in the card's accent that breathes slowly,
     out of step with the others (period and phase from a hash of the title). "Your page" is the biggest star.
     Wide screens (>= 900 px): cards stand upright (star on top), slightly staggered, and faint lines join the stars
     of each row into a constellation (SVG, redrawn on resize). Phones keep the calm 2-up grid.
  2. Opening a card (plain click on a site link) plays a 0.6 s eclipse: the star flares, a dark disk slides across,
     a corona rings it, the screen fades, then the page opens. Coming back plays it in reverse.
  3. Reduced motion: no breathing, no eclipse, no reverse. Halo animates only while its section is on screen.
Usage: python wire_stars.py <dir holding home.js + home.css>   (backs up both; anchors checked once; re-run = no-op)
"""
import shutil
import sys
import time
from pathlib import Path

D = Path(sys.argv[1])
JS, CSS = D / "home.js", D / "home.css"
STAMP = time.strftime("%Y%m%d-%H%M")


def sub(src, old, new, label):
    assert src.count(old) == 1, f"{label}: anchor found {src.count(old)} times"
    return src.replace(old, new)


js = JS.read_text(encoding="utf-8")
if "eclipse" in js:
    sys.exit("already wired")

# --- per-card breathing vars + the big star ------------------------------------------------------------------
js = sub(js, '    const acc = color(c.accent); if (acc) a.style.setProperty("--c", acc);\n',
         '    const acc = color(c.accent); if (acc) a.style.setProperty("--c", acc);\n'
         '    { let h = 7; for (const ch of String(c.title || "")) h = (h * 31 + ch.charCodeAt(0)) >>> 0;   // 12-09 stars: own breath\n'
         '      a.style.setProperty("--bd", (5 + (h % 40) / 10).toFixed(1) + "s"); a.style.setProperty("--bp", "-" + ((h >> 8) % 70) / 10 + "s"); }\n'
         '    if (c.title === "Your page") a.classList.add("big");\n', "appTile vars")

# --- constellation after the shelves are drawn -----------------------------------------------------------------
js = sub(js, '    $("apps-sec").hidden = !apps.length;\n',
         '    $("apps-sec").hidden = !apps.length;\n    starfield.lines();\n', "render hook")

# --- the stars module (constellation lines + eclipse), placed before awake() ------------------------------------
MOD = r'''  /* ---------- stars (12-09, part 1/7 of the v2 redesign; Jason "go" on the 11-04 plan) ----------
     Constellation: on wide screens the stars of each row are joined by faint lines (one SVG per shelf, behind the
     cards' text, redrawn when the layout changes). Eclipse: opening a card plays a 0.6 s flare + dark disk + corona +
     fade, then navigates; the page we come back to plays it in reverse. Reduced motion: none of it. */
  const starfield = (() => {
    const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const wide = () => window.matchMedia("(min-width: 900px)").matches;
    const KEY = "eclipse-back";
    function lines() {
      document.querySelectorAll(".shelf").forEach((sec) => {
        let svg = sec.querySelector("svg.constel");
        if (!wide()) { if (svg) svg.remove(); return; }
        if (!svg) { svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("class", "constel");
          svg.setAttribute("aria-hidden", "true"); sec.prepend(svg); }
        const box = sec.getBoundingClientRect(); svg.setAttribute("viewBox", `0 0 ${box.width} ${box.height}`);
        const pts = [...sec.querySelectorAll(".app .glyph")].map((g) => { const r = g.getBoundingClientRect();
          return [r.left + r.width / 2 - box.left, r.top + r.height / 2 - box.top, r.width / 2]; });
        let d = "";
        for (let i = 1; i < pts.length; i++) {            // same row only (a line down would cross the text)
          const [x1, y1, r1] = pts[i - 1], [x2, y2, r2] = pts[i];
          if (Math.abs(y2 - y1) > 60 || x2 < x1) continue;
          const len = Math.hypot(x2 - x1, y2 - y1), ux = (x2 - x1) / len, uy = (y2 - y1) / len;
          d += `M${(x1 + ux * (r1 + 6)).toFixed(1)} ${(y1 + uy * (r1 + 6)).toFixed(1)}L${(x2 - ux * (r2 + 6)).toFixed(1)} ${(y2 - uy * (r2 + 6)).toFixed(1)}`;
        }
        svg.innerHTML = d ? `<path d="${d}"/>` : "";
      });
    }
    let rt = 0; window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(lines, 150); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(lines);
    function layer(x, y, s, c) {
      const o = el("div", "eclipse"); o.setAttribute("aria-hidden", "true");
      o.style.setProperty("--x", x + "px"); o.style.setProperty("--y", y + "px"); o.style.setProperty("--s", s + "px");
      if (c) o.style.setProperty("--c", c);
      o.append(el("i", "ec-star"), el("i", "ec-disk"), el("i", "ec-corona"), el("i", "ec-veil"));
      document.body.append(o); return o;
    }
    const T = { duration: 600, easing: "cubic-bezier(.4, 0, .2, 1)", fill: "both" };
    function play(o, back) {
      const st = o.querySelector(".ec-star"), dk = o.querySelector(".ec-disk"), co = o.querySelector(".ec-corona"),
            vl = o.querySelector(".ec-veil"), dir = back ? "reverse" : "normal", t = Object.assign({}, T, { direction: dir });
      st.animate([{ transform: "scale(1)", opacity: .9 }, { transform: "scale(1.7)", opacity: 1, offset: .3 },
                  { transform: "scale(1.5)", opacity: 1, offset: .6 }, { transform: "scale(1.5)", opacity: 0 }], t);
      dk.animate([{ transform: "translateX(-140%)", opacity: 0 }, { transform: "translateX(-140%)", opacity: 1, offset: .2 },
                  { transform: "translateX(0)", opacity: 1, offset: .6 }, { transform: "translateX(0) scale(1.1)", opacity: 1 }], t);
      co.animate([{ transform: "scale(.6)", opacity: 0 }, { transform: "scale(.6)", opacity: 0, offset: .5 },
                  { transform: "scale(1.25)", opacity: 1, offset: .75 }, { transform: "scale(1.6)", opacity: 0 }], t);
      return vl.animate([{ opacity: 0 }, { opacity: 0, offset: .55 }, { opacity: 1 }], t).finished;
    }
    document.addEventListener("click", (e) => {
      const a = e.target.closest && e.target.closest("a.app");
      if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || still()) return;
      if (a.target && a.target !== "_self") return;
      let u; try { u = new URL(a.href, location.href); } catch (er) { return; }
      if (!/^https?:$/.test(u.protocol) || !/(^|\.)example\.com$/.test(u.hostname) && u.origin !== location.origin) return;
      const g = a.querySelector(".glyph"); if (!g) return;
      e.preventDefault();
      const r = g.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, c = a.style.getPropertyValue("--c");
      try { sessionStorage.setItem(KEY, JSON.stringify({ x, y, s: r.width, c, t: Date.now() })); } catch (er) { /* private mode */ }
      const go = () => { location.href = u.href; };
      play(layer(x, y, r.width, c), false).then(go, go);
      setTimeout(go, 900);                                  // never strand the visitor if an animation stalls
    });
    function back(fromCache) {
      document.querySelectorAll(".eclipse").forEach((o) => o.remove());   // the frozen layer from the back cache
      let v = null; try { v = JSON.parse(sessionStorage.getItem(KEY) || "null"); sessionStorage.removeItem(KEY); } catch (er) { /* none */ }
      if (!v || still() || Date.now() - v.t > 30 * 60 * 1000) return;
      const o = layer(v.x, v.y, v.s, v.c);
      play(o, true).then(() => o.remove(), () => o.remove());
    }
    window.addEventListener("pageshow", (e) => { if (e.persisted) back(true); });
    back(false);
    return { lines };
  })();

  function awake() {'''
js = sub(js, "  function awake() {", MOD, "stars module")

css = CSS.read_text(encoding="utf-8")
if "starbreathe" not in css:
    css += r'''
/* ---------- stars (12-09, v2 redesign part 1/7): round star cores, a breathing halo, the constellation, the eclipse ---------- */
.app .glyph { position: relative; border-radius: 50%; width: 3.25rem; height: 3.25rem; isolation: isolate;
  box-shadow: 0 0 0 1px color-mix(in oklab, var(--c) 35%, transparent), 0 0 18px color-mix(in oklab, var(--c) 30%, transparent); }
.app .glyph.art img { width: 100%; height: 100%; border-radius: 50%; object-fit: cover; }
.app .glyph::before { content: ""; position: absolute; inset: -38%; border-radius: 50%; z-index: -1; pointer-events: none;
  background: radial-gradient(closest-side, color-mix(in oklab, var(--c) 45%, transparent), transparent);
  opacity: .55; transform: scale(.9); }
.app.big .glyph { width: 4.5rem; height: 4.5rem; }
.app.big .glyph::before { inset: -45%; }
@media (prefers-reduced-motion: no-preference) {
  [data-awake="1"] .app .glyph::before { animation: starbreathe var(--bd, 6s) ease-in-out var(--bp, 0s) infinite; }
}
@keyframes starbreathe { 0%, 100% { opacity: .4; transform: scale(.88); } 50% { opacity: .85; transform: scale(1.06); } }

/* wide screens: upright cards (star on top, text under it), slightly staggered, joined by faint lines per row */
@media (min-width: 900px) {
  .shelf { position: relative; }
  .apps { position: relative; z-index: 1; row-gap: 22px; }
  .app { grid-template-columns: 1fr; justify-items: center; text-align: center; gap: 6px; padding: 18px 14px 16px;
    align-content: start; background: color-mix(in oklab, var(--surface) 72%, transparent); }
  .app > * { grid-column: 1; }          /* first check: older rules pinned .ctx to column 2 and squeezed the text */
  .app .glyph { grid-row: auto; margin-bottom: 6px; }
  .app .s { justify-content: center; flex-wrap: wrap; }
  .app .ctx { grid-column: 1; padding: 6px 0 0; border-left: 0; border-top: 1px solid color-mix(in oklab, var(--c) 55%, transparent); }
  .apps > li:nth-child(3n+2) { margin-top: 18px; }
  .apps > li:nth-child(3n) { margin-top: 8px; }
  .shelf svg.constel { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 2; pointer-events: none; overflow: visible; }
  .shelf svg.constel path { fill: none; stroke: color-mix(in oklab, var(--ink) 22%, transparent); stroke-width: 1; stroke-dasharray: 2 5; }
}
@media (max-width: 520px) { .app .glyph { width: 2.75rem; height: 2.75rem; } .app.big .glyph { width: 3.5rem; height: 3.5rem; } }

/* the eclipse layer (home.js starfield.play); built only on click, removed after */
.eclipse { position: fixed; inset: 0; z-index: 9999; pointer-events: none; }
.eclipse i { position: absolute; left: var(--x); top: var(--y); width: var(--s); height: var(--s); margin: calc(var(--s) / -2) 0 0 calc(var(--s) / -2); border-radius: 50%; }
.eclipse .ec-star { background: radial-gradient(closest-side, #fff8e6, color-mix(in oklab, var(--c, var(--flare)) 80%, #fff) 45%, transparent 72%); }
.eclipse .ec-disk { background: radial-gradient(closest-side, #020104 92%, transparent); }
.eclipse .ec-corona { box-shadow: 0 0 0 2px color-mix(in oklab, var(--c, var(--flare)) 70%, #fff), 0 0 28px 10px color-mix(in oklab, var(--c, var(--flare)) 60%, transparent); }
.eclipse .ec-veil { left: 0; top: 0; width: 100vw; height: 100vh; margin: 0; border-radius: 0;
  background: radial-gradient(circle at var(--x) var(--y), #0b0814, #020104 60%); }
@media (forced-colors: active) { .app .glyph { box-shadow: none; } .app .glyph::before { display: none; } }
'''
for f in (JS, CSS):
    shutil.copy2(f, f.with_name(f.name + f".bak-stars-{STAMP}"))
JS.write_text(js, encoding="utf-8")
CSS.write_text(css, encoding="utf-8")
print("stars wired")
