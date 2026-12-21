  // ---------- 12-17 grounding v2: slot maps (garden-art/tools/slot_map.py) ----------
  // Each scene has slots [x, y, s, maxH, maxW, ph]: base point (0..1 of the picture), size from distance, the tallest
  // item in metres and the widest base (0..1 of the picture width) that passed the hitbox test with 5 plain shapes.
  // An item goes on a slot only when its own box fits that slot and does not cover one already placed. At layout the
  // real picture size is checked again (naturalWidth / naturalHeight) and the item is shrunk to its slot, so a wrong
  // catalogue number cannot make it spill off (Jason 12-17: "test what happens if ... a large image pops up instead of
  // a small one"). ?g-stress=1 lies about sizes, shapes and count on purpose; window.gGround reports what the guards did.
  const MPX = 0.31, IMG_W = 1344, IMG_H = 768, CAP = .42, MAX_ITEMS = 16;
  const SEAS = { winter: "w", spring: "s", summer: "u", autumn: "a" };
  const PEOPLE = /person-|neighbor-/, ANIMAL = /\/(cat|dog-|deer|rabbit|squirrel)/;
  const CLUSTER = /\/(plant-|flower-|bush-|pot-)/;
  const NIGHT = /\/(lantern-|path-light|tiki-torch|firepit-|chiminea|fireplace-|fire-table|campfire)/;
  const HUES = /\/(flower-|bush-rose|plant-trailing|pot-geranium|plant-hydrangea|plant-lavender|plant-heuchera|plant-camellia)/;
  const STRESS = Q.get("g-stress") === "1";
  function cover() {                                       // where the picture lands: background cover, centre 62%
    const el = g.scene, W = el ? el.clientWidth : innerWidth, H = el ? el.clientHeight : innerHeight;
    const k = Math.max(W / IMG_W, H / IMG_H), w = IMG_W * k, h = IMG_H * k;
    return { W, x: (W - w) / 2, y: (H - h) * 0.62, w, h };
  }
  function groundLayout() {
    const layer = g.scene && g.scene.querySelector(".gground"); if (!layer) return;
    const c = cover(); let clamped = 0;
    for (const im of layer.children) {
      const d = im.dataset, s = +d.s, x = c.x + (+d.x + +d.dx) * c.w, y = c.y + (+d.y + +d.dy) * c.h;
      let hgt = +d.m * s * MPX * c.h * +d.sc;
      const a = im.naturalHeight ? im.naturalWidth / im.naturalHeight : +d.a;     // the real shape once it has loaded
      const k = Math.min(1, (+d.mh * s * MPX * c.h) / hgt, (+d.mw * c.w * +d.sc) / (hgt * a), (CAP * c.h) / hgt,
        (y - c.y - .02 * c.h) / hgt);
      if (k < .999) { hgt *= Math.max(0, k); clamped++; }
      im.style.left = x + "px"; im.style.top = y + "px"; im.style.height = Math.max(6, hgt) + "px";
      const base = "translate(-50%,-100%) rotate(" + d.r + "deg) scaleX(" + d.fl + ")";
      if (+d.tip) {                                   // tipped: lies on its side, pivot at the bottom corner it falls toward
        const key = "gtip:" + d.blk + ":" + im.src.split("/").pop().split("?")[0], seen = (() => { try { return localStorage.getItem(key); } catch (e) { return 1; } })();
        im.style.transformOrigin = (+d.tip > 0 ? "100%" : "0%") + " 100%";
        const down = base + " rotate(" + (+d.tip * 84) + "deg)";
        if (seen || still() || d.fell) im.style.transform = down;
        else { im.style.transform = base; d.fell = 1; setTimeout(() => { im.classList.add("gfall"); im.style.transform = down;
          try { localStorage.setItem(key, "1"); } catch (e) { /* private mode */ } }, 1500 + Math.random() * 4000); }
      } else im.style.transform = base;
      im.hidden = x < -40 || x > c.W + 40 || hgt < 6;
    }
    // last guard (stress test 12-17: a wrong shape in the catalogue made two items cover each other): measure the
    // drawn boxes; when two from different slots overlap by more than a third of the smaller, hide the smaller one
    const R = [...layer.children].filter((i) => !i.hidden).map((i) => { const h = parseFloat(i.style.height), a = i.naturalHeight ? i.naturalWidth / i.naturalHeight : +i.dataset.a;
      const x = parseFloat(i.style.left), y = parseFloat(i.style.top); return { i, k: i.dataset.x + "," + i.dataset.y, l: x - h * a / 2, r: x + h * a / 2, t: y - h, b: y, area: h * h * a }; });
    let hid = 0;
    for (let u = 0; u < R.length; u++) for (let v = u + 1; v < R.length; v++) {
      const A = R[u], B = R[v]; if (A.k === B.k || A.i.hidden || B.i.hidden) continue;
      const w = Math.min(A.r, B.r) - Math.max(A.l, B.l), h = Math.min(A.b, B.b) - Math.max(A.t, B.t);
      if (w > 0 && h > 0 && w * h > Math.min(A.area, B.area) / 3) { (A.area < B.area ? A : B).i.hidden = true; hid++; }
    }
    if (window.gGround) { window.gGround.clamped = clamped; window.gGround.hidden = hid; }
  }
  addEventListener("resize", () => { clearTimeout(groundLayout.t); groundLayout.t = setTimeout(groundLayout, 150); });
  // 12-17 (Jason: "the background gets dark ... the sprites don't"): items take the picture's light. Sample the ground
  // part of the scene (below its lawn line) at 48 px wide: brightness sets --gb, colour sets --gs (saturation) and
  // --gw (warm cast, sepia). Lanterns and fires (.lit) keep their own glow.
  function lightItems(layer, name, g0) {
    const im = new Image(); im.decoding = "async";
    im.addEventListener("load", () => {
      try {
        const W = 48, H = Math.round(48 * im.naturalHeight / im.naturalWidth), cv = document.createElement("canvas"); cv.width = W; cv.height = H;
        const cx = cv.getContext("2d", { willReadFrequently: true }); cx.drawImage(im, 0, 0, W, H);
        const y0 = Math.min(H - 2, Math.floor((g0 || .6) * H)), d = cx.getImageData(0, y0, W, H - y0).data, all = cx.getImageData(0, 0, W, H).data;
        let La = 0; for (let i = 0; i < all.length; i += 4) La += .2126 * all[i] + .7152 * all[i + 1] + .0722 * all[i + 2]; La /= all.length / 4 * 255;
        let r = 0, gg = 0, b = 0, n = 0; for (let i = 0; i < d.length; i += 4) { r += d[i]; gg += d[i + 1]; b += d[i + 2]; n++; }
        r /= n * 255; gg /= n * 255; b /= n * 255;
        const L = .2126 * r + .7152 * gg + .0722 * b, mx = Math.max(r, gg, b), sat = mx ? (mx - Math.min(r, gg, b)) / mx : 0;
        // snow stays bright at night: the darker of the ground and the whole picture wins
        layer.style.setProperty("--gb", Math.min(1.08, Math.max(.25, Math.min(L / .42, La / .36))).toFixed(2));
        layer.style.setProperty("--gs", Math.min(1, Math.max(.45, .5 + sat * 1.2)).toFixed(2));
        layer.style.setProperty("--gw", Math.min(.35, Math.max(0, (r - b) * 1.2)).toFixed(2));
      } catch (e) { /* no canvas: items keep plain light */ }
    }, { once: true });
    im.src = BASE + (g.man.scenedir || "scene") + "/" + name + ".webp";
  }
  function ground(box, name, season, blk) {
    const sp = g.man.spots && g.man.spots[name]; if (!sp || !sp.p || !sp.p.length) return;
    const place = name.split("-")[0], se = SEAS[season] || "", c0 = cover(), dark = /-(night|evening)$/.test(name);
    const rnd = (k) => hash(name + blk + k) / 4294967296;
    const slot = (p) => ({ x: p[0], y: p[1], s: p[2], mh: p[3] == null ? 9 : p[3], mw: p[4] == null ? 1 : p[4],
      ch: p[6] == null ? 9 : p[6], lb: p[7] == null ? "FBTH" : p[7] });   // 12-17 ch: room before things already drawn; lb: F B T H
    const vis = sp.p.map(slot).filter((p) => { const px = c0.x + p.x * c0.w; return px > 30 && px < c0.W - 30; });
    if (!vis.length) return;
    const report = { tried: 0, placed: 0, rejected: 0, clamped: 0, stress: STRESS };
    const wOf = (m, a, s) => m * s * MPX * a * IMG_H / IMG_W;
    const fits = (m, a, p) => m <= p.mh && wOf(m, a, p.s) <= p.mw && m * p.s * MPX <= CAP;
    const boxOf = (m, a, p, wide) => { const h = m * p.s * MPX, w = wOf(m, a, p.s) * (wide || 1); return [p.x - w / 2, p.x + w / 2, p.y - h, p.y]; };
    const put = [];
    const hits = (b) => put.some((q) => { const o = q.box; return b[0] < o[1] - .01 && b[1] > o[0] + .01 && b[2] < o[3] && b[3] > o[2]; });
    const add = (f, m, a, p, extra) => put.push(Object.assign({ f, m, a, p, box: boxOf(m, a, p), sc: 1, dx: 0, dy: 0, r: 0, fl: 1, hue: 0, tip: 0 }, extra));
    // the bed: a near slot wide enough for it, closest to the middle
    if (have("addon", "bed-" + place) && season !== "winter") {   // 12-17 no flower bed in the snow
      const b = vis.filter((p) => p.s >= .45 && fits(1, 1.7, p)).sort((p, q) => Math.abs(p.x - .4) - Math.abs(q.x - .4))[0];
      if (b) add("addon/bed-" + place + ".webp", 1, 1.7, b);
    }
    // 12-17 the catalogue (garden/items.json, edited by hand): one rule set per item, every picture variant listed in
    // index-v2.json "itemfiles" {file: width/height}. Without it, the old list in the manifest still works.
    const cat = g.cat && g.cat.items, files = g.man.itemfiles || {};
    let ok = [];
    if (cat) {
      for (const [n, it] of Object.entries(cat)) {
        if (it.off || it.themes || (it.seasons && !it.seasons.includes(se)) || (it.places && !it.places.split(" ").includes(place)) ||
          (it.time === "night" && !dark) || (it.time === "day" && dark)) continue;
        for (const f in files) if (f.split("~")[0] === n) {
          const [k0, k1] = it.scale || [.85, 1.15], k = k0 + rnd("k" + f) * (k1 - k0);   // Jason: not always the built size
          ok.push(["item/" + f, it.m * k, "", "", files[f], it]);
        }
      }
    } else ok = (g.man.items || []).filter(([f, , ss, pl]) => (!ss || ss.includes(se)) && (!pl || pl.split(" ").includes(place)) && (dark || !NIGHT.test(f)));
    const homeOf = (f, it) => { const sd = it.side || "any"; return typeof sd === "string" ? sd : sd[(f.match(/~(\d+)/) || [])[1]] || "any"; };
    const litOf = (r) => (r[5] ? !!r[5].lit : NIGHT.test(r[0]));
    if (STRESS) ok = ok.map(([f, m, ss, pl, a, it], i) => [f, m * [.25, .5, 2, 4, 6][i % 5], ss, pl, (a || 1) * [.4, 1, 2.5][i % 3], it]);
    let pool = shuffled(ok, "i" + name + blk);
    if (dark) pool = pool.filter(litOf).slice(0, 3).concat(pool.filter((r) => !litOf(r)));   // 1-3 lights first
    const free = shuffled(vis.filter((p) => !put.some((q) => q.p === p)), "p" + name + blk);
    // small side spots inside each slot's own ground (Jason 12-17: more, smaller things): +-1/3 of its free width
    for (const q of free.slice()) if (q.mw > .05) for (const sgn of [-1, 1])
      free.push({ x: q.x + sgn * q.mw / 3, y: Math.min(q.y + .006, .985), s: q.s, mh: Math.min(q.mh, .6), mw: q.mw / 3, ch: q.ch, lb: "F", sub: 1 });
    const want = STRESS ? 40 : c0.W < 700 ? 4 + (blk % 5) : 6 + (blk % 10); let people = 0, animals = 0;   // phone 4-8, desk 6-15
    for (const p of free) {
      if (put.length > want || put.length >= MAX_ITEMS) break;
      const half = p.x < .5 ? "left" : "right";
      const i = pool.findIndex(([f, m, , , a, it]) => {
        report.tried++;
        // Jason 12-17: no crowding what the picture already has (ch), except small things and flower drifts;
        // a tree only on a T spot, a shed or house only on an H spot, a bush on a B spot
        const kind = it && it.kind, small = m < .6 || (it ? it.group : CLUSTER.test(f));
        const good = fits(m, a || 1, p) && (small || m <= p.ch) && !(kind && !p.lb.includes({ tree: "T", building: "H", bush: "B", flowers: "F" }[kind] || "")) && !hits(boxOf(m, a || 1, p)) && !(PEOPLE.test(f) && people) && !(ANIMAL.test(f) && animals) &&
          put.filter((q) => q.f.split("~")[0] === f.split("~")[0]).length < (it ? it.max || 1 : 1) &&
          !(it && ((it.depth === "front" && p.s < .5) || (it.depth === "back" && p.s >= .5) || (homeOf(f, it) !== "any" && homeOf(f, it) !== half && it.mirror === false)));
        if (!good) report.rejected++;
        return good;
      });
      if (i < 0) continue;
      const [f, m, , , a0, it] = pool.splice(i, 1)[0], a = a0 || 1; if (PEOPLE.test(f)) people++; if (ANIMAL.test(f)) animals++;
      const lit = (it ? it.lit : NIGHT.test(f)) ? 1 : 0, grp = it ? it.group : CLUSTER.test(f);
      // Jason 12-17: on the half it was drawn for it stays as is; on the other half it is mirrored so the perspective fits
      const home = it ? homeOf(f, it) : "rand";
      const fl = home === "rand" ? (rnd("f" + f) > .6 ? -1 : 1) : home === "any" || home === half ? 1 : -1;
      // Jason 12-17: plants as drifts, not one: 2-5 copies in two depth rows, bigger and smaller, tilted, mirrored, and
      // flowers in other colours (hue turn), so a wide slot reads as a bed of that plant
      if (grp && p.mw >= wOf(m, a, p.s) * 2.8 && !hits(boxOf(m, a, p, 2.8))) {
        const w = wOf(m, a, p.s), n = Math.min(5, 2 + Math.floor(rnd(f) * 4), Math.floor(p.mw / (w * .55)));
        // Jason 12-17: variations, not new colours: mostly a small shift, sometimes the next colour over
        // (red to orange or yellow, purple to blue), never a rainbow
        const hue = () => { if (!HUES.test(f)) return 0; const v = rnd("h" + f + put.length), sgn = rnd("s" + f + put.length) > .5 ? 1 : -1;
          return v < .35 ? 0 : v < .8 ? Math.round(sgn * (4 + v * 14)) : Math.round(sgn * (30 + v * 25)); };
        add(f, m, a, p, { box: boxOf(m, a, p, 2.8), lit, hue: hue() });   // reserve the whole drift
        for (let k = 1; k < n; k++) {
          const side = k % 2 ? -1 : 1, back = k > 2;
          put.push({ f, m, a, p, box: [0, 0, 0, 0], sc: (back ? .6 : .75) + rnd(f + k) * .35,
            dx: side * w * ((back ? .25 : .5) + rnd(k + f) * .3), dy: back ? -.012 : -.004 * k,
            r: (rnd("r" + k + f) - .5) * 8, fl: rnd("f" + k + f) > .5 ? -1 : 1, lit, hue: hue() });
        }
      } else {
        // Jason 12-17: rain or storms tip light things over (medium ones only in storms); same for the whole 4-hour block
        const wt = it ? it.weight || "medium" : "heavy", wx = g.icon === "storm" ? 2 : ["rain", "light-rain"].includes(g.icon) ? 1 : 0;
        const tip = wx && ((wt === "light" && rnd("t" + f) < (wx === 2 ? .75 : .35)) || (wt === "medium" && wx === 2 && rnd("t" + f) < .3))
          ? (rnd("d" + f) > .5 ? 1 : -1) : 0;
        add(f, m, a, p, { lit, fl, tip });
      }
    }
    put.sort((a, b) => (a.p.y + a.dy) - (b.p.y + b.dy));   // far first, so near things overlap them
    const layer = document.createElement("div"); layer.className = "gground";
    for (const q of put) {
      const im = img("gaddon gg" + (q.lit ? " lit" : ""), q.f), d = im.dataset;
      Object.assign(d, { x: q.p.x, y: q.p.y, s: q.p.s, m: q.m, a: q.a, mh: q.p.mh, mw: q.p.mw, sc: q.sc, dx: q.dx, dy: q.dy, r: q.r, fl: q.fl, tip: q.tip || 0, blk });
      if (q.hue) im.style.setProperty("--hue", q.hue + "deg");
      if (q.sc !== 1) { im.style.setProperty("--sat", (.85 + rnd("t" + q.dx) * .3).toFixed(2)); im.style.setProperty("--bri", (.9 + rnd("b" + q.dx) * .18).toFixed(2)); }
      im.addEventListener("load", () => requestAnimationFrame(groundLayout), { once: true });
      im.addEventListener("error", () => im.remove(), { once: true });                     // a missing picture just goes
      layer.append(im);
    }
    report.placed = put.length; window.gGround = report;
    lightItems(layer, name, sp.g);
    box.append(layer);
    requestAnimationFrame(groundLayout);
  }
