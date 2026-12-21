/* addons/plants/layers.js = copy of the engine's living-layers.js (12-19, idle pre-download removed).
   living-layers.js - placed library sprites with live reflections (12-18). Jason: trees, shrubs, rocks, pebbles and
   grass from the scene library are placed on every page load (random picks from the approved list), sway in the
   wind from their base, and anything standing at the water gets its reflection drawn live - nothing pre-rendered.
   Scene data (manifest scene.layers): { lib: "living/library/", list: "approved.json",
     slots: [{ x, y, h, kinds: ["tree"], n: 1, spread: 0, mirror: .265, k: .5 }] }
     x / y = base point (0..1 of the picture), h = height (share of picture height), mirror = waterline y for the
     reflection (omit = no reflection), n + spread = how many, scattered across +-spread of width (pebbles, tufts).
   approved.json: [{ file, kind, ar, ax, ay }]  ar = width/height, ax/ay = base anchor inside the sprite (0..1).
   One 2D canvas (.lyr) above the water shader and the sky painter; living.css dims it per time of day like the tints.
   Reflection: each sprite mirrored once into its own buffer (darker), then drawn row-strips per frame with a ripple
   offset and fade, clipped to the scene's water mask. Reduced motion: one still frame. 30 fps cap, DPR cap 1.5. */
Living.part("layers", (L) => {
  const sc = L.scene, cfg = sc.layers;
  if (!cfg || !cfg.slots) return;
  const pic = L.stage.querySelector(".pic") || L.stage;
  const cv = document.createElement("canvas"); cv.className = "lyr"; cv.setAttribute("aria-hidden", "true");
  // above the sky painter (.skyp/.skyr repaint the photo's top rows and would hide far trees); the time-of-day
  // tints sit below that, so living.css dims .lyr with its own filter per data-time (12-18 first look)
  (pic.querySelector(".skyr") || pic.querySelector(".skyp") || pic.querySelector(".glb") || pic.querySelector(".base")).after(cv);
  const cx = cv.getContext("2d");
  const lib = new URL(cfg.lib, location.href).href;
  // 12-18 Jason: "sprites loaded so it's all done and can be swapped in and out faster": each file is fetched and
  // decoded once (shared by every copy on screen), each baked look (file + bloom hue + haze) is made once, and the
  // rest of the scene's approved set is fetched in idle time after the first frame so a swap needs no download
  const loaded = new Map(), baked = new Map(), mirrored = new WeakMap();
  const load = (src, low) => { if (!loaded.has(src)) loaded.set(src, new Promise((ok) => { const i = new Image(); i.decoding = "async";
    if (low) i.fetchPriority = "low"; i.onload = () => (i.decode ? i.decode().catch(() => {}) : Promise.resolve()).then(() => ok(i)); i.onerror = () => ok(null); i.src = src; })); return loaded.get(src); };
  let rnd = Math.random;
  const placed = [];
  let mask = null, W = 0, H = 0;

  function mirrorBuf(img) {                 // the sprite upside-down, darker and a little bluer (water absorbs)
    const b = document.createElement("canvas"); b.width = img.width; b.height = img.height;
    const c = b.getContext("2d"); c.translate(0, img.height); c.scale(1, -1); c.drawImage(img, 0, 0);
    c.globalCompositeOperation = "source-atop"; c.fillStyle = "rgba(20,40,60,.38)"; c.fillRect(0, 0, b.width, b.height);
    return b;
  }
  // 12-18: baked once per placed piece. haze = distance (far pieces lose contrast and colour like the photo's own far
  // trees); fl = the hydrangea's bloom layer, hue-shifted so one pale-blue drawing gives pink / purple / white / blue
  // 12-18 Jason "diff flower tips and colors": tip = second bloom look on the top of the plant, fading down into
  // the base colour (cream "sun-bleached" tops or a shifted hue), like a panicle going white to strawberry pink
  function bake(img, fl, hue, haze, tip) {
    if (!fl && !haze) return img;
    const b = document.createElement("canvas"); b.width = img.width; b.height = img.height; const c = b.getContext("2d");
    if (haze) c.filter = `saturate(${1 - .4 * haze}) contrast(${1 - .25 * haze}) brightness(${1 - .08 * haze}) blur(${(.7 * haze).toFixed(2)}px)`;
    c.drawImage(img, 0, 0);
    if (fl) { c.filter = `hue-rotate(${hue}deg)` + (haze ? ` saturate(${1 - .4 * haze})` : ""); c.drawImage(fl, 0, 0, img.width, img.height); }
    if (fl && tip) {
      const t = document.createElement("canvas"); t.width = img.width; t.height = img.height; const g = t.getContext("2d");
      g.filter = tip === "cream" ? "saturate(.25) brightness(1.18)" : `hue-rotate(${hue + tip}deg)`; g.drawImage(fl, 0, 0, img.width, img.height);
      g.filter = "none"; g.globalCompositeOperation = "destination-in";
      const gr = g.createLinearGradient(0, 0, 0, img.height); gr.addColorStop(0, "#000"); gr.addColorStop(.3, "rgba(0,0,0,.8)"); gr.addColorStop(.6, "rgba(0,0,0,0)");
      g.fillStyle = gr; g.fillRect(0, 0, img.width, img.height); c.filter = "none"; c.drawImage(t, 0, 0);
    }
    return b;
  }
  // 12-18 Jason ("they really stand out"): a base piece at each foot, recoloured to the photo's own ground colour there
  // (colour blend keeps the base's texture and light, takes the photo's hue), and moss / ivy / lichen on tree trunks
  function tintTo(img, rgb, amt) {
    const b = document.createElement("canvas"); b.width = img.width; b.height = img.height; const c = b.getContext("2d");
    c.drawImage(img, 0, 0); c.globalCompositeOperation = "color"; c.globalAlpha = amt; c.fillStyle = `rgb(${rgb})`; c.fillRect(0, 0, b.width, b.height);
    c.globalAlpha = 1; c.globalCompositeOperation = "destination-in"; c.drawImage(img, 0, 0); return b;
  }
  function skinOn(cv, it, skin) {                // paint a skin onto the lower trunk, clipped to the tree's own pixels
    const c = cv.getContext("2d"), w = cv.width, h = cv.height, sw = w * .3, sh = h * .35;   // beta look: big skins read as green blobs
    c.save(); c.globalCompositeOperation = "source-atop"; c.globalAlpha = .55;
    c.drawImage(skin, w * it.ax - sw / 2, h * it.ay - sh * 1.05, sw, sh); c.restore(); return cv;
  }
  function size() {
    const r = cv.getBoundingClientRect(), d = Math.min(1.5, devicePixelRatio || 1);
    W = cv.width = Math.max(1, Math.round(r.width * d)); H = cv.height = Math.max(1, Math.round(r.height * d));
  }
  function windNow() {
    const w = L.root.dataset.weather || "";
    return { hurricane: 1.4, storm: 1, wind: .8, rain: .4, breeze: .35 }[w] ?? .15;
  }
  function draw(t) {
    cx.clearRect(0, 0, W, H);
    const wv = L.calm ? 0 : windNow();
    const refl = [];
    for (const p of placed) {
      const h = p.h * H, w = h * p.it.ar, bx = p.x * W, by = p.y * H;
      // 12-18 Jason: gusts travel across a row ("wave": seconds per screen width), so neighbouring clumps bend one
      // after another instead of together; between gusts each clump keeps its own small sway
      const tt = t - p.dl, gust = Math.pow(Math.max(0, Math.sin(tt * .45)), 3);
      const lean = L.calm ? 0 : Math.sin(tt * (1.1 + p.k) + p.ph) * (.006 + .04 * wv * wv) * p.k + (.02 + .05 * gust) * wv * p.k;
      cx.save(); cx.translate(bx, by); cx.transform(1, 0, -lean, 1, 0, 0);
      cx.drawImage(p.img, -w * (p.ax ?? p.it.ax), -h * p.it.ay, w, h); cx.restore();
      if (p.mirror != null) refl.push({ p, h, w, bx, lean });
    }
    if (!refl.length) return;
    // reflections go on their own pass so the water mask can clip them without touching the sprites
    const rb = draw.rb || (draw.rb = document.createElement("canvas")); rb.width = W; rb.height = H;
    const rc = rb.getContext("2d");
    // 12-18 Jason's beta shot: half-pixel-overlapping strips at partial alpha drew dark stripes across each reflection.
    // Now: opaque strips on whole pixels into a per-sprite buffer, then one smooth fade gradient, then onto the pass.
    const tb = draw.tb || (draw.tb = document.createElement("canvas")), tc = tb.getContext("2d");
    for (const { p, h, w, bx, lean } of refl) {
      const my = p.mirror * H, top = Math.round(my + (my - p.y * H));
      const step = Math.max(1, Math.round(H / 480)), ih = p.img.height, rh = Math.ceil(h * .95);
      const pad = Math.ceil(Math.abs(lean) * rh + 4 * (1 + 3 * wv) * (H / 600)) + 2;
      const left = Math.round(bx - w * (p.ax ?? p.it.ax)) - pad, tw = Math.ceil(w) + 2 * pad;
      if (tb.width < tw) tb.width = tw; if (tb.height < rh) tb.height = rh;
      tc.globalCompositeOperation = "source-over"; tc.clearRect(0, 0, tb.width, tb.height);
      for (let d = 0; d < rh; d += step) {
        const sy = ((1 - p.it.ay) + d / h) * ih;                    // mirror buffer row for "d above the base"
        if (sy >= ih) break;
        const k = d / h, rip = L.calm ? 0 : Math.sin(d * .09 + t * 2.1 + p.ph) * (1 + 2.5 * k) * (1 + 3 * wv) * (H / 600);
        const y0 = d, y1 = Math.min(rh, d + step);
        tc.drawImage(p.mir, 0, sy, p.img.width, Math.max(1, Math.min(ih - sy, ih * (y1 - y0) / h)),
          pad + rip + lean * d, y0, w, y1 - y0);
      }
      const g = tc.createLinearGradient(0, 0, 0, rh);
      g.addColorStop(0, "rgba(0,0,0,.5)"); g.addColorStop(1, "rgba(0,0,0,.05)");
      tc.globalCompositeOperation = "destination-in"; tc.fillStyle = g; tc.fillRect(0, 0, tw, rh);
      rc.drawImage(tb, 0, 0, tw, rh, left, top, tw, rh);
    }
    rc.globalAlpha = 1;
    if (mask) { rc.globalCompositeOperation = "destination-in"; rc.drawImage(mask, 0, 0, W, H); rc.globalCompositeOperation = "source-over"; }
    cx.drawImage(rb, 0, 0);
  }

  (async () => {
    const list = await (await fetch(lib + (cfg.list || "approved.json"), { cache: "no-cache" })).json().catch(() => []);
    if (!list.length) return;
    if (sc.water) mask = await load(new URL(sc.water, location.href).href);
    const jobs = [];
    const adds = cfg.addons ? await (await fetch(lib + cfg.addons, { cache: "no-cache" })).json().catch(() => []) : [];
    const bases = adds.filter((it) => it.kind === "base"), skins = adds.filter((it) => it.kind === "skin");
    let pd = null;
    if (bases.length && sc.base) { const ph = await load(new URL(sc.base, location.href).href);
      if (ph) { const m = document.createElement("canvas"); m.width = 256; m.height = Math.max(1, Math.round(256 * ph.height / ph.width));
        const mc = m.getContext("2d", { willReadFrequently: true }); mc.drawImage(ph, 0, 0, m.width, m.height); pd = mc.getImageData(0, 0, m.width, m.height); } }
    const groundAt = (x, y) => {                                    // mean photo colour in a small box just above the foot
      if (!pd) return null; let r = 0, g = 0, b = 0, n = 0;
      for (let yy = Math.floor((y - .02) * pd.height); yy <= Math.floor(y * pd.height); yy++)
        for (let xx = Math.floor((x - .02) * pd.width); xx <= Math.floor((x + .02) * pd.width); xx++) {
          if (xx < 0 || yy < 0 || xx >= pd.width || yy >= pd.height) continue; const i = (yy * pd.width + xx) * 4; r += pd.data[i]; g += pd.data[i + 1]; b += pd.data[i + 2]; n++; }
      return n ? [r / n, g / n, b / n].map(Math.round).join(",") : null; };
    // 12-18 water slots ("area":[x0,y0,x1,y1], "water":true): random points the scene's water mask says are water,
    // a little way in from the edge; the piece mirrors about its own base
    let md = null;
    if (mask) { const m = document.createElement("canvas"); m.width = 256; m.height = Math.max(1, Math.round(256 * mask.height / mask.width));
      const mc = m.getContext("2d", { willReadFrequently: true }); mc.drawImage(mask, 0, 0, m.width, m.height); md = mc.getImageData(0, 0, m.width, m.height); }
    const wet = (x, y) => { if (!md) return false; const i = (Math.min(md.height - 1, Math.floor(y * md.height)) * md.width + Math.min(md.width - 1, Math.floor(x * md.width))) * 4 + 3; return md.data[i] > 200; };
    const used = new Set();
    const dry = (x, y) => !wet(x, y) && !wet(x, y - .03) && !wet(x, y - .06);
    const ab = new URLSearchParams(location.search).get("bank") || "bushes";   // 12-18 beta A/B: ?bank=row = one painted hedge layer
    for (const s of cfg.slots) {
      if (s.ab && s.ab !== ab) continue;
      // 12-18 beta look: "skip" drops species by word (dark rush clumps stood out in the grass row); single slots
      // prefer a picture no other slot used (three willows came up on one bank)
      const pool0 = s.item ? [s.item] : list.filter((it) => s.kinds.includes(it.kind) && !(s.skip || []).some((w) => it.species.includes(w)) && (!s.only || s.only.some((w) => it.species.includes(w))));
      const fresh = pool0.filter((it) => !used.has(it.species)), pool = (s.n || 1) === 1 && fresh.length ? fresh : pool0;
      if (!pool.length) continue;
      for (let i = 0; i < (s.n || 1); i++) {
        const it = pool[Math.floor(rnd() * pool.length)]; used.add(it.species);
        const sz = s.n > 1 ? .6 + rnd() * .8 : 1;                    // scattered items vary in size
        let px = s.x + (rnd() * 2 - 1) * (s.spread || 0), py = s.y + (rnd() - .5) * (s.yspread || 0);
        if (s.x2 != null) px = s.x + (s.x2 - s.x) * (i + .5 + (rnd() - .5) * .8) / s.n;   // row: even steps, jittered
        let ph = null;                                               // 12-18 Jason: hydrangeas replace the photo's ivy bank; "path":[[x,y,h],...] places bushes evenly along that line, height read off the line
        if (s.path) { const P = s.path, t = Math.min(.999, Math.max(0, (i + .5 + (rnd() - .5) * .6) / s.n)) * (P.length - 1), j = Math.floor(t), f = t - j;
          px = P[j][0] + (P[j + 1][0] - P[j][0]) * f; py = P[j][1] + (P[j + 1][1] - P[j][1]) * f; ph = P[j][2] + (P[j + 1][2] - P[j][2]) * f; }
        if (s.edge && s.area) { let k = 0; do { px = s.area[0] + rnd() * (s.area[2] - s.area[0]); py = s.area[1] + rnd() * (s.area[3] - s.area[1]); }   // 12-18 Jason: hydrangeas around the water's edge: dry ground with water just in front or beside
          // solid land behind (not a dry hole among the ivy pads) and water in front or beside (beta look: hydrangeas sat mid-pond)
          while (++k < 300 && !(dry(px, py) && (wet(px, py + .03) || (wet(px + .03, py) && dry(px - .03, py)) || (wet(px - .03, py) && dry(px + .03, py))))); if (k >= 300) continue; }
        if (s.land && s.area) { let k = 0; do { px = s.area[0] + rnd() * (s.area[2] - s.area[0]); py = s.area[1] + rnd() * (s.area[3] - s.area[1]); }
          while (++k < 60 && (wet(px, py) || wet(px, py + .015))); if (k >= 60) continue; }
        if (s.water && s.area) { let k = 0; do { px = s.area[0] + rnd() * (s.area[2] - s.area[0]); py = s.area[1] + rnd() * (s.area[3] - s.area[1]); }
          while (++k < 200 && !(s.shore ? wet(px, py) && (!wet(px, py - .04) || !wet(px - .04, py) || !wet(px + .04, py))       // shallow edge water (iris)
            : wet(px, py) && wet(px, py - .02) && wet(px - .02, py) && wet(px + .02, py))); if (k >= 200) continue; }
        const dz = s.area && s.depth ? 1 - s.depth + 2 * s.depth * (py - s.area[1]) / (s.area[3] - s.area[1]) : 1;   // nearer = bigger
        placed.push({ it, x: px, y: py,
          h: ph != null ? ph * (1 - (s.vary || .12) + rnd() * 2 * (s.vary || .12)) : s.h * sz * dz, k: s.k ?? .5, ph: s.ph ?? rnd() * 6.28, water: !!s.water, nobase: s.base === false, noflip: !!s.item || s.flip === false, mirror: s.water ? py : s.mirror, dl: px * (s.wave || 0), haze: s.haze || 0,
          hue: (s.hues || [0, -50, -110])[Math.floor(rnd() * (s.hues || [0, -50, -110]).length)], tip: s.tips ? s.tips[Math.floor(rnd() * s.tips.length)] : null });
      }
    }
    for (const p of [...placed]) {
      if (!bases.length || p.water || p.nobase || !["tree", "shrub", "ground"].includes(p.it.kind)) continue;
      const bt = bases[Math.floor(rnd() * bases.length)], tr = p.it.kind === "tree";
      placed.push({ it: bt, x: p.x + (rnd() - .5) * .004, y: p.y + .0005, h: Math.min(p.h * (tr ? .2 : .35), p.h * p.it.ar * (tr ? .5 : 1.15) / bt.ar), k: .6,   // width-matched (beta look: wide collars read as mats) ph: rnd() * 6.28,
        mirror: p.mirror, dl: p.dl, haze: p.haze, hue: 0, tint: groundAt(p.x, p.y), base: true });
      if (tr && skins.length && rnd() < .7) p.skin = skins[Math.floor(rnd() * skins.length)];
    }
    placed.sort((a, b) => a.y - b.y);                                // far first, near last
    for (const p of placed) jobs.push(Promise.all([load(lib + p.it.file), p.it.fl ? load(lib + p.it.fl) : null]).then(([img, fl]) => {
      // 12-18 Jason: "infill reverse and mirrored and filtered with other colors": half the copies are flipped
      // left-right, so one picture reads as two plants; flip + bloom hue are part of the cached look
      const flip = !p.base && !p.noflip && p.it.kind !== "tree" && rnd() < .5; if (flip) p.ax = 1 - p.it.ax; const bk = p.it.file + "|" + p.hue + "|" + p.haze + "|" + flip + "|" + p.tip;
      const mk = () => { const c = bake(img, fl, p.hue, p.haze, p.tip); if (!flip) return c;
        const f = document.createElement("canvas"); f.width = c.width; f.height = c.height; const g = f.getContext("2d"); g.scale(-1, 1); g.drawImage(c, -c.width, 0); return f; };
      if (img && !p.tint && !p.skin && !baked.has(bk)) baked.set(bk, mk());
      p.img = img && (!p.tint && !p.skin ? baked.get(bk) : mk());
      if (p.img && p.tint) p.img = tintTo(p.img, p.tint, .7);
      return p.skin && p.img ? load(lib + p.skin.file).then((sk) => { if (sk) { if (p.img === img) p.img = bake(img, null, 0, .001); skinOn(p.img, p.it, sk); } }) : null;
    }).then(() => { if (p.img && p.mirror != null) { if (!mirrored.has(p.img)) mirrored.set(p.img, mirrorBuf(p.img)); p.mir = mirrored.get(p.img); } }));
    await Promise.all(jobs);
    for (let i = placed.length - 1; i >= 0; i--) if (!placed[i].img) placed.splice(i, 1);
    size(); addEventListener("resize", size);
    const idle = window.requestIdleCallback || ((f) => setTimeout(f, 1500));
    // 12-19 plants add-on: the global library is ~170 pictures; nothing here swaps pieces, so no idle pre-download of the rest
    void idle;   // warm the rest for swaps, low priority (modern-web-guidance optimize-image-priority)
    if (L.calm) { draw(0); return; }
    let last = 0;
    (function f(now) {
      if (!document.hidden && now - last > 33) { last = now; draw(now / 1000); }
      requestAnimationFrame(f);
    })(0);
  })();
});
