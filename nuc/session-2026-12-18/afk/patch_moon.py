"""AFK 12-18: the moon is cut in half along the top of the photo on scenes with a sky strip (ivy-pond).

Found (moon.png crop of the relax preview, 1440x900): the sky moon is drawn by the WebGL layer inside the photo, at
photo rows 2-9 % (ys(alt), made before the strip existed), so it sits right on the photo's top edge and everything
above that edge (the strip) has no moon. Fix: on a strip scene the band painter draws the moon in the strip + photo
sky rows (behind the branches, dimmed by cloud and storm, real phase), and the shader's own sky moon is switched off
(MSV 0) so there is never a second one. The moon's light on the water (MOON, MOONL) is untouched.
Run in the folder holding living/living-sky.js.
"""
import sys
P = "living/living-sky.js"
s = open(P, encoding="utf-8").read()
PAIRS = [
    ("let skyCol = [.7, .75, .8], ready = false, hasGx = false, gxImg = null;",
     "let skyCol = [.7, .75, .8], ready = false, hasGx = false, gxImg = null, moonImg = null;"),
    ("    gxImg = gx;\n", "    gxImg = gx; moonImg = mo;\n"),
    ("gl.uniform1f(U.MSV, L.MSV);", "gl.uniform1f(U.MSV, band ? 0 : L.MSV);"),   # strip scenes: drawBand draws the moon
    ("    const mt = stage._meteor;",
     "    drawMoon(v, L, w, H);   // 12-18 behind the branches, in the strip (was cut in half at the photo's top edge)\n"
     "    const mt = stage._meteor;"),
    ("  function drawBand(L, T) {",
     "  // Moon on the strip: altitude 0 = the treeline (low in the open sky), ~55 deg = near the top; same x as the\n"
     "  // water reflection (x(az)); size as the shader's (.045 of the photo height); lit side by the real phase.\n"
     "  function drawMoon(c, L, w, H) {\n"
     "    const a = L.MSV * Math.max(0, 1 - sky.cloud * 1.2) * (1 - sky.rain * .8) * (1 - L.STORM * .9);\n"
     "    if (a < .02 || !ok(moonImg)) return;\n"
     "    const rows = sc.h * (+sc.sky_extend || 0) + (sc.sky_photo_rows || 0), r = .045 * sc.h / rows * H;\n"
     "    const cx = L.MS[0] * w, cy = H * (.8 - .7 * Math.min(1, Math.max(0, L.m.alt) / .95));\n"
     "    const f = Math.max(.02, L.ph.f), s = L.ph.waxing ? 1 : -1, k = r * (1 - 2 * f);\n"
     "    c.save(); c.globalAlpha = a * .06; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r);   // earthshine\n"
     "    c.beginPath(); c.arc(cx, cy, r, -Math.PI / 2, Math.PI / 2, s < 0);\n"
     "    if (s * k >= 0) c.ellipse(cx, cy, Math.abs(k), r, 0, Math.PI / 2, -Math.PI / 2, true);\n"
     "    else c.ellipse(cx, cy, Math.abs(k), r, 0, Math.PI / 2, 3 * Math.PI / 2, false);\n"
     "    c.closePath(); c.clip(); c.globalAlpha = a; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r); c.restore();\n"
     "  }\n"
     "  function drawBand(L, T) {"),
]
for old, new in PAIRS:
    if s.count(old) != 1:
        sys.exit(f"pattern count {s.count(old)}: {old[:50]}")
    s = s.replace(old, new)
open(P, "w", encoding="utf-8").write(s)
print("ok")
