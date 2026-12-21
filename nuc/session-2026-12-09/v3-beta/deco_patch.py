"""deco_patch.py - /home-beta: asteroids + ringed planets inside the cards, and a theme tint on every card (2026-12-09).

Jason 12-09: "Where are the asteroids and rings and stuff from earlier" ... "In the cards and the cards need a subtle
color like the theme". Spec 11-28: asteroid cards he liked: rough outline, slightly see-through, glowing streaks in
cyan / magenta / lime / amber through the rock; realistic, not cartoon.

What it does (on the beta files in OUT, after make_beta.py):
  home.css  every .card and .app gets a theme tint (the theme's --accent glow top-left, --ring-b bottom-right) instead
            of the per-card colour wash; the card's own colour stays on its lit top edge and hover. Plus .deco styles.
  home.js   module `rocks`: after each render, every card and app tile without one gets a decorative SVG in its
            bottom-right corner, behind the text, clipped to the card (span.deco, aria-hidden). Seeded by the card
            title, so a card keeps the same rock on every load and in every theme:
              7 in 10  an asteroid: 11-13 rough vertices, light from top-left, 2-3 craters, 1-2 glowing cracks
              3 in 10  a ringed planet in the theme colours (back half of the ring behind, front half over it)
            Built with createElementNS + CSSOM (no inline style attributes: the page's CSP has style-src 'self').
            Static: no animation (the cards already float), so it costs nothing after the first paint.
Run: python deco_patch.py <OUT dir>   (asserts every anchor; refuses to run twice)
"""
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
css_p, js_p = OUT / "home.css", OUT / "home.js"
css, js = css_p.read_text(encoding="utf-8"), js_p.read_text(encoding="utf-8")
assert "const rocks = " not in js, "already patched"


def sub1(text, old, new, what):
    n = text.count(old)
    assert n == 1, f"{what}: expected 1 match, found {n}"
    return text.replace(old, new)


css = sub1(css, "  background: linear-gradient(160deg, color-mix(in oklab, var(--c) 9%, var(--surface)) 0%, var(--surface) 55%);\n  box-shadow: var(--shadow); }",
           "  background: radial-gradient(120% 85% at 0% 0%, color-mix(in oklab, var(--accent) 18%, transparent), transparent 64%),\n"
           "    radial-gradient(90% 80% at 100% 100%, color-mix(in oklab, var(--ring-b) 13%, transparent), transparent 68%), var(--surface);\n"
           "  box-shadow: var(--shadow); isolation: isolate; }   /* 12-09: theme tint (was the card's own colour) */",
           ".card background")
css = sub1(css, "  background: color-mix(in oklab, var(--surface) 88%, transparent);\n  transition: border-color",
           "  background: linear-gradient(150deg, color-mix(in oklab, var(--accent) 17%, var(--surface)),\n"
           "    color-mix(in oklab, var(--ring-b) 10%, var(--surface)));   /* 12-09: theme tint */\n"
           "  position: relative; isolation: isolate;\n  transition: border-color",
           ".app background")
css += """
/* ---------- rocks in the cards (12-09): asteroids + ringed planets, behind the text, clipped to the card ---------- */
.deco { position: absolute; inset: 0; z-index: -1; overflow: hidden; border-radius: inherit; pointer-events: none; }
.deco svg { position: absolute; right: -5%; top: -12%; width: clamp(90px, 30%, 160px); height: auto; opacity: .7; }   /* top-right: the empty corner */
.app .deco svg { width: 96px; right: -16px; top: -18px; opacity: .62; }
.deco .crack { fill: none; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
.deco .glow { filter: drop-shadow(0 0 2px var(--g)) drop-shadow(0 0 5px var(--g)); }
.deco .ring { fill: none; stroke-width: 2.4; }
@media (prefers-color-scheme: light) {
  .deco svg { opacity: .5; }
  .app .deco svg { opacity: .42; }
  .deco .glow { filter: drop-shadow(0 0 1.5px var(--g)); }
}
@media (max-width: 640px) { .deco svg { width: clamp(70px, 30%, 120px); } }
"""

MOD = r"""
  /* ---------- rocks in the cards (12-09, Jason: "asteroids and rings ... in the cards") ----------
     One decorative SVG per card / app tile, seeded by its title (same rock every load, every theme). Asteroids glow
     through cracks in cyan, magenta, lime or amber (spec 11-28); ringed planets take the theme's own colours. */
  const rocks = (() => {
    const NS = "http://www.w3.org/2000/svg", NEON = ["#3ff0ff", "#ff4fd8", "#b6ff3b", "#ffb52e"];
    let uid = 0;
    const mk = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };
    function rng(seed) { let s = seed || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
    function seedOf(t) { let h = 2166136261; for (const ch of String(t)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0; return h; }
    function grad(id, stops) {   // radial gradient whose colours come from the theme (CSSOM, so CSP-safe)
      const g = mk("radialGradient", { id, cx: "35%", cy: "30%", r: "75%" });
      for (const [off, col] of stops) { const s = mk("stop", { offset: off }); s.style.stopColor = col; g.append(s); }
      return g;
    }
    function asteroid(r) {
      const id = "rk" + (++uid), svg = mk("svg", { viewBox: "0 0 100 100", "aria-hidden": "true", focusable: "false" });
      const defs = mk("defs", {}); defs.append(grad(id, [["0%", "color-mix(in oklab, var(--ink-2) 75%, var(--surface-2))"],
        ["55%", "color-mix(in oklab, var(--ink-3) 45%, var(--surface-2))"], ["100%", "color-mix(in oklab, var(--bg) 70%, var(--surface-2))"]]));
      svg.append(defs);
      const n = 11 + Math.floor(r() * 3), pts = [];
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2 + r() * .25, rad = 31 + r() * 13;
        pts.push([50 + Math.cos(a) * rad, 50 + Math.sin(a) * rad * (.82 + r() * .12)]);
      }
      let d = "";   // quadratic curves through edge midpoints: rough, not spiky
      pts.forEach((p, i) => { const q = pts[(i + 1) % n], m = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
        d += (i ? ` Q${p[0].toFixed(1)},${p[1].toFixed(1)} ` : `M${m[0].toFixed(1)},${m[1].toFixed(1)} `) + `${m[0].toFixed(1)},${m[1].toFixed(1)}`; });
      const body = mk("path", { d: d + " Z" }); body.style.fill = `url(#${id})`;
      body.style.stroke = "color-mix(in oklab, var(--line) 70%, var(--ink-3))"; body.style.strokeWidth = "1";
      svg.append(body);
      for (let k = 0, c = 2 + Math.floor(r() * 2); k < c; k++) {   // craters: a dark bowl with a lit lower rim
        const cx = 34 + r() * 32, cy = 34 + r() * 30, rr = 3 + r() * 5;
        const bowl = mk("ellipse", { cx, cy, rx: rr, ry: rr * .8 }); bowl.style.fill = "color-mix(in oklab, var(--bg) 55%, transparent)";
        const rim = mk("path", { d: `M${cx - rr},${cy} A${rr},${rr * .8} 0 0 0 ${cx + rr},${cy}`, fill: "none" });
        rim.style.stroke = "color-mix(in oklab, var(--ink-3) 45%, transparent)"; rim.style.strokeWidth = ".8";
        svg.append(bowl, rim);
      }
      const col = NEON[Math.floor(r() * NEON.length)];
      for (let k = 0, c = 1 + Math.floor(r() * 2); k < c; k++) {   // glowing cracks: a short random walk, kept inside the rock (x <= ~75)
        let x = 30 + r() * 10, y = 38 + r() * 24, p = `M${x.toFixed(1)},${y.toFixed(1)}`;
        for (let s = 0; s < 5; s++) { x += 3 + r() * 4; y += (r() - .5) * 9; p += ` L${x.toFixed(1)},${y.toFixed(1)}`; }
        const cr = mk("path", { d: p, class: "crack glow" }); cr.style.stroke = col; cr.style.setProperty("--g", col);
        svg.append(cr);
      }
      return svg;
    }
    function planet(r) {
      const id = "pl" + (++uid), svg = mk("svg", { viewBox: "0 0 100 100", "aria-hidden": "true", focusable: "false" });
      const defs = mk("defs", {}); defs.append(grad(id, [["0%", "color-mix(in oklab, var(--accent) 75%, var(--ink))"],
        ["55%", "color-mix(in oklab, var(--accent) 45%, var(--surface-2))"], ["100%", "var(--bg)"]]));
      svg.append(defs);
      const tilt = -14 - r() * 16, g = mk("g", { transform: `rotate(${tilt.toFixed(1)} 50 50)` });
      const back = mk("path", { d: "M5,50 A45,12 0 0 1 95,50", class: "ring" });
      const front = mk("path", { d: "M5,50 A45,12 0 0 0 95,50", class: "ring" });
      const RING = ["--ring-a", "--flare", "--ring-b"][Math.floor(r() * 3)];   // design review 12-09: planets were all one ring colour
      for (const x of [back, front]) x.style.stroke = `color-mix(in oklab, var(${RING}) 80%, transparent)`;
      back.style.opacity = ".55";
      const ball = mk("circle", { cx: 50, cy: 50, r: 18 + r() * 11 }); ball.style.fill = `url(#${id})`;
      const band = mk("ellipse", { cx: 50, cy: 46, rx: 22, ry: 3 }); band.style.fill = "color-mix(in oklab, var(--ring-b) 35%, transparent)";
      g.append(back, ball, band, front); svg.append(g);
      return svg;
    }
    function add(node, title, rock) {   // 12-09 later, Jason: "not liking the asteroids in the cards themselves":
      if (!node || node.querySelector(":scope > .deco")) return;   // the box stays (it carries the faded AI art), no rock
      const box = document.createElement("span");
      box.className = "deco"; box.setAttribute("aria-hidden", "true");
      if (rock) { const r = rng(seedOf(title || "card")); box.append(r() < .7 ? asteroid(r) : planet(r)); }
      node.prepend(box);
    }
    return {
      all() {
        for (const a of document.querySelectorAll(".apps .app")) add(a, (a.querySelector("b") || a).textContent, false);
      },
    };
  })();
"""
js = sub1(js, "  async function load() {", MOD.lstrip("\n") + "\n  async function load() {", "load()")
js = sub1(js, "    starfield.lines();\n", "    starfield.lines();\n    rocks.all();   // 12-09: asteroids + planets in the cards\n", "render hook")
css_p.write_text(css, encoding="utf-8", newline="\n")
js_p.write_text(js, encoding="utf-8", newline="\n")
print("deco patched")
