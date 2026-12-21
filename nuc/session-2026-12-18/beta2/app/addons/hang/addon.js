/* addons/hang/addon.js - ivy beta add-on 2 (12-19). Jason: "I want all of these to hang on the foreground images ...
   don't put them all on ... if one tree has one type of fruit or pod, it keeps that kind ... Christmas bulbs can have a
   variety all over everything". Each load: `show` foreground branches (different species) come in from the top edge
   at random slots, maybe mirrored; each hangs ONE kind of item (its species' list in `items`) from its own tip points
   (found by make_carrier.py). Dec 1 - Jan 6 (`xmas`) every tip gets an ornament of any colour instead.
   Branches sway slowly from the top, items swing a little on their own (CSS only, no per-frame script); the time/
   weather tints only cover the photo, so the add-on follows their strength to darken at evening/night/overcast.
   Self-contained: own folder; reads only the engine's sky.sunAt (12-19); uninstall = drop the folder / switch. Reduced motion: still. */
(() => {
  "use strict";
  const me = document.currentScript, HERE = new URL(".", me.src).href, V = (me.src.split("v=")[1] || "");
  const css = document.createElement("link"); css.rel = "stylesheet"; css.href = HERE + "addon.css?v=" + V;   // CSP: no inline <style>
  document.head.append(css);
  const pick = a => a[Math.floor(Math.random() * a.length)];
  const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  function inSeason(x, d = new Date()) {   // "MM-DD" window, may wrap the new year
    if (!x) return false; const k = (d.getMonth() + 1) * 100 + d.getDate(), n = s => +s.slice(0, 2) * 100 + +s.slice(3);
    const f = n(x.from), t = n(x.to); return f <= t ? k >= f && k <= t : k >= f || k <= t;
  }
  function sprite(file, cls) { const im = new Image(); im.decoding = "async"; im.alt = ""; im.className = cls; im.src = HERE + file; return im; }
  function build(stage, fx, cfg) {
    const box = document.createElement("div"); box.className = "addon-hang"; box.setAttribute("aria-hidden", "true");
    const q = new URLSearchParams(location.search), xmas = q.get("xmas") === "1" || (q.get("xmas") !== "0" && inSeason(cfg.xmas));
    const seen = new Set(), chosen = [];
    for (const c of shuffle(cfg.carriers)) { if (seen.has(c.species)) continue; seen.add(c.species); chosen.push(c); if (chosen.length >= cfg.show) break; }
    // 12-19: a branch the picture cut off on its left/right side goes in that top corner of the frame (mirrored to fit
    // the free corner), so the cut never shows; a branch cut only at the top goes along the top middle
    const edges = shuffle(["left", "right"]), placed = [];
    for (const c of chosen) {
      const cut = c.cut || ["top"], side = cut.includes("left") ? "left" : cut.includes("right") ? "right" : null;
      if (side) { const e = edges.shift(); if (!e) continue; placed.push({ c, flip: e !== side, w: cfg.edgeW * (.9 + Math.random() * .25), edge: e }); }
      else placed.push({ c, flip: Math.random() < .5, w: cfg.midW, x: .35 + Math.random() * .3 });
    }
    // 12-19 Jason picked 5 dome hives: about one load in three, one branch carries one hive at one of its tips
    let hiveLeft = (cfg.hives || []).length && (q.get("hive") === "1" || Math.random() < (cfg.hiveChance ?? .35)) ? 1 : 0;   // ?hive=1 forces one
    placed.forEach(({ c, flip, w, edge, x }) => {
      w = Math.min(w, (cfg.maxH ?? .34) * c.ar);   // 12-19 a tall branch hung halfway down the picture: cap its height (stage-width units)
      const b = document.createElement("div"); b.className = "hang-branch"; const st = b.style;
      st.left = (edge === "left" ? w / 2 - .005 : edge === "right" ? 1 - w / 2 + .005 : x) * 100 + "%";
      st.top = "-1%"; st.width = w * 100 + "%";
      st.aspectRatio = String(c.ar); st.setProperty("--t", 7 + Math.random() * 4 + "s"); st.setProperty("--d", -Math.random() * 10 + "s");
      if (edge) st.transformOrigin = edge === "left" ? "0 0" : "100% 0";   // corner branches pivot at their corner
      if (flip) b.classList.add("flip");
      b.append(sprite(c.file, "hang-shade"), sprite(c.file, "hang-wood"));   // 12-19 Jason: "an overlaying shadow effect"
      // one kind per branch: its own species' seeds/pods, or (12-19 Jason: "just random fruit") about half of the plain
      // carrier branches carry one fruit kind instead (all its tips the same fruit); overhang branches keep their own fruit
      const fk = Object.keys(cfg.fruit || {}), fruity = fk.length && c.file.startsWith("carrier-") && Math.random() < (cfg.fruitChance ?? .5);
      const kinds = fruity ? cfg.fruit[pick(fk)] : cfg.items[c.species] || [], one = kinds.length ? pick(kinds) : null;
      const hiveI = hiveLeft ? Math.floor(Math.random() * c.attach.length) : -1; if (hiveI >= 0) hiveLeft = 0;
      // 12-19 Jason "maybe a hanging vine": some branches trail one long vine from a tip (behind the fruit, slower swing)
      const vineI = (cfg.vines || []).length && Math.random() < (cfg.vineChance ?? .4) ? Math.floor(Math.random() * c.attach.length) : -1;
      if (vineI >= 0 && vineI !== hiveI) { const v = pick(cfg.vines), [vx, vy] = c.attach[vineI], im = sprite(v.file, "hang-item vine"), s3 = im.style;
        s3.left = (flip ? 1 - vx : vx) * 100 + "%"; s3.top = vy * 100 + "%"; s3.width = v.w * (.85 + Math.random() * .3) * 100 + "%";
        s3.setProperty("--sw", (v.sw ?? 2) + "deg"); s3.setProperty("--t", 6 + Math.random() * 3 + "s"); s3.setProperty("--d", -Math.random() * 8 + "s"); b.append(im); }
      for (const [i, [ax, ay]] of c.attach.entries()) {
        const it = i === hiveI ? pick(cfg.hives) : xmas ? pick(cfg.xmas.files) : (one && Math.random() < (cfg.fill ?? .6) ? one : null);
        if (!it) continue;
        const im = sprite(it.file, "hang-item"), s2 = im.style;
        s2.left = (flip ? 1 - ax : ax) * 100 + "%"; s2.top = ay * 100 + "%"; s2.width = it.w * (.85 + Math.random() * .3) * 100 + "%";
        s2.setProperty("--sw", (it.sw ?? 4) + "deg"); s2.setProperty("--t", 3 + Math.random() * 2.5 + "s"); s2.setProperty("--d", -Math.random() * 6 + "s");
        b.append(im);
      }
      box.append(b); b._c = c; b._flip = flip; b._edge = edge;
    });
    stage.insertBefore(box, fx);   // over the sky strip (the overhanging oak lives there), under rain/lightning (.fx)
    const T = [...stage.querySelectorAll(".pic > .tint.time, .pic > .tint.weather")];
    const dim = () => { const o = k => { const e = T.find(t => t.classList.contains(k)); return e ? +getComputedStyle(e).opacity || 0 : 0; };
      const d = Math.min(.75, o("t-night") * 1.4 + o("t-evening") * .5 + o("w-overcast") * .3);   // night tint peaks ~.34; 12-19 shot: .7 left the leaves glowing
      box.style.filter = d > .02 ? `brightness(${(1 - d).toFixed(2)}) saturate(${(1 - d * .5).toFixed(2)})` : ""; };
    dim(); setInterval(dim, 4000);
    light(stage, fx, box);
    far(stage, box, cfg);
  }
  // 12-19 Jason: "the new hanging fruits and honey combs in the background". Tiny hazy clusters on the far treeline.
  // The treeline you see is drawn by the engine on its sky-strip canvases (.skyx above the photo, .skyp over the photo's
  // top), not the photo itself, so spots are read from those canvases once drawn: dark-green pixels with canopy on all
  // four sides (never sky, never the lighter grass). Lives in the near box (same night/overcast dimming), under the
  // near branches; rebuilt on resize; none when no canopy is found (bare winter trees).
  function far(stage, box, cfg, tries = 30) {
    const f = cfg.far, cv = [...stage.querySelectorAll(".skyx, .pic > .skyp")]; if (!f || !cv.length) return;
    const S = stage.getBoundingClientRect(), spots = [];
    const leaf = (d, i) => d[i + 3] > 200 && d[i + 1] > d[i] * 1.04 && d[i + 1] >= d[i + 2] && d[i + 1] < 150;
    for (const c of cv) {
      let d; try { d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; } catch (e) { continue; }
      const R = c.getBoundingClientRect(), W = c.width, H = c.height, k = Math.max(2, Math.round(W / 240)), y0 = c.classList.contains("skyx") ? Math.round(H * .35) : 0;
      for (let y = Math.max(y0, 3 * k); y < (c.classList.contains("skyp") ? H * .7 : H - k); y += 3) for (let x = k; x < W - k; x += 3) {
        const at = (u, v) => leaf(d, (v * W + u) * 4);
        if (at(x, y) && at(x - k, y) && at(x + k, y) && at(x, y - k) && at(x, y + k) && at(x, y - 3 * k) && at(x, y + 3 * k) && at(x - 3 * k, y) && at(x + 3 * k, y))   // deep inside a crown (not a bush top or an edge)
          spots.push([(R.left - S.left + x / W * R.width) / S.width, (R.top - S.top + y / H * R.height) / S.height, R.width / S.width]);
      }
    }
    if (spots.length < 20) { if (tries > 0) setTimeout(() => far(stage, box, cfg, tries - 1), 500); return; }   // engine not drawn yet
    const old = box.querySelector(":scope > .hang-far"); if (old) old.remove();
    const fb = document.createElement("div"); fb.className = "hang-far";
    const fk = shuffle(Object.keys(cfg.fruit || {})).slice(0, f.kinds || 2), pool = shuffle(spots), got = [];
    const n = f.n[0] + Math.floor(Math.random() * (f.n[1] - f.n[0] + 1)), gap = .03;
    const next = () => { while (pool.length) { const p = pool.pop(); if (got.every(q => Math.hypot(q[0] - p[0], (q[1] - p[1]) * S.height / S.width) > gap)) { got.push(p); return p; } } return null; };
    const put = (it, p, w) => { if (!p) return; const im = sprite(it.file, "hang-item"), s = im.style;
      s.left = p[0] * 100 + "%"; s.top = p[1] * 100 + "%"; s.width = w * (.8 + Math.random() * .4) * 100 + "%";
      s.setProperty("--sw", "2deg"); s.setProperty("--t", 4 + Math.random() * 3 + "s"); s.setProperty("--d", -Math.random() * 7 + "s"); fb.append(im); };
    if (fk.length) for (let i = 0; i < n; i++) put(pick(cfg.fruit[pick(fk)]), next(), f.w);
    if ((cfg.hives || []).length && (new URLSearchParams(location.search).get("hive") === "1" || Math.random() < (f.hiveChance ?? .5))) put(pick(cfg.hives), next(), f.hiveW);
    box.prepend(fb);
    if (!box._farR) { box._farR = 1; let t; addEventListener("resize", () => { clearTimeout(t); t = setTimeout(() => far(stage, box, cfg), 800); }); }
  }
  // 12-19 Jason: "the views that are over any sunlight help block out sunlight, but don't block out lens flare ... an
  // overlaying effect when the light comes over it and the breeze changes the lighting effect". The engine paints the
  // sun (+ its streak) under the branches, so leaves already hide it; this puts the lens streak back on top in
  // proportion to how much leaf covers the sun right now (sampled from the sprite's alpha at its current sway angle,
  // so it flickers as the branch moves), rim-lights branches near the sun, and sets the shade strength by daylight.
  // Needs the engine's read-only sky.sunAt (sun on the .skyx strip); without it only the shade runs. ~12 checks/s.
  function light(stage, fx, box) {
    const fl = document.createElement("canvas"); fl.className = "hang-flare"; fl.setAttribute("aria-hidden", "true");
    stage.insertBefore(fl, fx); const g = fl.getContext("2d"), band = stage.querySelector(":scope > .skyx");
    const masks = new Map();   // file -> small alpha array
    const mask = c => { if (masks.has(c.file)) return masks.get(c.file); masks.set(c.file, null);
      const im = new Image(); im.onload = () => { const w = 160, h = Math.max(1, Math.round(w / c.ar)), cv = document.createElement("canvas");
        cv.width = w; cv.height = h; const x = cv.getContext("2d", { willReadFrequently: true }); x.drawImage(im, 0, 0, w, h);
        const d = x.getImageData(0, 0, w, h).data, A = new Uint8Array(w * h); for (let i = 0; i < A.length; i++) A[i] = d[i * 4 + 3];
        masks.set(c.file, { w, h, A }); }; im.src = HERE + c.file; return null; };
    let last = 0, cov = 0, prevKey = "";
    function tick(ts) {
      requestAnimationFrame(tick); if (document.hidden || ts - last < 80) return; last = ts;
      const sun = window.gardenSky && window.gardenSky.sunAt, sr = stage.getBoundingClientRect();
      if (fl.width !== Math.round(sr.width) || fl.height !== Math.round(sr.height)) { fl.width = Math.round(sr.width); fl.height = Math.round(sr.height); }
      g.clearRect(0, 0, fl.width, fl.height);
      box.style.setProperty("--shade", sun ? (.05 + .1 * sun[2]).toFixed(2) : ".04");   // 12-19 shot: .12-.32 read as a dark smudge on open sky
      if (!sun || !band) { if (prevKey) { box.querySelectorAll(".hang-branch").forEach(b => b.style.filter = ""); prevKey = ""; } cov *= .8; return; }
      const brr = band.getBoundingClientRect(), sx = brr.left - sr.left + sun[0] * brr.width, sy = brr.top - sr.top + sun[1] * brr.height;
      let c2 = 0, key = "";
      for (const b of box.querySelectorAll(".hang-branch")) {
        const W = b.offsetWidth, H = b.offsetHeight, L0 = b.offsetLeft - W / 2, T0 = b.offsetTop;
        const ox = L0 + (b._edge === "left" ? 0 : b._edge === "right" ? W : W / 2), oy = T0;
        const r = -(parseFloat(getComputedStyle(b).rotate) || 0) * Math.PI / 180, dx = sx - ox, dy = sy - oy;
        const px = ox + dx * Math.cos(r) - dy * Math.sin(r), py = oy + dx * Math.sin(r) + dy * Math.cos(r);
        let u = (px - L0) / W; const v = (py - T0) / H; if (b._flip) u = 1 - u;
        const m = mask(b._c);
        if (m && u > -.05 && u < 1.05 && v > -.05 && v < 1.05) {   // average alpha over the sun disc (~1.2% of the width)
          let s = 0, n = 0; const rr = Math.max(1, Math.round(.012 * sr.width / W * m.w));
          for (let j = -rr; j <= rr; j += Math.max(1, rr >> 1)) for (let i = -rr; i <= rr; i += Math.max(1, rr >> 1)) {
            const x = Math.round(u * m.w) + i, y = Math.round(v * m.h) + j; n++; if (x >= 0 && y >= 0 && x < m.w && y < m.h) s += m.A[y * m.w + x]; }
          c2 = Math.max(c2, s / n / 255);
        }
        // rim light: branches near the sun glow at their edges
        const near = Math.exp(-Math.hypot(sx - (L0 + W / 2), sy - (T0 + H / 2)) / (.28 * sr.width)) * sun[2], k = Math.round(near * 20) / 20;
        key += k; if (k !== b._k) { b._k = k; b.style.filter = k > .05 ? `drop-shadow(0 0 ${(4 + 6 * k).toFixed(1)}px rgba(255,214,150,${(.6 * k).toFixed(2)})) brightness(${(1 + .18 * k).toFixed(2)})` : ""; }
      }
      prevKey = key || "x"; cov += (c2 - cov) * .5;
      const a = cov * sun[2]; if (a < .03) return;
      // lens streak + a small star where the hidden sun is (what the leaves covered), on top of the branches
      g.save(); g.globalCompositeOperation = "lighter";
      const hg = g.createLinearGradient(sx - sr.width * .45, 0, sx + sr.width * .45, 0);
      hg.addColorStop(0, "rgba(255,220,170,0)"); hg.addColorStop(.5, `rgba(255,226,180,${(.35 * a).toFixed(3)})`); hg.addColorStop(1, "rgba(255,220,170,0)");
      g.fillStyle = hg; g.fillRect(sx - sr.width * .45, sy - 1.5, sr.width * .9, 3);
      const rg = g.createRadialGradient(sx, sy, 0, sx, sy, sr.width * .05);
      rg.addColorStop(0, `rgba(255,240,210,${(.45 * a).toFixed(3)})`); rg.addColorStop(1, "rgba(255,230,190,0)");
      g.fillStyle = rg; g.beginPath(); g.arc(sx, sy, sr.width * .05, 0, 6.3); g.fill(); g.restore();
    }
    requestAnimationFrame(tick);
  }
  function start(tries) {
    const stage = document.querySelector(".stage"), fx = stage && stage.querySelector(":scope > .fx");
    if (!fx) return tries > 0 && setTimeout(() => start(tries - 1), 250);
    fetch(HERE + "addon.json?v=" + V).then(r => r.json()).then(cfg => build(stage, fx, cfg)).catch(e => console.error("addon hang", e));
  }
  start(80);
})();
