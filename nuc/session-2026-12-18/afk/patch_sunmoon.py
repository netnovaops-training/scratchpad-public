"""AFK 12-18 (Jason: "the moon will need to be fixed over the sky and sun ... behind clouds ... clouds as a slow overlay
on sunset or sunrise ... lens flare that move very slow ... the moon and sun growing and shrinking over the horizon
with its phase").

On a scene with a sky strip:
- sun and moon are drawn by the band painter right after the sky colour, so the clouds and the branches pass in front;
  both grow up to 1.5x near the horizon and shrink as they climb; low sun deep orange, low moon a warm glow; the
  moon keeps its real phase; below the horizon they sink behind the treeline.
- the shader's sun flare (rays, low-sun streak, lens ghosts) and moon halo are re-aimed at the same place (photo-space
  y may be above the photo), so the flare lines up with the drawn sun; the shader's own sky moon stays off.
- at sunrise / sunset the clouds are lit warm from the sun's side (radial glow), fading as the sun climbs or sets.
Applies on top of patch_moon.py. Run in the folder holding living/living-sky.js.
"""
import sys
P = "living/living-sky.js"
s = open(P, encoding="utf-8").read()
MOON_OLD_START = "  // Moon on the strip:"
MOON_OLD_END = "  function drawBand(L, T) {"
i, j = s.index(MOON_OLD_START), s.index(MOON_OLD_END)
NEW_FN = '''  // 12-18 sun and moon on the strip: altitude 0 = the treeline (low in the open sky), ~55 deg = near the top, below 0
  // they sink behind the trees; same x as their light on the water; bigger near the horizon (up to 1.5x).
  const EXR = () => sc.h * (+sc.sky_extend || 0), ROWS = () => EXR() + (sc.sky_photo_rows || 0);
  const bandF = alt => .8 - .7 * Math.max(-.15, Math.min(1, alt / .95));        // 0..1 of the strip + photo sky rows
  const photoY = alt => (bandF(alt) * ROWS() - EXR()) / sc.h;                  // the same place in photo units (shader)
  const grow = alt => 1 + .5 * (1 - Math.min(1, Math.max(0, alt) / .35));
  const lowK = alt => 1 - Math.min(1, Math.max(0, alt) / .3);
  function drawSun(c, L, w, H) {
    const a = Math.min(1, L.SB[2] * 1.4); if (a < .02) return;
    const alt = L.s.alt, cx = L.SB[0] * w, cy = H * bandF(alt), r = .028 * sc.h / ROWS() * H * grow(alt), lo = lowK(alt);
    const col = [255, Math.round(236 - 96 * lo), Math.round(200 - 140 * lo)];
    c.save(); c.globalCompositeOperation = "lighter";
    const g = c.createRadialGradient(cx, cy, r * .6, cx, cy, r * 8);
    g.addColorStop(0, `rgba(${col},${(.55 * a).toFixed(3)})`); g.addColorStop(.35, `rgba(${col},${(.16 * a).toFixed(3)})`); g.addColorStop(1, `rgba(${col},0)`);
    c.fillStyle = g; c.fillRect(cx - r * 8, cy - r * 8, r * 16, r * 16);
    c.globalCompositeOperation = "source-over"; c.globalAlpha = a;
    const d = c.createRadialGradient(cx, cy, 0, cx, cy, r); d.addColorStop(0, "rgba(255,252,240,1)"); d.addColorStop(.7, `rgba(${col},1)`); d.addColorStop(1, `rgba(${col},0)`);
    c.fillStyle = d; c.beginPath(); c.arc(cx, cy, r, 0, 7); c.fill(); c.restore();
  }
  function drawMoon(c, L, w, H) {
    const a = L.MSV * (1 - sky.rain * .8) * (1 - L.STORM * .9);
    if (a < .02 || !ok(moonImg)) return;
    const alt = L.m.alt, r = .045 * sc.h / ROWS() * H * grow(alt), cx = L.MS[0] * w, cy = H * bandF(alt), lo = lowK(alt);
    const f = Math.max(.02, L.ph.f), s = L.ph.waxing ? 1 : -1, k = r * (1 - 2 * f);
    c.save();
    if (lo > .05) { const g = c.createRadialGradient(cx, cy, r, cx, cy, r * 4); g.addColorStop(0, `rgba(255,190,130,${(.25 * lo * a * f).toFixed(3)})`); g.addColorStop(1, "rgba(255,190,130,0)");
      c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.fillRect(cx - r * 4, cy - r * 4, r * 8, r * 8); c.globalCompositeOperation = "source-over"; }
    c.globalAlpha = a * .06; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r);   // earthshine
    c.beginPath(); c.arc(cx, cy, r, -Math.PI / 2, Math.PI / 2, s < 0);
    if (s * k >= 0) c.ellipse(cx, cy, Math.abs(k), r, 0, Math.PI / 2, -Math.PI / 2, true);
    else c.ellipse(cx, cy, Math.abs(k), r, 0, Math.PI / 2, 3 * Math.PI / 2, false);
    c.closePath(); c.clip(); c.globalAlpha = a; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r); c.restore();
  }
'''
s = s[:i] + NEW_FN + s[j:]
PAIRS = [
    ("    drawMoon(v, L, w, H);   // 12-18 behind the branches, in the strip (was cut in half at the photo's top edge)\n", ""),
    ("    // (2) clouds: true shape", "    drawSun(v, L, w, H); drawMoon(v, L, w, H);   // 12-18 behind the clouds and the branches\n    // (2) clouds: true shape"),
    ("      if (L.NIGHT > .02) { c.globalCompositeOperation = \"source-atop\";",
     "      const gold = lowK(L.s.alt) * Math.min(1, Math.max(0, (L.s.alt + .1) / .1)) * (1 - L.STORM) * .55;   // 12-18 sunrise / sunset: lit from the sun's side\n"
     "      if (gold > .02) { const sx = L.SB[0] * w, sy = H * bandF(L.s.alt), rg = c.createRadialGradient(sx, sy, 0, sx, sy, w * .9);\n"
     "        rg.addColorStop(0, `rgba(255,150,80,${gold.toFixed(3)})`); rg.addColorStop(.5, `rgba(250,120,110,${(gold * .5).toFixed(3)})`); rg.addColorStop(1, `rgba(200,110,140,${(gold * .2).toFixed(3)})`);\n"
     "        c.globalCompositeOperation = \"source-atop\"; c.fillStyle = rg; c.fillRect(0, 0, w, H); }\n"
     "      if (L.NIGHT > .02) { c.globalCompositeOperation = \"source-atop\";"),
    ("gl.uniform4fv(U.MS, L.MS); gl.uniform4fv(U.SB, L.SB);",
     "gl.uniform4fv(U.MS, band ? [L.MS[0], photoY(L.m.alt), L.MS[2], L.MS[3]] : L.MS); gl.uniform4fv(U.SB, band ? [L.SB[0], photoY(L.s.alt), L.SB[2], L.SB[3]] : L.SB);   // 12-18 flare + halo aimed at the strip's sun / moon"),
]
for old, new in PAIRS:
    if s.count(old) != 1:
        sys.exit(f"pattern count {s.count(old)}: {old[:50]}")
    s = s.replace(old, new)
open(P, "w", encoding="utf-8").write(s)
print("ok")
