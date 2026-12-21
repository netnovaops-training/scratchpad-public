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
      const fk = Object.keys(cfg.fruit || {}), fruity = fk.length && c.file.startsWith("carrier-") && (q.get("fruit") === "1" || Math.random() < (cfg.fruitChance ?? .5));   // ?fruit=1: every plain branch carries fruit (checks)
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
        im._kind = i === hiveI ? "hive" : xmas ? "bulb" : fruity || BERRY.has(c.species) ? "fruit" : "seed";
        if (im._kind === "fruit" && !(window.Living.off || new Set()).has("fruit-storm")) ripen(im);   // 12-20 switch
        s2.left = (flip ? 1 - ax : ax) * 100 + "%"; s2.top = ay * 100 + "%"; s2.width = it.w * (.85 + Math.random() * .3) * 100 + "%";
        s2.setProperty("--sw", Math.min(2, it.sw ?? 2) + "deg"); s2.setProperty("--t", 5 + Math.random() * 3 + "s");   // 12-19 Jason: gentle s2.setProperty("--d", -Math.random() * 6 + "s");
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
    if (!(window.Living.off || new Set()).has("fruit-storm")) storm(stage, box);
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

  // 12-19 Jason "give them filters of different levels of ripeness": every fruit cluster gets a ripeness at random,
  // weighted by the month. Only the fruit's own pixels (reds, oranges, yellows, purples) are recoloured; leaves and
  // stems keep their green. 0 green, 1 turning, 2 ripe (the picture as is), 3 over-ripe (darker, browner).
  // ?ripe=0..1 sets every fruit (checks).
  const BERRY = new Set(["dogwood", "holly"]);
  const RIPE_M = [.75, .7, .6, .45, .35, .3, .35, .55, .7, .75, .75, .75];   // mean ripeness, Jan..Dec
  function ripeness() { const q = new URLSearchParams(location.search).get("ripe"); if (q != null && q !== "" && isFinite(+q)) return +q;
    return Math.max(0, Math.min(1, RIPE_M[new Date().getMonth()] + (Math.random() - .5) * .7)); }
  function ripen(im) {
    const r = ripeness(), lv = r < .3 ? 0 : r < .55 ? 1 : r < .85 ? 2 : 3; im._r = r; if (lv === 2) return;
    const go = () => { const w = im.naturalWidth, h = im.naturalHeight; if (!w || !im.parentNode) return;
      const cv = document.createElement("canvas"); cv.width = w; cv.height = h; const x = cv.getContext("2d", { willReadFrequently: true });
      x.drawImage(im, 0, 0); let d; try { d = x.getImageData(0, 0, w, h); } catch (e) { return; }
      const p = d.data, k0 = lv === 0 ? .85 : lv === 1 ? .45 : .9;
      for (let i = 0; i < p.length; i += 4) {
        if (p[i + 3] < 8) continue;
        const R = p[i], G = p[i + 1], B = p[i + 2], mx = Math.max(R, G, B), mn = Math.min(R, G, B), c = mx - mn, sat = mx ? c / mx : 0;
        if (sat < .22) continue;
        let hu = mx === R ? (G - B) / c * 60 : mx === G ? (2 + (B - R) / c) * 60 : (4 + (R - G) / c) * 60; if (hu < 0) hu += 360;
        if (hu > 68 && hu < 200) continue;                    // leaves and stems stay as they are
        const k = k0 * Math.min(1, (sat - .22) / .2);         // soft edge between the fruit and the rest
        if (lv < 2) { const Y = R * .3 + G * .59 + B * .11;   // unripe green, keeping the fruit's own light and shade
          p[i] = R + (Y * .55 + 52 - R) * k; p[i + 1] = G + (Y * .7 + 88 - G) * k; p[i + 2] = B + (Y * .3 + 22 - B) * k; }   // pale green even for dark fruit (tuned on ripe_sheet.py)
        else { const Y = R * .3 + G * .59 + B * .11; p[i] = (R * .75 + Y * .25) * (1 - .32 * k); p[i + 1] = (G * .75 + Y * .25) * (1 - .5 * k); p[i + 2] = (B * .75 + Y * .25) * (1 - .58 * k); }
      }
      x.putImageData(d, 0, 0);
      cv.className = im.className; cv.style.cssText = im.style.cssText; cv._kind = im._kind; cv._r = r; cv.setAttribute("aria-hidden", "true");
      im.replaceWith(cv); };
    if (im.complete && im.naturalWidth) setTimeout(go, 0); else im.addEventListener("load", go, { once: true });
  }
  // 12-19 Jason "let the hanging fruit fall and other hanging things fall in storms and heavy wind at random": in strong
  // wind (sky.wind > .7), a gale or after lightning, now and then one item lets go - ripest fruit most likely - and drops
  // with gravity, a spin and drift with the wind; a ring where it lands on water, then it fades. At most a third of the
  // items go; after ~5 calm minutes they grow back (slow fade in). Reduced motion: the item only fades away.
  // ?fall=1 = storm on, about one drop every 4 s (checks).
  function storm(stage, box) {
    const L0 = window.living, force = new URLSearchParams(location.search).get("fall") === "1", rm = matchMedia("(prefers-reduced-motion: reduce)");
    let mask = null;
    if (L0 && L0.scene && L0.scene.water) { const m = new Image();
      m.onload = () => { const c = document.createElement("canvas"); c.width = 160; c.height = Math.max(1, Math.round(160 * L0.scene.h / L0.scene.w));
        const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(m, 0, 0, c.width, c.height);
        mask = { w: c.width, h: c.height, a: g.getImageData(0, 0, c.width, c.height).data }; };
      m.src = new URL(L0.scene.water, location.href).href; }
    const water = (u, v) => !!mask && u > 0 && u < 1 && v > 0 && v < 1 && mask.a[(Math.floor(v * mask.h) * mask.w + Math.floor(u * mask.w)) * 4 + 3] > 200;
    const gone = []; let calm = 0, last = performance.now(), stormT = -1e9, told = false;
    setInterval(() => {
      const now = performance.now(), dt = Math.min(2, (now - last) / 1000); last = now; if (document.hidden) return;
      const s = window.gardenSky || {}; if (((L0 && L0.flash) || 0) > .1) stormT = now;
      const k = force ? 1 : Math.min(1.5, Math.max(0, ((s.wind || 0) - .7) / .3) + (s.gale || 0) + (now - stormT < 6e4 ? .6 : 0));
      const items = [...box.querySelectorAll(".hang-branch > .hang-item:not(.vine)")].filter(e => !e._gone);
      if (k > 0) { calm = 0; if (Math.random() < (force ? dt / 4 : k * dt / 90) && gone.length < (items.length + gone.length) / 3) drop(items, s); }
      else if (gone.length && (calm += dt) > 300) { calm = 0; regrow(); }
    }, 500);
    function drop(items, s) {
      if (!items.length) return;
      let tot = 0; const w = items.map(e => { const x = e._kind === "fruit" ? .15 + (e._r ?? .6) : .35; tot += x; return x; });
      let r = Math.random() * tot, i = 0; while (i < w.length - 1 && (r -= w[i]) > 0) i++;
      const el = items[i]; el._gone = true; gone.push(el);
      if (!told && window.Living && window.Living.note) { told = true; window.Living.note(el._kind === "fruit" ? "Fruit falling in the wind" : "Things falling in the wind", "fall", 60 * 60e3); }
      if (rm.matches) { el.style.transition = "opacity 1.2s"; el.style.opacity = "0"; return; }
      const S = stage.getBoundingClientRect(), R = el.getBoundingClientRect(), pic = stage.querySelector(":scope > .pic") || stage, P = pic.getBoundingClientRect();
      let f; if (el.tagName === "CANVAS") { f = document.createElement("canvas"); f.width = el.width; f.height = el.height; f.getContext("2d").drawImage(el, 0, 0); }
      else f = el.cloneNode(false);
      f.className = "hang-drop"; f.removeAttribute("style"); f.setAttribute("aria-hidden", "true");
      const x0 = R.left - S.left, y0 = R.top - S.top;
      Object.assign(f.style, { left: x0 + "px", top: y0 + "px", width: R.width + "px" });
      const layer = box.querySelector(":scope > .hang-fall") || box.appendChild(Object.assign(document.createElement("div"), { className: "hang-fall" }));
      layer.append(f); el.style.visibility = "hidden";   // the tip is empty now
      const vEnd = .62 + Math.random() * .33, yEnd = Math.max(y0 + 40, P.top - S.top + P.height * vEnd - R.height * .5);
      const dx = (Math.random() < .5 ? -1 : 1) * (.3 + (s.wind || .5)) * S.width * .04, dy = yEnd - y0, rot = (Math.random() < .5 ? -1 : 1) * (120 + Math.random() * 300);
      const end = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px) rotate(${rot.toFixed(0)}deg)`, dur = Math.min(2400, 500 + dy * 1.4);
      f.animate([{ transform: "translate(0, 0) rotate(0deg)" }, { transform: end }], { duration: dur, easing: "cubic-bezier(.45, 0, .9, .55)", fill: "forwards" })
        .finished.then(() => {
          const u = (x0 + dx + R.width / 2 - (P.left - S.left)) / P.width, v = (y0 + dy + R.height / 2 - (P.top - S.top)) / P.height, wet = water(u, v);
          if (wet && L0 && L0.rings) L0.rings.push({ x: u, y: v, r: 0, m: 60, v: .45 });
          return f.animate([{ transform: end, opacity: 1 }, { transform: end + (wet ? " translateY(6px) scale(.8)" : " scale(.92)"), opacity: 0 }], { duration: wet ? 600 : 1400, fill: "forwards" }).finished;
        }).then(() => f.remove(), () => f.remove());
    }
    function regrow() {
      for (const e of gone.splice(0)) { e._gone = false; e.style.transition = "none"; e.style.opacity = "0"; e.style.visibility = "";
        requestAnimationFrame(() => requestAnimationFrame(() => { e.style.transition = "opacity 4s"; e.style.opacity = ""; })); }
    }
  }
  function start(tries) {
    const stage = document.querySelector(".stage"), fx = stage && stage.querySelector(":scope > .fx");
    if (!fx) return tries > 0 && setTimeout(() => start(tries - 1), 250);
    fetch(HERE + "addon.json?v=" + V).then(r => r.json()).then(cfg => build(stage, fx, cfg)).catch(e => console.error("addon hang", e));
  }
  start(80);
  // 12-20 tug (Jason "the foreground branches don't move at all especially during hurricanes"): branches and
  // hanging items lean with the wind (+x, like the clouds) and gust on top of their sway.
  // 12-20 perf rewrite (same motion): the w42 version wrote style.transform on every element every frame, which made
  // Chrome rebuild its compositor layers (Layerize) each frame: /home trace 9.8 -> 4.3 ms per main frame without it.
  // matrix(), translateZ(0) and will-change: transform did not avoid it, and a second Web Animation on top of the CSS
  // sway is refused by the compositor ("incompatible animations", trace bitmask 64). So each element now has exactly
  // one compositor animation on `rotate`: calm = an exact clone of its CSS hang-sway (same keyframes, timing and start
  // time; the CSS one is switched off); windy = sway + lean sampled at 15/s for 20 s, rebuilt every 20 s or when the
  // wind moves by .06. Each rebuild starts from the value on screen now (phases integrated, wind eased over 3 s), so
  // there are no jumps; the lean fades in over wind 0-.06 (was a small step at .03).
  (function wind() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const SPAN = 20000, HZ = 15, EASE = 3000, st = new Map();   // element -> its state
    const ss = u => u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u);
    const bez = (x1, y1, x2, y2) => p => {   // CSS cubic-bezier: solve x(s) = p, return y(s)
      let s = p; for (let i = 0; i < 8; i++) { const x = 3 * x1 * s * (1 - s) ** 2 + 3 * x2 * s * s * (1 - s) + s ** 3 - p,
        d = 3 * x1 * (1 - s) ** 2 + 6 * (x2 - x1) * s * (1 - s) + 3 * (1 - x2) * s * s; if (Math.abs(x) < 1e-5 || !d) break; s -= x / d; }
      s = Math.min(1, Math.max(0, s)); return 3 * y1 * s * (1 - s) ** 2 + 3 * y2 * s * s * (1 - s) + s ** 3; };
    const EASES = { "ease-in-out": bez(.42, 0, .58, 1), ease: bez(.25, .1, .25, 1), linear: p => p, "ease-in": bez(.42, 0, 1, 1), "ease-out": bez(0, 0, .58, 1) };
    const lean = (it, k, i, W, p1, p2) => -ss(W / .06) * (k * (.4 + 3.2 * W * W) + k * (.3 + 2.6 * W) * (.7 * Math.sin(p1 + i * 1.7) + .3 * Math.sin(p1 * 2.9 + i))
      + (it ? .8 * W * Math.sin(p2 + i * 2.3) : 0));
    function adopt(e, i) {   // take over the CSS sway: same keyframes, timing and start time, run by Web Animations
      const css = e.getAnimations().find(a => a.animationName === "hang-sway"); if (!css || css.startTime == null) return null;
      const kf = css.effect.getKeyframes(), tm = css.effect.getComputedTiming(), deg = v => parseFloat(v) || 0;
      const s = { i, it: e.classList.contains("hang-item"), a0: deg(kf[0].rotate), a1: deg(kf[kf.length - 1].rotate),
        ez: EASES[kf[0].easing] || EASES["ease-in-out"], kf: kf.map(k => ({ rotate: k.rotate, easing: k.easing })),
        dur: tm.duration, delay: tm.delay, dir: tm.direction, t0: css.startTime, an: null, mode: "" };
      s.k = s.it ? 2.2 : 1; s.p1 = 0; s.p2 = 0; s.W = 0; s.at = 0;
      e.style.animation = "none";   // the CSS one goes; calm() below starts its clone in the same task
      return s;
    }
    const swayAt = (s, t) => {   // the CSS sway's angle at document time t
      const l = (t - s.t0 - s.delay) / s.dur, n = Math.floor(l); let p = l - n;
      if (s.dir === "alternate" ? n % 2 : s.dir === "reverse") p = 1 - p;
      return s.a0 + (s.a1 - s.a0) * s.ez(p); };
    function calm(e, s) {
      s.an && s.an.cancel();
      s.an = e.animate(s.kf, { duration: s.dur, delay: s.delay, direction: s.dir, iterations: Infinity });
      s.an.startTime = s.t0; s.mode = "calm"; s.W = 0;
    }
    function windy(e, s, Wto, now) {   // phases and wind as they are on screen now, then 20 s ahead
      if (s.mode === "windy") { const j = Math.min(s.Ws.length - 1, Math.max(0, Math.round((now - s.at) / 1000 * HZ)));
        s.p1 = s.P1[j]; s.p2 = s.P2[j]; s.W = s.Ws[j]; }
      else { s.p1 = now / 1000 * .6; s.p2 = now / 1000 * 4; s.W = 0; }
      const n = SPAN / 1000 * HZ, dt = 1 / HZ, kf = [], P1 = [], P2 = [], Ws = []; let p1 = s.p1, p2 = s.p2;
      for (let j = 0; j <= n; j++) {
        const t = now + j * 1000 / HZ, W = s.W + (Wto - s.W) * ss((t - now) / EASE);
        P1.push(p1); P2.push(p2); Ws.push(W);
        kf.push({ rotate: (swayAt(s, t) + lean(s.it, s.k, s.i, W, p1, p2)).toFixed(3) + "deg" });
        p1 += (.6 + 1.2 * W) * dt; p2 += (4 + 3 * W) * dt;
      }
      s.an && s.an.cancel();
      s.an = e.animate(kf, { duration: SPAN, fill: "forwards" }); s.an.startTime = now;
      Object.assign(s, { mode: "windy", at: now, P1, P2, Ws, Wto });
    }
    setInterval(() => {
      const sky = window.gardenSky || {}, W = Math.min(1.3, (sky.wind || 0) + .3 * (sky.gale || 0)), now = document.timeline.currentTime;
      const els = [...document.querySelectorAll(".addon-hang .hang-branch, .addon-hang .hang-branch > .hang-item")];
      for (const [e, s] of st) if (!e.isConnected) { s.an && s.an.cancel(); st.delete(e); }
      els.forEach((e, i) => {
        let s = st.get(e); if (!s) { s = adopt(e, i); if (!s) return; st.set(e, s); calm(e, s); }
        if (s.mode === "calm") { if (W >= .03) windy(e, s, W, now); return; }
        const age = now - s.at;
        if (s.Wto < .001 && W < .03 && age > EASE + 200) calm(e, s);    // eased down to no lean: back to the plain sway
        else if (W < .03 && s.Wto >= .001) windy(e, s, 0, now);          // wind dropped: ease the lean out
        else if (W >= .03 && (Math.abs(W - s.Wto) > .06 || age > SPAN - 1500)) windy(e, s, W, now);
      });
    }, 1000);
  })();
})();
