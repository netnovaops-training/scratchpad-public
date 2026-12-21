r"""wire_float.py - /home: cards drift slightly up and down + a "Motion off" button (2026-12-09).

Jason (after part 1/7 went live): "Can the cards move slightly up and down with a motion off button".
- Each card drifts about 4 px up and down, slowly and out of step with the others. The timing is the same hash as
  the star breath; the vars now sit on the <li>, so the card and its star share them.
- Animation runs only while the apps section is on screen (data-awake). It moves only the <li> transform, so the
  card's own :active press and hover still work.
- "Motion off" button next to "Your apps": it stops the drift, the star breath and the eclipse. It is saved in
  localStorage ("home-motion" = "off"), sets <html class="still">, and starfield.still() reads it. The system
  reduced-motion setting still wins: the drift is off there anyway, and the button then says "Motion off (system)".
Usage: python wire_float.py <dir with home.js, home.css, index.html>  (needs wire_stars.py first; re-run = no-op)
"""
import shutil
import sys
import time
from pathlib import Path

D = Path(sys.argv[1])
JS, CSS, IX = D / "home.js", D / "home.css", D / "index.html"
STAMP = time.strftime("%Y%m%d-%H%M")


def sub(src, old, new, label):
    assert src.count(old) == 1, f"{label}: anchor found {src.count(old)} times"
    return src.replace(old, new)


js = JS.read_text(encoding="utf-8")
if "home-motion" in js:
    sys.exit("already wired")
js = sub(js, 'a.style.setProperty("--bd", (5 + (h % 40) / 10).toFixed(1) + "s"); a.style.setProperty("--bp", "-" + ((h >> 8) % 70) / 10 + "s"); }',
         'li.style.setProperty("--bd", (5 + (h % 40) / 10).toFixed(1) + "s"); li.style.setProperty("--bp", "-" + ((h >> 8) % 70) / 10 + "s"); }',
         "vars on li")
js = sub(js, '    const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;\n',
         '    const sysStill = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;\n'
         '    // 12-09 Jason: "a motion off button" -> localStorage home-motion=off, <html class="still">\n'
         '    const userStill = () => { try { return localStorage.getItem("home-motion") === "off"; } catch (er) { return false; } };\n'
         '    const still = () => sysStill() || userStill();\n'
         '    function motionBtn() {\n'
         '      const b = $("motion-btn"); if (!b) return;\n'
         '      const off = still(); document.documentElement.classList.toggle("still", userStill());\n'
         '      b.setAttribute("aria-pressed", String(off)); b.disabled = sysStill();\n'
         '      b.textContent = sysStill() ? "Motion off (system)" : off ? "Motion on" : "Motion off";\n'
         '    }\n'
         '    document.addEventListener("click", (e) => { if (!e.target.closest || !e.target.closest("#motion-btn") || sysStill()) return;\n'
         '      try { localStorage.setItem("home-motion", userStill() ? "on" : "off"); } catch (er) { /* private mode */ } motionBtn(); });\n'
         '    motionBtn();\n', "still()")
JS_OK = js

css = CSS.read_text(encoding="utf-8")
css = sub(css, '  [data-awake="1"] .app .glyph::before { animation: starbreathe var(--bd, 6s) ease-in-out var(--bp, 0s) infinite; }\n',
          '  [data-awake="1"] .app .glyph::before { animation: starbreathe var(--bd, 6s) ease-in-out var(--bp, 0s) infinite; }\n'
          '  [data-awake="1"] .apps > li { animation: starfloat calc(var(--bd, 6s) * 1.3) ease-in-out var(--bp, 0s) infinite; }\n'
          '  html.still .app .glyph::before, html.still .apps > li { animation: none !important; }\n', "float anim")
css += r'''
/* 12-09: cards drift a few px (home.js "Motion off" button = html.still stops it) */
@keyframes starfloat { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-4px); } }
.sec-h .motion { margin-left: auto; align-self: center; font: inherit; font-size: .875rem; color: var(--ink-2); cursor: pointer;
  padding: .45rem .85rem; min-height: 44px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); }
.sec-h .motion:hover:not(:disabled) { color: var(--ink); border-color: color-mix(in oklab, var(--accent) 50%, var(--line)); }
.sec-h .motion:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.sec-h .motion:disabled { cursor: default; opacity: .7; }
'''

ix = IX.read_text(encoding="utf-8")
ix = sub(ix, '<div class="sec-h"><h2 id="h-apps">Your apps</h2><p id="apps-sum"></p></div>',
         '<div class="sec-h"><h2 id="h-apps">Your apps</h2><p id="apps-sum"></p>'
         '<button type="button" class="motion" id="motion-btn" aria-pressed="false">Motion off</button></div>', "button")

for f in (JS, CSS, IX):
    shutil.copy2(f, f.with_name(f.name + f".bak-float-{STAMP}"))
JS.write_text(JS_OK, encoding="utf-8", newline="\n")
CSS.write_text(css, encoding="utf-8", newline="\n")
IX.write_text(ix, encoding="utf-8", newline="\n")
print("float wired")
