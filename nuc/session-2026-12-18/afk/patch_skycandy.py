# 12-18 Jason: "rainbows after rain ... partial rainbows that fade", "on a cloudy moonrise ... a halo effect sometimes over
# the moon", "a cloud in front of [the setting sun] ... a nice cloud flare". All in the shared sky painter / lens part,
# so every scene with a sky strip gets them.
# living-sky.js: drawRainbow (opposite the sun, behind clouds and branches, partial: one end fades, lasts ~6 min after
#   the rain eases, needs a low sun that is shining); drawMoon gets a faint 22-degree halo under thin cloud.
# living-lens.js: thin cloud no longer kills the flare: a cloud in front of a low sun turns it into a wider soft burst.
# Usage: patch_skycandy.py <worktree dir>
import sys, os
W = sys.argv[1]
def edit(rel, pairs):
    p = os.path.join(W, rel); s = open(p, encoding="utf-8", newline="").read()
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70]); s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s)

edit("living/living-sky.js", [
 ("    drawSun(v, L, w, H); drawMoon(v, L, w, H);   // 12-18 behind the clouds and the branches\n",
  "    drawSun(v, L, w, H); drawMoon(v, L, w, H); drawRainbow(v, L, w, H, T);   // 12-18 behind the clouds and the branches\n"),
 ("  function drawBand(L, T) {",
  '''  // 12-18 rainbow: after rain (or in light rain) with a low sun shining, a partial bow opposite the sun; one end fades
  // out, it brightens and fades over ~6 min. Drawn on its own canvas, then laid on the sky with "screen".
  const bowC = document.createElement("canvas"); let bowT = -1, bowSide = 1, bowWas = 0;
  function drawRainbow(c, L, w, H, T) {
    const now = performance.now() / 1000, alt = L.s.alt, sunA = Math.min(1, L.SB[2] * 1.6);
    if (sky.rain > .25) bowWas = now;                                       // raining hard: remember when it eased
    const fresh = bowWas > 0 && now - bowWas < 360, light = sky.rain > .03 && sky.rain < .25;
    const want = (fresh || light) && alt > .02 && alt < .7 && sunA > .15 && L.NIGHT < .2 && L.STORM < .4;
    if (want && bowT < 0) { bowT = now; bowSide = Math.random() < .5 ? -1 : 1; }
    if (!want && bowT >= 0 && now - bowT > 8) bowT = -1;
    if (bowT < 0) return;
    const life = now - bowT, k = Math.min(1, life / 25) * Math.min(1, fresh ? (360 - (now - bowWas)) / 90 : 1) * sunA * (1 - alt / .7);
    if (k < .01) return;
    if (bowC.width !== w || bowC.height !== H) { bowC.width = w; bowC.height = H; }
    const b = bowC.getContext("2d"); b.clearRect(0, 0, w, H);
    const cx = w * (.5 - (L.SB[0] - .5) * .6), cy = H * bandF(0) + alt * H * 2.2, R = w * .46, bw = R * .085;
    const cols = ["255,70,60", "255,150,50", "255,230,80", "90,220,110", "70,150,255", "150,90,230"];
    b.globalCompositeOperation = "lighter";
    cols.forEach((col, i) => { b.strokeStyle = `rgba(${col},${(.16 * k).toFixed(3)})`; b.lineWidth = bw / cols.length * 1.6;
      b.beginPath(); b.arc(cx, cy, R - i * bw / cols.length, Math.PI, 2 * Math.PI); b.stroke(); });
    b.globalCompositeOperation = "destination-in";                       // partial: one end fades away, soft top
    const g = b.createLinearGradient(cx - R, 0, cx + R, 0);
    g.addColorStop(bowSide > 0 ? 0 : 1, "rgba(0,0,0,1)"); g.addColorStop(.55, "rgba(0,0,0,.75)"); g.addColorStop(bowSide > 0 ? 1 : 0, "rgba(0,0,0,0)");
    b.fillStyle = g; b.fillRect(0, 0, w, H);
    c.save(); c.globalCompositeOperation = "screen"; c.filter = "blur(" + Math.max(1, bw * .06).toFixed(1) + "px)"; c.drawImage(bowC, 0, 0); c.restore();
    sky.bow = k;   // read by the check scripts
  }
  function drawBand(L, T) {'''),
 ("    c.globalAlpha = a * .06; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r);   // earthshine\n",
  '''    const haze = Math.max(0, Math.min(1, (sky.cloud - .2) / .25)) * Math.max(0, Math.min(1, (.8 - sky.cloud) / .2)) * (1 - sky.rain) * L.NIGHT;
    if (haze > .03) {   // 12-18 22-degree moon halo under thin, high cloud (a pale ring with a faint warm inside edge)
      const R0 = r / grow(alt) * 9, hg = c.createRadialGradient(cx, cy, R0 * .86, cx, cy, R0 * 1.08);
      hg.addColorStop(0, "rgba(230,232,245,0)"); hg.addColorStop(.38, `rgba(255,214,190,${(.05 * haze * a).toFixed(3)})`);
      hg.addColorStop(.55, `rgba(232,236,250,${(.11 * haze * a).toFixed(3)})`); hg.addColorStop(1, "rgba(230,232,245,0)");
      c.globalCompositeOperation = "lighter"; c.fillStyle = hg; c.fillRect(cx - R0 * 1.1, cy - R0 * 1.1, R0 * 2.2, R0 * 2.2); c.globalCompositeOperation = "source-over";
      sky.halo = haze;
    } else sky.halo = 0;
    c.globalAlpha = a * .06; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r);   // earthshine
'''),
])
edit("living/living-lens.js", [
 ("    const vis = p.a * (1 - Math.min(1, (sky.rain || 0) * 2)) * (1 - Math.min(1, (sky.cloud || 0) * 1.2)) * (sky.sunUp == null ? 1 : Math.min(1, sky.sunUp * 2));",
  "    const cl = sky.cloud || 0, thru = cl > .15 && cl < .75 ? Math.sin((cl - .15) / .6 * Math.PI) : 0;   // thin cloud in front: a wider soft burst\n"
  "    const vis = p.a * (1 - Math.min(1, (sky.rain || 0) * 2)) * Math.max(1 - Math.min(1, cl * 1.2), .6 * thru) * (sky.sunUp == null ? 1 : Math.min(1, Math.max(sky.sunUp, .5 * thru) * 2));"),
 ("    const bl = ctx.createRadialGradient(sx, sy, 0, sx, sy, W * .55);",
  "    const bl = ctx.createRadialGradient(sx, sy, 0, sx, sy, W * (.55 + .35 * thru));"),
])
print("ok")
