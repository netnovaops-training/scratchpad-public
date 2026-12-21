"""12-19 Jason: play real eclipse pictures instead of drawing them. Patches living-sky.js (run in an engine dir):
lunar eclipse = NASA SVS 5472 frames (eclipse-lunar-strip.webp, 8x4 cells, cross-faded by eclipse progress);
solar totality = NASA/Carla Thomas 2017 corona (eclipse-solar-corona.webp, disc radius = 1/8 of the picture).
Both load only once an eclipse starts; until they arrive the drawn version stays (fallback).
Usage: python3 patch_eclipse_frames.py <living-sky.js>"""
import sys

p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "eclipse-lunar-strip" in s:
    sys.exit("already patched")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep("  let dimWas = 0;\n",
    "  // 12-19 real eclipse pictures (NASA, public domain), fetched on the first eclipse frame only\n"
    "  const EIMG = {};\n"
    "  function eAsset(n) { const v = EIMG[n]; if (v === undefined) { EIMG[n] = null; load(LV.engine + n).then(i => { EIMG[n] = i || false; }); return null; } return v && ok(v) ? v : null; }\n"
    "  let dimWas = 0;\n")

# solar: the photographed corona replaces the drawn gradient once it has loaded
rep("      if (se.k > .85) { const ck = (se.k - .85) / .15, cg = c.createRadialGradient(cx, cy, r, cx, cy, r * 3.4);   // corona at totality\n",
    "      const co = se.k > .6 ? eAsset(\"eclipse-solar-corona.webp\") : null;\n"
    "      if (co && se.k > .85) { const ck = (se.k - .85) / .15, W = r * 1.02 * 8;   // NASA 2017 corona photo; its moon disc is 1/8 of the picture\n"
    "        c.globalAlpha = ck; c.drawImage(co, ox - W / 2, cy - W / 2, W, W); }\n"
    "      else if (se.k > .85) { const ck = (se.k - .85) / .15, cg = c.createRadialGradient(cx, cy, r, cx, cy, r * 3.4);   // drawn corona (fallback)\n")

# lunar: frames of the real eclipse; in = frames 0-13, out = 18-31 (11-20 are totality)
rep("    if (lk > .01) { const R = r * 2.6, ux = cx + (1 - lk) * (R + r) * le.dir, deep = .55 + .4 * lk;   // 12-19 lunar eclipse: Earth's shadow turns it copper\n",
    "    const ls = lk > .005 ? eAsset(\"eclipse-lunar-strip.webp\") : null;\n"
    "    if (ls) { const fi = le.dir < 0 ? lk * 13 : 31 - lk * 13, i0 = Math.floor(fi), t = fi - i0, C = ls.width / 8;   // NASA SVS 5472 frames\n"
    "      const cell = (i, al) => { if (al < .004) return; c.globalAlpha = al; c.drawImage(ls, (i % 8) * C, (i >> 3) * C, C, C, cx - r, cy - r, 2 * r, 2 * r); };\n"
    "      c.globalCompositeOperation = \"source-over\"; cell(i0, a); cell(Math.min(31, i0 + 1), a * t); }\n"
    "    else if (lk > .01) { const R = r * 2.6, ux = cx + (1 - lk) * (R + r) * le.dir, deep = .55 + .4 * lk;   // drawn umbra (fallback until the frames load)\n")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
