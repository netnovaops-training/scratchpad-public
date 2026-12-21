"""patch_split.py - 12-18 split sky (Jason: "separate it and color it differently ... draw one piece at a time and
then layer it"). One sky painter draws the open sky for the strip AND the photo's own sky gaps; the outpainted trees /
overhanging branches (sky-trees.webp) are laid over it as their own piece; the 12-17 picture stays untouched.
Usage: python patch_split.py <living.js> <living-sky.js> <living.css>  (edits in place; run on copies, then upload)"""
import sys

js, skyjs, css = sys.argv[1:4]

s = open(js, encoding="utf-8").read()
old = '      pic.style.height = (100 / (1 + ex)).toFixed(3) + "%";'
assert old in s
s = s.replace(old, '''      if (sc.sky_mask && sc.sky_photo_rows) {   // 12-18 split sky: the same sky painter also covers the photo's own sky rows
        const sp = document.createElement("canvas"); sp.className = "skyp"; sp.setAttribute("aria-hidden", "true");
        pic.querySelector(".glb").after(sp); sp.style.height = (100 * sc.sky_photo_rows / sc.h).toFixed(3) + "%";
      }
''' + old, 1)
open(js, "w", encoding="utf-8").write(s)

c = open(css, encoding="utf-8").read()
if ".skyp" not in c:
    c = c.replace(".stage > .skyx { bottom: auto }", ".stage > .skyx { bottom: auto }\n.stage .skyp { bottom: auto; pointer-events: none }   /* 12-18 split sky: photo sky rows, under the tints */")
open(css, "w", encoding="utf-8").write(c)

k = open(skyjs, encoding="utf-8").read()
a = k.index("  const bandImg = n =>"); b = k.index("  function draw(T, L) {")
NEW = r'''  const bandImg = n => { if (!n) return null; const i = new Image(); i.src = n; return i; };
  // 12-18 split sky: pieces, one at a time - (1) sky colour, (2) clouds, (3) Milky Way + stars, all kept to the open
  // sky (sky_mask), (4) the trees / overhanging branches (sky_trees) laid on top. One virtual canvas spans the strip
  // and the photo's sky rows, so both match; the strip half goes to .skyx (+ the page tints), the photo half to .skyp
  // (under the page tints, like the photo).
  const skyp = stage.querySelector(".skyp"), px = skyp && skyp.getContext("2d");
  const tS = bandImg(sc.sky_trees), tW = bandImg(sc.sky_trees_winter) || tS, sMask = bandImg(sc.sky_mask);
  const ok = i => i && i.complete && i.naturalWidth;
  const PR = (sc.sky_photo_rows || 0) / (sc.h * (+sc.sky_extend || 1));
  const off = () => document.createElement("canvas"), E = [off(), off(), off()];
  function masked(c, w, h, fn) {                         // draw fn() into an offscreen canvas, keep only the open sky
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    const x = c.getContext("2d"); x.globalCompositeOperation = "source-over"; x.globalAlpha = 1; x.clearRect(0, 0, w, h); fn(x);
    if (ok(sMask)) { x.globalCompositeOperation = "destination-in"; x.drawImage(sMask, 0, 0, w, h); }
    x.globalCompositeOperation = "source-over"; return c;
  }
  const mixc = (u, v, t) => u.map((x, i) => x + (v[i] - x) * t);
  function drawBand(L, T) {
    const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1) * .75, w = Math.max(2, Math.round(band.clientWidth * k)), bh = Math.max(2, Math.round(band.clientHeight * k));
    if (band.width !== w || band.height !== bh) { band.width = w; band.height = bh; }
    const ph = px ? Math.max(1, Math.round(bh * PR)) : 0, H = bh + ph;
    const V = E[2]; if (V.width !== w || V.height !== H) { V.width = w; V.height = H; }
    const v = V.getContext("2d"); v.globalCompositeOperation = "source-over"; v.globalAlpha = 1; v.clearRect(0, 0, w, H);
    const snowy = sc.winter && (still.currentSrc || still.src || "").includes(sc.winter.split("/").pop());
    // (1) sky colour: the hour's gradient, greyer under cloud, storm grey
    const gcl = Math.min(1, sky.cloud * .85 + L.STORM * .3), grey = [.62, .65, .7].map(c => c * (1 - L.NIGHT * .9));
    v.drawImage(masked(E[0], w, H, c => {
      const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, rgb(mixc(L.SKYTOP, grey, gcl * .8))); g.addColorStop(1, rgb(mixc(L.SKYHOR, grey, gcl * .6)));
      c.fillStyle = g; c.fillRect(0, 0, w, H);
      if (L.STORM > .02) { c.fillStyle = `rgba(112,118,130,${(L.STORM * .6).toFixed(3)})`; c.fillRect(0, 0, w, H); }
    }), 0, 0);
    // (2) clouds: true shape, larger up here, soft top, hazy toward the treeline
    if (LV.clouds) v.drawImage(masked(E[1], w, H, c => {
      const cv = LV.clouds.canvas, hz = Math.min(1, (sc.horizon || .1) * 1.25), s2 = w / cv.width * 1.7, dw = cv.width * s2, dh = cv.height * hz * s2;
      const top = H * .97 - dh; c.drawImage(cv, 0, 0, cv.width, cv.height * hz, (w - dw) / 2, top, dw, dh);
      const f = c.createLinearGradient(0, 0, 0, H);
      f.addColorStop(0, "rgba(0,0,0,1)"); f.addColorStop(Math.max(.01, Math.min(.5, (top + dh * .18) / H)), "rgba(0,0,0,0)");
      f.addColorStop(.75, "rgba(0,0,0,0)"); f.addColorStop(1, "rgba(0,0,0,.7)");
      c.globalCompositeOperation = "destination-out"; c.fillStyle = f; c.fillRect(0, 0, w, H);
    }), 0, 0);
    // (3) Milky Way + stars on clear nights (before the tints, so strip and photo rows dim alike)
    const clear = Math.max(0, 1 - sky.cloud * 1.4) * (1 - sky.rain) * (1 - L.STORM);
    const gal = hasGx && gxImg ? L.NIGHT * clear * (1 - .5 * L.MOONL) : 0, sa = L.NIGHT * clear;
    if (gal > .01 || sa > .02) {
      v.globalCompositeOperation = "lighter";
      v.drawImage(masked(E[0], w, H, c => {
        if (gal > .01) { c.globalAlpha = Math.min(1, gal * 1.4); c.drawImage(gxImg, 0, -H * .05, w, H * 1.15); c.globalAlpha = 1; }
        for (const [sx, sy, sb, sp] of stars) {
          const tw = .65 + .35 * Math.sin(T * (1 + sb) + sp);
          c.fillStyle = `rgba(235,240,255,${Math.min(1, 1.5 * sa * sb * tw * (1 - sy * .6)).toFixed(3)})`; c.fillRect(sx * w, sy * H * .9, 1.4, 1.4);
        }
      }), 0, 0);
      v.globalCompositeOperation = "source-over";
    }
    // (4) the trees and overhanging branches, their own piece on top
    const tr = snowy ? tW : tS; if (ok(tr)) v.drawImage(tr, 0, 0, w, H);
    // strip: copy + the page tints by hand; photo rows: copy only (the page tints sit above .skyp)
    const x = bx; x.globalCompositeOperation = "copy"; x.drawImage(V, 0, 0, w, bh, 0, 0, w, bh);
    const tm = body.dataset.time, nightA = tm === "night" ? parseFloat(getComputedStyle(body).getPropertyValue("--night")) || .42 : 0;
    x.globalCompositeOperation = "multiply";
    if (tm === "evening") { x.fillStyle = "rgba(255,170,120,.5)"; x.fillRect(0, 0, w, bh); }
    if (nightA) { x.globalAlpha = nightA; x.fillStyle = "#1c2b55"; x.fillRect(0, 0, w, bh); x.globalAlpha = 1; }
    if (L.NIGHT > .3) { x.globalAlpha = .35 * L.NIGHT; x.fillStyle = "#2a3550"; x.fillRect(0, 0, w, bh); x.globalAlpha = 1; }
    if (LV.flash > .03 && bolt) {                       // lightning bolt in the strip (the flash itself is the CSS --flash)
      x.globalCompositeOperation = "screen"; x.strokeStyle = `rgba(245,248,255,${Math.min(1, LV.flash * 1.4).toFixed(3)})`; x.lineWidth = 2.2; x.shadowColor = "rgba(190,200,255,.9)"; x.shadowBlur = 14;
      x.beginPath(); bolt.forEach(([bxp, byp], i) => i ? x.lineTo(bxp * w, byp * bh) : x.moveTo(bxp * w, byp * bh)); x.stroke(); x.shadowBlur = 0;
    }
    x.globalCompositeOperation = "source-over";
    if (px) {
      const pw = Math.max(2, Math.round(skyp.clientWidth * k)), phh = Math.max(1, Math.round(skyp.clientHeight * k));
      if (skyp.width !== pw || skyp.height !== phh) { skyp.width = pw; skyp.height = phh; }
      px.globalCompositeOperation = "copy"; px.drawImage(V, 0, bh, w, ph, 0, 0, pw, phh); px.globalCompositeOperation = "source-over";
    }
  }

'''
k = k[:a] + NEW + k[b:]
open(skyjs, "w", encoding="utf-8").write(k)
print("patched", js, skyjs, css)
