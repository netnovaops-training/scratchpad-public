"""patch_storm.py - 12-18 Jason: "light the milky way", "make sure the clouds also look good with a few sets that can
flash with lighting especially in the summer". One authored moment (impeccable animate): lightning lights the storm
clouds from inside, around where it strikes. Supporting: summer thunderheads, slate storm clouds, cloud-to-cloud
flashes (no bolt), a cached soft glow round the Milky Way.
Usage: python patch_storm.py <living-sky.js> <living-clouds.js>   (edits in place)"""
import sys

skyjs, cl = sys.argv[1:3]

c = open(cl, encoding="utf-8").read()
if "THUNDER" not in c:
    old = "  const STORM = {"
    c = c.replace(old, "  // 12-18 summer storms: towering thunderheads that the lightning lights from inside (living-sky.js)\n"
                  "  const THUNDER = [[\"cumulus-near\", \"near\", 2], [\"cumulus-mid\", \"mid\", 1], [\"stratocumulus\", \"mid\", 1]];\n" + old, 1)
    old = "    for (const [grp, dist, count] of SETS[weather] || SETS.calm) {"
    assert old in c
    c = c.replace(old, "    const summerStorm = weather === \"rain\" && document.body.dataset.season === \"summer\";\n"
                  "    for (const [grp, dist, count] of summerStorm ? THUNDER : SETS[weather] || SETS.calm) {")
    old = '    const k = weather + "/" + (time === "evening" || time === "morning" ? "warm" : "plain");'
    assert old in c
    c = c.replace(old, '    const k = weather + "/" + (time === "evening" || time === "morning" ? "warm" : "plain") + "/" + (document.body.dataset.season === "summer");')
open(cl, "w", encoding="utf-8").write(c)

k = open(skyjs, encoding="utf-8").read()
# lightning: summer storms flash more often; ~45% are cloud-to-cloud (no bolt, softer page flash); remember where
old = "      flashAt = ts; nextBolt = ts + 6000 + Math.random() * 14000;"
assert old in k
k = k.replace(old, "      const summer = body.dataset.season === \"summer\";\n"
              "      flashAt = ts; nextBolt = ts + (summer ? 4000 + Math.random() * 8000 : 6000 + Math.random() * 14000);")
old = "      while (y < .95) { y += .06 + Math.random() * .1; x += (Math.random() - .5) * .06; bolt.push([x, Math.min(1, y)]); }"
assert old in k
k = k.replace(old, old + "\n      LV.flashX = bolt[0][0]; LV.flashK = 1;\n"
              "      if (Math.random() < (summer ? .45 : .3)) { bolt = null; LV.flashX = .1 + Math.random() * .8; LV.flashK = .55; }   // inside the cloud")
old = '    body.style.setProperty("--flash", Math.min(1, LV.flash).toFixed(3));'
assert old in k
k = k.replace(old, '    body.style.setProperty("--flash", Math.min(1, LV.flash * (LV.flashK ?? 1)).toFixed(3));')

# clouds: slate in a storm; keep the shape for the lightning glow
old = "      if (L.NIGHT > .02) { c.globalCompositeOperation = \"source-atop\";"
assert old in k
k = k.replace(old, "      const slate = Math.min(.62, L.STORM * .55 + sky.rain * .2);   // storm clouds are slate, not fair-weather white\n"
              "      if (slate > .02) { c.globalCompositeOperation = \"source-atop\"; c.fillStyle = `rgba(58,64,80,${slate.toFixed(3)})`; c.fillRect(0, 0, w, H); }\n" + old)
old = "    if (LV.clouds) v.drawImage(masked(E[1], w, H, c => {"
assert old in k
k = k.replace(old, "    const cloudShape = LV.clouds ? E[1] : null;\n" + old)

# Milky Way: cached soft glow + sharp band, brighter
old = "        if (gal > .01) { c.globalAlpha = Math.min(1, gal * 1.4); c.drawImage(gxImg, 0, -H * .05, w, H * 1.15); c.globalAlpha = 1; }"
assert old in k
k = k.replace(old, "        if (gal > .01) { c.globalAlpha = Math.min(1, gal * 1.5); c.drawImage(galaxyLit(w, H), 0, 0); c.globalAlpha = 1; }")
old = "  const mixc = (u, v, t) =>"
assert old in k
k = k.replace(old, '''  // 12-18 "light the milky way": the band drawn once per size with a soft glow under it (blurred copy, screen),
  // then reused every frame (no per-frame blur cost)
  const GL = off(); let glKey = "";
  function galaxyLit(w, H) {
    const key = w + "x" + H + (gxImg && gxImg.naturalWidth ? "+" : "-");
    if (key !== glKey && gxImg && gxImg.naturalWidth) {
      GL.width = w; GL.height = H; const g = GL.getContext("2d"); g.clearRect(0, 0, w, H);
      g.filter = `blur(${Math.max(4, Math.round(w / 140))}px)`; g.globalAlpha = .9; g.drawImage(gxImg, 0, -H * .05, w, H * 1.15);
      g.filter = "none"; g.globalCompositeOperation = "screen"; g.globalAlpha = 1; g.drawImage(gxImg, 0, -H * .05, w, H * 1.15);
      g.globalCompositeOperation = "source-over"; glKey = key;
    }
    return GL;
  }
''' + old, 1)

# the focal moment: after the tints, the lightning lights the clouds from inside round where it strikes
old = "    v.globalCompositeOperation = \"destination-in\"; v.drawImage(A, 0, 0);"
assert old in k
k = k.replace(old, '''    if (LV.flash > .03 && cloudShape) {
      const F = E[4] || (E[4] = off()); if (F.width !== w || F.height !== H) { F.width = w; F.height = H; }
      const f = F.getContext("2d"); f.globalCompositeOperation = "copy"; f.drawImage(cloudShape, 0, 0);
      const cx = (LV.flashX ?? .5) * w, rg = f.createRadialGradient(cx, H * .7, 0, cx, H * .7, w * .38);
      rg.addColorStop(0, "rgba(235,240,255,1)"); rg.addColorStop(.45, "rgba(190,200,240,.55)"); rg.addColorStop(1, "rgba(160,170,220,0)");
      f.globalCompositeOperation = "source-in"; f.fillStyle = rg; f.fillRect(0, 0, w, H);
      v.globalCompositeOperation = "screen"; v.globalAlpha = Math.min(1, LV.flash * 1.3); v.drawImage(F, 0, 0); v.globalAlpha = 1;
    }
''' + old)
open(skyjs, "w", encoding="utf-8").write(k)
print("ok")
