/* living-lens.js - screen effects for every Living Scene (12-18, Jason: "when it rains, can the rain fall on the camera
   ... where it beads on the camera and falls down"; "blooming and screen flare ... apply to everything we do").
   One canvas over the whole stage (picture + sky strip). It reads only shared engine values, never a scene's files:
     rain on the lens  sky.rain / sky.wind / sky.gale: beads land, grow, merge, then run down leaving a short wet trail;
                       wind pushes them sideways; they dry slowly when the rain stops
     bloom + flare     sky.sunPos (living-sky.js drawSun: x, y in the strip, strength a, low = near the horizon):
                       a soft glow round the sun and a few faint ghosts along the line through the centre, strongest
                       at golden hour; none at night or in rain
   30 fps cap, pauses while the tab is hidden; reduced motion: nothing is drawn (the scene itself shows the weather).
   Outcome: look_lens.py 12-18 (rain beads count, sun flare at evening, reduced motion = no canvas). */
Living.part("lens", LV => {
  const stage = LV.stage;
  let sky = {};   // the sky part may register after this one: read LV.sky every frame
  if (!stage || LV.calm) return;
  const cv = document.createElement("canvas"); cv.className = "lens"; cv.setAttribute("aria-hidden", "true");
  Object.assign(cv.style, { position: "absolute", inset: "0", width: "100%", height: "100%", pointerEvents: "none", zIndex: "6" });
  stage.append(cv);
  const ctx = cv.getContext("2d");
  let W = 0, H = 0, D = 1;
  const fit = () => { D = Math.min(1.5, devicePixelRatio || 1); W = cv.width = Math.round(cv.clientWidth * D); H = cv.height = Math.round(cv.clientHeight * D); };
  new ResizeObserver(fit).observe(cv); fit();
  // 12-20 perf: the sky band's place in the stage, cached (was two getBoundingClientRect per effect per frame = forced layout)
  let BAND = null; const bandRO = new ResizeObserver(() => { BAND = null; }); bandRO.observe(stage); setInterval(() => { BAND = null; }, 2000);
  const bandAt = band => { if (!BAND || BAND.el !== band) { bandRO.observe(band); const sr = stage.getBoundingClientRect(), br = band.getBoundingClientRect();
    BAND = { el: band, left: br.left - sr.left, top: br.top - sr.top, width: br.width, height: br.height }; } return BAND; };
  const R = (a, b) => a + Math.random() * (b - a);
  const beads = [];
  const MAX = 70;

  function bead(b, u) {   // a water drop on glass: clear middle, bright lower rim (sky light bent through it), dark upper edge, one glint
    const x = b.x * W, y = b.y * H, r = b.r * u, a = b.a;
    if (r < .6) return;
    ctx.save(); ctx.globalAlpha = a;
    const g = ctx.createRadialGradient(x, y + r * .25, r * .1, x, y, r);
    g.addColorStop(0, "rgba(255,255,255,.10)"); g.addColorStop(.75, "rgba(255,255,255,.04)"); g.addColorStop(1, "rgba(20,28,36,.28)");
    ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(x, y, r, r * 1.06, 0, 0, 7); ctx.fill();
    ctx.strokeStyle = "rgba(235,242,250,.35)"; ctx.lineWidth = Math.max(.6, r * .12);
    ctx.beginPath(); ctx.arc(x, y, r * .78, .25 * Math.PI, .75 * Math.PI); ctx.stroke();
    ctx.fillStyle = "rgba(255,255,255,.75)"; ctx.beginPath(); ctx.arc(x - r * .35, y - r * .4, Math.max(.5, r * .14), 0, 7); ctx.fill();
    ctx.restore();
  }

  function moonGlow(u) {   // 12-19 the moon's bloom: cool when high, warm and wider while it rises
    const p = sky.moonPos, band = stage.querySelector(".skyx");
    if (!p || !band || p.a < .05) return;
    const vis = p.a * (1 - Math.min(1, (sky.rain || 0) * 2)) * (1 - Math.min(1, (sky.cloud || 0) * 1.1)) * (1 - .85 * (sky.moonCover || 0));
    if (vis < .03) return;
    const br = bandAt(band), sr = { left: 0, top: 0 };
    const sx = (br.left - sr.left + p.x * br.width) * D, sy = (br.top - sr.top + p.y * br.height) * D, lo = p.low || 0, k = vis * (.6 + .6 * lo);
    const col = lo > .05 ? "255,205,160" : "205,218,255", R0 = W * (.28 + .2 * lo);
    ctx.save(); ctx.globalCompositeOperation = "screen";
    const bl = ctx.createRadialGradient(sx, sy, 0, sx, sy, R0);
    bl.addColorStop(0, `rgba(${col},${(.14 * k).toFixed(3)})`); bl.addColorStop(.35, `rgba(${col},${(.04 * k).toFixed(3)})`); bl.addColorStop(1, `rgba(${col},0)`);
    ctx.fillStyle = bl; ctx.fillRect(sx - R0, sy - R0, R0 * 2, R0 * 2); ctx.restore();
  }
  function flare(u) {
    const p = sky.sunPos, band = stage.querySelector(".skyx");
    if (!p || !band || p.a < .05) return;
    const cl = sky.cloud || 0, thru = cl > .15 && cl < .75 ? Math.sin((cl - .15) / .6 * Math.PI) : 0;   // thin cloud in front: a wider soft burst
    const vis = p.a * (1 - Math.min(1, (sky.rain || 0) * 2)) * Math.max(1 - Math.min(1, cl * 1.2), .6 * thru) * (sky.sunUp == null ? 1 : Math.min(1, Math.max(sky.sunUp, .5 * thru) * 2)) * (1 - .85 * (sky.sunCover || 0));   // 12-19 leaves over the sun (living-sky.js sunCover)
    if (vis < .03) return;
    const br = bandAt(band), sr = { left: 0, top: 0 };
    const sx = (br.left - sr.left + p.x * br.width) * D, sy = (br.top - sr.top + p.y * br.height) * D;
    const k = vis * (.45 + .55 * (p.low || 0));          // stronger low in the sky (golden hour)
    ctx.save(); ctx.globalCompositeOperation = "screen";
    const bl = ctx.createRadialGradient(sx, sy, 0, sx, sy, W * (.55 + .35 * thru));   // bloom: warm light spilling over the picture
    bl.addColorStop(0, `rgba(255,214,160,${(.22 * k).toFixed(3)})`); bl.addColorStop(.4, `rgba(255,190,130,${(.06 * k).toFixed(3)})`); bl.addColorStop(1, "rgba(255,190,130,0)");
    ctx.fillStyle = bl; ctx.fillRect(0, 0, W, H);
    const st = ctx.createLinearGradient(sx - W * .35, sy, sx + W * .35, sy);   // a faint horizontal streak through the sun
    st.addColorStop(0, "rgba(255,220,180,0)"); st.addColorStop(.5, `rgba(255,230,200,${(.10 * k).toFixed(3)})`); st.addColorStop(1, "rgba(255,220,180,0)");
    ctx.fillStyle = st; ctx.fillRect(sx - W * .35, sy - 1.5 * u, W * .7, 3 * u);
    const cx = W / 2, cy = H / 2;                         // ghosts along the line from the sun through the centre
    for (const [t, rr, col, al] of [[.45, 18, "255,236,190", .05], [.8, 9, "190,255,220", .06], [1.2, 34, "200,190,255", .035], [1.5, 14, "255,210,170", .05], [1.85, 52, "180,220,255", .025]]) {
      const gx = sx + (cx - sx) * t, gy = sy + (cy - sy) * t, R0 = rr * u;
      const gg = ctx.createRadialGradient(gx, gy, R0 * .2, gx, gy, R0);
      gg.addColorStop(0, `rgba(${col},${(al * k).toFixed(3)})`); gg.addColorStop(.85, `rgba(${col},${(al * k * .6).toFixed(3)})`); gg.addColorStop(1, `rgba(${col},0)`);
      ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(gx, gy, R0, 0, 7); ctx.fill();
    }
    ctx.restore();
  }

  let last = 0;
  function frame(ts) {
    requestAnimationFrame(frame);
    if (document.hidden || ts - last < 33) return;
    const dt = Math.min(.1, (ts - (last || ts)) / 1000); last = ts;
    sky = LV.sky || {};
    const u = H / 720, rain = sky ? sky.rain || 0 : 0, wind = sky ? sky.wind || 0 : 0, gale = sky ? sky.gale || 0 : 0;
    ctx.clearRect(0, 0, W, H);
    // land: more and faster in heavier rain; a gale flings them on almost sideways
    if (rain > .12 && beads.length < MAX && Math.random() < dt * rain * (5 + 10 * gale)) beads.push({ x: R(0, 1), y: R(-.02, .95), r: R(3, 9), vy: 0, a: 0, t: 0 });
    for (const b of beads) {
      b.t += dt; b.a = Math.min(1, b.a + dt * 4);
      if (rain < .08) b.r -= dt * .08;                                     // drying
      else b.r += dt * R(0, .35) * rain * (1 + gale);                       // more rain lands on it
      if (b.r > 12) { b.vy = Math.min(.25, b.vy + dt * .05 * (b.r / 12)); }   // heavy enough to run
      const sideways = (.004 + .03 * gale) * wind;
      b.y += b.vy * dt; b.x += sideways * dt * (b.vy > 0 ? 1 : .2);
      if (b.vy > 0 && Math.random() < dt * 3 && beads.length < MAX) { beads.push({ x: b.x + R(-.002, .002), y: b.y - b.r * u / H * 1.2, r: b.r * .3, vy: 0, a: .8, t: 0 }); b.r -= .08; }
    }
    for (let i = 0; i < beads.length; i++) for (let j = i + 1; j < beads.length; j++) {   // touching beads merge
      const a = beads[i], b = beads[j]; if (!a || !b) continue;
      const dx = (a.x - b.x) * W, dy = (a.y - b.y) * H, rr = (a.r + b.r) * u * .8;
      if (dx * dx + dy * dy < rr * rr) { const big = a.r >= b.r ? a : b, sm = big === a ? b : a; big.r = Math.sqrt(big.r * big.r + sm.r * sm.r); sm.r = 0; }
    }
    for (let i = beads.length - 1; i >= 0; i--) if (beads[i].r < .5 || beads[i].y > 1.1 || beads[i].x > 1.1 || beads[i].x < -.1) beads.splice(i, 1);
    if (rain > .5) { ctx.fillStyle = `rgba(190,200,212,${(.05 * (rain - .5)).toFixed(3)})`; ctx.fillRect(0, 0, W, H); }   // a wet lens softens the view a little
    for (const b of beads) bead(b, u);
    flare(u); moonGlow(u);
  }
  requestAnimationFrame(frame);
  LV.lens = { beads };   // read by the check scripts
});
