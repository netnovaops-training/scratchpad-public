/* addons/lanterns/addon.js - ivy beta add-on 3 (12-19). Jason: "The lanterns need to be able to turn and twist in any
   direction and should be red and yellow ... long [elongated] squares that are hollow and be illuminated at night and
   float on the water like little boats ... Just like I look on Chinese New Year" (remembrance water lanterns, Ghost
   Festival / Obon). His answers: some nights (about 1 in 3), 5-12 lanterns.
   Each lantern is a real little 3D box (tall square paper walls on a thin wooden frame, open top, candle inside),
   rotated in 3D and projected each frame, so it can turn and tip any way. They float on the water only (the scene's
   water mask), drift with the wind, bob and slowly spin, glow on the water and reflect below themselves.
   Shown from evening to dawn on a lantern night (date hash, ?lanterns=1 / 0 to force; the beta page always shows them
   when switched on). Self-contained: own folder, reads only the engine's root data-time and gardenSky.wind.
   Reduced motion: lanterns stay where they are, lit, not moving. 30 fps cap; stops when the tab is hidden. */
(() => {
  "use strict";
  const me = document.currentScript, HERE = new URL(".", me.src).href, V = (me.src.split("v=")[1] || "");
  const css = document.createElement("link"); css.rel = "stylesheet"; css.href = HERE + "addon.css?v=" + V;   // CSP: no inline <style>
  document.head.append(css);
  const R = (a, b) => a + Math.random() * (b - a);
  const still = matchMedia("(prefers-reduced-motion: reduce)");

  function lanternNight(cfg, q) {
    if (q.get("lanterns") === "1" || /\/ivy-beta\//.test(location.pathname)) return true;
    if (q.get("lanterns") === "0") return false;
    const d = new Date(); if (d.getHours() < 12) d.setDate(d.getDate() - 1);   // the night belongs to the evening it began
    const key = `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`;
    let h = 2166136261; for (const ch of key) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); }
    return ((h >>> 0) % 1000) / 1000 < (cfg.chance ?? .34);
  }

  // ---- 3D box: unit lantern, x/z = -.5...5 (square), y = 0 (water) ... tall (up) ------------------------------
  function corners(tall) {
    const v = [];
    for (const y of [0, tall]) for (const [x, z] of [[-.5, -.5], [.5, -.5], [.5, .5], [-.5, .5]]) v.push([x, y, z]);
    return v;   // 0-3 bottom ring, 4-7 top ring
  }
  const SIDES = [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]];

  function build(stage, fx, cfg, mask) {
    const L = window.living, root = L && L.root;
    const cv = document.createElement("canvas"); cv.className = "addon-lanterns"; cv.setAttribute("aria-hidden", "true");
    stage.insertBefore(cv, fx);   // over the picture, under rain / fireflies (.fx)
    const g = cv.getContext("2d");
    const pic = stage.querySelector(":scope > .pic") || stage;
    const sc = L.scene, wt = sc.water_top ?? .25;
    // water mask -> small alpha grid for "is this spot water?"
    const MW = 192, MH = Math.round(MW * sc.h / sc.w), mc = document.createElement("canvas"); mc.width = MW; mc.height = MH;
    const mg = mc.getContext("2d"); mg.drawImage(mask, 0, 0, MW, MH);
    const ma = mg.getImageData(0, 0, MW, MH).data;
    const water = (u, v) => { if (u < .02 || u > .98 || v < wt + .02 || v > .985) return false;
      const i = (Math.floor(v * MH) * MW + Math.floor(u * MW)) * 4 + 3; return ma[i] > 200; };
    const spots = []; for (let k = 0; k < 4000 && spots.length < 400; k++) { const u = R(.04, .96), v = R(wt + .04, .9); if (water(u, v)) spots.push([u, v]); }
    if (spots.length < 20) { cv.remove(); return; }
    const n = Math.round(R(cfg.min ?? 5, (cfg.max ?? 12) + .99));
    const lan = Array.from({ length: n }, () => {
      const [u, v] = spots[Math.floor(Math.random() * spots.length)];
      return { u, v, yaw: R(0, 6.28), spin: R(-.12, .12), tip: R(.02, .08), ph: R(0, 6.28), bob: R(.6, 1.1),
               vu: R(-1, 1) * .0025, vv: R(-1, 1) * .0008, tall: R(1.35, 1.7),
               col: cfg.colors[Math.floor(Math.random() * cfg.colors.length)], flick: R(0, 6.28), lit: R(.85, 1) };
    });
    let W = 0, H = 0, px = { x: 0, y: 0, w: 1, h: 1 }, dpr = 1;
    function size() {
      const s = stage.getBoundingClientRect(), p = pic.getBoundingClientRect();
      dpr = Math.min(1.5, devicePixelRatio || 1);
      W = cv.width = Math.max(1, Math.round(s.width * dpr)); H = cv.height = Math.max(1, Math.round(s.height * dpr));
      px = { x: (p.left - s.left) * dpr, y: (p.top - s.top) * dpr, w: p.width * dpr, h: p.height * dpr };
    }
    size(); addEventListener("resize", size);
    let vis = 0, last = 0, T = 0;

    // 12-20 Jason "impressions on the water": rings spreading from each lantern as it bobs, in its own light
    function ripples(o, k) {
      if (!o.rg || !o.rg.length) return;
      const depth = (o.v - wt) / (1 - wt), S = px.w * (cfg.size ?? .018) * (.45 + 1.1 * depth), bx = px.x + o.u * px.w, by = px.y + o.v * px.h + S * .12;
      g.save(); g.globalCompositeOperation = "lighter"; g.lineWidth = Math.max(.8, S * .045);
      for (const a of o.rg) { const q = a / 3.2, r = S * (.75 + 2.6 * q), al = (1 - q) * (1 - q) * .5 * k;
        g.strokeStyle = `rgba(255,186,105,${al.toFixed(3)})`; g.beginPath(); g.ellipse(bx, by, r, r * .28, 0, 0, 6.29); g.stroke(); }
      g.restore();
    }

    function draw(o, k, t, reflect) {
      // screen spot + size: farther (higher on the water) = smaller
      const depth = (o.v - wt) / (1 - wt), S = px.w * (cfg.size ?? .018) * (.45 + 1.1 * depth);
      const bx = px.x + o.u * px.w, by = px.y + o.v * px.h;
      const bobY = still.matches ? 0 : Math.sin(t * o.bob + o.ph) * S * .06;
      const tipX = still.matches ? 0 : Math.sin(t * .7 + o.ph) * o.tip, tipZ = still.matches ? 0 : Math.cos(t * .55 + o.ph * 1.3) * o.tip;
      const cy = Math.cos(o.yaw), sy = Math.sin(o.yaw), view = .42;   // camera looks down at the water a little
      const P = ([x, y, z]) => {
        x *= S; z *= S; y *= S;
        let X = x * cy - z * sy, Z = x * sy + z * cy, Y = y;                     // yaw
        Y += X * tipX + Z * tipZ;                                                // small tip
        const sx = X, sy2 = -Y * Math.cos(view) + Z * Math.sin(view);            // tilt to the camera
        return [bx + sx, (reflect ? by - sy2 * .9 + S * .05 : by + sy2) + bobY, Z * Math.cos(view) + Y * Math.sin(view)];
      };
      const v = corners(o.tall).map(P);
      const flick = .85 + .15 * Math.sin(t * 7.3 + o.flick) * Math.sin(t * 3.1 + o.flick * 2);
      const glow = k * o.lit * flick;
      g.save();
      if (reflect) { g.globalAlpha = .2 * k; }   // 12-19: ctx.filter blur cost 10 -> 2 fps; faint instead
      // the little boat: a dark wooden base a bit wider than the lantern, at the water line
      const base = [[-.62, 0, -.62], [.62, 0, -.62], [.62, 0, .62], [-.62, 0, .62], [-.62, -.1, -.62], [.62, -.1, -.62], [.62, -.1, .62], [-.62, -.1, .62]].map(P);
      g.beginPath(); [4, 5, 6, 7].forEach((i, j) => j ? g.lineTo(base[i][0], base[i][1]) : g.moveTo(base[i][0], base[i][1])); g.closePath();
      g.fillStyle = "rgba(48,26,12,.95)"; g.fill();
      for (const f of [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]) {
        g.beginPath(); f.forEach((i, j) => j ? g.lineTo(base[i][0], base[i][1]) : g.moveTo(base[i][0], base[i][1])); g.closePath();
        g.fillStyle = `rgba(${70 + 50 * glow * .5},${38 + 25 * glow * .5},16,.95)`; g.fill(); }
      g.beginPath(); [0, 1, 2, 3].forEach((i, j) => j ? g.lineTo(base[i][0], base[i][1]) : g.moveTo(base[i][0], base[i][1])); g.closePath();
      g.fillStyle = `rgba(${90 + 80 * glow},${52 + 50 * glow},20,.95)`; g.fill();
      // walls back-to-front by depth
      const faces = SIDES.map(f => ({ f, z: f.reduce((a, i) => a + v[i][2], 0) / 4 })).sort((a, b) => b.z - a.z);
      for (const { f, z } of faces) {
        const front = z < 0;
        g.beginPath(); f.forEach((i, j) => j ? g.lineTo(v[i][0], v[i][1]) : g.moveTo(v[i][0], v[i][1])); g.closePath();
        const top = (v[f[2]][1] + v[f[3]][1]) / 2, bot = (v[f[0]][1] + v[f[1]][1]) / 2;
        const gr = g.createLinearGradient(0, bot, 0, top);
        const [r, gg, b] = o.col;
        const lift = front ? 1 : .75;   // the inside of the far walls reads brighter through the open top
        gr.addColorStop(0, `rgba(${Math.min(255, r + 70 * glow)},${Math.min(255, gg + 90 * glow)},${b + 40 * glow},${(.92 * lift).toFixed(3)})`);
        gr.addColorStop(1, `rgba(${r * .55 + 40 * glow},${gg * .5 + 30 * glow},${b * .5},${(.85 * lift).toFixed(3)})`);
        g.fillStyle = gr; g.fill();
        g.lineWidth = Math.max(1, S * .045); g.strokeStyle = "rgba(60,30,14,.85)"; g.stroke();   // thin wooden frame
        const a0 = v[f[0]], a1 = v[f[1]], b1 = v[f[2]], b0 = v[f[3]];
        for (const fr of [.33, .66]) {   // two thin ribs across each paper wall
          g.beginPath(); g.moveTo(a0[0] + (b0[0] - a0[0]) * fr, a0[1] + (b0[1] - a0[1]) * fr);
          g.lineTo(a1[0] + (b1[0] - a1[0]) * fr, a1[1] + (b1[1] - a1[1]) * fr);
          g.lineWidth = Math.max(.6, S * .025); g.strokeStyle = "rgba(70,34,14,.55)"; g.stroke(); }
      }
      // open top: the dark-gold inside with the candle seen from above
      g.beginPath(); [4, 5, 6, 7].forEach((i, j) => j ? g.lineTo(v[i][0], v[i][1]) : g.moveTo(v[i][0], v[i][1])); g.closePath();
      g.fillStyle = `rgba(${120 + 120 * glow},${70 + 110 * glow},20,.9)`; g.fill();
      g.lineWidth = Math.max(1, S * .05); g.strokeStyle = "rgba(60,30,14,.9)"; g.stroke();
      g.restore();
      if (!reflect && glow > .02) {   // the light: a soft halo round the lantern and a pool of light on the water
        const cx = (v[0][0] + v[2][0] + v[4][0] + v[6][0]) / 4, cyy = (v[0][1] + v[6][1]) / 2;
        g.save(); g.globalCompositeOperation = "lighter";
        const h = g.createRadialGradient(cx, cyy, 0, cx, cyy, S * 2.2);
        h.addColorStop(0, `rgba(255,196,100,${(.45 * glow).toFixed(3)})`); h.addColorStop(1, "rgba(255,150,60,0)");
        g.fillStyle = h; g.beginPath(); g.arc(cx, cyy, S * 2.2, 0, 6.29); g.fill();
        g.translate(bx, by + S * .15); g.scale(1, .28);
        const p = g.createRadialGradient(0, 0, 0, 0, 0, S * 2.4);
        p.addColorStop(0, `rgba(255,170,70,${(.5 * glow).toFixed(3)})`); p.addColorStop(1, "rgba(255,140,50,0)");
        g.fillStyle = p; g.beginPath(); g.arc(0, 0, S * 2.4, 0, 6.29); g.fill();
        g.restore();
      }
    }

    function tick(now) {
      requestAnimationFrame(tick);
      if (document.hidden || now - last < 33) return;
      const dt = Math.min(.1, (now - last) / 1000); last = now; T += dt;
      const tm = root ? root.dataset.time : "night", want = tm === "night" ? 1 : tm === "evening" ? .75 : 0;
      vis += (want - vis) * Math.min(1, dt / 4);   // ~4 s fade, matching the engine's time glide
      g.clearRect(0, 0, W, H);
      if (vis < .01) return;
      const wind = (window.gardenSky && window.gardenSky.wind) || .2;
      for (const o of lan) {
        if (!still.matches) {
          const nu = o.u + o.vu * dt * (1 + 2.5 * wind), nv = o.v + o.vv * dt;
          if (water(nu, nv)) { o.u = nu; o.v = nv; } else { o.vu = -o.vu + R(-.0005, .0005); o.vv = -o.vv + R(-.0003, .0003); }
          o.yaw += o.spin * dt * (1 + wind);
          o.rg = (o.rg || []).map(a => a + dt).filter(a => a < 3.2);
          if (vis > .3 && (o.rk = (o.rk ?? R(0, 3)) - dt) <= 0) { o.rk = R(2, 3.5); o.rg.push(0);
            if ((o.rn = !o.rn) && L && L.rings) L.rings.push({ x: o.u, y: o.v + .004, r: 0, m: 22, v: .18 }); }   // every other one bends the reflection too
        }
      }
      lan.sort((a, b) => a.v - b.v);   // far first
      g.save(); g.globalAlpha = vis;
      for (const o of lan) ripples(o, vis);          // 12-20 rings on the water, under everything
      for (const o of lan) draw(o, vis, T, true);    // reflections first
      g.restore();
      g.save(); g.globalAlpha = vis;
      for (const o of lan) draw(o, vis, T, false);
      g.restore();
    }
    requestAnimationFrame(t => { last = t; tick(t); });
  }

  function start(tries) {
    const stage = document.querySelector(".stage"), fx = stage && stage.querySelector(":scope > .fx");
    const L = window.living;
    if (!fx || !L || !L.scene) return tries > 0 && setTimeout(() => start(tries - 1), 250);
    if (!L.scene.water) return;
    fetch(HERE + "addon.json?v=" + V).then(r => r.json()).then(cfg => {
      if (!lanternNight(cfg, new URLSearchParams(location.search))) return;
      const m = new Image(); m.decoding = "async";
      m.onload = () => build(stage, fx, cfg, m);
      m.src = new URL(L.scene.water, location.href).href;
    }).catch(e => console.error("addon lanterns", e));
  }
  start(80);
})();
